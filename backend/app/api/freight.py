from typing import Optional, List
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.freight_repository import (
    FreightRouteRepository,
    FreightRateSnapshotRepository,
)
from app.services.external_data.freight_route_adapter import FreightosRouteProvider
from app.services.external_data.adapter_interface import FreightRateProvider

router = APIRouter()


@router.get("/routes")
def list_routes(
    origin_warehouse_code: Optional[str] = None,
    destination_country: Optional[str] = None,
    db: Session = Depends(get_db),
):
    route_repo = FreightRouteRepository(db)
    routes = route_repo.list_active(
        origin_warehouse_code=origin_warehouse_code,
        destination_country=destination_country,
    )
    return [
        {
            "id": r.id,
            "origin_warehouse_code": r.origin_warehouse_code,
            "origin_country": r.origin_country,
            "destination_country": r.destination_country,
            "provider": r.provider,
            "multiplier": r.multiplier,
            "manual_rate_override_usd_per_feu": r.manual_rate_override_usd_per_feu,
            "is_active": r.is_active,
        }
        for r in routes
    ]


@router.get("/rates")
def list_rates(
    origin_warehouse_code: Optional[str] = None,
    destination_country: Optional[str] = None,
    start_date: Optional[str] = Query(None, description="Format: YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="Format: YYYY-MM-DD"),
    db: Session = Depends(get_db),
):
    route_repo = FreightRouteRepository(db)
    snapshot_repo = FreightRateSnapshotRepository(db)

    start = None
    end = None
    if start_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start_date format. Use YYYY-MM-DD")
    if end_date:
        try:
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end_date format. Use YYYY-MM-DD")

    if start or end or (origin_warehouse_code and destination_country):
        routes = route_repo.list_active(
            origin_warehouse_code=origin_warehouse_code,
            destination_country=destination_country,
        )
        if not routes:
            return []

        route_map = {r.id: r for r in routes}
        results = []
        for r_id in route_map:
            snapshots = snapshot_repo.list_by_route(r_id, start_date=start, end_date=end)
            r = route_map[r_id]
            for s in snapshots:
                results.append({
                    "route_id": r.id,
                    "origin_warehouse_code": r.origin_warehouse_code,
                    "origin_country": r.origin_country,
                    "destination_country": r.destination_country,
                    "snapshot_date": s.snapshot_date.strftime("%Y-%m-%d"),
                    "provider": s.provider,
                    "raw_provider_rate": s.raw_provider_rate,
                    "bdry_index_value": s.bdry_index_value,
                    "rate_origin": s.rate_origin,
                    "rate_destination": s.rate_destination,
                    "rate_currency": s.rate_currency,
                    "rate_container_type": s.rate_container_type,
                    "validity_start": s.validity_start.strftime("%Y-%m-%d") if s.validity_start else None,
                    "validity_end": s.validity_end.strftime("%Y-%m-%d") if s.validity_end else None,
                    "computed_rate_usd_per_feu": s.computed_rate_usd_per_feu,
                })
        return results

    routes = route_repo.list_active(
        origin_warehouse_code=origin_warehouse_code,
        destination_country=destination_country,
    )
    if not routes:
        return []

    route_map = {r.id: r for r in routes}
    snapshots = snapshot_repo.list_latest_per_route()
    results = []
    for s in snapshots:
        if s.route_id in route_map:
            r = route_map[s.route_id]
            results.append({
                "route_id": r.id,
                "origin_warehouse_code": r.origin_warehouse_code,
                "origin_country": r.origin_country,
                "destination_country": r.destination_country,
                "snapshot_date": s.snapshot_date.strftime("%Y-%m-%d"),
                "provider": s.provider,
                "raw_provider_rate": s.raw_provider_rate,
                "bdry_index_value": s.bdry_index_value,
                "rate_origin": s.rate_origin,
                "rate_destination": s.rate_destination,
                "rate_currency": s.rate_currency,
                "rate_container_type": s.rate_container_type,
                "validity_start": s.validity_start.strftime("%Y-%m-%d") if s.validity_start else None,
                "validity_end": s.validity_end.strftime("%Y-%m-%d") if s.validity_end else None,
                "computed_rate_usd_per_feu": s.computed_rate_usd_per_feu,
            })
    return results


@router.post("/refresh")
def refresh_freight_rates(db: Session = Depends(get_db)):
    provider = FreightosRouteProvider()
    routes = provider.fetch_route_rates()
    from app.services.freight_route_service import _apply_route_overrides
    _apply_route_overrides(db, routes)
    return {"status": "success", "refreshed_count": len(routes), "provider": provider.name()}

