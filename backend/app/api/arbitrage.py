import time
from typing import Optional, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.arbitrage_service import get_arbitrage_recommendations
from app.services.cache_service import get_db_state_hash

router = APIRouter()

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
def get_arbitrage_report(
    commodity: Optional[str] = Query(None, description="Filter by commodity e.g. pp, pe, pvc"),
    source_type: Optional[str] = Query(None, description="Filter by sourcing type: inventory, contract, spot"),
    force: bool = Query(False, description="Bypass cache"),
    db: Session = Depends(get_db),
):
    if commodity and commodity.lower() not in ["pp", "pe", "pvc"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid commodity. Supported commodities: pp, pe, pvc",
        )

    db_hash = get_db_state_hash(db)
    cache_key = f"{db_hash}:arbitrage:{commodity.lower() if commodity else 'all'}:{source_type.lower() if source_type else 'all'}"
    
    if not force:
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

    result = get_arbitrage_recommendations(db, commodity=commodity, source_type=source_type)
    _cache_set(cache_key, result)
    return result
