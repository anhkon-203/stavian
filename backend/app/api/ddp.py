from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.ddp_engine_service import (
    calculate_ddp_for_lot,
    get_ddp_recommendations,
)

router = APIRouter()


@router.get("/calculate")
def get_ddp_calculation(
    lot_number: str,
    destination_country: str,
    db: Session = Depends(get_db),
):
    result = calculate_ddp_for_lot(db, lot_number, destination_country)
    if not result:
        raise HTTPException(
            status_code=404,
            detail=f"Lot {lot_number} not found or calculation failed.",
        )
    return result


@router.get("/recommendations")
def list_ddp_recommendations(
    warehouse_code: Optional[str] = None,
    sku_code: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return get_ddp_recommendations(
        db, warehouse_code=warehouse_code, sku_code=sku_code
    )
