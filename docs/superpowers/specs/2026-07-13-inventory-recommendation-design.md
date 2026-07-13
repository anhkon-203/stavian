# Inventory Recommendation — Design Spec

Ngày: 2026-07-13
Sub-project: 5 / 5 (Stavian AI Market Intelligence) — Động cơ kiến nghị tồn kho, tự động cảnh báo ngưỡng an toàn, xả hàng tối ưu hoặc khuyến nghị giữ hàng.

## Bối cảnh

Hệ thống cần theo dõi mức tồn kho thực tế tại các kho nguồn Việt Nam đối với từng SKU. Dựa trên các ngưỡng an toàn, tốc độ bán/bidding và các tín hiệu cầu tăng từ thị trường, AI Agent sẽ đưa ra cảnh báo thừa/thiếu hàng và đề xuất các quyết định thương mại tối ưu (bán đi đâu, giữ hàng lại hay xả bớt tồn kho).

## Mục tiêu

1. Thiết lập cơ chế xác định ngưỡng an toàn và nhu cầu thị trường ngắn hạn cho từng SKU/kho.
2. Xây dựng logic khuyến nghị giữ hàng (Hold) hoặc xả hàng (Liquidation) tích hợp thông tin cầu thị trường đột biến và DDP Engine.
3. Expose REST API `/api/inventory/recommendations` để truy vấn danh sách kiến nghị tồn kho.

## Thuật toán Khuyến nghị Tồn kho

Với mỗi cặp (Kho - `sap_warehouses`, sản phẩm - `sap_skus`):

### 1. Thu thập dữ liệu nền tảng
* **Tồn kho hiện tại ($\text{Current Stock}$)**: Tổng `quantity_remaining_tons` từ các lô hàng `InventoryLot` đang hoạt động (`active`) của SKU tại kho đó.
* **Ngưỡng tồn kho an toàn ($\text{Safety Stock}$)**: Mức tồn kho tối thiểu để đảm bảo vận hành. Mặc định thiết lập là **200.0 tấn** cho mỗi SKU tại một kho (có thể cấu hình qua API hoặc config).
* **Nhu cầu ngắn hạn ($\text{Short-term Demand}$)**: Tổng khối lượng `quantity_tons` của các đơn hỏi hàng/bidding của khách hàng đang mở (`CustomerBid` status `open`) đối với SKU này.
* **Tín hiệu cầu tăng (Demand Signal)**: Phát hiện nếu có bất kỳ `MarketEvent` nào trong 7 ngày qua chứa các từ khóa tích cực về nhu cầu/giá tăng cho commodity tương ứng của SKU.

### 2. Logic Đánh giá và Đề xuất Hành động

Hệ thống đánh giá theo các điều kiện ưu tiên từ trên xuống dưới:

#### Trường hợp A: Khuyến nghị Giữ hàng (HOLD)
Đưa ra khi có tín hiệu thị trường tích cực hoặc nhu cầu vượt quá khả năng cung ứng trong kho:
* **Điều kiện**:
  * Có tín hiệu cầu sắp tăng (Demand Signal = True).
  * **HOẶC** lượng hàng thực tế trong kho ít hơn khả năng bán ngắn hạn ($\text{Current Stock} < \text{Short-term Demand}$).
* **Hành động đề xuất**: `HOLD` (Giữ hàng).
* **Lý do**: Thị trường có tín hiệu tăng giá/cầu tăng hoặc lượng hàng trong kho không đủ đáp ứng các đơn bid mở của khách hàng, việc bán ngay có thể mất cơ hội tối ưu hóa giá bán.

#### Trường hợp B: Cảnh báo Thiếu hàng (UNDERSTOCKED)
* **Điều kiện**: $\text{Current Stock} < \text{Safety Stock}$ (và không thỏa mãn điều kiện giữ hàng HOLD ở trên).
* **Hành động đề xuất**: `REPLENISH` (Cần nhập thêm hàng).
* **Lý do**: Lượng tồn kho thực tế thấp hơn ngưỡng an toàn, cần có kế hoạch mua thêm hàng để dự trữ.

#### Trường hợp C: Khuyến nghị Xả hàng (SELL / LIQUIDATE)
* **Điều kiện**: $\text{Current Stock} > \text{Safety Stock}$ (Vượt ngưỡng tồn kho an toàn).
* **Hành động đề xuất**: `SELL` (Xả hàng thừa).
* **Chi tiết đề xuất**:
  * **Số lượng đề xuất xả**: $\text{Qty}_{\text{liquidate}} = \text{Current Stock} - \text{Safety Stock}$.
  * **Thị trường đề xuất**: Gọi DDP Engine để tìm quốc gia đích có biên lợi nhuận (Margin) cao nhất cho SKU này từ kho nguồn hiện tại.
  * **Lý do**: Tồn kho vượt ngưỡng an toàn, đề xuất đẩy lượng hàng dư thừa đi thị trường xuất khẩu có biên lợi nhuận tối ưu nhất.

#### Trường hợp D: Tồn kho Ổn định (NORMAL)
* **Điều kiện**: Các trường hợp còn lại (Tồn kho nằm trong khoảng an toàn và không có biến động cầu đột biến).
* **Hành động đề xuất**: `MONITOR` (Theo dõi tiếp tục).

## REST API Endpoints

### `GET /api/inventory/recommendations`

Trả về danh sách kiến nghị tồn kho cho tất cả SKU tại các kho.
* **Query Params**:
  * `warehouse_code` (optional)
  * `sku_code` (optional)
  * `safety_stock_threshold` (optional, default 200.0)
* **Response**:
```json
[
  {
    "warehouse_code": "HCM01",
    "warehouse_name": "Kho Ho Chi Minh 01",
    "sku_code": "PP-J340-HOMO",
    "commodity": "pp",
    "current_stock": 500.0,
    "safety_stock": 200.0,
    "short_term_demand": 100.0,
    "has_demand_surge_signal": false,
    "status": "SELL",
    "recommendation": {
      "action": "SELL",
      "quantity_to_sell_tons": 300.0,
      "recommended_market": "Philippines",
      "expected_margin_usd_per_ton": 64.5,
      "reason": "Tồn kho thực tế (500.0T) vượt ngưỡng an toàn (200.0T). Đề xuất xả 300.0T sang Philippines để đạt biên lợi nhuận tối ưu."
    }
  }
]
```

## Layer tổ chức code

* **Service**: `app/services/inventory_recommendation_service.py` - chứa logic theo dõi tồn kho, so sánh ngưỡng, lấy tín hiệu thị trường và gọi DDP Engine để đề xuất xả hàng.
* **API Router**: `app/api/inventory.py` - đăng ký endpoint `/api/inventory/recommendations`.
* **Testing**: `backend/test_inventory_recommendation.py` - unit/integration test logic kiểm tra tồn kho và đề xuất.
