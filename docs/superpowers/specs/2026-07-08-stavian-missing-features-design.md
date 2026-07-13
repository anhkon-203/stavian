# Stavian — Thiết kế các tính năng còn thiếu so với Slide

**Ngày:** 2026-07-08  
**Dự án:** D:\workspace\stavian  
**Stack:** FastAPI (Python) + React + Vite + Tailwind + SQLite + XGBoost + TimesFM  
**Phạm vi:** 6 sub-project độc lập, từ thấp đến cao theo độ phức tạp

---

## Tổng quan

Slide "WECAN Hệ thống AI Dự báo Giá Nhựa" mô tả 6 nhóm tính năng chưa có trong codebase. Mỗi sub-project được thiết kế độc lập, có thể triển khai và kiểm tra riêng. Thứ tự thực hiện: từ đơn giản nhất (mobile/PWA) đến phức tạp nhất (Auth/RBAC).

---

## SUB-PROJECT 1 — Mobile-first & PWA

### Mức độ: Thấp

### Vấn đề
Frontend dùng Tailwind với responsive class nhưng chưa được tối ưu mobile thực sự. Không có PWA manifest. Slide 28 nêu rõ: "Tra giá, xem cảnh báo và hỏi trợ lý ngay cả khi đang gặp khách hàng bên ngoài."

### Thiết kế

**Vite PWA Plugin:**
- Thêm `vite-plugin-pwa` vào `frontend/package.json`
- Tạo `manifest.webmanifest` với name, icons (192x192, 512x512), theme color xanh indigo
- Service worker: cache-first cho assets tĩnh, network-first cho API calls
- Offline page hiển thị khi mất kết nối

**Responsive fixes:**
- Header nav: ẩn text label trên mobile (<640px), chỉ hiển thị icon
- Dashboard KPI cards: stack 1 cột trên mobile thay vì 3 cột
- Chat drawer: full-screen trên mobile thay vì drawer cố định
- Intelligence page: filter toolbar collapse thành accordion trên mobile
- Biểu đồ ECharts: thêm `touchZoom`, điều chỉnh `grid` padding cho mobile

**Không thay đổi:** App logic, API calls, state management.

### Files bị ảnh hưởng
- `frontend/vite.config.js` — thêm VitePWA plugin
- `frontend/public/` — thêm icons, manifest
- `frontend/src/App.jsx` — responsive header
- `frontend/src/pages/Dashboard.jsx` — responsive grid
- `frontend/src/components/ChatbotDrawer.jsx` — full-screen mobile

---

## SUB-PROJECT 2 — Chat: Hiển thị nguồn + Câu hỏi gợi ý

### Mức độ: Thấp

### Vấn đề
- Slide 22: "Câu trả lời kèm số liệu và nguồn dữ liệu để người dùng kiểm chứng"
- Backend đã có `source` field trong `ChatResponse` nhưng frontend không render
- Không có câu hỏi gợi ý để người dùng mới bắt đầu nhanh

### Thiết kế

**Backend (không đổi):** `ChatResponse.source` đã tồn tại. Cần thêm `sources` field (list) để trả về nhiều nguồn.

```python
class ChatResponse(BaseModel):
    reply: str
    source: str           # giữ lại cho tương thích
    sources: list[str] = []  # thêm mới: danh sách nguồn chi tiết
```

Trong `chat.py`, khi build response từ LLM, thêm sources từ macro_context (date, brent, PP price, PE price).

**Frontend:**
- Dưới mỗi tin nhắn assistant, hiển thị pill "Nguồn: ..." nhỏ màu xám
- `ChatbotDrawer.jsx` và `Dashboard.jsx` Quick Chat đều cập nhật
- Thêm component `SuggestedQuestions`: 4 câu hỏi gợi ý hiển thị khi chat rỗng:
  - "Giá hạt nhựa PP tháng tới dự báo thế nào?"
  - "Nên chốt mua PE tuần này hay chờ?"
  - "Rủi ro giá lớn nhất tháng này là gì?"
  - "Các yếu tố nào đang ảnh hưởng giá PP?"
- Click vào gợi ý → tự động điền vào input và gửi

### Files bị ảnh hưởng
- `backend/app/api/chat.py`
- `frontend/src/components/ChatbotDrawer.jsx`
- `frontend/src/pages/Dashboard.jsx`
- `frontend/src/services/api.js` — cập nhật response mapping

---

## SUB-PROJECT 3 — Multi-commodity Dashboard + PVC đầy đủ

### Mức độ: Trung bình

### Vấn đề
- Slide 27: "Bảng điều khiển tổng quan — PP 1.330 +2.1%, PE 1.180 -0.8%, PVC 980 +1.4%"
- Dashboard hiện toggle PP/PE riêng lẻ, không có overview đa hàng hóa
- PVC không tồn tại trong DB schema, seed data, hay forecasting engine

### Thiết kế

**Backend — Thêm PVC:**

1. `schema.py`: thêm column `price_pvc` vào `PriceData`
2. `seed_data.py`: thêm synthetic PVC data (tương quan với Brent, thấp hơn PP ~25%)
3. `ml_models.py`: 
   - `XGBoostForecaster` hỗ trợ `commodity='pvc'`  
   - Thêm PVC vào regex validation trong `forecast.py`
4. `data.py`: `GET /data/prices` trả thêm `price_pvc`
5. `forecast.py`: regex `^(pp|pe|pvc|PP|PE|PVC)$`

**Frontend — Overview Tab:**

Thêm tab "Tổng quan" (Overview) trong Dashboard bên cạnh PP/PE toggle hiện tại.

Khi ở tab Tổng quan:
- Hiển thị 3 KPI card ngang nhau: PP, PE, PVC — mỗi card có giá hiện tại + % thay đổi 7 ngày + AI signal (Bullish/Bearish/Neutral)
- Phía dưới: biểu đồ multi-line so sánh lịch sử PP+PE+PVC trên cùng trục Y (chuẩn hóa theo % thay đổi so với ngày đầu để dễ so sánh)
- Badge "Cảnh báo" (placeholder đến khi có sub-project 5) hiển thị 0 alerts

Khi ở tab PP hoặc PE hoặc PVC: giữ nguyên layout hiện tại (single commodity).

**API mới:**
```
GET /api/data/overview
→ { pp: {price, change_7d_pct, signal}, pe: {...}, pvc: {...} }
```

### Files bị ảnh hưởng
- `backend/app/models/schema.py`
- `backend/app/api/data.py`
- `backend/app/api/forecast.py`
- `backend/app/services/forecasting/ml_models.py`
- `backend/seed_data.py`
- `frontend/src/pages/Dashboard.jsx`
- `frontend/src/services/api.js`

### Lưu ý DB migration
SQLite không hỗ trợ `ALTER TABLE ADD COLUMN NOT NULL` không có default. Giải pháp: dùng `ALTER TABLE price_data ADD COLUMN price_pvc REAL DEFAULT 0.0` rồi seed lại data. Hoặc xóa DB và recreate (dev environment).

---

## SUB-PROJECT 4 — Nhập liệu thủ công + Upload Excel/CSV

### Mức độ: Trung bình

### Vấn đề
Slide 16: "3 cách nhập liệu — Tự động API / Nhập tay qua form / Tải file Excel/CSV"
Slide 17: "Form có gợi ý thông minh, chặn lỗi ngay khi nhập, lưu vết đầy đủ"
Hiện tại không có API nào để INSERT/UPDATE `price_data`.

### Thiết kế

**Backend — API mới:**

```
POST /api/data/prices
Body: { date, price_pp?, price_pe?, price_pvc?, price_brent?, price_naphtha?,
        freight_index?, usd_vnd?, usd_cny?, price_resin_idx? }
→ { id, date, ... }  (upsert — nếu date đã tồn tại thì update)

POST /api/data/upload
Body: multipart/form-data, file: .xlsx hoặc .csv
→ { inserted: N, updated: M, errors: [...] }
```

Validation rules trong POST /api/data/prices:
- `price_brent`: 20 < x < 300 (USD/bbl)
- `price_pp`, `price_pe`, `price_pvc`: 500 < x < 3000 (USD/ton)
- `date`: không được trong tương lai quá 1 ngày
- Nếu giá nhập lệch >50% so với 7-day average → trả về warning (không block)

Upload Excel/CSV:
- Dùng `openpyxl` cho .xlsx, `pandas` cho .csv
- Cột expected: `date, price_pp, price_pe, price_pvc, price_brent, price_naphtha, freight_index, usd_vnd, usd_cny, price_resin_idx`
- Cột nào thiếu → skip (nullable)
- Trả về report: số dòng inserted/updated/skipped/error

Audit trail: thêm column `updated_at` vào `PriceData`, tự động set khi insert/update.

**Frontend — Trang Data Entry mới:**

Thêm tab "Nhập liệu" trong navigation (`currentPage === 'dataentry'`).

Layout:
1. **Form nhập tay** (card trên cùng):
   - Datepicker ngày
   - Fields: Giá PP, PE, PVC (USD/ton), Brent (USD/bbl), Freight (USD/FEU), Tỷ giá USD/VND
   - "Gợi ý thông minh": tự fill giá hôm qua làm placeholder
   - Inline validation: màu đỏ nếu ngoài range, màu cam nếu lệch >30% so với trung bình
   - Nút "Lưu dữ liệu"

2. **Upload Excel/CSV** (card giữa):
   - Drag & drop tương tự Intelligence.jsx
   - Download template button (file CSV mẫu)
   - Hiển thị kết quả: X dòng đã lưu, Y dòng lỗi (kèm chi tiết)

3. **Lịch sử nhập liệu** (card dưới):
   - Bảng 10 dòng gần nhất từ `GET /api/data/prices?limit=10`

### Files bị ảnh hưởng
- `backend/app/api/data.py` — thêm POST endpoints
- `backend/app/models/schema.py` — thêm `updated_at`
- `backend/requirements.txt` — thêm `openpyxl`
- `frontend/src/App.jsx` — thêm nav tab
- `frontend/src/pages/DataEntry.jsx` — trang mới
- `frontend/src/services/api.js` — thêm dataEntryService

---

## SUB-PROJECT 5 — Alert System: Cảnh báo giá ngưỡng

### Mức độ: Cao

### Vấn đề
Slide 8: "Tự động báo khi giá biến động mạnh hoặc chạm ngưỡng quan trọng"
Slide 27: Badge "Cảnh báo 3 cần chú ý" trên Dashboard lãnh đạo
Hiện không có alert nào trong hệ thống.

### Thiết kế

**Kiến trúc:** Polling-based (đơn giản, phù hợp tech stack hiện tại, không cần WebSocket hay worker riêng).

**Backend:**

Model mới `PriceAlert`:
```python
class PriceAlert(Base):
    __tablename__ = "price_alerts"
    id = Column(Integer, primary_key=True)
    commodity = Column(String)          # 'pp', 'pe', 'pvc'
    alert_type = Column(String)         # 'threshold_above', 'threshold_below', 'change_pct'
    threshold_value = Column(Float)     # giá ngưỡng hoặc % thay đổi
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime)
    triggered_at = Column(DateTime, nullable=True)
    message = Column(String, nullable=True)
```

Model `AlertEvent` (log khi alert được kích hoạt):
```python
class AlertEvent(Base):
    __tablename__ = "alert_events"
    id = Column(Integer, primary_key=True)
    alert_id = Column(Integer, ForeignKey("price_alerts.id"))
    triggered_at = Column(DateTime)
    price_at_trigger = Column(Float)
    message = Column(String)
    is_read = Column(Boolean, default=False)
```

API endpoints:
```
GET  /api/alerts              → list all active alerts + recent events
POST /api/alerts              → tạo alert mới
DELETE /api/alerts/{id}       → xóa alert
POST /api/alerts/check        → kiểm tra tất cả alert dựa vào giá mới nhất (gọi định kỳ)
GET  /api/alerts/events       → lấy unread alert events
POST /api/alerts/events/{id}/read → đánh dấu đã đọc
```

Logic kiểm tra alert (`POST /api/alerts/check`):
- Lấy giá mới nhất từ `price_data`
- Với mỗi active alert:
  - `threshold_above`: giá hiện tại > threshold → trigger
  - `threshold_below`: giá hiện tại < threshold → trigger
  - `change_pct`: |% thay đổi so với 7 ngày trước| > threshold → trigger
- Khi trigger: tạo `AlertEvent`, set `alert.triggered_at`

**Frontend:**

1. **Alert Badge trên Dashboard header**: hiển thị số unread events (poll `/api/alerts/events` mỗi 60s)

2. **Alert Panel** (dropdown khi click badge):
   - Danh sách unread events với icon ⚠️, màu theo severity
   - Nút "Đánh dấu đã đọc tất cả"

3. **Alert Management** (section trong trang Nhập liệu hoặc tab riêng):
   - Form tạo alert: chọn hàng hóa, loại alert, giá ngưỡng
   - Danh sách alert đang active với nút xóa

4. **Auto-check trigger**: Frontend gọi `POST /api/alerts/check` ngay sau khi nhập liệu mới thành công (từ sub-project 4).

### Files bị ảnh hưởng
- `backend/app/models/schema.py`
- `backend/app/api/alerts.py` — file mới
- `backend/app/main.py` — đăng ký router
- `frontend/src/App.jsx` — alert badge, polling
- `frontend/src/components/AlertPanel.jsx` — component mới
- `frontend/src/pages/DataEntry.jsx` — alert management section
- `frontend/src/services/api.js` — alertService

---

## SUB-PROJECT 6 — Auth / RBAC

### Mức độ: Cao nhất

### Vấn đề
Slide 28: "Mỗi người chỉ thấy dữ liệu và chức năng phù hợp: Sales, lãnh đạo, quản trị viên"
Slide 31: "Tài khoản an toàn, đăng nhập bảo mật, xác thực nhiều lớp"
Hiện không có auth nào. CORS mở `*`.

### Thiết kế

**Authentication:** JWT với `python-jose` + `passlib[bcrypt]`. Không dùng OAuth bên ngoài vì đây là hệ thống nội bộ.

**Roles:**
- `admin`: full access — nhập liệu, quản lý users, xem mọi thứ
- `executive`: read-only dashboard + chat + alerts, không nhập liệu
- `sales`: dashboard + chat + cảnh báo, không thấy trang nhập liệu

**Backend:**

Model `User`:
```python
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True)
    hashed_password = Column(String)
    role = Column(String)  # 'admin', 'executive', 'sales'
    full_name = Column(String)
    is_active = Column(Boolean, default=True)
    last_login = Column(DateTime, nullable=True)
```

API:
```
POST /api/auth/login        → { access_token, token_type, role, full_name }
POST /api/auth/refresh      → refresh JWT
GET  /api/auth/me           → thông tin user hiện tại
POST /api/auth/logout       → blacklist token (in-memory set, đủ cho SQLite env)

GET  /api/users             → (admin only) danh sách users
POST /api/users             → (admin only) tạo user
PUT  /api/users/{id}        → (admin only) sửa role/active
```

JWT: expire 8 giờ. Secret từ env `JWT_SECRET_KEY`. Middleware: `get_current_user` dependency injection vào tất cả protected routes.

Phân quyền endpoints:
- `GET /api/data/prices` → tất cả roles
- `POST /api/data/prices` → admin only
- `POST /api/data/upload` → admin only
- `POST /api/alerts` → admin + executive
- `GET /api/forecast/*` → tất cả roles
- `POST /api/chat` → tất cả roles

CORS: thu hẹp `allow_origins` từ `*` thành domain thực tế khi deploy.

**Frontend:**

1. **Login page** (`/login`): form username/password, lưu JWT vào `localStorage`

2. **Auth context** (`AuthContext.jsx`): cung cấp `user`, `role`, `logout()` toàn app

3. **Protected routes**: redirect về `/login` nếu chưa đăng nhập

4. **Conditional UI theo role:**
   - `sales`: ẩn tab Nhập liệu, ẩn User Management
   - `executive`: ẩn tab Nhập liệu, ẩn User Management, thấy Dashboard đầy đủ
   - `admin`: thấy tất cả, thêm tab "Quản lý" với User Management

5. **Logout button** trong header

6. **Axios interceptor**: tự động gắn `Authorization: Bearer <token>` vào mọi request; redirect về login khi nhận 401.

**Seed users mặc định** (seed_data.py):
- `admin` / `admin123` (role: admin)
- `sales1` / `sales123` (role: sales)
- `exec1` / `exec123` (role: executive)

### Files bị ảnh hưởng
- `backend/app/models/schema.py`
- `backend/app/api/auth.py` — file mới
- `backend/app/api/users.py` — file mới
- `backend/app/core/security.py` — file mới (JWT utils)
- `backend/app/core/config.py` — thêm `JWT_SECRET_KEY`
- `backend/app/main.py`
- `backend/requirements.txt` — `python-jose[cryptography]`, `passlib[bcrypt]`
- `frontend/src/contexts/AuthContext.jsx` — file mới
- `frontend/src/pages/Login.jsx` — file mới
- `frontend/src/App.jsx`
- `frontend/src/services/api.js` — axios interceptor

---

## Thứ tự triển khai và dependencies

```
SP1 (PWA)          → độc lập, làm trước
SP2 (Chat)         → độc lập, làm song song với SP1
SP3 (PVC + Overview) → cần SP1 xong (để test responsive)
SP4 (Data Entry)   → độc lập với SP1/SP2, cần DB migration từ SP3 nếu PVC cần
SP5 (Alerts)       → cần SP4 xong (trigger check sau nhập liệu)
SP6 (Auth)         → làm sau cùng, wrap lên tất cả endpoints
```

## Quyết định kỹ thuật quan trọng

1. **TimesFM:** Không thay đổi. `timesfm_model.py` đã tích hợp đúng. AGENTS.md chỉ là navigation file, không ảnh hưởng thiết kế.

2. **Database migration:** Dùng `ALTER TABLE ... ADD COLUMN ... DEFAULT` cho SQLite thay vì Alembic (overhead không cần thiết cho dev environment với SQLite).

3. **Alert delivery:** Polling đơn giản (không push notification, không email) cho MVP. Có thể mở rộng sau.

4. **Auth storage:** JWT trong `localStorage` (đủ cho internal tool). Cookie httpOnly là option tốt hơn cho production nhưng phức tạp hơn với CORS.

5. **PVC forecasting:** Dùng cùng XGBoostForecaster + TimesFM ensemble đã có. Chỉ cần thêm `price_pvc` vào feature set.
