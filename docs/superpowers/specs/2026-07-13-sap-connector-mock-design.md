# SAP Connector (Mock) — Design Spec

Ngày: 2026-07-13
Sub-project: 1 / 5 (Stavian AI Market Intelligence) — nền tảng dữ liệu nội bộ cho Luồng 3 (DDP engine) và Luồng 5 (kiến nghị tồn kho).

## Bối cảnh

Codebase hiện tại (Stavian Price Predictor) đã có kiến trúc layered rõ ràng:
`app/api/` → `app/services/` → `app/repositories/` → `app/models/schema.py`, dùng SQLAlchemy + SQLite,
`BaseRepository[T]` generic làm nền cho các repository domain-specific (xem `price_repository.py`).

Dữ liệu nội bộ (tồn kho, giá vốn, hợp đồng PP, đơn hàng bán, bidding khách hàng, chi phí tài chính) hiện
**chưa có** trong hệ thống — cần lấy từ SAP + hệ thống nội bộ, nhưng API/DB thật của SAP chưa được xác nhận
(cần a. Nghĩa cung cấp). Vì vậy cần xây một **mock/stub connector** với interface rõ ràng, để:
- Luồng 3 (DDP/landed cost engine) và Luồng 5 (kiến nghị tồn kho) có thể phát triển và test ngay.
- Khi có SAP thật, chỉ cần viết thêm 1 adapter mới (`RealSAPConnector`) implement cùng interface, không
  phải sửa logic downstream.

## Mục tiêu

Cung cấp 6 nhóm dữ liệu nội bộ qua một interface thống nhất (`SAPConnector`), với implementation mock
(`MockSAPConnector`) đọc từ SQLite local (bảng riêng, tách khỏi `price_data`/`market_events` hiện có):

1. Tồn kho theo kho/quốc gia (lot-level, có FOB cost riêng từng lô)
2. Giá mua / giá vốn / hợp đồng PP
3. Giá bán / đơn hàng đã chốt
4. Bidding khách hàng
5. Chi phí tài chính theo nguồn hàng (placeholder — logic tính để trống, chỉ có field)
6. Danh mục kho (warehouse) và SKU (mã hàng cụ thể theo grade nhựa)

## OOP đánh giá

Dự án đã áp dụng OOP nhất quán (Repository pattern kế thừa `BaseRepository`, Service class stateless).
Sub-project này tiếp tục đúng pattern:
- Cần state bền (tồn kho biến đổi qua thời gian, nhiều loại entity liên quan) → dùng SQLAlchemy models + Repository.
- Cần khả năng swap nguồn dữ liệu (mock → real SAP) → dùng abstract base class (`SAPConnector`) + 1
  implementation hiện tại (`MockSAPConnector`).
→ **Có dùng OOP**, lý do: nhiều loại dữ liệu liên quan, cần tái sử dụng ở Luồng 3 và 5, cần interface để
swap nguồn dữ liệu sau.

## Data Model (`app/models/sap_schema.py`)

Tất cả model mới, tách file riêng khỏi `schema.py` hiện có (giữ `schema.py` chỉ cho domain giá/dự báo/alert
hiện tại, tránh trộn lẫn domain).

```python
class Warehouse(Base):
    __tablename__ = "sap_warehouses"
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, nullable=False, index=True)   # "HCM01"
    name = Column(String, nullable=False)                             # "Kho Hồ Chí Minh 01"
    country = Column(String, nullable=False)                          # "Vietnam"
    region = Column(String, nullable=False)                           # "Southeast Asia"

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
    quantity_tons = Column(Float, nullable=False)              # số lượng nhập ban đầu
    quantity_remaining_tons = Column(Float, nullable=False)    # số lượng còn lại (giảm khi bán)
    fob_cost_usd_per_ton = Column(Float, nullable=False)       # giá vốn FOB của lô này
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
    status = Column(String, nullable=False, default="active")   # "active" | "expired" | "cancelled"

class SalesOrder(Base):
    __tablename__ = "sap_sales_orders"
    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String, unique=True, nullable=False, index=True)
    sku_id = Column(Integer, ForeignKey("sap_skus.id"), nullable=False, index=True)
    customer_name = Column(String, nullable=False)
    market_country = Column(String, nullable=False, index=True)  # thị trường đích, VD "Philippines"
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
    status = Column(String, nullable=False, default="open")     # "open" | "won" | "lost" | "expired"

class FinancingCost(Base):
    """Placeholder — cách tính chi phí tài chính sẽ được business xác nhận sau.
    Field có sẵn để Luồng 3 (DDP) cắm vào công thức khi logic được định nghĩa."""
    __tablename__ = "sap_financing_costs"
    id = Column(Integer, primary_key=True, index=True)
    inventory_lot_id = Column(Integer, ForeignKey("sap_inventory_lots.id"), nullable=False, index=True)
    financing_rate_pct = Column(Float, nullable=True)          # % lãi vay/năm, để trống chờ business
    financing_days = Column(Integer, nullable=True)             # số ngày tài trợ vốn, để trống chờ business
    computed_cost_usd_per_ton = Column(Float, nullable=True)   # kết quả tính (nếu có), để trống
    notes = Column(String, nullable=True)
```

Quan hệ: `Sku 1—N InventoryLot`, `Sku 1—N PPContract`, `Sku 1—N SalesOrder`, `Sku 1—N CustomerBid`,
`Warehouse 1—N InventoryLot`, `InventoryLot 1—1 FinancingCost` (optional).

## Layer tổ chức

```
app/
├── models/
│   └── sap_schema.py            # 7 model trên
├── repositories/
│   └── sap_repository.py        # 6 repository class, kế thừa BaseRepository
├── services/
│   └── sap_connector.py         # SAPConnector (ABC) + MockSAPConnector
├── api/
│   └── sap.py                   # router mới, prefix /api/sap
└── scripts/
    └── seed_sap_mock_data.py    # seed data mẫu, theo pattern seed_market_events.py
```

### `sap_repository.py`

6 class, mỗi class kế thừa `BaseRepository[Model]`, thêm query method domain-specific tương tự
`PriceRepository` (VD: `InventoryLotRepository.get_active_by_sku()`, `.get_by_warehouse()`).

### `sap_connector.py`

```python
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

class SAPConnector(ABC):
    """Interface chuẩn hóa cho dữ liệu nội bộ (SAP + hệ thống nội bộ).
    RealSAPConnector sẽ implement interface này khi có API/DB thật từ SAP."""

    @abstractmethod
    def get_warehouses(self) -> List[Dict[str, Any]]: ...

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
    """Đọc dữ liệu mock từ SQLite local qua các repository sap_repository.py."""

    def __init__(self, db: Session):
        self.db = db
        self._warehouse_repo = WarehouseRepository(db)
        self._sku_repo = SkuRepository(db)
        self._inventory_repo = InventoryLotRepository(db)
        self._contract_repo = PPContractRepository(db)
        self._order_repo = SalesOrderRepository(db)
        self._bid_repo = CustomerBidRepository(db)
        self._financing_repo = FinancingCostRepository(db)

    # ... implement từng method, trả list[dict] đã serialize
```

Constructor chỉ nhận `db: Session` (dependency), không chứa logic phức tạp — đúng convention repo hiện tại.

### `api/sap.py`

Router mới, đăng ký ở `main.py` giống các router khác:
```python
app.include_router(sap.router, prefix="/api/sap", tags=["SAP (Mock)"])
```

Endpoints (đều dùng `Depends(get_db)` + `MockSAPConnector`, filter qua query param):

| Method | Path | Query params |
|---|---|---|
| GET | `/api/sap/warehouses` | — |
| GET | `/api/sap/inventory` | `sku_code`, `warehouse_code` |
| GET | `/api/sap/contracts` | `sku_code` |
| GET | `/api/sap/sales-orders` | `sku_code`, `market_country` |
| GET | `/api/sap/bids` | `sku_code`, `market_country` |
| GET | `/api/sap/financing-cost` | `sku_code` |
| GET | `/api/sap/skus` | `commodity` (pp/pe/pvc) |

Mỗi endpoint không viết logic trực tiếp — chỉ gọi `MockSAPConnector`, giữ router mỏng đúng pattern
`alerts.py`/`data.py` hiện tại.

## Seed data (`scripts/seed_sap_mock_data.py`)

Theo pattern `seed_market_events.py` (idempotent — kiểm tra tồn tại trước khi insert).

- **Warehouse**: 2 kho tại Việt Nam — `HCM01` (Hồ Chí Minh, Southeast Asia), `HPH01` (Hải Phòng, Southeast Asia).
- **Sku**: 2 grade mỗi loại nhựa (6 SKU): VD PP — "PP Homopolymer Injection J340", "PP Copolymer Film K490";
  PE — "LDPE Film 2426H", "HDPE Blow Molding 5502"; PVC — "PVC Suspension SG-5", "PVC Paste Resin P440".
- **InventoryLot**: 2-3 lô mỗi SKU, FOB cost khác nhau theo lô (mô phỏng biến động giá nhập theo thời gian),
  phân bố ở cả 2 kho.
- **PPContract**: 1 hợp đồng active mỗi SKU thuộc nhóm PP (2 hợp đồng), supplier giả định.
- **SalesOrder**: vài đơn hàng lịch sử mỗi SKU, `market_country` trải trên các thị trường châu Á tiềm năng
  (Philippines, Indonesia, Thailand, Bangladesh, China).
- **CustomerBid**: vài bidding đang `open` mỗi SKU, cùng nhóm thị trường trên.
- **FinancingCost**: tạo record cho mỗi `InventoryLot`, để `financing_rate_pct`/`financing_days`/
  `computed_cost_usd_per_ton` = `None`, chỉ set `notes = "Chờ business xác nhận công thức tính chi phí tài chính"`.

## Ngoài phạm vi (out of scope)

- Không xây `RealSAPConnector` (chờ a. Nghĩa xác nhận API/DB SAP thật).
- Không tính toán DDP/landed cost (thuộc Luồng 3, sub-project riêng).
- Không có logic chi phí tài chính thật (chỉ placeholder field).
- Không có auth/role (đã xác nhận bỏ qua ở giai đoạn này).
- Không sửa `schema.py`, `market_data_fetcher.py`, hay bất kỳ router/service hiện có — đây là bổ sung độc lập.

## Testing

- Unit test cho `MockSAPConnector`: mỗi method trả đúng data đã seed, filter đúng theo tham số.
- Test API endpoint qua FastAPI TestClient (giống `test_api_server.py` hiện có): status 200, đúng shape JSON.
- Edge case: filter với `sku_code`/`warehouse_code` không tồn tại → trả list rỗng, không lỗi 500.
