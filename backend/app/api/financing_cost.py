from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.financing_cost_service import get_financing_cost_for_lot, auto_calculate_financing_costs
from app.repositories.sap_repository import InventoryLotRepository
from app.models.sap_schema import InventoryLot

router = APIRouter()


@router.get("/lot/{lot_number}")
def get_financing_cost_for_lot_endpoint(lot_number: str, db: Session = Depends(get_db)):
    lot = InventoryLotRepository(db).db.query(InventoryLot).filter(InventoryLot.lot_number == lot_number).first()
    if not lot:
        return {"detail": "Lot not found"}
    return get_financing_cost_for_lot(db, lot)


@router.post("/recalculate")
def recalculate_financing_costs(
    sku_code: Optional[str] = None,
    warehouse_code: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return auto_calculate_financing_costs(db, sku_code=sku_code, warehouse_code=warehouse_code)
