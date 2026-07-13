# SAP Connector (Mock) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a mock SAP/internal-data connector (warehouses, inventory lots, PP contracts, sales orders, customer bids, financing cost placeholder) with a swappable interface, backed by new SQLite tables, exposed via REST API, so Luồng 3 (DDP engine) and Luồng 5 (inventory recommendation) can be built against it.

**Architecture:** Follows the existing layered pattern (`api/` → `services/` → `repositories/` → `models/`). New SQLAlchemy models live in `app/models/sap_schema.py` (separate file, kept apart from the price/forecast domain in `schema.py`). Six repositories extend the existing generic `BaseRepository[T]`. A `SAPConnector` abstract base class defines the read interface; `MockSAPConnector` is the only implementation for now, reading through the repositories. A new router at `/api/sap` exposes it. A seed script populates realistic sample data (Vietnam warehouses, Asian export markets).

**Tech Stack:** FastAPI, SQLAlchemy 2.0, SQLite (existing `stavian.db`), Python 3.11 (`.venv311`). No new dependencies.

**Important — no git repository:** `D:\workspace\stavian` is not a git repo (confirmed at session start). Every "commit" step from the standard template is replaced with a **verify** step (run a script, inspect printed output). Do not attempt `git add`/`git commit` while executing this plan.

**No test framework installed:** `requirements.txt` has no `pytest`. The codebase's existing convention for tests is a standalone script using plain `assert` + `print`, run directly with `python` (see `backend/test_api_server.py`, `backend/test_forecasting.py`). This plan follows the same convention — no new dependency is added.

---

## Task 1: SAP data models

**Files:**
- Create: `D:\workspace\stavian\backend\app\models\sap_schema.py`

- [ ] **Step 1: Write the models file**

```python
"""
sap_schema.py
--------------
Mo hinh du lieu noi bo (SAP + he thong noi bo) dung cho Luong 3 (DDP engine)
va Luong 5 (kien nghi ton kho). Day la mock/stub — khi co API/DB SAP thuc,
chi can them RealSAPConnector (app/services/sap_connector.py) doc tu nguon
thuc, khong sua model nay.
"""
from sqlalchemy import Column, Integer, String, Float, Date, ForeignKey
from app.core.database import Base


class Warehouse(Base):
    __tablename__ = "sap_warehouses"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, nullable=False, index=True)  # "HCM01"
    name = Column(String, nullable=False)                           # "Kho Ho Chi Minh 01"
    country = Column(String, nullable=False)                        # "Vietnam"
    region = Column(String, nullable=False)                         # "Southeast Asia"


class Sku(Base):
    __tablename__ = "sap_skus"

    id = Column(Integer, primary_key=True, index=True)
    sku_code = Column(String, unique=True, nullable=False, index=True)  # "PP-J340-HOMO"
    commodity = Column(String, nullable=False, index=True)              # "pp" | "pe" | "pvc"
    grade_name = Column(String, nullable=False)                         # "PP Homopolymer Injection J340"
    description = Column(String, nullable=True)


class InventoryLot(Base):
    __tablename__ = "sap_inventory_lots"

    id = Column(Integer, primary_key=True, index=True)
    lot_number = Column(String, unique=True, nullable=False, index=True)
    sku_id = Column(Integer, ForeignKey("sap_skus.id"), nullable=False, index=True)
    warehouse_id = Column(Integer, ForeignKey("sap_warehouses.id"), nullable=False, index=True)
    quantity_tons = Column(Float, nullable=False)             # so luong nhap ban dau
    quantity_remaining_tons = Column(Float, nullable=False)   # so luong con lai (giam khi ban)
    fob_cost_usd_per_ton = Column(Float, nullable=False)       # gia von FOB cua lo nay
    import_date = Column(Date, nullable=False)
    status = Column(String, nullable=False, default="active")  # "active" | "depleted"


class PPContract(Base):
    __tablename__ = "sap_pp_contracts"

    id = Column(Integer, primary_key=True, index=True)
    contract_number = Column(String, unique=True, nullable=False, index=True)
    sku_id = Column(Integer, ForeignKey("sap_skus.id"), nullable=False, index=True)
    supplier_name = Column(String, nullable=False)
    contract_price_usd_per_ton = Column(Float, nullable=False)
    quantity_tons = Column(Float, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(String, nullable=False, default="active")  # "active" | "expired" | "cancelled"


class SalesOrder(Base):
    __tablename__ = "sap_sales_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String, unique=True, nullable=False, index=True)
    sku_id = Column(Integer, ForeignKey("sap_skus.id"), nullable=False, index=True)
    customer_name = Column(String, nullable=False)
    market_country = Column(String, nullable=False, index=True)  # thi truong dich, VD "Philippines"
    sale_price_usd_per_ton = Column(Float, nullable=False)
    quantity_tons = Column(Float, nullable=False)
    order_date = Column(Date, nullable=False)
    status = Column(String, nullable=False, default="confirmed")  # "confirmed" | "delivered" | "cancelled"


class CustomerBid(Base):
    __tablename__ = "sap_customer_bids"

    id = Column(Integer, primary_key=True, index=True)
    sku_id = Column(Integer, ForeignKey("sap_skus.id"), nullable=False, index=True)
    customer_name = Column(String, nullable=False)
    market_country = Column(String, nullable=False, index=True)
    bid_price_usd_per_ton = Column(Float, nullable=False)
    bid_date = Column(Date, nullable=False)
    valid_until = Column(Date, nullable=False)
    status = Column(String, nullable=False, default="open")  # "open" | "won" | "lost" | "expired"


class FinancingCost(Base):
    """Placeholder — cach tinh chi phi tai chinh se duoc business xac nhan sau.
    Field co san de Luong 3 (DDP) cam vao cong thuc khi logic duoc dinh nghia."""
    __tablename__ = "sap_financing_costs"

    id = Column(Integer, primary_key=True, index=True)
    inventory_lot_id = Column(Integer, ForeignKey("sap_inventory_lots.id"), nullable=False, index=True)
    financing_rate_pct = Column(Float, nullable=True)         # % lai vay/nam, de trong cho business
    financing_days = Column(Integer, nullable=True)            # so ngay tai tro von, de trong cho business
    computed_cost_usd_per_ton = Column(Float, nullable=True)  # ket qua tinh (neu co), de trong
    notes = Column(String, nullable=True)
```

- [ ] **Step 2: Verify the models import and register with Base**

Run:
```bash
cd D:\workspace\stavian\backend && .venv311\Scripts\python.exe -c "from app.models import sap_schema; print([t for t in sap_schema.Base.metadata.tables.keys() if t.startswith('sap_')])"
```
Expected output (order may vary):
```
['sap_warehouses', 'sap_skus', 'sap_inventory_lots', 'sap_pp_contracts', 'sap_sales_orders', 'sap_customer_bids', 'sap_financing_costs']
```
If it raises `ModuleNotFoundError` or `ImportError`, fix the file before proceeding.

---

## Task 2: SAP repositories

**Files:**
- Create: `D:\workspace\stavian\backend\app\repositories\sap_repository.py`
- Modify: `D:\workspace\stavian\backend\app\repositories\__init__.py`

- [ ] **Step 1: Write the repository file**

```python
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
        if commodity:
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
        if market_country:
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
        if market_country:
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
            .all()
        )
```

- [ ] **Step 2: Update the repositories package `__init__.py`**

Read current content first (already read — it exports `BaseRepository`, `PriceRepository`, `EventRepository`). Replace the whole file:

```python
"""
Repositories package — OOP data access layer for Stavian.
"""
from app.repositories.base_repository import BaseRepository
from app.repositories.price_repository import PriceRepository
from app.repositories.event_repository import EventRepository
from app.repositories.sap_repository import (
    WarehouseRepository,
    SkuRepository,
    InventoryLotRepository,
    PPContractRepository,
    SalesOrderRepository,
    CustomerBidRepository,
    FinancingCostRepository,
)

__all__ = [
    "BaseRepository",
    "PriceRepository",
    "EventRepository",
    "WarehouseRepository",
    "SkuRepository",
    "InventoryLotRepository",
    "PPContractRepository",
    "SalesOrderRepository",
    "CustomerBidRepository",
    "FinancingCostRepository",
]
```

- [ ] **Step 3: Verify repositories work against an in-memory DB**

Run:
```bash
cd D:\workspace\stavian\backend && .venv311\Scripts\python.exe -c "
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.database import Base
from app.models.sap_schema import Warehouse
from app.repositories.sap_repository import WarehouseRepository
from datetime import date

engine = create_engine('sqlite:///:memory:')
Base.metadata.create_all(bind=engine)
db = sessionmaker(bind=engine)()

repo = WarehouseRepository(db)
repo.save(Warehouse(code='HCM01', name='Kho HCM 01', country='Vietnam', region='Southeast Asia'))
found = repo.get_by_code('HCM01')
assert found is not None and found.name == 'Kho HCM 01'
assert len(repo.list_all()) == 1
print('OK: WarehouseRepository works')
"
```
Expected output: `OK: WarehouseRepository works`
If it raises an error, fix `sap_repository.py` before proceeding.

---

## Task 3: SAPConnector interface + MockSAPConnector

**Files:**
- Create: `D:\workspace\stavian\backend\app\services\sap_connector.py`

- [ ] **Step 1: Write the connector file**

```python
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
        return {s.id: s for s in self._sku_repo.list_by_commodity()}

    def _warehouse_lookup(self) -> Dict[int, Any]:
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
        return [
            {
                "lot_number": lot.lot_number,
                "sku_code": skus[lot.sku_id].sku_code,
                "grade_name": skus[lot.sku_id].grade_name,
                "commodity": skus[lot.sku_id].commodity,
                "warehouse_code": warehouses[lot.warehouse_id].code,
                "country": warehouses[lot.warehouse_id].country,
                "quantity_tons": lot.quantity_tons,
                "quantity_remaining_tons": lot.quantity_remaining_tons,
                "fob_cost_usd_per_ton": lot.fob_cost_usd_per_ton,
                "import_date": lot.import_date.strftime("%Y-%m-%d"),
                "status": lot.status,
            }
            for lot in lots
        ]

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
```

- [ ] **Step 2: Verify the connector against an in-memory DB with seeded rows**

Run:
```bash
cd D:\workspace\stavian\backend && .venv311\Scripts\python.exe -c "
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.database import Base
from app.models.sap_schema import Warehouse, Sku, InventoryLot, FinancingCost
from app.services.sap_connector import MockSAPConnector

engine = create_engine('sqlite:///:memory:')
Base.metadata.create_all(bind=engine)
db = sessionmaker(bind=engine)()

wh = Warehouse(code='HCM01', name='Kho HCM 01', country='Vietnam', region='Southeast Asia')
sku = Sku(sku_code='PP-J340-HOMO', commodity='pp', grade_name='PP Homopolymer Injection J340')
db.add_all([wh, sku]); db.commit(); db.refresh(wh); db.refresh(sku)

lot = InventoryLot(
    lot_number='LOT-001', sku_id=sku.id, warehouse_id=wh.id,
    quantity_tons=500.0, quantity_remaining_tons=500.0,
    fob_cost_usd_per_ton=900.0, import_date=date(2026, 6, 1), status='active',
)
db.add(lot); db.commit(); db.refresh(lot)
db.add(FinancingCost(inventory_lot_id=lot.id, notes='Cho business xac nhan'))
db.commit()

connector = MockSAPConnector(db)
inv = connector.get_inventory()
assert len(inv) == 1 and inv[0]['sku_code'] == 'PP-J340-HOMO' and inv[0]['fob_cost_usd_per_ton'] == 900.0
inv_filtered = connector.get_inventory(sku_code='NONEXISTENT')
assert inv_filtered == []
fin = connector.get_financing_cost()
assert len(fin) == 1 and fin[0]['financing_rate_pct'] is None
print('OK: MockSAPConnector works')
"
```
Expected output: `OK: MockSAPConnector works`
If it fails, fix `sap_connector.py` before proceeding (common mistake: forgetting `_resolve_sku_id`/`_resolve_warehouse_id` returning `-1` for unknown codes so filters correctly yield empty lists).

---

## Task 4: SAP API router

**Files:**
- Create: `D:\workspace\stavian\backend\app\api\sap.py`

- [ ] **Step 1: Write the router file**

Router stays thin — it only calls `MockSAPConnector`, matching the convention in `app/api/alerts.py` and `app/api/data.py` (business logic lives in services, not routers).

```python
# backend/app/api/sap.py
from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.sap_connector import MockSAPConnector

router = APIRouter()


@router.get("/warehouses")
def list_warehouses(db: Session = Depends(get_db)):
    return MockSAPConnector(db).get_warehouses()


@router.get("/skus")
def list_skus(
    commodity: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_skus(commodity=commodity)


@router.get("/inventory")
def list_inventory(
    sku_code: Optional[str] = None,
    warehouse_code: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_inventory(sku_code=sku_code, warehouse_code=warehouse_code)


@router.get("/contracts")
def list_contracts(
    sku_code: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_purchase_contracts(sku_code=sku_code)


@router.get("/sales-orders")
def list_sales_orders(
    sku_code: Optional[str] = None,
    market_country: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_sales_orders(sku_code=sku_code, market_country=market_country)


@router.get("/bids")
def list_bids(
    sku_code: Optional[str] = None,
    market_country: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_customer_bids(sku_code=sku_code, market_country=market_country)


@router.get("/financing-cost")
def list_financing_cost(
    sku_code: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_financing_cost(sku_code=sku_code)
```

- [ ] **Step 2: Register the router in `main.py`**

Read `D:\workspace\stavian\backend\app\main.py` first (already read — line 28 imports routers, lines 208-212 register them). Apply this edit:

Change line 28 from:
```python
from app.api import data, document, forecast, chat, alerts
```
to:
```python
from app.api import data, document, forecast, chat, alerts, sap
```

Change lines 208-212 from:
```python
app.include_router(data.router, prefix="/api/data", tags=["Data"])
app.include_router(document.router, prefix="/api/document", tags=["Document"])
app.include_router(forecast.router, prefix="/api/forecast", tags=["Forecast"])
app.include_router(chat.router, prefix="/api/chat", tags=["Chat"])
app.include_router(alerts.router, prefix="/api/alerts", tags=["Alerts"])
```
to:
```python
app.include_router(data.router, prefix="/api/data", tags=["Data"])
app.include_router(document.router, prefix="/api/document", tags=["Document"])
app.include_router(forecast.router, prefix="/api/forecast", tags=["Forecast"])
app.include_router(chat.router, prefix="/api/chat", tags=["Chat"])
app.include_router(alerts.router, prefix="/api/alerts", tags=["Alerts"])
app.include_router(sap.router, prefix="/api/sap", tags=["SAP (Mock)"])
```

Also add `sap_schema` to the table-creation import so `Base.metadata.create_all` picks up the new tables. Change line 30 from:
```python
from app.models.schema import PriceData, MarketEvent, Document, PriceAlert, AlertEvent
```
to:
```python
from app.models.schema import PriceData, MarketEvent, Document, PriceAlert, AlertEvent
from app.models import sap_schema  # noqa: F401 - ensures SAP mock tables register with Base.metadata
```

- [ ] **Step 3: Verify the app still imports cleanly and the new tables get created**

Run:
```bash
cd D:\workspace\stavian\backend && .venv311\Scripts\python.exe -c "
from app.main import app
tables = [t for t in app.router.routes]
sap_routes = [r.path for r in app.router.routes if r.path.startswith('/api/sap')]
print(sorted(sap_routes))
"
```
Expected output (order may vary):
```
['/api/sap/bids', '/api/sap/contracts', '/api/sap/financing-cost', '/api/sap/inventory', '/api/sap/sales-orders', '/api/sap/skus', '/api/sap/warehouses']
```
If it raises an `ImportError`, check that `app/api/sap.py` has no typos and `main.py`'s new import line is correct.

---

## Task 5: Seed script for sample data

**Files:**
- Create: `D:\workspace\stavian\backend\scripts\seed_sap_mock_data.py`

- [ ] **Step 1: Write the seed script**

Follows the idempotent pattern from `backend/scripts/seed_market_events.py` (check-before-insert, safe to re-run). Warehouses are in Vietnam (Ho Chi Minh, Hai Phong); sales orders and bids are spread across Asian export markets (Philippines, Indonesia, Thailand, Bangladesh, China).

```python
"""
seed_sap_mock_data.py
-----------------------
Seed du lieu mau cho SAP mock connector (dung cho Luong 3, Luong 5).
Idempotent: kiem tra ton tai truoc khi insert, an toan de chay lai nhieu lan.
"""
import os
import sys
from datetime import date

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal, engine, Base
from app.models import sap_schema  # noqa: F401 - ensures tables registered with Base.metadata
from app.models.sap_schema import (
    Warehouse,
    Sku,
    InventoryLot,
    PPContract,
    SalesOrder,
    CustomerBid,
    FinancingCost,
)

WAREHOUSES = [
    {"code": "HCM01", "name": "Kho Ho Chi Minh 01", "country": "Vietnam", "region": "Southeast Asia"},
    {"code": "HPH01", "name": "Kho Hai Phong 01", "country": "Vietnam", "region": "Southeast Asia"},
]

SKUS = [
    {"sku_code": "PP-J340-HOMO", "commodity": "pp", "grade_name": "PP Homopolymer Injection J340", "description": "Injection molding grade"},
    {"sku_code": "PP-K490-COPO", "commodity": "pp", "grade_name": "PP Copolymer Film K490", "description": "Film grade copolymer"},
    {"sku_code": "PE-2426H-LD", "commodity": "pe", "grade_name": "LDPE Film 2426H", "description": "Film grade LDPE"},
    {"sku_code": "PE-5502-HD", "commodity": "pe", "grade_name": "HDPE Blow Molding 5502", "description": "Blow molding grade HDPE"},
    {"sku_code": "PVC-SG5", "commodity": "pvc", "grade_name": "PVC Suspension SG-5", "description": "General purpose suspension PVC"},
    {"sku_code": "PVC-P440", "commodity": "pvc", "grade_name": "PVC Paste Resin P440", "description": "Paste resin grade PVC"},
]

# lot_number, sku_code, warehouse_code, quantity_tons, fob_cost_usd_per_ton, import_date
INVENTORY_LOTS = [
    ("LOT-PPJ340-01", "PP-J340-HOMO", "HCM01", 500.0, 890.0, date(2026, 5, 10)),
    ("LOT-PPJ340-02", "PP-J340-HOMO", "HPH01", 300.0, 905.0, date(2026, 6, 15)),
    ("LOT-PPK490-01", "PP-K490-COPO", "HCM01", 400.0, 950.0, date(2026, 5, 20)),
    ("LOT-PPK490-02", "PP-K490-COPO", "HPH01", 250.0, 965.0, date(2026, 6, 25)),
    ("LOT-PE2426-01", "PE-2426H-LD", "HCM01", 350.0, 870.0, date(2026, 5, 5)),
    ("LOT-PE2426-02", "PE-2426H-LD", "HPH01", 200.0, 885.0, date(2026, 6, 10)),
    ("LOT-PE5502-01", "PE-5502-HD", "HCM01", 450.0, 860.0, date(2026, 5, 15)),
    ("LOT-PE5502-02", "PE-5502-HD", "HPH01", 300.0, 875.0, date(2026, 6, 20)),
    ("LOT-PVCSG5-01", "PVC-SG5", "HCM01", 600.0, 780.0, date(2026, 5, 1)),
    ("LOT-PVCSG5-02", "PVC-SG5", "HPH01", 400.0, 795.0, date(2026, 6, 5)),
    ("LOT-PVCP440-01", "PVC-P440", "HCM01", 250.0, 820.0, date(2026, 5, 25)),
    ("LOT-PVCP440-02", "PVC-P440", "HPH01", 150.0, 835.0, date(2026, 6, 30)),
]

# contract_number, sku_code, supplier_name, contract_price_usd_per_ton, quantity_tons, start_date, end_date
PP_CONTRACTS = [
    ("PPC-2026-001", "PP-J340-HOMO", "PetroVietnam Trading", 875.0, 1000.0, date(2026, 1, 1), date(2026, 12, 31)),
    ("PPC-2026-002", "PP-K490-COPO", "Formosa Plastics", 930.0, 800.0, date(2026, 1, 1), date(2026, 12, 31)),
]

# order_number, sku_code, customer_name, market_country, sale_price_usd_per_ton, quantity_tons, order_date
SALES_ORDERS = [
    ("SO-2026-001", "PP-J340-HOMO", "ABC Plastics Manila", "Philippines", 1010.0, 100.0, date(2026, 5, 20)),
    ("SO-2026-002", "PP-J340-HOMO", "Jakarta Polymer Co", "Indonesia", 995.0, 80.0, date(2026, 6, 1)),
    ("SO-2026-003", "PP-K490-COPO", "Bangkok Film Industries", "Thailand", 1050.0, 60.0, date(2026, 6, 10)),
    ("SO-2026-004", "PE-2426H-LD", "Dhaka Packaging Ltd", "Bangladesh", 960.0, 70.0, date(2026, 5, 28)),
    ("SO-2026-005", "PE-5502-HD", "Guangzhou Molding Co", "China", 940.0, 90.0, date(2026, 6, 15)),
    ("SO-2026-006", "PVC-SG5", "Manila Pipe Corp", "Philippines", 860.0, 120.0, date(2026, 6, 5)),
    ("SO-2026-007", "PVC-P440", "Jakarta Leather Co", "Indonesia", 900.0, 50.0, date(2026, 6, 20)),
]

# sku_code, customer_name, market_country, bid_price_usd_per_ton, bid_date, valid_until
CUSTOMER_BIDS = [
    ("PP-J340-HOMO", "Cebu Plastics Inc", "Philippines", 1020.0, date(2026, 7, 1), date(2026, 7, 31)),
    ("PP-K490-COPO", "Surabaya Film Co", "Indonesia", 1040.0, date(2026, 7, 3), date(2026, 7, 31)),
    ("PE-2426H-LD", "Chittagong Packaging", "Bangladesh", 970.0, date(2026, 7, 5), date(2026, 8, 5)),
    ("PE-5502-HD", "Shanghai Auto Parts", "China", 950.0, date(2026, 7, 2), date(2026, 8, 1)),
    ("PVC-SG5", "Hanoi Pipe Export", "Philippines", 870.0, date(2026, 7, 8), date(2026, 8, 8)),
    ("PVC-P440", "Bangkok Leather Supply", "Thailand", 910.0, date(2026, 7, 6), date(2026, 8, 6)),
]


def seed_warehouses(db):
    inserted = 0
    for w in WAREHOUSES:
        if db.query(Warehouse).filter(Warehouse.code == w["code"]).first():
            continue
        db.add(Warehouse(**w))
        inserted += 1
    db.commit()
    return inserted


def seed_skus(db):
    inserted = 0
    for s in SKUS:
        if db.query(Sku).filter(Sku.sku_code == s["sku_code"]).first():
            continue
        db.add(Sku(**s))
        inserted += 1
    db.commit()
    return inserted


def _sku_map(db):
    return {s.sku_code: s.id for s in db.query(Sku).all()}


def _warehouse_map(db):
    return {w.code: w.id for w in db.query(Warehouse).all()}


def seed_inventory_lots(db):
    skus = _sku_map(db)
    warehouses = _warehouse_map(db)
    inserted = 0
    for lot_number, sku_code, wh_code, qty, fob, import_date in INVENTORY_LOTS:
        if db.query(InventoryLot).filter(InventoryLot.lot_number == lot_number).first():
            continue
        db.add(InventoryLot(
            lot_number=lot_number,
            sku_id=skus[sku_code],
            warehouse_id=warehouses[wh_code],
            quantity_tons=qty,
            quantity_remaining_tons=qty,
            fob_cost_usd_per_ton=fob,
            import_date=import_date,
            status="active",
        ))
        inserted += 1
    db.commit()
    return inserted


def seed_pp_contracts(db):
    skus = _sku_map(db)
    inserted = 0
    for contract_number, sku_code, supplier, price, qty, start, end in PP_CONTRACTS:
        if db.query(PPContract).filter(PPContract.contract_number == contract_number).first():
            continue
        db.add(PPContract(
            contract_number=contract_number,
            sku_id=skus[sku_code],
            supplier_name=supplier,
            contract_price_usd_per_ton=price,
            quantity_tons=qty,
            start_date=start,
            end_date=end,
            status="active",
        ))
        inserted += 1
    db.commit()
    return inserted


def seed_sales_orders(db):
    skus = _sku_map(db)
    inserted = 0
    for order_number, sku_code, customer, market, price, qty, order_date in SALES_ORDERS:
        if db.query(SalesOrder).filter(SalesOrder.order_number == order_number).first():
            continue
        db.add(SalesOrder(
            order_number=order_number,
            sku_id=skus[sku_code],
            customer_name=customer,
            market_country=market,
            sale_price_usd_per_ton=price,
            quantity_tons=qty,
            order_date=order_date,
            status="confirmed",
        ))
        inserted += 1
    db.commit()
    return inserted


def seed_customer_bids(db):
    skus = _sku_map(db)
    inserted = 0
    for sku_code, customer, market, price, bid_date, valid_until in CUSTOMER_BIDS:
        exists = db.query(CustomerBid).filter(
            CustomerBid.sku_id == skus[sku_code],
            CustomerBid.customer_name == customer,
            CustomerBid.bid_date == bid_date,
        ).first()
        if exists:
            continue
        db.add(CustomerBid(
            sku_id=skus[sku_code],
            customer_name=customer,
            market_country=market,
            bid_price_usd_per_ton=price,
            bid_date=bid_date,
            valid_until=valid_until,
            status="open",
        ))
        inserted += 1
    db.commit()
    return inserted


def seed_financing_costs(db):
    inserted = 0
    for lot in db.query(InventoryLot).all():
        if db.query(FinancingCost).filter(FinancingCost.inventory_lot_id == lot.id).first():
            continue
        db.add(FinancingCost(
            inventory_lot_id=lot.id,
            financing_rate_pct=None,
            financing_days=None,
            computed_cost_usd_per_ton=None,
            notes="Cho business xac nhan cong thuc tinh chi phi tai chinh",
        ))
        inserted += 1
    db.commit()
    return inserted


def seed_sap_mock_data():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        counts = {
            "warehouses": seed_warehouses(db),
            "skus": seed_skus(db),
            "inventory_lots": seed_inventory_lots(db),
            "pp_contracts": seed_pp_contracts(db),
            "sales_orders": seed_sales_orders(db),
            "customer_bids": seed_customer_bids(db),
            "financing_costs": seed_financing_costs(db),
        }
        print(f"SAP mock seeding completed: {counts}")
        return counts
    except Exception as e:
        db.rollback()
        print(f"Failed to seed SAP mock data: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_sap_mock_data()
```

- [ ] **Step 2: Run the seed script against the real dev database**

Run:
```bash
cd D:\workspace\stavian\backend && .venv311\Scripts\python.exe scripts\seed_sap_mock_data.py
```
Expected output (first run):
```
SAP mock seeding completed: {'warehouses': 2, 'skus': 6, 'inventory_lots': 12, 'pp_contracts': 2, 'sales_orders': 7, 'customer_bids': 6, 'financing_costs': 12}
```

- [ ] **Step 3: Verify idempotency by running it again**

Run the same command again:
```bash
cd D:\workspace\stavian\backend && .venv311\Scripts\python.exe scripts\seed_sap_mock_data.py
```
Expected output (second run — all counts zero, nothing duplicated):
```
SAP mock seeding completed: {'warehouses': 0, 'skus': 0, 'inventory_lots': 0, 'pp_contracts': 0, 'sales_orders': 0, 'customer_bids': 0, 'financing_costs': 0}
```
If any count is non-zero on the second run, the idempotency check for that entity is broken — fix it before proceeding.

---

## Task 6: Integration test for the SAP API endpoints

**Files:**
- Create: `D:\workspace\stavian\backend\test_sap_api.py`

Follows the standalone-script convention already used by `backend/test_api_server.py` (plain `assert` + `print`, run directly with the venv's `python`, no pytest dependency).

- [ ] **Step 1: Write the test script**

```python
"""
test_sap_api.py
-----------------
Integration test cho SAP mock connector API. Chay bang python truc tiep
(khong dung pytest — codebase hien tai khong co dependency pytest).
Yeu cau: da chay `python scripts/seed_sap_mock_data.py` truoc do it nhat 1 lan.
"""
import os
import sys

try:
    with open(".env", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ[key.strip()] = val.strip()
except Exception:
    pass

import torch  # Must be imported before statsmodels/numpy to prevent c10.dll WinError 1114

backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.append(backend_dir)

from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_sap_endpoints():
    print("=== STARTING SAP MOCK CONNECTOR API TESTS ===")

    # 1. Warehouses
    print("\n1. Testing GET /api/sap/warehouses...")
    res = client.get("/api/sap/warehouses")
    assert res.status_code == 200
    warehouses = res.json()
    assert isinstance(warehouses, list) and len(warehouses) >= 2
    assert all(w["country"] == "Vietnam" for w in warehouses)
    print(f"Warehouses: OK ({len(warehouses)} returned)")

    # 2. Skus
    print("\n2. Testing GET /api/sap/skus?commodity=pp...")
    res = client.get("/api/sap/skus", params={"commodity": "pp"})
    assert res.status_code == 200
    skus = res.json()
    assert isinstance(skus, list) and len(skus) >= 1
    assert all(s["commodity"] == "pp" for s in skus)
    print(f"Skus (pp): OK ({len(skus)} returned)")

    # 3. Inventory (unfiltered)
    print("\n3. Testing GET /api/sap/inventory...")
    res = client.get("/api/sap/inventory")
    assert res.status_code == 200
    inventory = res.json()
    assert isinstance(inventory, list) and len(inventory) >= 1
    first_lot = inventory[0]
    assert "fob_cost_usd_per_ton" in first_lot
    assert "warehouse_code" in first_lot
    print(f"Inventory: OK ({len(inventory)} lots returned)")

    # 4. Inventory filtered by a known sku_code from step 3
    sku_code = first_lot["sku_code"]
    print(f"\n4. Testing GET /api/sap/inventory?sku_code={sku_code}...")
    res = client.get("/api/sap/inventory", params={"sku_code": sku_code})
    assert res.status_code == 200
    filtered = res.json()
    assert all(lot["sku_code"] == sku_code for lot in filtered)
    print(f"Inventory filtered: OK ({len(filtered)} lots for {sku_code})")

    # 5. Inventory filtered by a non-existent sku_code -> empty list, not an error
    print("\n5. Testing GET /api/sap/inventory?sku_code=NONEXISTENT...")
    res = client.get("/api/sap/inventory", params={"sku_code": "NONEXISTENT"})
    assert res.status_code == 200
    assert res.json() == []
    print("Inventory unknown sku_code: OK (empty list, no 500)")

    # 6. Contracts
    print("\n6. Testing GET /api/sap/contracts...")
    res = client.get("/api/sap/contracts")
    assert res.status_code == 200
    contracts = res.json()
    assert isinstance(contracts, list) and len(contracts) >= 1
    assert "contract_price_usd_per_ton" in contracts[0]
    print(f"Contracts: OK ({len(contracts)} returned)")

    # 7. Sales orders filtered by market_country
    print("\n7. Testing GET /api/sap/sales-orders?market_country=Philippines...")
    res = client.get("/api/sap/sales-orders", params={"market_country": "Philippines"})
    assert res.status_code == 200
    orders = res.json()
    assert isinstance(orders, list)
    assert all(o["market_country"] == "Philippines" for o in orders)
    print(f"Sales orders (Philippines): OK ({len(orders)} returned)")

    # 8. Customer bids
    print("\n8. Testing GET /api/sap/bids...")
    res = client.get("/api/sap/bids")
    assert res.status_code == 200
    bids = res.json()
    assert isinstance(bids, list) and len(bids) >= 1
    assert bids[0]["status"] == "open"
    print(f"Customer bids: OK ({len(bids)} returned)")

    # 9. Financing cost (placeholder fields must be present but null)
    print("\n9. Testing GET /api/sap/financing-cost...")
    res = client.get("/api/sap/financing-cost")
    assert res.status_code == 200
    financing = res.json()
    assert isinstance(financing, list) and len(financing) >= 1
    assert financing[0]["financing_rate_pct"] is None
    assert financing[0]["financing_days"] is None
    print(f"Financing cost: OK ({len(financing)} returned, placeholder fields null as expected)")

    print("\n=== ALL SAP MOCK CONNECTOR API TESTS PASSED SUCCESSFULLY ===")


if __name__ == "__main__":
    test_sap_endpoints()
```

- [ ] **Step 2: Ensure the dev database has seed data, then run the test**

Run (only if Task 5's seed script hasn't been run against this exact `stavian.db` yet):
```bash
cd D:\workspace\stavian\backend && .venv311\Scripts\python.exe scripts\seed_sap_mock_data.py
```

Then run the test:
```bash
cd D:\workspace\stavian\backend && .venv311\Scripts\python.exe test_sap_api.py
```
Expected output: all 9 numbered checks print `OK`, ending with:
```
=== ALL SAP MOCK CONNECTOR API TESTS PASSED SUCCESSFULLY ===
```
If step 4's `Philippines` filter comes back empty, this is not necessarily a bug — it means no seeded sales order targets that market for the specific `sku_code` picked in step 3's `first_lot`. The seed data in Task 5 guarantees at least one `Philippines` order exists for `PP-J340-HOMO` and `PVC-SG5`; if `first_lot["sku_code"]` happens to be a different SKU, step 4 (which filters inventory, not sales orders, by that SKU) is unaffected — only step 7 filters by `market_country=Philippines` directly against all sales orders, so it does not depend on step 3's SKU at all. No fix needed; re-read the assertions if confused, they are independent checks.

---

## Plan Self-Review

**1. Spec coverage** — checked against `docs/superpowers/specs/2026-07-13-sap-connector-mock-design.md`:
- Data model (7 tables: Warehouse, Sku, InventoryLot, PPContract, SalesOrder, CustomerBid, FinancingCost) → Task 1.
- Repositories extending `BaseRepository` → Task 2.
- `SAPConnector` ABC + `MockSAPConnector` → Task 3.
- API endpoints under `/api/sap` (7 routes: warehouses, skus, inventory, contracts, sales-orders, bids, financing-cost) → Task 4.
- Seed data (2 VN warehouses, 6 SKUs across pp/pe/pvc, lot-level inventory with varying FOB, PP contracts, sales orders across Asian markets, open bids, financing-cost placeholders) → Task 5.
- Testing (unit-level via inline verification steps in Tasks 1-3, API-level integration test) → Task 6.
- Out-of-scope items (RealSAPConnector, DDP calc, real financing logic, auth/role) — correctly not included in any task.

**2. Placeholder scan** — no "TBD"/"TODO" in any task; the `FinancingCost` fields are intentionally `None` per spec, with a `notes` string documenting why (matches spec's explicit placeholder design, not an unfinished plan step).

**3. Type consistency** — verified across tasks:
- `MockSAPConnector.__init__(self, db: Session)` (Task 3) matches usage in Task 4 (`MockSAPConnector(db)`) and Task 6 (via the FastAPI dependency chain).
- Repository class names in Task 2 (`WarehouseRepository`, `SkuRepository`, `InventoryLotRepository`, `PPContractRepository`, `SalesOrderRepository`, `CustomerBidRepository`, `FinancingCostRepository`) exactly match the imports used in Task 3.
- Field names returned by `MockSAPConnector` methods (Task 3, e.g. `sku_code`, `fob_cost_usd_per_ton`, `warehouse_code`) match the assertions used in Task 6's test script.
- Router function names in Task 4 don't collide with any existing router in `app/api/` (checked against `data.py`, `document.py`, `forecast.py`, `chat.py`, `alerts.py` — all use distinct prefixes).

No gaps found. Plan is ready for execution.

---

**Plan complete and saved to `docs/superpowers/plans/2026-07-13-sap-connector-mock.md`. Two execution options:**

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

**Which approach?**

