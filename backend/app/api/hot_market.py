from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.hot_market_service import calculate_hot_market_ranking

router = APIRouter()


@router.get("/ranking")
def get_hot_market_ranking(
    commodity: str = Query(..., description="Commodity type e.g. pp, pe, pvc"),
    w_margin: float = Query(0.30, description="Weight for margin score"),
    w_volatility: float = Query(0.15, description="Weight for volatility score"),
    w_demand: float = Query(0.20, description="Weight for demand surge score"),
    w_producer_cost: float = Query(0.15, description="Weight for producer cost score"),
    w_spread: float = Query(0.20, description="Weight for spread score"),
    db: Session = Depends(get_db),
):
    if commodity.lower() not in ["pp", "pe", "pvc"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid commodity. Supported commodities: pp, pe, pvc",
        )

    # Validate weight sums roughly equal 1.0 (with floating tolerance)
    weight_sum = w_margin + w_volatility + w_demand + w_producer_cost + w_spread
    if not (0.99 <= weight_sum <= 1.01):
        raise HTTPException(
            status_code=400,
            detail=f"Sum of weights must be equal to 1.0. Current sum: {weight_sum}",
        )

    return calculate_hot_market_ranking(
        db,
        commodity=commodity,
        w_margin=w_margin,
        w_volatility=w_volatility,
        w_demand=w_demand,
        w_producer_cost=w_producer_cost,
        w_spread=w_spread,
    )
