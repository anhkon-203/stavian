# Câu Hỏi Cần Khách Hàng Trả Lời — POC Rebuild v2

> **Mục đích**: Để tiếp tục demo POC thuyết phục, Stavian cần xác nhận một số thông tin kỹ thuật và business từ phía khách hàng. Các câu hỏi này **không chặn** việc code — hệ thống đã chạy được với dữ liệu mẫu, nhưng để đạt độ chính xác cao nhất cần khách hàng xác nhận.

---

## Q1. YQN — Xác thực & Scraping

**Câu hỏi**: Credential YQN được cấp qua phương thức nào?

- **(A)** Username/password → env variables (`YQN_USERNAME`, `YQN_PASSWORD`)
- **(B)** SSO Microsoft Entra (Azure AD) → OAuth2 token hoặc session cookie
- **(C)** Shared session cookie file → lưu vào `state/yqn_session.json`
- **(D)** Khác — xin specify:

**Ghi chú kỹ thuật**: Đã implement `YQNRouteProvider` (Playwright headless) trong `backend/app/services/external_data/yqn_scraper.py`. Cần xác định selectors (CSS) của bảng rates trên trang YQN để scrape chính xác. Có thể cung cấp screenshot/trang HTML mẫu để mapping.

---

## Q2. SAP — Kết nối & Refresh

**Câu hỏi**: Dữ liệu SAP (tồn kho, hợp đồng, giá mua/bán, chi phí tài chính) được truy cập qua:

- **(A)** API endpoint riêng của SAP (thường qua SAP Gateway / OData)
- **(B)** Kết nối DB trực tiếp (SQL Server / HANA)
- **(C)** File export định kỳ (Excel / CSV) — tần suất?
- **(D)** Mock data để demo (chưa cần kết nối thật)

**Ghi chú kỹ thuật**: Hiện tại dùng `MockSAPConnector` trong `backend/app/services/sap_service.py`. Interface đã sẵn sàng để swap. Refresh interval mong muốn là bao nhiêu phút?

---

## Q3. Benchmark Giá Thị Trường Theo Quốc Gia

**Câu hỏi**: Với mỗi thị trường đích, benchmark "giá khảo sát ngoài thị trường" dùng index nào?

| Thị trường đích | Benchmark đề xuất |
|---|---|
| China | Platts CFR China / ICIS PP Raffia China |
| Vietnam | Platts CFR FE Asia |
| Indonesia | Platts CFR SE Asia |
| Turkey | Platts CFR Turkey / FOB Middle East |
| India | Platts CFR India |
| ... | ... |

**Câu hỏi phụ**:
- Khách hàng có subscription Platts/ICIS không? Nếu có, account để integrate?
- Nếu không có subscription, có file PDF report định kỳ không? (Đã parse được PDF từ `data_cuss/`)
- Benchmark nào phù hợp nhất với business model của Stavian?

---

## Q4. Ngưỡng Cảnh Báo (Alert Thresholds)

**Câu hỏi**: Các ngưỡng trigger alert realtime nên đặt như thế nào?

| Alert Type | Ngưỡng đề xuất | Ghi chú |
|---|---|---|
| Giá PP thay đổi | ±3% / 24h | Mặc định hiện tại |
| Giá cước biển thay đổi | ±5% / 7 ngày | Mặc định hiện tại |
| Market event severity | > 0.7 / 1.0 | Sự kiện quan trọng |
| Inventory vượt ngưỡng an toàn | > 200 tấn | Có thể tùy chỉnh |
| Inventory dưới ngưỡng REPLENISH | < avg_sell_through × 1.2 | Tự động tính |

**Câu hỏi phụ**: Khách hàng có muốn cảnh báo qua email/SMS không? Hoặc chỉ cần hiển thị trên dashboard?

---

## Q5. Audit Log & Evidence Trail Retention

**Câu hỏi**: Log hệ thống và evidence trail nên lưu trong bao lâu?

| Loại dữ liệu | Retention đề xuất |
|---|---|
| Evidence trail (căn cứ quyết định AI) | 30 ngày |
| Alert log (lịch sử cảnh báo) | 90 ngày |
| Price data (internal + external) | Vô thời hạn |
| Freight rate snapshots | 1 năm |
| Chat history (RAG context) | 30 ngày |

**Câu hỏi phụ**: Có yêu cầu compliance/audit nào từ pháp luật Việt Nam hoặc internal policy không?

---

## Q6. (Bonus) — Dữ Liệu Thực Tế Để Demo

Để POC thuyết phục nhất, rất mong khách hàng cung cấp:

1. **Dữ liệu tồn kho SAP thực tế** (1-3 tháng gần nhất, anonymized nếu cần)
2. **Hợp đồng mua/bán PP mẫu** (giá FOB, khối lượng, thời hạn)
3. **Báo cáo giá ICIS/Platts** (nếu có subscription)
4. **Cước biển YQN thực tế** (screenshots hoặc export)
5. **Thông tin nhà cung cấp/nhà sản xuất PP** (để map vào DDP calculation)

---

## Tóm Tắt Trạng Thái

| Câu hỏi | Trạng thái | Ưu tiên |
|---|---|---|
| Q1 — YQN credentials | Chờ phản hồi | 🔴 Cao |
| Q2 — SAP connection | Chờ phản hồi | 🔴 Cao |
| Q3 — Benchmark pricing | Chờ phản hồi | 🟡 Trung bình |
| Q4 — Alert thresholds | Có thể tạm dùng mặc định | 🟢 Thấp |
| Q5 — Audit retention | Có thể tạm dùng mặc định | 🟢 Thấp |
| Q6 — Real data for demo | Rất mong muốn | 🔴 Cao |

---

*Document created: 2026-07-16 — Stavian POC Rebuild Sprint 5*
