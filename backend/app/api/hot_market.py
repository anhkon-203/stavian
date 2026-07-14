from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
import time
from typing import Any

from app.core.database import get_db
from app.services.hot_market_service import calculate_hot_market_ranking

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


@router.get("/ranking")
def get_hot_market_ranking(
    commodity: str = Query(..., description="Commodity type e.g. pp, pe, pvc"),
    w_margin: float = Query(0.30, description="Weight for margin score"),
    w_volatility: float = Query(0.15, description="Weight for volatility score"),
    w_demand: float = Query(0.20, description="Weight for demand surge score"),
    w_producer_cost: float = Query(0.15, description="Weight for producer cost score"),
    w_spread: float = Query(0.20, description="Weight for spread score"),
    force: bool = Query(False, description="Bypass cache"),
    db: Session = Depends(get_db),
):
    if commodity.lower() not in ["pp", "pe", "pvc"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid commodity. Supported commodities: pp, pe, pvc",
        )

    weight_sum = w_margin + w_volatility + w_demand + w_producer_cost + w_spread
    if not (0.99 <= weight_sum <= 1.01):
        raise HTTPException(
            status_code=400,
            detail=f"Sum of weights must be equal to 1.0. Current sum: {weight_sum}",
        )

    db_hash = get_db_state_hash(db)
    cache_key = f"{db_hash}:{commodity.lower()}:{w_margin}:{w_volatility}:{w_demand}:{w_producer_cost}:{w_spread}"
    if not force:
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

    result = calculate_hot_market_ranking(
        db,
        commodity=commodity,
        w_margin=w_margin,
        w_volatility=w_volatility,
        w_demand=w_demand,
        w_producer_cost=w_producer_cost,
        w_spread=w_spread,
    )
    _cache_set(cache_key, result)
    return result
