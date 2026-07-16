from datetime import date
from typing import Any, Dict, List, Optional
import logging
import os
import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.repositories.freight_repository import (
    FreightRouteRepository,
    FreightRateSnapshotRepository,
)
from app.models.freight_schema import FreightRateSnapshot, FreightRoute
from app.services.external_data.freight_route_adapter import FreightosRouteProvider
from app.services.external_data.yqn_scraper import YQNRouteProvider

logger = logging.getLogger(__name__)


def _build_freight_provider():
    """
    Sprint 2 rebuild: chọn provider theo env FREIGHT_PROVIDER.
    - 'freightos' (default nếu có FREIGHTOS_API_KEY) → FreightosRouteProvider
    - 'yqn' (nếu có YQN_USERNAME & YQN_PASSWORD) → YQNRouteProvider (Playwright)
    - Không có gì → fallback rỗng
    """
    name = os.getenv("FREIGHT_PROVIDER", "").lower()
    if name == "yqn":
        logger.info("Freight provider: YQN (Playwright)")
        return YQNRouteProvider()
    if name == "freightos" and os.getenv("FREIGHTOS_API_KEY"):
        logger.info("Freight provider: Freightos")
        return FreightosRouteProvider()
    if os.getenv("YQN_USERNAME") and os.getenv("YQN_PASSWORD"):
        logger.info("Freight provider: YQN (auto-detected credentials)")
        return YQNRouteProvider()
    if os.getenv("FREIGHTOS_API_KEY"):
        logger.info("Freight provider: Freightos (auto-detected)")
        return FreightosRouteProvider()
    logger.warning("No freight provider configured — sẽ trả về rỗng")
    return FreightosRouteProvider()  # fallback object, không có key → trả []


_freight_provider = _build_freight_provider()


def _load_warehouse_route_map(db: Session) -> Dict[str, str]:
    try:
        from app.services.sap_connector import MockSAPConnector
        connector = MockSAPConnector(db)
        warehouses = connector.get_warehouses()
        result = {}
        for warehouse in warehouses:
            code = warehouse.get("code")
            country = warehouse.get("country")
            if code and country:
                result[code] = country
        return result
    except Exception as exc:
        logger.warning("Warehouse route map load failed: %s", exc)
        return {}


def _fallback_computed_rate(route: FreightRoute, bdry_index_value: Optional[float]) -> Optional[float]:
    if route.manual_rate_override_usd_per_feu is not None:
        return route.manual_rate_override_usd_per_feu
    if bdry_index_value is not None and bdry_index_value > 0:
        return round(bdry_index_value * route.multiplier, 2)
    return None


def _apply_route_overrides(db: Session, overrides: List[Dict[str, Any]]) -> None:
    route_repo = FreightRouteRepository(db)
    snapshot_repo = FreightRateSnapshotRepository(db)
    today = date.today()
    warehouse_country_map = _load_warehouse_route_map(db)

    for item in overrides:
        warehouse_code = item.get("origin_warehouse_code")
        destination_country = item.get("destination_country")
        rate = item.get("rate_usd_per_container")
        if not warehouse_code or not destination_country or rate is None:
            continue

        route = route_repo.get_by_warehouse_and_country(warehouse_code, destination_country)
        if not route:
            origin_country = item.get("origin_country") or warehouse_country_map.get(warehouse_code) or "Vietnam"
            route = FreightRoute(
                origin_warehouse_code=warehouse_code,
                origin_country=origin_country,
                destination_country=destination_country,
                origin_port_code=item.get("origin_port"),
                destination_port_code=item.get("destination_port"),
                provider=item.get("source", "freightos"),
                multiplier=1.0,
                manual_rate_override_usd_per_feu=float(rate),
                is_active=True,
            )
            db.add(route)
            db.flush()
        else:
            route.manual_rate_override_usd_per_feu = float(rate)
            if item.get("origin_country"):
                route.origin_country = item["origin_country"]
            elif warehouse_country_map.get(warehouse_code):
                route.origin_country = warehouse_country_map[warehouse_code]
            if item.get("source"):
                route.provider = item["source"]
            if item.get("origin_port"):
                route.origin_port_code = item["origin_port"]
            if item.get("destination_port"):
                route.destination_port_code = item["destination_port"]

        snapshot = snapshot_repo.get_by_route_and_date(route.id, today)
        if snapshot:
            snapshot.raw_provider_rate = float(rate)
            snapshot.computed_rate_usd_per_feu = float(rate)
            snapshot.provider = item.get("source", snapshot.provider)
        else:
            snapshot = FreightRateSnapshot(
                route_id=route.id,
                snapshot_date=today,
                provider=item.get("source", "freightos"),
                raw_provider_rate=float(rate),
                computed_rate_usd_per_feu=float(rate),
            )
            snapshot_repo.create(snapshot)

    db.commit()


def _build_rate_snapshot(
    route: FreightRoute,
    provider_rates: List[Dict[str, Any]],
    warehouse_country_map: Dict[str, str],
    bdry_index_value: Optional[float],
    today: date,
) -> Optional[FreightRateSnapshot]:
    matched = None
    for item in provider_rates:
        if item.get("origin_port") != route.origin_port_code:
            continue
        if item.get("destination_port") != route.destination_port_code:
            continue
        matched = item
        break

    if not matched:
        origin_country = warehouse_country_map.get(route.origin_warehouse_code)
        origin_port = route.origin_port_code or origin_country or route.origin_warehouse_code
        destination_port = route.destination_port_code or route.destination_country
        for item in provider_rates:
            if item.get("origin_port") != origin_port:
                continue
            if item.get("destination_port") != destination_port:
                continue
            matched = item
            break

    if matched:
        rate = matched.get("rate_usd_per_container")
        if rate is not None:
            return FreightRateSnapshot(
                route_id=route.id,
                snapshot_date=today,
                provider=matched.get("source", "freightos"),
                raw_provider_rate=float(rate),
                bdry_index_value=bdry_index_value,
                rate_origin=matched.get("origin_port"),
                rate_destination=matched.get("destination_port"),
                rate_currency=matched.get("currency", "USD"),
                rate_container_type=matched.get("container_type", "FEU"),
                validity_start=_parse_optional_date(matched.get("validity_start")),
                validity_end=_parse_optional_date(matched.get("validity_end")),
                computed_rate_usd_per_feu=float(rate),
            )

    computed_rate = _fallback_computed_rate(route, bdry_index_value)
    if computed_rate is None:
        return None

    return FreightRateSnapshot(
        route_id=route.id,
        snapshot_date=today,
        provider=route.provider,
        bdry_index_value=bdry_index_value,
        computed_rate_usd_per_feu=computed_rate,
    )


def _parse_optional_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except Exception:
        return None


def sync_today_freight_rates(db: Session, bdry_index_value: Optional[float] = None) -> Dict[str, Any]:
    route_repo = FreightRouteRepository(db)
    snapshot_repo = FreightRateSnapshotRepository(db)
    today = date.today()
    active_routes = route_repo.list_active()

    provider_rates = _freight_provider.fetch_route_rates()
    warehouse_country_map = _load_warehouse_route_map(db)
    synced_count = 0
    inserted_count = 0
    updated_count = 0
    skipped_count = 0
    provider_count = len(provider_rates)

    for route in active_routes:
        snapshot = _build_rate_snapshot(route, provider_rates, warehouse_country_map, bdry_index_value, today)
        if not snapshot:
            skipped_count += 1
            continue

        existing = snapshot_repo.get_by_route_and_date(route.id, today)
        if existing:
            existing.provider = snapshot.provider
            existing.raw_provider_rate = snapshot.raw_provider_rate
            existing.bdry_index_value = snapshot.bdry_index_value or existing.bdry_index_value
            existing.rate_origin = snapshot.rate_origin or existing.rate_origin
            existing.rate_destination = snapshot.rate_destination or existing.rate_destination
            existing.rate_currency = snapshot.rate_currency or existing.rate_currency
            existing.rate_container_type = snapshot.rate_container_type or existing.rate_container_type
            existing.validity_start = snapshot.validity_start or existing.validity_start
            existing.validity_end = snapshot.validity_end or existing.validity_end
            existing.computed_rate_usd_per_feu = snapshot.computed_rate_usd_per_feu
            updated_count += 1
        else:
            snapshot_repo.create(snapshot)
            inserted_count += 1
        synced_count += 1

    if provider_count > 0:
        _apply_route_overrides(db, provider_rates)

    db.commit()
    logger.info(
        "Freight sync completed for %s routes from %s provider records (inserted=%s, updated=%s, skipped=%s)",
        synced_count,
        provider_count,
        inserted_count,
        updated_count,
        skipped_count,
    )
    return {
        "status": "success",
        "synced_count": synced_count,
        "inserted_count": inserted_count,
        "updated_count": updated_count,
        "skipped_count": skipped_count,
        "provider_count": provider_count,
        "provider": _freight_provider.name(),
    }
