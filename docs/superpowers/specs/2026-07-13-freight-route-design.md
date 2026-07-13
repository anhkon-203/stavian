# Freight Route (Cước biển theo tuyến) — Design Spec

Ngày: 2026-07-13
Sub-project: 2 / 5 (Stavian AI Market Intelligence) — bổ sung dữ liệu cước biển theo tuyến,
nền tảng cho Luồng 3 (DDP engine, thành phần F = Freight) và Luồng 1 (lịch sử/volatility).

## Bối cảnh

Hệ thống hiện tại (`market_data_fetcher.py`) đã fetch `freight_index` — 1 giá trị chung mỗi ngày
(BDRY ETF qua yfinance, dùng làm proxy Baltic Dry Index, nhân hệ số quy đổi ra USD/FEU), lưu vào
`PriceData.freight_index`. Đây là **index chung**, không phân biệt tuyến vận chuyển cụ thể.

Công thức DDP ở Luồng 3 (`DDP = FOB + F + I + Dn + T`) cần **F theo từng tuyến cụ thể**
(kho nguồn tại Việt Nam → thị trường đích). Không có nguồn miễn phí cung cấp cước biển theo tuyến
chi tiết (đã xác nhận ở sub-project 1: Platts/ICIS/Xeneta đều là dịch vụ trả phí, cần subscription
riêng). Do đó cần một cách suy ra cước biển theo tuyến từ index chung đã có sẵn, đủ để Luồng 3 và
Luồng 4 (volatility) hoạt động, và có thể thay bằng nguồn dữ liệu thật khi có subscription.

Từ sub-project 1 (SAP mock), hệ thống đã có 2 kho tại Việt Nam (`HCM01`, `HPH01`) và 5 thị trường
đích xuất hiện trong `SalesOrder`/`CustomerBid` (Philippines, Indonesia, Thailand, Bangladesh, China)
— đây chính là các tuyến cần cước biển.

## Mục tiêu

- Định nghĩa tuyến vận chuyển ở mức **kho nguồn (warehouse) → quốc gia đích (country)**.
- Suy ra cước biển theo từng tuyến bằng **hệ số nhân (multiplier) cố định × giá trị BDRY index
  chung** đã fetch mỗi ngày — mỗi tuyến có hệ số riêng phản ánh khoảng cách tương đối.
- Lưu lịch sử snapshot cước biển theo tuyến mỗi ngày, để tính volatility ở Luồng 4 sau này.
- Tích hợp vào job đồng bộ dữ liệu hiện có (`job_sync_market_data`, chạy 7:00 VNT), không tạo job
  riêng.
- Expose qua REST API để xem/test, theo đúng pattern đã dùng ở sub-project 1.

## OOP đánh giá

Tiếp tục pattern layered đã thiết lập (`api/` → `services/` → `repositories/` → `models/`):
- Cần lưu state theo thời gian (snapshot lịch sử) → dùng SQLAlchemy model + Repository.
- Logic tính rate là một service riêng, tách biệt domain "cước biển theo tuyến" khỏi domain
  "dữ liệu thị trường chung" (`market_data_fetcher.py`), vì đây là 2 domain khác nhau dù cùng dùng
  giá trị BDRY.
→ **Có dùng OOP**, lý do: cần tái sử dụng ở Luồng 3/4, cần giữ lịch sử qua nhiều lần gọi, và tách
biệt domain rõ ràng khỏi module fetch dữ liệu thị trường hiện có.

## Data Model (`app/models/freight_schema.py`)

File riêng, theo đúng pattern đã dùng cho `sap_schema.py` — tách biệt khỏi `schema.py` (domain
giá/dự báo/alert hiện tại).

```python
from sqlalchemy import Column, Integer, String, Float, Date, Boolean, ForeignKey, UniqueConstraint
from app.core.database import Base


class FreightRoute(Base):
    __tablename__ = "freight_routes"

    id = Column(Integer, primary_key=True, index=True)
    origin_warehouse_code = Column(String, nullable=False, index=True)  # khớp SAP Warehouse.code
    destination_country = Column(String, nullable=False, index=True)    # khớp SalesOrder.market_country
    multiplier = Column(Float, nullable=False)          # hệ số nhân với BDRY index chung
    is_active = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("origin_warehouse_code", "destination_country", name="uq_freight_route"),
    )


class FreightRateSnapshot(Base):
    __tablename__ = "freight_rate_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    route_id = Column(Integer, ForeignKey("freight_routes.id"), nullable=False, index=True)
    snapshot_date = Column(Date, nullable=False, index=True)
    bdry_index_value = Column(Float, nullable=False)            # giá trị BDRY index tại thời điểm fetch
    computed_rate_usd_per_feu = Column(Float, nullable=False)   # = bdry_index_value * route.multiplier

    __table_args__ = (
        UniqueConstraint("route_id", "snapshot_date", name="uq_freight_snapshot_per_day"),
    )
```

Quan hệ: `FreightRoute 1—N FreightRateSnapshot`. Unique constraint `(route_id, snapshot_date)` đảm
bảo tối đa 1 snapshot/tuyến/ngày — dùng để tính volatility (chuỗi thời gian) ở Luồng 4.

## Layer tổ chức

```
app/
├── models/
│   └── freight_schema.py            # 2 model trên
├── repositories/
│   └── freight_repository.py        # FreightRouteRepository, FreightRateSnapshotRepository
├── services/
│   └── freight_route_service.py     # logic tính rate theo tuyến, gọi từ job
├── api/
│   └── freight.py                   # router mới, prefix /api/freight
└── scripts/
    └── seed_freight_routes.py       # seed 10 tuyến (2 kho x 5 thị trường)
```

### `freight_repository.py`

2 class kế thừa `BaseRepository[T]`, theo đúng pattern `sap_repository.py`:

- `FreightRouteRepository`:
  - `get_by_warehouse_and_country(origin_warehouse_code, destination_country) -> Optional[FreightRoute]`
  - `list_active(origin_warehouse_code=None, destination_country=None) -> List[FreightRoute]`
- `FreightRateSnapshotRepository`:
  - `get_by_route_and_date(route_id, snapshot_date) -> Optional[FreightRateSnapshot]`
  - `list_latest_per_route() -> List[FreightRateSnapshot]` (mỗi route lấy snapshot mới nhất)
  - `list_by_route(route_id, start_date=None, end_date=None) -> List[FreightRateSnapshot]`

### `freight_route_service.py`

```python
def sync_today_freight_rates(db: Session, bdry_index_value: float) -> dict:
    """
    Tinh va luu snapshot cuoc bien cho tat ca tuyen active, dua tren gia tri
    BDRY index chung da fetch trong ngay. Idempotent theo (route_id, ngay hom nay):
    neu da co snapshot cho ngay hom nay, cap nhat lai gia tri thay vi tao trung.
    """
```
Logic: lấy tất cả `FreightRoute` đang active, với mỗi route tính
`computed_rate_usd_per_feu = bdry_index_value * route.multiplier`, upsert `FreightRateSnapshot`
theo `(route_id, date.today())`.

### Job integration (`main.py`)

Sửa `job_sync_market_data()` — hiện tại đang gọi `sync_today_market_data(db)` rồi lấy kết quả
`values` (chứa `freight_index` nếu fetch thành công). Sau bước này, gọi thêm:

```python
if result.get("values", {}).get("freight_index"):
    from app.services.freight_route_service import sync_today_freight_rates
    freight_result = sync_today_freight_rates(db, result["values"]["freight_index"])
    logger.info(f"[Scheduler] Freight route rates synced: {freight_result}")
```
Nếu `freight_index` không fetch được trong ngày đó (all fetches failed), bỏ qua bước tính freight
theo tuyến — không tạo snapshot với giá trị rỗng/giả.

### `api/freight.py`

Router mỏng, chỉ gọi service/repository, đăng ký ở `main.py` với `prefix="/api/freight"`:

| Method | Path | Query params |
|---|---|---|
| GET | `/api/freight/routes` | `origin_warehouse_code`, `destination_country` |
| GET | `/api/freight/rates` | `origin_warehouse_code`, `destination_country`, `start_date`, `end_date` (không có date range → trả snapshot mới nhất mỗi tuyến) |

## Seed data (`scripts/seed_freight_routes.py`)

Idempotent (check-before-insert), theo pattern `seed_sap_mock_data.py`. Full 10 tuyến (2 kho ×
5 thị trường), multiplier phản ánh khoảng cách tương đối (ước lượng hợp lý, không phải số liệu
thật):

| origin_warehouse_code | destination_country | multiplier (ước lượng) |
|---|---|---|
| HCM01 | Philippines | 0.35 |
| HCM01 | Indonesia | 0.30 |
| HCM01 | Thailand | 0.25 |
| HCM01 | Bangladesh | 0.55 |
| HCM01 | China | 0.20 |
| HPH01 | Philippines | 0.38 |
| HPH01 | Indonesia | 0.33 |
| HPH01 | Thailand | 0.28 |
| HPH01 | Bangladesh | 0.50 |
| HPH01 | China | 0.18 |

(HPH01 ở phía Bắc nên khoảng cách tới các thị trường Đông Nam Á hơi xa hơn HCM01, riêng Bangladesh
và China thì ngược lại một phần — các hệ số này chỉ mang tính minh họa hợp lý cho mock data, không
phải số liệu vận tải thực tế.)

## Ngoài phạm vi (out of scope)

- Không mở rộng `PriceAlert`/`AlertEvent` để hỗ trợ threshold theo tuyến (đã xác nhận bỏ qua ở
  giai đoạn này — có thể làm sau khi Luồng 3 cần).
- Không tích hợp Xeneta/Freightos hoặc bất kỳ API cước biển trả phí nào (cần subscription riêng,
  ngoài khả năng tự thực hiện — chờ quyết định ngân sách).
- Không sửa `market_data_fetcher.py`, `PriceData` schema, hay logic fetch BDRY hiện có — chỉ dùng
  giá trị `freight_index` đã fetch làm input.
- Không có auth/role (đã xác nhận bỏ qua ở giai đoạn trước).

## Testing

- Unit-level: verify `sync_today_freight_rates()` tính đúng `computed_rate_usd_per_feu` cho mỗi
  route active, và upsert đúng khi gọi lại cùng ngày (không tạo duplicate snapshot).
- Test API qua FastAPI TestClient (giống `test_sap_api.py`): status 200, đúng shape JSON, filter
  đúng theo `origin_warehouse_code`/`destination_country`, filter với giá trị không tồn tại trả
  list rỗng không lỗi 500.
- Edge case: `bdry_index_value` không truyền vào (giá trị None/0) → không tạo snapshot rỗng.
