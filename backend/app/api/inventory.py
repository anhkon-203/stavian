from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.inventory_recommendation_service import get_inventory_recommendations

router = APIRouter()


@router.get("/recommendations")
def get_inventory_recommendation_report(
    warehouse_code: Optional[str] = None,
    sku_code: Optional[str] = None,
    safety_stock_threshold: float = Query(200.0, description="Safety stock threshold limit in tons"),
    db: Session = Depends(get_db),
):
    return get_inventory_recommendations(
        db,
        warehouse_code=warehouse_code,
        sku_code=sku_code,
        safety_stock_threshold=safety_stock_threshold,
    )
