# AI Agent Market Intelligence (Stavian) — Roadmap 5 Sub-Project

Ngày: 2026-07-13

## Bối cảnh

Brief gốc mô tả 5 luồng nghiệp vụ (Luồng 1-5) cho hệ thống AI Agent Market Intelligence:

- **Luồng 1** — Data real-time & cảnh báo ngưỡng
- **Luồng 2** — Nguồn dữ liệu (external: Platts/ICIS, cước biển, tin tức; internal: SAP)
- **Luồng 3** — Logic khuyến nghị mua/bán (Long/Short/Hold) qua công thức DDP/landed cost
- **Luồng 4** — Thị trường "hot" (composite score)
- **Luồng 5** — Kiến nghị tồn kho

Brief cũng đề xuất thứ tự triển khai (implementation order) gồm 5 việc cụ thể — đây chính là 5
sub-project được dùng làm đơn vị brainstorm → spec → plan → implementation trong toàn bộ project
này. Mỗi sub-project độc lập, có spec/plan riêng, tránh brainstorm dồn một lúc 5 luồng nghiệp vụ
lớn vào 1 spec duy nhất.

## Mapping: Luồng nghiệp vụ → Sub-project

| Luồng (business) | Sub-project (implementation) |
|---|---|
| Luồng 1 (Data real-time & cảnh báo) | Đã có sẵn phần lớn trong codebase trước khi bắt đầu roadmap này (xem "Nền có sẵn" dưới) |
| Luồng 2 (Nguồn dữ liệu) | Sub-project 1 (SAP/internal) + Sub-project 2 (external/freight) |
| Luồng 3 (DDP / khuyến nghị mua bán) | Sub-project 3 |
| Luồng 4 (Thị trường hot) | Sub-project 4 |
| Luồng 5 (Kiến nghị tồn kho) | Sub-project 5 |

## Nền có sẵn (trước roadmap này)

Trước khi bắt đầu 5 sub-project, codebase (Stavian Price Predictor) đã có sẵn:

- `PriceData` — lịch sử giá PP/PE/PVC (proxy DCE/Sina Finance, không phải Platts/ICIS thật),
  Brent, naphtha, FX, freight index chung. Job `job_sync_market_data` chạy 7:00 VNT hàng ngày.
  ⚠️ **Chưa đạt yêu cầu "real-time"** theo định nghĩa business đã xác nhận (xem mục "Cập nhật yêu
  cầu" dưới) — cần polling tần suất phút, không phải cron 1 lần/ngày.
- `MarketEvent` — tin tức/sự kiện ảnh hưởng cung-cầu, crawl RSS + LLM extract, job 7:15 VNT.
- `PriceAlert` / `AlertEvent` — threshold alert (above/below/change_pct) theo commodity, đã có
  API `/api/alerts`.
- Forecasting ensemble (XGBoost + TimesFM + SARIMA) — không thuộc phạm vi Market Intelligence,
  là feature dự báo giá riêng của app gốc.

Đây đã cover phần lớn Luồng 1 và một phần Luồng 2 (external data). Phần thiếu được xử lý trong
Sub-project 1 và 2 dưới đây.

## 5 Sub-project

### Sub-project 1 — SAP Connector (Mock)

- **Mục tiêu:** Interface chuẩn hoá (`SAPConnector`) + mock implementation
  (`MockSAPConnector`) cho dữ liệu nội bộ: tồn kho theo lô (FOB cost riêng từng lô), hợp đồng PP,
  đơn hàng bán, bidding khách hàng, chi phí tài chính (placeholder — chờ business xác nhận công
  thức).
- **Scope:** 7 model (`Warehouse`, `Sku`, `InventoryLot`, `PPContract`, `SalesOrder`,
  `CustomerBid`, `FinancingCost`), 7 repository, `SAPConnector`/`MockSAPConnector`, API
  `/api/sap` (7 endpoint), seed data (2 kho VN, 6 SKU PP/PE/PVC, 10+ record mỗi loại).
- **Phụ thuộc:** Không.
- **Trạng thái:** ✅ Hoàn tất — 6/6 task đã implement, qua spec-compliance + code-quality review,
  integration test pass.
- **Tài liệu:** spec
  [`2026-07-13-sap-connector-mock-design.md`](2026-07-13-sap-connector-mock-design.md), plan
  [`../plans/2026-07-13-sap-connector-mock.md`](../plans/2026-07-13-sap-connector-mock.md).

### Sub-project 2 — External Data: Freight Route theo tuyến

- **Mục tiêu:** Bổ sung cước biển theo tuyến cụ thể (kho nguồn Việt Nam → quốc gia đích), vì
  `freight_index` hiện có chỉ là 1 giá trị chung, không đủ cho công thức DDP ở Sub-project 3
  (thành phần F = Freight phải thay đổi theo tuyến). Giá PP/PE/PVC (Platts/ICIS proxy) đã có
  pipeline hoạt động sẵn (`market_data_fetcher.py`), không cần làm lại — không có nguồn cước biển
  theo tuyến miễn phí, nên suy ra bằng hệ số nhân (multiplier) cố định theo tuyến × giá trị BDRY
  index chung.
- **Scope:** 2 model (`FreightRoute`, `FreightRateSnapshot`), repository, service
  `freight_route_service.py`, tích hợp vào `job_sync_market_data` hiện có (không tạo job riêng),
  API `/api/freight`, seed 10 tuyến (2 kho × 5 thị trường: Philippines, Indonesia, Thailand,
  Bangladesh, China).
- **Phụ thuộc:** Sub-project 1 (dùng `Warehouse.code` và `SalesOrder.market_country` làm định danh
  tuyến — liên kết qua string code, không FK cứng giữa 2 domain).
- **Trạng thái:** 🔶 Spec đã viết và duyệt, plan chưa viết.
- **Tài liệu:** spec
  [`2026-07-13-freight-route-design.md`](2026-07-13-freight-route-design.md).
- **Ngoài phạm vi (ghi rõ trong spec):** không mở rộng `PriceAlert` để hỗ trợ threshold theo
  tuyến; không tích hợp Xeneta/Freightos (dịch vụ trả phí, chờ quyết định ngân sách).

### Sub-project 3 — DDP / Landed Cost Engine (Luồng 3)

- **Mục tiêu:** Tính `DDP = FOB + F + I + Dn + T` theo từng thị trường đích (I và Dn có thể bỏ khi
  so sánh tương đối giữa các nguồn hàng tương đương; F và T bắt buộc). So sánh DDP với giá thị
  trường ngoài, giá đơn hàng bán trước, giá bidding khách hàng. Rank thị trường theo biên lợi
  nhuận khả thi. Output: khuyến nghị Long/Short/Hold + thị trường đích + lý do kèm số liệu.
- **Scope (sơ bộ, đã brainstorm chi tiết trong spec):**
  - Lấy FOB + tồn kho theo lô từ `MockSAPConnector` (Sub-project 1).
  - Lấy F (freight) theo tuyến từ `FreightRoute`/`FreightRateSnapshot` (Sub-project 2).
  - T (thuế nhập khẩu theo thị trường đích) — bảng `Tariff` mới.
  - Chi phí tài chính — tính từ `FinancingCost` hoặc công thức lãi vay dựa trên rate/days.
  - So sánh với `SalesOrder`/`CustomerBid` (Sub-project 1) theo `market_country`.
- **Phụ thuộc:** Sub-project 1, Sub-project 2.
- **Trạng thái:** 🔶 Spec đã viết và duyệt, plan chưa viết.
- **Tài liệu:** spec
  [`2026-07-13-ddp-landed-cost-engine-design.md`](2026-07-13-ddp-landed-cost-engine-design.md).

### Sub-project 4 — Hot Market Scoring (Luồng 4)

- **Mục tiêu:** Composite score từ 5 tiêu chí thực tế — biên lợi nhuận (từ Sub-project 3), volatility giá
  (từ lịch sử `PriceData`/`FreightRateSnapshot`), khối lượng cầu tăng đột biến (từ `MarketEvent`),
  spread giá giữa khu vực địa lý, chi phí nhà sản xuất tăng đột biến. Trọng số cấu hình được (không hardcode). Output: bảng xếp hạng
  thị trường, filter/re-weight theo lựa chọn người dùng.
- **Scope (sơ bộ):** service tính composite score, đọc lịch sử từ `FreightRateSnapshot` (Sub-project
  2) để tính volatility theo tuyến, đọc margin từ engine DDP (Sub-project 3), đọc `MarketEvent`
  để phát hiện tín hiệu cầu tăng, hỗ trợ cấu hình trọng số linh hoạt qua API query params.
- **Phụ thuộc:** Sub-project 2 (lịch sử freight cho volatility), Sub-project 3 (margin).
- **Trạng thái:** 🔶 Spec đã viết và duyệt, plan chưa viết.
- **Tài liệu:** spec
  [`2026-07-13-hot-market-scoring-design.md`](2026-07-13-hot-market-scoring-design.md).

### Sub-project 5 — Inventory Recommendation (Luồng 5)

- **Mục tiêu:** Theo dõi tồn kho theo SKU/kho (từ Sub-project 1). So với ngưỡng an toàn/tốc độ bán
  trung bình. Khi vượt ngưỡng → gọi lại engine DDP
  (Sub-project 3) để tìm thị trường có gap giá khả thi nhất → đề xuất xả hàng (số lượng, thị
  trường, thời điểm). Khi có tín hiệu cầu tăng sắp tới (từ `MarketEvent` hoặc do hàng trong kho ít hơn khả năng bán) → đề xuất giữ hàng thay
  vì bán ngay (Hold).
- **Phụ thuộc:** Sub-project 1 (tồn kho), Sub-project 3 (engine DDP để tìm thị trường xả hàng).
- **Trạng thái:** 🔶 Spec đã viết và duyệt, plan chưa viết.
- **Tài liệu:** spec
  [`2026-07-13-inventory-recommendation-design.md`](2026-07-13-inventory-recommendation-design.md).

## Thứ tự triển khai

1. ✅ Sub-project 1 — SAP Connector (Mock)
2. ✅ Sub-project 2 — Freight Route theo tuyến (Triển khai xong)
3. 🔶 Sub-project 3 — DDP / Landed Cost Engine (Spec xong, plan tiếp theo)
4. 🔶 Sub-project 4 — Hot Market Scoring (Spec xong, plan tiếp theo)
5. 🔶 Sub-project 5 — Inventory Recommendation (Spec xong, plan tiếp theo)

## Ngoài phạm vi toàn roadmap

- Auth/role theo team BOBM — đã xác nhận bỏ qua ở giai đoạn này, làm sau khi có yêu cầu cụ thể từ
  business.
- Platts/ICIS/Xeneta thật (API trả phí) — cần a. Nghĩa hoặc người có quyền quyết định ngân sách
  xác nhận subscription; hiện dùng nguồn free/proxy có gắn nhãn rõ nguồn (`PROXY` vs dữ liệu thật).

## Cập nhật yêu cầu

Các yêu cầu mới từ quá trình tinh chỉnh brief (brief refine) được ghi nhận chi tiết tại tài liệu [market_intelligence_requirements.md](file:///d:/workspace/stavian/market_intelligence_requirements.md) bao gồm:
- **Định nghĩa Real-time**: Cập nhật tần suất polling phút (thay vì cron ngày 7:00 VNT).
- **Mở rộng nguồn dữ liệu**: Bổ sung các yếu tố địa chính trị (chiến tranh) và chỉ số vĩ mô (GDP) vào phân tích cung-cầu.
- **Công thức DDP**: Giữ nguyên $DDP = FOB + F + I + Dn + T$ (loại bỏ $Dn$ khi so sánh tương đối, giữ lại $T$ do sự khác biệt giữa các thị trường).
- **Mismatch tiêu chí Luồng 4**: Tích hợp đầy đủ 5 tiêu chí thực tế (mặc dù brief ghi 4 tiêu chí).
- **Điều kiện giữ hàng Luồng 5**: Bổ sung logic khuyến nghị giữ hàng (Hold) khi có tín hiệu cầu tăng hoặc tồn kho ít hơn khả năng bán.

