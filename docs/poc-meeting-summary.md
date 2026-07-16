# TÓM TẮT YÊU CẦU & HƯỚNG ĐI TIẾP THEO
**Dự án:** Market Intelligence System - POC  
**Ngày:** 15/07/2026  
**Phạm vi:** Nhựa PP (Polypropylene)

---

## 1. YÊU CẦU CHÍNH

### 1.1 Khách hàng muốn gì?

> **Một hệ thống AI giúp trả lời câu hỏi: "NÊN MUA HAY BÁN? BAO NHIÊU? LÚC NÀO?"**

### 1.2 Các tính năng cần thiết

| Tính năng | Mô tả |
|------------|--------|
| **Dashboard giá** | Hiển thị giá PP hiện tại, so sánh với ngày trước |
| **AI dự báo** | Dự báo xu hướng giá 3-10 ngày tới |
| **Phân tích kịch bản** | Base case / Giá tăng / Giá giảm |
| **Khuyến nghị Mua/Bán/Giữ** | AI đưa ra đề xuất cụ thể |
| **Arbitrage** | So sánh giá giữa các thị trường (VN, SE Asia, China) |
| **Upload báo cáo** | Upload PDF ICIS/Platts → AI đọc và phân tích |
| **Chat hỏi đáp** | Hỏi tự nhiên → AI trả lời |

---

## 2. DỮ LIỆU ĐÃ CÓ

| File | Nguồn | Nội dung |
|------|-------|----------|
| `Book2.xlsx` | Dữ liệu nội bộ | Time series PP Raffia CFR FE Asia |
| `ICIS Report` | ICIS (29/05/2026) | Báo cáo PP Asia Pacific |
| `Polymerscan` | S&P Global (20/05/2026) | Báo cáo polymers toàn cầu |

---

## 3. CÁC VẤN ĐỀ CẦN CLARIFY

| # | Câu hỏi | Tại sao quan trọng |
|---|---------|-------------------|
| 1 | Index nào làm chuẩn? (ICIS hay Platts?) | Mỗi nguồn cho số khác nhau |
| 2 | PP Raffia có phải priority đầu tiên? | Hay cần thêm loại PP khác? |
| 3 | Dữ liệu lịch sử cần bao xa? (3 tháng, 1 năm?) | AI cần đủ data để dự báo |
| 4 | Output quan trọng nhất là gì? | Chỉ forecast? Hay kèm khuyến nghị Mua/Bán? |
| 5 | Có cần tích hợp với SAP không? | Hay chỉ là hệ thống đọc? |

---

## 4. HƯỚNG ĐI TIẾP THEO

### Bước 1: Import dữ liệu có sẵn
- Đọc Book2.xlsx → Đưa vào database
- Parse ICIS/Platts PDF → Trích xuất bảng giá PP

### Bước 2: Demo với PP Raffia trước
- Tập trung 1 sản phẩm, chứng minh concept
- Nếu OK → Mở rộng thêm PE, PVC

### Bước 3: Xây AI Forecast
- Dùng time series để train model dự báo
- Test accuracy với dữ liệu đã có

### Bước 4: Thêm tính năng khuyến nghị
- Sau khi forecast ổn → Thêm logic Mua/Bán/Giữ
- Threshold biên lợi nhuận

---

## 5. PHAINNG CỦA KHÁCH HÀNG

- [ ] Gửi thêm dữ liệu mẫu
- [ ] Xác nhận product codes mapping với SAP
- [ ] Chốt ưu tiên: Forecast hay Khuyến nghị quan trọng hơn?

---

## 6. KẾ HOẠCH DỰ KIẾN

| Giai đoạn | Nội dung | Thời gian |
|-----------|----------|-----------|
| **Phase 1** | Import data + Dashboard cơ bản | 1-2 tuần |
| **Phase 2** | AI Forecast + Scenario Analysis | 2-3 tuần |
| **Phase 3** | Khuyến nghị + Chatbot | 2-3 tuần |
| **Phase 4** | Mở rộng PE, PVC, tích hợp SAP | TBD |

---

*Document: Draft for BA Meeting*  
*Status: Chờ clarify với khách hàng*
