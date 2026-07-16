# Đề Xuất Xác Nhận Phạm Vi — Intelligence Platform v2.0

**Ngày**: 2026-07-16
**Người soạn**: Development Team (Stavian POC)
**Gửi**: Khách hàng — để xác nhận trước khi tiếp tục đầu tư thêm effort

---

## 1. Bối cảnh

Trong buổi họp POC (15-16/07/2026), khách hàng đưa ra yêu cầu cốt lõi:

> **"NÊN MUA HAY BÁN? BAO NHIÊU? LÚC NÀO?"**

Các tính năng đã thống nhất (xem `poc-meeting-summary.md`, `session-2026-07-16-intelligence-fix.md`):

| Tính năng | Priority |
|---|---|
| Dashboard giá PP/PE/PVC | P0 |
| AI dự báo 3-30 ngày | P0 |
| Scenario Base/Bull/Bear | P0 |
| Khuyến nghị Mua/Bán/Giữ | P0 |
| Arbitrage giữa các thị trường | P1 |
| Upload & phân tích PDF ICIS/Platts | P1 |
| Chatbot hỏi đáp | P1 |
| Cảnh báo giá | P1 |
| Tồn kho SELL/HOLD/REPLENISH | P1 |

**Toàn bộ nhóm tính năng trên đã được triển khai** — có API endpoint và service riêng cho từng phần (`forecast.py`, `arbitrage.py`, `inventory.py`, `ddp.py`, `chat.py`, `alerts.py`, cùng 6 model dự báo: TimesFM, XGBoost, LightGBM, Prophet, SARIMA, Ensemble).

## 2. Phần đã làm thêm ngoài scope ban đầu

Trong quá trình phát triển, team đã chủ động xây dựng thêm **Intelligence Platform v2.0** — một tầng phân tích tin tức/địa chính trị lấy cảm hứng từ mô hình "World Monitor":

| Thành phần | Mô tả | Trạng thái code |
|---|---|---|
| Signal Fetcher | Thu thập tin từ 15+ nguồn RSS/API | Đã code (`signal_fetcher.py`, 708 dòng) |
| Correlation Engine | Nhóm các tín hiệu liên quan, chỉ tạo cảnh báo khi ≥3/5 nguồn xác nhận cùng sự kiện | Đã code (`correlation_engine.py`, 720 dòng) |
| Hotspot Tracker | Theo dõi 7 điểm nghẽn địa chính trị (Biển Đỏ, Eo biển Hormuz, Malacca...) + tính điểm gián đoạn 0-100 | Đã code (`hotspot_tracker.py`, 451 dòng) |
| Brief Generator | Tóm tắt thị trường hàng ngày dạng "Country Brief" | Đã code (`brief_generator.py`, 422 dòng) |
| 3 tab Frontend | Signals / Hotspots / Brief | Đã code |

Lý do đề xuất tính năng này: RSS Feeds / geopolitical events đã được khách hàng liệt kê là một trong các nguồn dữ liệu đầu vào, và các sự kiện như gián đoạn tuyến vận tải biển thực sự ảnh hưởng đến giá nhựa PP/PE (qua chi phí freight, chi phí feedstock). Ý tưởng đúng, nhưng **mức đầu tư đã vượt quy mô ban đầu** — ước tính riêng phần này là 36 ngày effort (xem `plan-2026-07-16-intelligence-platform-v2.md`), tương đương hoặc lớn hơn toàn bộ scope P0/P1 đã thống nhất.

## 3. Vấn đề cần xác nhận

Việc mở rộng này **chưa được khách hàng chính thức yêu cầu hoặc phê duyệt**. Trước khi tiếp tục đầu tư thêm (Phase 2-4 trong plan: Causal Reasoning Engine, Maritime AIS real-time, Advanced Correlation), team cần khách hàng xác nhận:

1. **Có muốn giữ tính năng Signals/Hotspots/Brief trong bản demo tiếp theo không?** Phần đã code có thể demo ngay (không cần đầu tư thêm), nhưng nếu tiếp tục mở rộng theo plan gốc (causal reasoning LLM, AIS real-time tracking...) sẽ cần thêm effort đáng kể và có thể trì hoãn các câu hỏi nền tảng đang chờ (Q1 - YQN, Q2 - SAP, xem mục 4).

2. **Đây có phải giá trị khách hàng thực sự cần**, hay chỉ nên giữ ở mức "tham khảo tin tức làm 1 input cho forecast/khuyến nghị" như yêu cầu gốc, không cần dashboard riêng cho Hotspot/Corroboration?

## 4. Đề xuất thứ tự ưu tiên

Team đề xuất tạm dừng mở rộng thêm Intelligence Platform v2.0 (Phase 2-4), và ưu tiên:

| Việc | Lý do ưu tiên |
|---|---|
| Chốt Q1 (YQN credentials), Q2 (SAP connection), Q6 (dữ liệu thật) — xem `client-questions-v2.md` | Đang ở mức 🔴 Cao, chặn việc chuyển từ mock sang dữ liệu thật cho core POC |
| Xác nhận field-level SAP mapping — xem `client-questions-v3-sap-fields.md` (mới gửi kèm) | Cần để viết `RealSAPConnector`, hiện đang dùng `MockSAPConnector` |
| Hoàn thiện demo core (forecast + khuyến nghị Mua/Bán/Giữ) với dữ liệu thật thay vì mock | Đúng trọng tâm khách hàng yêu cầu, tăng độ tin cậy khi demo |
| Sau khi core ổn định + khách xác nhận muốn đầu tư thêm → tiếp tục Intelligence Platform v2.0 Phase 2-4 | Tính năng bổ sung, không phải blocker của POC |

## 5. Cần khách hàng trả lời

- [ ] Đồng ý giữ Signals/Hotspots/Brief ở mức hiện tại (demo được, không mở rộng thêm) hay muốn dừng hẳn để tập trung core?
- [ ] Nếu muốn mở rộng tiếp Intelligence Platform v2.0, xác nhận đây là ưu tiên ngang hoặc cao hơn việc chốt dữ liệu SAP/YQN thật?
- [ ] Phản hồi Q1/Q2/Q6 trong `client-questions-v2.md` và field mapping trong `client-questions-v3-sap-fields.md`

---

*Document created: 2026-07-16*
