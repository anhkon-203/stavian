from typing import Optional, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.ddp_engine_service import (
    calculate_ddp_for_lot,
    get_ddp_recommendations,
)

import time

router = APIRouter()

from app.services.cache_service import get_db_state_hash

_CACHE: dict[str, tuple[float, Any]] = {}
_CACHE_TTL = 86400.0  # 1 day cache since cache invalidates automatically on DB change


def _cache_get(key: str) -> Any | None:
    entry = _CACHE.get(key)
    if not entry:
        return None
    ts, data = entry
    if time.time() - ts > _CACHE_TTL:
        _CACHE.pop(key, None)
        return None
    return data


def _cache_set(key: str, data: Any) -> None:
    _CACHE[key] = (time.time(), data)


@router.get("/calculate")
def get_ddp_calculation(
    lot_number: str,
    destination_country: str,
    force: bool = Query(False, description="Bypass cache"),
    db: Session = Depends(get_db),
):
    db_hash = get_db_state_hash(db)
    cache_key = f"{db_hash}:calculate:{lot_number}:{destination_country}"
    if not force:
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

    result = calculate_ddp_for_lot(db, lot_number, destination_country)
    if not result:
        raise HTTPException(
            status_code=404,
            detail=f"Lot {lot_number} not found or calculation failed.",
        )
    _cache_set(cache_key, result)
    return result


@router.get("/recommendations")
def list_ddp_recommendations(
    warehouse_code: Optional[str] = None,
    sku_code: Optional[str] = None,
    force: bool = Query(False, description="Bypass cache"),
    db: Session = Depends(get_db),
):
    db_hash = get_db_state_hash(db)
    cache_key = f"{db_hash}:recommendations:{warehouse_code or '*'}:{sku_code or '*'}"
    if not force:
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

    result = get_ddp_recommendations(
        db, warehouse_code=warehouse_code, sku_code=sku_code
    )
    _cache_set(cache_key, result)
    return result
