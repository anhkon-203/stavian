"""
financing_cost_service.py
-------------------------
Auto-calculate financing cost for inventory lots.

Rules:
- financing_rate_pct = manual override > rules > external > global default
- financing_days = manual override > rules > external > global default
- computed_cost_usd_per_ton = fob * rate_pct/100 * days/365
"""

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.sap_schema import InventoryLot, FinancingCost, Sku, Warehouse
from app.repositories.sap_repository import InventoryLotRepository, FinancingCostRepository

logger = logging.getLogger(__name__)

DEFAULT_RATE_PCT = 12.0
DEFAULT_DAYS = 30


def _resolve_rate_pct(existing_rate: Optional[float], rules: Optional[Dict[str, Any]]) -> float:
    if existing_rate is not None and existing_rate > 0:
        return float(existing_rate)
    if rules and "financing_rate_pct" in rules and rules["financing_rate_pct"] is not None:
        return float(rules["financing_rate_pct"])
    return DEFAULT_RATE_PCT


def _resolve_financing_days(existing_days: Optional[int], rules: Optional[Dict[str, Any]]) -> int:
    if existing_days is not None and existing_days > 0:
        return int(existing_days)
    if rules and "financing_days" in rules and rules["financing_days"] is not None:
        return int(rules["financing_days"])
    return DEFAULT_DAYS


def _compute_cost(fob: float, rate_pct: float, days: int) -> float:
    if fob <= 0 or rate_pct <= 0 or days <= 0:
        return 0.0
    return round(fob * (rate_pct / 100.0) * (days / 365.0), 2)


def get_financing_cost_for_lot(
    db: Session,
    lot: InventoryLot,
    rules: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    fc_repo = FinancingCostRepository(db)
    fc = fc_repo.get_by_lot(lot.id)

    if fc and fc.computed_cost_usd_per_ton is not None:
        return {
            "financing_rate_pct": fc.financing_rate_pct,
            "financing_days": fc.financing_days,
            "computed_cost_usd_per_ton": float(fc.computed_cost_usd_per_ton),
        }

    rate_pct = _resolve_rate_pct(fc.financing_rate_pct if fc else None, rules)
    days = _resolve_financing_days(fc.financing_days if fc else None, rules)
    cost = _compute_cost(float(lot.fob_cost_usd_per_ton), rate_pct, days)

    return {
        "financing_rate_pct": rate_pct,
        "financing_days": days,
        "computed_cost_usd_per_ton": cost,
    }


def auto_calculate_financing_costs(
    db: Session,
    sku_code: Optional[str] = None,
    warehouse_code: Optional[str] = None,
    rules: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    lot_repo = InventoryLotRepository(db)
    query = db.query(InventoryLot).filter(InventoryLot.status == "active")

    if warehouse_code:
        warehouse = db.query(Warehouse).filter(Warehouse.code == warehouse_code).first()
        if warehouse:
            query = query.filter(InventoryLot.warehouse_id == warehouse.id)

    lots = query.all()
    updated_count = 0
    skipped_count = 0
    fc_repo = FinancingCostRepository(db)

    for lot in lots:
        if sku_code:
            sku = db.query(Sku).filter(Sku.id == lot.sku_id).first()
            if not sku or sku.sku_code != sku_code:
                skipped_count += 1
                continue

        financing = get_financing_cost_for_lot(db, lot, rules=rules)
        fc = fc_repo.get_by_lot(lot.id)
        if not fc:
            fc = FinancingCost(
                inventory_lot_id=lot.id,
                financing_rate_pct=financing["financing_rate_pct"],
                financing_days=financing["financing_days"],
                computed_cost_usd_per_ton=financing["computed_cost_usd_per_ton"],
                notes="auto_calculated",
            )
            db.add(fc)
        else:
            fc.financing_rate_pct = financing["financing_rate_pct"]
            fc.financing_days = financing["financing_days"]
            fc.computed_cost_usd_per_ton = financing["computed_cost_usd_per_ton"]
            fc.notes = "auto_calculated"
        updated_count += 1

    db.commit()
    logger.info(
        "Auto-calculated financing costs: updated=%s, skipped=%s",
        updated_count,
        skipped_count,
    )
    return {"updated_count": updated_count, "skipped_count": skipped_count}
