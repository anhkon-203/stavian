# Yêu cầu Hệ thống Market Intelligence (Stavian) - Cập nhật từ Brief Refine

Tài liệu này ghi nhận các yêu cầu nghiệp vụ và chi tiết kỹ thuật được cập nhật sau quá trình tinh chỉnh (refine brief) cho hệ thống AI Agent Market Intelligence.

---

## 1. Định nghĩa Dữ liệu Real-time
* **Yêu cầu tinh chỉnh**: Tần suất cập nhật dữ liệu thị trường (giá sản phẩm, cước biển) và đưa ra khuyến nghị/cảnh báo biến động phải ở mức **real-time thật sự (tần suất phút - polling minutes)**.
* **Thay đổi so với thiết kế cũ**: Trước đây, hệ thống chạy job `job_sync_market_data` theo dạng cron daily (7:00 VNT hàng ngày). Thiết kế mới yêu cầu chuyển đổi sang polling theo phút đối với các nguồn dữ liệu hỗ trợ cập nhật liên tục để đảm bảo tính thời sự và cảnh báo kịp thời khi biến động vượt ngưỡng.

## 2. Mở rộng Nguồn dữ liệu Đầu vào
Hệ thống kết hợp dữ liệu từ hai nhóm chính:
* **Dữ liệu bên ngoài (External Data - Tự động)**:
  * Nguồn giá: Platts, ICIS (hoặc các proxy tương đương).
  * Logistics: Cước biển theo từng tuyến cụ thể.
  * Các yếu tố ảnh hưởng cung - cầu mở rộng bao gồm:
    * Thời tiết cực đoan (thiên tai, bão lũ ảnh hưởng vận chuyển/sản xuất).
    * Chu kỳ nhập khẩu theo mùa vụ.
    * Chính sách thuế nhập khẩu/xuất khẩu.
    * **[Mới] Sự kiện địa chính trị/chiến tranh** (ảnh hưởng tuyến đường vận tải, nguồn cung dầu/feedstock).
    * **[Mới] Chỉ số kinh tế vĩ mô (GDP)** của các thị trường đích và quốc gia xuất khẩu lớn.
* **Dữ liệu nội bộ (Internal Data)**:
  * Được kết nối trực tiếp qua SAP và hệ thống nội bộ. Phương thức kết nối cụ thể (API/DB) đang được phát triển chung và team sẽ trao đổi trực tiếp với Anh Nghĩa để thống nhất phương án triển khai.
  * Bao gồm: Tồn kho thực tế, giá mua, giá vốn, hợp đồng PP, đơn hàng bán trước đó, giá bidding của khách hàng và chi phí tài chính theo từng nguồn hàng (lấy từ SAP).

## 3. Logic Khuyến nghị Mua/Bán (DDP/Landed Cost Engine)
Sử dụng công thức tính giá tới tay (landed cost) theo từng thị trường đích để đưa ra khuyến nghị tối ưu nguồn hàng:
$$\text{DDP} = \text{FOB} + F + I + Dn + T$$
Trong đó:
* **FOB**: Giá tại cảng xếp hàng (lấy từ tồn kho theo lô trong SAP).
* **F**: Cước vận chuyển biển (Freight) theo tuyến cụ thể (từ nguồn dữ liệu logistics).
* **I**: Chi phí bảo hiểm (Insurance).
* **Dn**: Chi phí nội địa (Domestic/Local charges). Do chi phí này giống nhau giữa các nguồn hàng nhập khẩu nên **có thể loại bỏ khi thực hiện so sánh tương đối** giữa các phương án.
* **T**: Thuế nhập khẩu (Tariff) tại thị trường đích (bắt buộc giữ lại vì có sự khác biệt lớn giữa các quốc gia đích).
* **Chi phí tài chính**: Được tính toán theo từng nguồn hàng cụ thể dựa trên dữ liệu tài chính từ SAP.

**Nguyên tắc khuyến nghị**: So sánh giá DDP tính toán được với giá khảo sát thị trường ngoài, các đơn hàng bán trước đó, và giá bidding hiện tại của khách hàng để đưa ra khuyến nghị: *Nguồn hàng nào nên được bán đi thị trường nào để đạt biên lợi nhuận cao nhất*.

## 4. Đánh giá Thị trường "Hot" (Luồng 4)
* **Mismatch về số lượng tiêu chí**: Brief ban đầu ghi nhận đánh giá theo **4 tiêu chí**, tuy nhiên phần mô tả chi tiết lại liệt kê **5 tiêu chí** cụ thể. Để đảm bảo tính chính xác và đầy đủ của mô hình đánh giá, hệ thống sẽ tích hợp toàn bộ cả **5 tiêu chí** này vào composite score:
  1. **Biên lợi nhuận khả thi** (Margin tính từ DDP Engine).
  2. **Độ biến động giá** (Volatility của giá sản phẩm và cước biển).
  3. **Khối lượng cung - cầu tăng đột biến** (Phát hiện từ tin tức/Market Event).
  4. **Giá cost của nhà sản xuất trong khu vực tăng đột biến** (Ảnh hưởng đến sức cạnh tranh).
  5. **Spread giá (chênh lệch giá) giữa các khu vực địa lý**.

## 5. Kiến nghị Tồn kho (Luồng 5)
* **Cảnh báo vượt ngưỡng**: Tự động đưa ra cảnh báo khi mức tồn kho vượt quá ngưỡng an toàn (đã cấu hình) và đề xuất thị trường/thời điểm xả hàng phù hợp dựa trên DDP Engine.
* **[Mới] Điều kiện giữ hàng (Hold)**: Ngoài việc đề xuất xả hàng khi thừa, Agent sẽ đưa ra khuyến nghị **giữ hàng (Hold)** khi thỏa mãn các điều kiện:
  * Có tín hiệu cầu sắp tăng (dự báo từ phân tích sự kiện thị trường/mùa vụ).
  * Lượng hàng thực tế trong kho ít hơn khả năng bán dự kiến của doanh nghiệp (hàng trong kho < nhu cầu thị trường ngắn hạn).
