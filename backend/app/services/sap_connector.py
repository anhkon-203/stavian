"""
sap_connector.py
-----------------
Interface chuan hoa cho du lieu noi bo (SAP + he thong noi bo).
MockSAPConnector doc tu SQLite local qua sap_repository.py.
Khi co API/DB SAP thuc, viet them RealSAPConnector(SAPConnector) goi SAP
truc tiep — cung interface nay, khong sua logic downstream (Luong 3, Luong 5).
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.repositories.sap_repository import (
    WarehouseRepository,
    SkuRepository,
    InventoryLotRepository,
    PPContractRepository,
    SalesOrderRepository,
    CustomerBidRepository,
    FinancingCostRepository,
)


class SAPConnector(ABC):
    """Interface chuan hoa cho du lieu noi bo (SAP + he thong noi bo)."""

    @abstractmethod
    def get_warehouses(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_skus(self, commodity: Optional[str] = None) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_inventory(
        self, sku_code: Optional[str] = None, warehouse_code: Optional[str] = None
    ) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_purchase_contracts(self, sku_code: Optional[str] = None) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_sales_orders(
        self, sku_code: Optional[str] = None, market_country: Optional[str] = None
    ) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_customer_bids(
        self, sku_code: Optional[str] = None, market_country: Optional[str] = None
    ) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_financing_cost(self, sku_code: Optional[str] = None) -> List[Dict[str, Any]]: ...


class MockSAPConnector(SAPConnector):
    """Doc du lieu mock tu SQLite local qua cac repository sap_repository.py."""

    def __init__(self, db: Session):
        self.db = db
        self._warehouse_repo = WarehouseRepository(db)
        self._sku_repo = SkuRepository(db)
        self._inventory_repo = InventoryLotRepository(db)
        self._contract_repo = PPContractRepository(db)
        self._order_repo = SalesOrderRepository(db)
        self._bid_repo = CustomerBidRepository(db)
        self._financing_repo = FinancingCostRepository(db)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_sku_id(self, sku_code: Optional[str]) -> Optional[int]:
        """Tra ve sku_id tu sku_code, hoac None neu khong loc theo sku.
        Neu sku_code khong ton tai, tra ve -1 (id khong bao gio khop) de
        cac ham goi sau tra list rong thay vi bo qua filter."""
        if not sku_code:
            return None
        sku = self._sku_repo.get_by_code(sku_code)
        return sku.id if sku else -1

    def _resolve_warehouse_id(self, warehouse_code: Optional[str]) -> Optional[int]:
        if not warehouse_code:
            return None
        wh = self._warehouse_repo.get_by_code(warehouse_code)
        return wh.id if wh else -1

    def _sku_lookup(self) -> Dict[int, Any]:
        """Fetch toan bo SKU de lookup O(1) khi serialize.
        Chap nhan duoc voi SQLite mock (bang nho); RealSAPConnector sau nay
        nen cache hoac lazy-load de tranh full-table scan tren SAP thuc."""
        return {s.id: s for s in self._sku_repo.list_by_commodity()}

    def _warehouse_lookup(self) -> Dict[int, Any]:
        """Fetch toan bo Warehouse de lookup O(1) khi serialize.
        Cung luu y ve hieu nang nhu _sku_lookup() o tren."""
        return {w.id: w for w in self._warehouse_repo.list_all()}

    # ------------------------------------------------------------------
    # SAPConnector implementation
    # ------------------------------------------------------------------

    def get_warehouses(self) -> List[Dict[str, Any]]:
        return [
            {"code": w.code, "name": w.name, "country": w.country, "region": w.region}
            for w in self._warehouse_repo.list_all()
        ]

    def get_skus(self, commodity: Optional[str] = None) -> List[Dict[str, Any]]:
        return [
            {
                "sku_code": s.sku_code,
                "commodity": s.commodity,
                "grade_name": s.grade_name,
                "description": s.description,
            }
            for s in self._sku_repo.list_by_commodity(commodity)
        ]

    def get_inventory(
        self, sku_code: Optional[str] = None, warehouse_code: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        sku_id = self._resolve_sku_id(sku_code)
        warehouse_id = self._resolve_warehouse_id(warehouse_code)
        skus = self._sku_lookup()
        warehouses = self._warehouse_lookup()
        lots = self._inventory_repo.list_active(sku_id=sku_id, warehouse_id=warehouse_id)
        
        # Lấy tỷ giá usd_vnd từ PriceData
        from app.models.schema import PriceData
        usd_vnd_rate = 25400.0
        try:
            latest = self.db.query(PriceData).order_by(PriceData.date.desc()).first()
            if latest and latest.usd_vnd and latest.usd_vnd > 0:
                usd_vnd_rate = float(latest.usd_vnd)
        except Exception:
            pass

        out = []
        for lot in lots:
            fob_usd = lot.fob_cost_usd_per_ton
            if (not fob_usd or fob_usd == 0) and lot.fob_cost_vnd_per_ton:
                fob_usd = round(lot.fob_cost_vnd_per_ton / usd_vnd_rate, 2)
            out.append({
                "lot_number": lot.lot_number,
                "sku_code": skus[lot.sku_id].sku_code,
                "grade_name": skus[lot.sku_id].grade_name,
                "commodity": skus[lot.sku_id].commodity,
                "warehouse_code": warehouses[lot.warehouse_id].code,
                "country": warehouses[lot.warehouse_id].country,
                "quantity_tons": lot.quantity_tons,
                "quantity_remaining_tons": lot.quantity_remaining_tons,
                "fob_cost_usd_per_ton": fob_usd,
                "fob_cost_vnd_per_ton": lot.fob_cost_vnd_per_ton,
                "import_date": lot.import_date.strftime("%Y-%m-%d"),
                "status": lot.status,
            })
        return out

    def get_purchase_contracts(self, sku_code: Optional[str] = None) -> List[Dict[str, Any]]:
        sku_id = self._resolve_sku_id(sku_code)
        skus = self._sku_lookup()
        contracts = self._contract_repo.list_by_sku(sku_id=sku_id)
        return [
            {
                "contract_number": c.contract_number,
                "sku_code": skus[c.sku_id].sku_code,
                "grade_name": skus[c.sku_id].grade_name,
                "supplier_name": c.supplier_name,
                "contract_price_usd_per_ton": c.contract_price_usd_per_ton,
                "quantity_tons": c.quantity_tons,
                "start_date": c.start_date.strftime("%Y-%m-%d"),
                "end_date": c.end_date.strftime("%Y-%m-%d"),
                "status": c.status,
            }
            for c in contracts
        ]

    def get_sales_orders(
        self, sku_code: Optional[str] = None, market_country: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        sku_id = self._resolve_sku_id(sku_code)
        skus = self._sku_lookup()
        orders = self._order_repo.list_by_filters(sku_id=sku_id, market_country=market_country)
        return [
            {
                "order_number": o.order_number,
                "sku_code": skus[o.sku_id].sku_code,
                "grade_name": skus[o.sku_id].grade_name,
                "customer_name": o.customer_name,
                "market_country": o.market_country,
                "sale_price_usd_per_ton": o.sale_price_usd_per_ton,
                "quantity_tons": o.quantity_tons,
                "order_date": o.order_date.strftime("%Y-%m-%d"),
                "status": o.status,
            }
            for o in orders
        ]

    def get_customer_bids(
        self, sku_code: Optional[str] = None, market_country: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        sku_id = self._resolve_sku_id(sku_code)
        skus = self._sku_lookup()
        bids = self._bid_repo.list_by_filters(sku_id=sku_id, market_country=market_country)
        return [
            {
                "sku_code": skus[b.sku_id].sku_code,
                "grade_name": skus[b.sku_id].grade_name,
                "customer_name": b.customer_name,
                "market_country": b.market_country,
                "bid_price_usd_per_ton": b.bid_price_usd_per_ton,
                "bid_date": b.bid_date.strftime("%Y-%m-%d"),
                "valid_until": b.valid_until.strftime("%Y-%m-%d"),
                "status": b.status,
            }
            for b in bids
        ]

    def get_financing_cost(self, sku_code: Optional[str] = None) -> List[Dict[str, Any]]:
        sku_id = self._resolve_sku_id(sku_code)
        skus = self._sku_lookup()
        lots = self._inventory_repo.list_active(sku_id=sku_id)
        lot_ids = [lot.id for lot in lots]
        lot_by_id = {lot.id: lot for lot in lots}
        records = self._financing_repo.list_by_lots(lot_ids)
        return [
            {
                "lot_number": lot_by_id[fc.inventory_lot_id].lot_number,
                "sku_code": skus[lot_by_id[fc.inventory_lot_id].sku_id].sku_code,
                "financing_rate_pct": fc.financing_rate_pct,
                "financing_days": fc.financing_days,
                "computed_cost_usd_per_ton": fc.computed_cost_usd_per_ton,
                "notes": fc.notes,
            }
            for fc in records
        ]
