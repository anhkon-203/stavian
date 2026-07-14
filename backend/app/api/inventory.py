from typing import Optional, Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.inventory_recommendation_service import get_inventory_recommendations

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


@router.get("/recommendations")
def get_inventory_recommendation_report(
    warehouse_code: Optional[str] = None,
    sku_code: Optional[str] = None,
    safety_stock_threshold: float = Query(200.0, description="Safety stock threshold limit in tons"),
    force: bool = Query(False, description="Bypass cache"),
    db: Session = Depends(get_db),
):
    db_hash = get_db_state_hash(db)
    cache_key = f"{db_hash}:{warehouse_code or '*'}:{sku_code or '*'}:{safety_stock_threshold}"
    if not force:
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

    result = get_inventory_recommendations(
        db,
        warehouse_code=warehouse_code,
        sku_code=sku_code,
        safety_stock_threshold=safety_stock_threshold,
    )
    _cache_set(cache_key, result)
    return result
