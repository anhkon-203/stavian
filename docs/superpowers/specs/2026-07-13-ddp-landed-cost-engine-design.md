# DDP / Landed Cost Engine — Design Spec

Ngày: 2026-07-13
Sub-project: 3 / 5 (Stavian AI Market Intelligence) — Tính toán giá DDP tới tay và đưa ra khuyến nghị mua bán tối ưu biên lợi nhuận.

## Bối cảnh

Để đề xuất nguồn hàng (lô hàng trong kho) nên bán đi thị trường quốc tế nào, hệ thống cần tính toán được **Landed Cost (giá tới tay - DDP)** cho từng thị trường đích theo công thức:
$$\text{DDP} = \text{FOB} + F + I + Dn + T$$
Và cộng thêm **Chi phí tài chính (Financing Cost)** phát sinh riêng cho từng lô hàng (lot) nếu có.

Sau đó, giá DDP này được so sánh với các mức giá mục tiêu tại thị trường đích (giá bidding của khách hàng, giá đơn hàng bán trước đó, hoặc giá thị trường tham chiếu) để tính toán **Biên lợi nhuận khả thi (Margin)** và xếp hạng các thị trường xuất khẩu tối ưu nhất.

## Mục tiêu

1. Thiết lập bảng Thuế suất nhập khẩu (`Tariff`) cho các quốc gia đích và sản phẩm.
2. Xây dựng động cơ tính toán `DDP` và `Financing Cost` chi tiết cho từng lô hàng (`InventoryLot`) đi các nước đích.
3. So sánh DDP với các mức giá đích (Bids, SalesOrders, Market prices) để đề xuất thị trường bán tốt nhất cho từng lô hàng/SKU.
4. Cung cấp REST API `/api/ddp/calculate` và `/api/ddp/recommendations`.

## Data Model bổ sung (`app/models/tariff_schema.py`)

Bổ sung bảng lưu trữ thuế suất nhập khẩu:

```python
from sqlalchemy import Column, Integer, String, Float, Boolean, UniqueConstraint
from app.core.database import Base


class Tariff(Base):
    __tablename__ = "tariffs"

    id = Column(Integer, primary_key=True, index=True)
    commodity = Column(String, nullable=False, index=True)              # "pp" | "pe" | "pvc"
    destination_country = Column(String, nullable=False, index=True)    # "Philippines", "Indonesia", ...
    tariff_pct = Column(Float, nullable=False, default=0.0)             # Ví dụ: 0.05 đại diện cho 5%
    is_active = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("commodity", "destination_country", name="uq_tariff_per_country"),
    )
```

## Layer tổ chức

```
app/
├── models/
│   └── tariff_schema.py             # Model Tariff trên
├── repositories/
│   └── tariff_repository.py         # TariffRepository
├── services/
│   └── ddp_engine_service.py        # Logic tính DDP, Financing Cost và sinh khuyến nghị
├── api/
│   └── ddp.py                       # router mới, prefix /api/ddp
└── scripts/
    └── seed_tariffs.py              # seed thuế suất mẫu cho 5 quốc gia đích
```

### 1. `tariff_repository.py`
Kế thừa `BaseRepository[Tariff]`:
* `get_tariff(commodity: str, destination_country: str) -> Optional[Tariff]`
* `list_active() -> List[Tariff]`

### 2. `ddp_engine_service.py`

#### A. Công thức tính chi phí tài chính (`Financing Cost`)
Đọc từ bảng `sap_financing_costs` liên kết với `InventoryLot`:
* Nếu `computed_cost_usd_per_ton` đã có giá trị $\neq \text{None}$: sử dụng trực tiếp giá trị này.
* Ngược lại, nếu có `financing_rate_pct` và `financing_days`:
  $$\text{Financing Cost} = \text{FOB} \times \frac{\text{financing\_rate\_pct}}{100} \times \frac{\text{financing\_days}}{365}$$
* Nếu không có thông tin: mặc định bằng `0.0`.

#### B. Công thức tính DDP (Landed Cost)
$$\text{DDP} = \text{FOB} + F + I + Dn + T$$
Trong đó:
* **FOB**: Lấy từ `InventoryLot.fob_cost_usd_per_ton`.
* **F (Freight)**: Lấy từ `computed_rate_usd_per_feu` của snapshot cước biển mới nhất cho tuyến `origin_warehouse -> destination_country`.
  * Vì Freight tính theo container (FEU), quy đổi ra USD/tấn: giả định 1 FEU chứa được **20 tấn** hạt nhựa $\implies F = \frac{\text{Freight Rate FEU}}{20}$.
* **I (Insurance)**: Phí bảo hiểm cố định, mock hằng số là `2.0` USD/tấn.
* **Dn (Domestic charges)**: Chi phí nội địa cố định, mock hằng số là `5.0` USD/tấn (giống nhau giữa các nguồn nên có thể loại khi so sánh tương đối, nhưng cộng vào để ra giá DDP tuyệt đối).
* **T (Import Tariff)**: Thuế nhập khẩu tính trên CIF:
  $$T = (\text{FOB} + F + I) \times \text{tariff\_pct}$$
  *(Với `tariff_pct` lấy từ bảng `Tariff` cho commodity và quốc gia đích tương ứng).*

#### C. Sinh khuyến nghị mua bán
Với mỗi lô hàng (`InventoryLot`) đang active trong kho:
1. Xác định SKU và Commodity tương ứng.
2. Với mỗi quốc gia đích khả thi (5 nước: Philippines, Indonesia, Thailand, Bangladesh, China):
   * Tính toán DDP và Financing Cost cho tuyến tương ứng.
   * Lấy **Target Price** (giá kỳ vọng bán được) tại quốc gia đích bằng cách ưu tiên:
     1. Giá bid cao nhất còn hiệu lực (`CustomerBid`) của SKU tại nước đó.
     2. Nếu không có bid: Lấy giá bán trung bình từ các đơn hàng bán gần đây (`SalesOrder`) của SKU tại nước đó.
     3. Nếu không có đơn hàng bán: Lấy giá thị trường tham chiếu gần nhất (`PriceData`) của commodity đó.
   * Tính toán biên lợi nhuận:
     $$\text{Margin} = \text{Target Price} - \text{DDP} - \text{Financing Cost}$$
3. Xếp hạng (Rank) các quốc gia đích theo Margin giảm dần. Đề xuất quốc gia có Margin tốt nhất làm thị trường bán tối ưu.
4. Đưa ra kiến nghị hành động:
   * **Long (Nên bán mạnh / Đẩy hàng đi)**: Nếu $\text{Margin} > 50$ USD/tấn.
   * **Hold (Giữ hàng)**: Nếu $-20 \le \text{Margin} \le 50$ USD/tấn.
   * **Short (Không nên bán lúc này / Tránh thị trường này)**: Nếu $\text{Margin} < -20$ USD/tấn.

## API Endpoints

### 1. `GET /api/ddp/calculate`
Tính DDP cho một lô hàng cụ thể đi một nước đích.
* **Query Params**: `lot_number` (required), `destination_country` (required)
* **Response**: DDP breakdown (FOB, Freight, Insurance, Domestic, Tariff, Financing Cost, Total DDP).

### 2. `GET /api/ddp/recommendations`
Lấy danh sách khuyến nghị xuất khẩu cho toàn bộ các lô hàng hiện có trong kho.
* **Query Params**: `warehouse_code` (optional), `sku_code` (optional)
* **Response**:
```json
[
  {
    "lot_number": "LOT-PPJ340-01",
    "sku_code": "PP-J340-HOMO",
    "origin_warehouse_code": "HCM01",
    "quantity_remaining_tons": 500.0,
    "recommendations": [
      {
        "destination_country": "Philippines",
        "target_price": 1020.0,
        "target_price_source": "customer_bid",
        "ddp": 955.5,
        "financing_cost": 0.0,
        "margin": 64.5,
        "recommendation": "LONG",
        "rank": 1
      }
    ]
  }
]
```

## Seed Data (`scripts/seed_tariffs.py`)

Thuế suất nhập khẩu giả lập cho các quốc gia Đông Nam Á và khu vực lân cận đối với sản phẩm nhựa (PP/PE/PVC):

| Quốc gia đích | Commodity | Thuế suất (tariff_pct) |
|---|---|---|
| Philippines | pp | 0.05 (5%) |
| Philippines | pe | 0.05 (5%) |
| Philippines | pvc | 0.07 (7%) |
| Indonesia | pp | 0.05 (5%) |
| Indonesia | pe | 0.05 (5%) |
| Indonesia | pvc | 0.05 (5%) |
| Thailand | pp | 0.00 (0% - ASEAN) |
| Thailand | pe | 0.00 (0% - ASEAN) |
| Thailand | pvc | 0.00 (0% - ASEAN) |
| Bangladesh | pp | 0.10 (10%) |
| Bangladesh | pe | 0.10 (10%) |
| Bangladesh | pvc | 0.12 (12%) |
| China | pp | 0.065 (6.5%) |
| China | pe | 0.065 (6.5%) |
| China | pvc | 0.065 (6.5%) |

## Testing

* Kiểm thử logic tính DDP khớp công thức bằng tay.
* Verify việc xếp hạng và sinh khuyến nghị chuẩn theo Margin.
* Test các API trả về đúng status 200 và cấu hình filter.
