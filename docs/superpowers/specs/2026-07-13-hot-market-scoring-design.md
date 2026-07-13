# Hot Market Scoring — Design Spec

Ngày: 2026-07-13
Sub-project: 4 / 5 (Stavian AI Market Intelligence) — Đánh giá và xếp hạng thị trường "nóng" (Hot Market) dựa trên composite score từ 5 tiêu chí.

## Bối cảnh

Để hỗ trợ bộ phận kinh doanh xác định nhanh chóng thị trường xuất khẩu tiềm năng nhất tại mỗi thời điểm, hệ thống cần tính toán một chỉ số tổng hợp **Hot Market Score** cho từng cặp (Commodity, Destination Country). Chỉ số này được tính bằng tổng trọng số của 5 tiêu chí nghiệp vụ chính.

## Mục tiêu

1. Định nghĩa và thuật toán hóa 5 tiêu chí đánh giá thị trường.
2. Thiết lập cơ chế cấu hình trọng số linh hoạt (configurable weights) cho các tiêu chí.
3. Expose REST API `/api/hot-market/ranking` để truy vấn bảng xếp hạng thị trường tiềm năng.

## 5 Tiêu chí Đánh giá & Thuật toán

Chỉ số tổng hợp được tính theo công thức:
$$\text{Hot Market Score} = w_1 \cdot S_{\text{margin}} + w_2 \cdot S_{\text{volatility}} + w_3 \cdot S_{\text{demand}} + w_4 \cdot S_{\text{producer\_cost}} + w_5 \cdot S_{\text{spread}}$$
Với tổng trọng số $\sum w_i = 1.0$.

### 1. Điểm Biên lợi nhuận ($S_{\text{margin}}$) - Trọng số mặc định: 30%
* **Ý nghĩa**: Thị trường tiềm năng phải là thị trường mang lại biên lợi nhuận thực tế cao nhất.
* **Cách tính**:
  1. Gọi DDP Engine để lấy danh sách các khuyến nghị của commodity tương ứng tại nước đích.
  2. Lấy Margin trung bình ($\text{Margin}_{\text{avg}}$) của các lô hàng active.
  3. Chuẩn hóa về thang điểm 0-100:
     * Nếu $\text{Margin}_{\text{avg}} \le 0 \implies 0$ điểm.
     * Nếu $\text{Margin}_{\text{avg}} \ge 100 \implies 100$ điểm.
     * Ở giữa: $S_{\text{margin}} = \text{Margin}_{\text{avg}} \times 1.0$.

### 2. Điểm Độ biến động giá ($S_{\text{volatility}}$) - Trọng số mặc định: 15%
* **Ý nghĩa**: Đo lường sự sôi động và tính biến động cao của thị trường, mở ra các cơ hội giao dịch ngắn hạn.
* **Cách tính**:
  1. Lấy dữ liệu lịch sử cước biển (`computed_rate_usd_per_feu`) của tuyến trong 30 ngày gần đây từ `FreightRateSnapshot`.
  2. Tính độ lệch chuẩn (Standard Deviation) của chuỗi giá cước này.
  3. Chuẩn hóa: $S_{\text{volatility}} = \min(100, \text{StdDev} \times 2)$. Nếu không có đủ dữ liệu lịch sử ($< 5$ ngày), mặc định trả về $50.0$ điểm.

### 3. Điểm Cung - Cầu tăng đột biến ($S_{\text{demand}}$) - Trọng số mặc định: 20%
* **Ý nghĩa**: Phát hiện các tín hiệu thị trường thiếu hụt nguồn cung cục bộ hoặc cầu tăng mạnh thông qua tin tức sự kiện.
* **Cách tính**:
  1. Quét các sự kiện `MarketEvent` trong 7 ngày gần đây.
  2. Đếm số lượng sự kiện chứa các từ khóa tích cực/đột biến (ví dụ: `shortage`, `shutdown`, `surge`, `increase`, `demand`, `force majeure`, `maintenance`) có đề cập đến commodity hoặc quốc gia đích tương ứng.
  3. Mỗi sự kiện khớp cộng 25 điểm, tối đa 100 điểm.

### 4. Điểm Chi phí nhà sản xuất tăng đột biến ($S_{\text{producer\_cost}}$) - Trọng số mặc định: 15%
* **Ý nghĩa**: Giá dầu/feedstock tăng mạnh đẩy chi phí sản xuất của các nhà máy nội địa khu vực lên cao $\implies$ tăng lợi thế cạnh tranh của hàng nhập khẩu từ kho Việt Nam.
* **Cách tính**:
  1. Lấy giá dầu Brent hiện tại so với trung bình 30 ngày trước đó.
  2. Tính mức tăng trưởng: $\Delta\% = \frac{\text{Brent}_{\text{today}} - \text{Brent}_{\text{avg\_30d}}}{\text{Brent}_{\text{avg\_30d}}}$.
  3. Nếu giá dầu giảm hoặc đi ngang ($\Delta\% \le 0$), điểm bằng 0.
  4. Nếu tăng: $S_{\text{producer\_cost}} = \min(100, \Delta\% \times 5 \times 100)$ (Ví dụ: Brent tăng 10% so với trung bình 30 ngày $\to 50$ điểm).

### 5. Điểm Chênh lệch giá vùng ($S_{\text{spread}}$) - Trọng số mặc định: 20%
* **Ý nghĩa**: Spread giá giữa các khu vực địa lý phản ánh mức độ hấp dẫn của hoạt động kinh doanh chênh lệch giá (arbitrage).
* **Cách tính**:
  1. Lấy giá kỳ vọng bán tại thị trường đích ($\text{Price}_{\text{dest}}$) trừ đi giá bán nội địa Việt Nam của SKU tương ứng (lấy từ các SalesOrder tại Việt Nam hoặc giá thị trường tham chiếu làm proxy).
  2. $\text{Spread} = \text{Price}_{\text{dest}} - \text{Price}_{\text{base}}$.
  3. Chuẩn hóa: $S_{\text{spread}} = \max(0, \min(100, \text{Spread} \times 0.5))$. (Ví dụ: Chênh lệch vùng đạt 100 USD/tấn $\to 50$ điểm).

## REST API Endpoints

### `GET /api/hot-market/ranking`

Trả về bảng xếp hạng thị trường nóng cho từng loại sản phẩm.
* **Query Params**:
  * `commodity` (required): `pp` | `pe` | `pvc`
  * `w_margin` (optional, default 0.30)
  * `w_volatility` (optional, default 0.15)
  * `w_demand` (optional, default 0.20)
  * `w_producer_cost` (optional, default 0.15)
  * `w_spread` (optional, default 0.20)
* **Response**:
```json
{
  "commodity": "pp",
  "weights": {
    "margin": 0.30,
    "volatility": 0.15,
    "demand": 0.20,
    "producer_cost": 0.15,
    "spread": 0.20
  },
  "ranking": [
    {
      "rank": 1,
      "destination_country": "Philippines",
      "composite_score": 78.5,
      "breakdown": {
        "score_margin": 85.0,
        "score_volatility": 60.0,
        "score_demand": 75.0,
        "score_producer_cost": 80.0,
        "score_spread": 90.0
      }
    }
  ]
}
```

## Layer tổ chức code

* **Service**: `app/services/hot_market_service.py` - chứa logic tính toán các điểm thành phần, chuẩn hóa và tổng hợp điểm.
* **API Router**: `app/api/hot_market.py` - đăng ký endpoint `/api/hot-market/ranking`.
* **Testing**: `backend/test_hot_market.py` - unit test tính toán điểm số và xếp hạng.
