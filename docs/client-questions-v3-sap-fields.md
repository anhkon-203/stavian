# Câu Hỏi Field-Level Dữ Liệu SAP — Bổ Sung Q2 (client-questions-v2.md)

> **Mục đích**: POC hiện dùng `MockSAPConnector` (đọc từ SQLite local, xem
> `backend/app/services/sap_connector.py` + `backend/app/models/sap_schema.py`).
> Interface đã chuẩn hoá và sẵn sàng swap sang `RealSAPConnector` khi có dữ
> liệu thật. Để mapping đúng, cần khách hàng xác nhận **tên trường/table SAP
> thực tế** tương ứng với từng field mock dưới đây — không cần chờ có full
> API access mới trả lời được câu này.
>
> Đây là bổ sung **field-level** cho câu hỏi Q2 (SAP — Kết nối & Refresh) đã
> gửi trước đó.

---

## 1. Warehouse (Kho)

| Field mock (POC) | Ý nghĩa | Field/Table SAP tương ứng (khách điền) |
|---|---|---|
| `code` | Mã kho, VD "HCM01" | ? (thường là Plant/Storage Location — MARD, T001W?) |
| `name` | Tên kho | ? |
| `country` | Quốc gia | ? |
| `region` | Khu vực (VD "Southeast Asia") | Có field này trong SAP không, hay tự nhóm từ country? |

## 2. SKU / Sản phẩm

| Field mock (POC) | Ý nghĩa | Field/Table SAP tương ứng |
|---|---|---|
| `sku_code` | Mã SKU, VD "PP-J340-HOMO" | Material Number (MARA-MATNR)? |
| `commodity` | Nhóm hàng: "pp"/"pe"/"pvc" | Material Group / Product Hierarchy? |
| `grade_name` | Tên grade, VD "PP Homopolymer Injection J340" | Material Description? |
| `description` | Mô tả thêm | ? |

**Câu hỏi phụ**: Mapping `commodity` (pp/pe/pvc) dựa trên field nào trong SAP — Material Group, Product Hierarchy, hay cần bảng mapping riêng do Stavian cung cấp?

## 3. Inventory Lot (Tồn kho theo lô)

| Field mock (POC) | Ý nghĩa | Field/Table SAP tương ứng |
|---|---|---|
| `lot_number` | Số lô | Batch Number (MCHB-CHARG)? |
| `quantity_tons` | Số lượng nhập ban đầu | ? |
| `quantity_remaining_tons` | Số lượng còn lại | Stock quantity — lấy real-time hay theo kỳ đóng sổ? |
| `fob_cost_usd_per_ton` | Giá vốn FOB của lô | Moving Average Price / Standard Cost? Đơn vị tiền có luôn là USD? |
| `import_date` | Ngày nhập | Goods Receipt Date? |
| `status` | "active"/"depleted" | Suy ra từ quantity = 0, hay có status field riêng trong SAP? |

**Câu hỏi phụ**: `quantity_remaining_tons` cần đồng bộ real-time hay theo batch (VD: cuối ngày)? Nếu real-time, refresh interval mong muốn là bao lâu (đã hỏi ở Q2, nhắc lại vì ảnh hưởng trực tiếp field này)?

## 4. Purchase Contract (Hợp đồng mua)

| Field mock (POC) | Ý nghĩa | Field/Table SAP tương ứng |
|---|---|---|
| `contract_number` | Số hợp đồng | Purchase Contract Number (EKKO)? |
| `supplier_name` | Tên nhà cung cấp | Vendor Master (LFA1)? |
| `contract_price_usd_per_ton` | Giá hợp đồng | Net Price (EKPO-NETPR)? Đơn vị/tiền tệ? |
| `quantity_tons` | Khối lượng | ? |
| `start_date` / `end_date` | Thời hạn hợp đồng | Validity Start/End (EKKO)? |
| `status` | "active"/"expired"/"cancelled" | Field trạng thái tương ứng? |

## 5. Sales Order (Đơn bán)

| Field mock (POC) | Ý nghĩa | Field/Table SAP tương ứng |
|---|---|---|
| `order_number` | Số đơn hàng | Sales Order Number (VBAK-VBELN)? |
| `customer_name` | Tên khách hàng | Customer Master (KNA1)? |
| `market_country` | Thị trường đích | Ship-to Country hay field riêng? |
| `sale_price_usd_per_ton` | Giá bán | Net Price (VBAP)? |
| `quantity_tons` | Khối lượng | ? |
| `order_date` | Ngày đặt hàng | ? |
| `status` | "confirmed"/"delivered"/"cancelled" | Order Status field tương ứng? |

## 6. Customer Bid (Chào giá khách hàng)

**Câu hỏi quan trọng**: SAP có module quản lý bid/quote (VD: Quotation VBAK type QT) không, hay đây là dữ liệu **không nằm trong SAP** (quản lý ở Excel/CRM riêng)? Nếu không có trong SAP, cần nguồn khác để tích hợp.

| Field mock (POC) | Ý nghĩa | Nguồn dữ liệu thực tế (khách điền) |
|---|---|---|
| `customer_name` | Tên khách hàng | ? |
| `market_country` | Thị trường | ? |
| `bid_price_usd_per_ton` | Giá chào | ? |
| `bid_date` / `valid_until` | Ngày chào / hết hạn | ? |
| `status` | "open"/"won"/"lost"/"expired" | ? |

## 7. Financing Cost (Chi phí tài chính)

> Model này hiện là **placeholder** (`sap_schema.py` ghi rõ "cách tính chi phí
> tài chính sẽ được business xác nhận sau"). Cần khách hàng/business xác nhận
> công thức trước khi có field SAP tương ứng.

**Câu hỏi phụ**:
- Chi phí tài chính (lãi vay vốn lưu kho) được tính theo công thức nào? (VD: `fob_cost × rate% × số ngày tồn / 365`)
- Có field lãi suất vay theo từng lô/hợp đồng trong SAP không, hay dùng một mức lãi suất chung công ty?

---

## Tóm tắt hành động

| Việc cần làm | Người thực hiện |
|---|---|
| Điền field/table SAP tương ứng cho từng mục trên | Khách hàng (IT/SAP team) |
| Xác nhận nguồn Customer Bid nếu không có trong SAP | Khách hàng |
| Xác nhận công thức Financing Cost | Khách hàng (business/finance) |
| Sau khi có mapping, viết `RealSAPConnector` theo interface hiện tại | Development team |

*Document created: 2026-07-16 — bổ sung cho `client-questions-v2.md` (Q2)*
