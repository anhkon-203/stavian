"""
sap_repository.py
------------------
Repository OOP layer cho du lieu noi bo (SAP mock). Moi class ke thua
BaseRepository[T], them query method domain-specific — cung pattern voi
PriceRepository (app/repositories/price_repository.py).
"""
from datetime import date
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.sap_schema import (
    Warehouse,
    Sku,
    InventoryLot,
    PPContract,
    SalesOrder,
    CustomerBid,
    FinancingCost,
)
from app.repositories.base_repository import BaseRepository


class WarehouseRepository(BaseRepository[Warehouse]):
    def __init__(self, db: Session):
        super().__init__(Warehouse, db)

    def get_by_code(self, code: str) -> Optional[Warehouse]:
        return self.db.query(Warehouse).filter(Warehouse.code == code).first()

    def list_all(self) -> List[Warehouse]:
        return self.db.query(Warehouse).order_by(Warehouse.code).all()


class SkuRepository(BaseRepository[Sku]):
    def __init__(self, db: Session):
        super().__init__(Sku, db)

    def get_by_code(self, sku_code: str) -> Optional[Sku]:
        return self.db.query(Sku).filter(Sku.sku_code == sku_code).first()

    def list_by_commodity(self, commodity: Optional[str] = None) -> List[Sku]:
        query = self.db.query(Sku)
        if commodity is not None:
            query = query.filter(Sku.commodity == commodity.lower())
        return query.order_by(Sku.sku_code).all()


class InventoryLotRepository(BaseRepository[InventoryLot]):
    def __init__(self, db: Session):
        super().__init__(InventoryLot, db)

    def list_active(
        self, sku_id: Optional[int] = None, warehouse_id: Optional[int] = None
    ) -> List[InventoryLot]:
        query = self.db.query(InventoryLot).filter(InventoryLot.status == "active")
        if sku_id is not None:
            query = query.filter(InventoryLot.sku_id == sku_id)
        if warehouse_id is not None:
            query = query.filter(InventoryLot.warehouse_id == warehouse_id)
        return query.order_by(InventoryLot.import_date.asc()).all()


class PPContractRepository(BaseRepository[PPContract]):
    def __init__(self, db: Session):
        super().__init__(PPContract, db)

    def list_by_sku(self, sku_id: Optional[int] = None) -> List[PPContract]:
        query = self.db.query(PPContract)
        if sku_id is not None:
            query = query.filter(PPContract.sku_id == sku_id)
        return query.order_by(PPContract.start_date.desc()).all()


class SalesOrderRepository(BaseRepository[SalesOrder]):
    def __init__(self, db: Session):
        super().__init__(SalesOrder, db)

    def list_by_filters(
        self, sku_id: Optional[int] = None, market_country: Optional[str] = None
    ) -> List[SalesOrder]:
        query = self.db.query(SalesOrder)
        if sku_id is not None:
            query = query.filter(SalesOrder.sku_id == sku_id)
        if market_country is not None:
            query = query.filter(SalesOrder.market_country == market_country)
        return query.order_by(SalesOrder.order_date.desc()).all()


class CustomerBidRepository(BaseRepository[CustomerBid]):
    def __init__(self, db: Session):
        super().__init__(CustomerBid, db)

    def list_by_filters(
        self, sku_id: Optional[int] = None, market_country: Optional[str] = None
    ) -> List[CustomerBid]:
        query = self.db.query(CustomerBid)
        if sku_id is not None:
            query = query.filter(CustomerBid.sku_id == sku_id)
        if market_country is not None:
            query = query.filter(CustomerBid.market_country == market_country)
        return query.order_by(CustomerBid.bid_date.desc()).all()


class FinancingCostRepository(BaseRepository[FinancingCost]):
    def __init__(self, db: Session):
        super().__init__(FinancingCost, db)

    def get_by_lot(self, inventory_lot_id: int) -> Optional[FinancingCost]:
        return (
            self.db.query(FinancingCost)
            .filter(FinancingCost.inventory_lot_id == inventory_lot_id)
            .first()
        )

    def list_by_lots(self, inventory_lot_ids: List[int]) -> List[FinancingCost]:
        if not inventory_lot_ids:
            return []
        return (
            self.db.query(FinancingCost)
            .filter(FinancingCost.inventory_lot_id.in_(inventory_lot_ids))
            .order_by(FinancingCost.inventory_lot_id)
            .all()
        )
