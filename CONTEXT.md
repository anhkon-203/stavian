# Stavian — Project Context

## 1. Tổng quan dự án
- **Tên**: Stavian Price Predictor / Stavian AI Market Intelligence
- **Mục tiêu**: Dự báo giá nhựa PP/PE/PVC, dự báo bằng AI, cung cấp thông tin thị trường, tư vấn xuất khẩu DDP, cảnh báo giá và đề xuất tồn kho.
- **Ngôn ngữ chính**: Backend Python/FastAPI, Frontend React/Vite.
- **Chạy local**: `run_all.bat` khởi động backend port 8000 và frontend port 5173.

## 2. Kiến trúc tổng thể
```
frontend (Vite + React + Tailwind) -> backend (FastAPI) -> SQLite + các nguồn dữ liệu bên ngoài
```

## 3. Backend

### 3.1 Cấu trúc chính
- Entry: `backend/run.py` -> chạy `uvicorn app.main:app` port 8000, tự kill port cũ, reload=True.
- App: `backend/app/main.py` đăng ký routers và lifespan/startup/shutdown.
- DB: SQLAlchemy + SQLite `backend/stavian.db`.
- Config: `backend/app/core/config.py` dùng `pydantic-settings`, đọc `.env`.
- Định nghĩa bảng: `backend/app/models/schema.py` và các module `*_schema.py` liên quan.

### 3.2 Routers chính
| Prefix | File | Mục tiêu chính |
| --- | --- | --- |
| `/api/data` | `backend/app/api/data.py` | Lấy giá lịch sử |
| `/api/document` | `backend/app/api/document.py` | Upload/nhập liệu tài liệu, sự kiện thị trường |
| `/api/forecast` | `backend/app/api/forecast.py` | Dự báo chuẩn Base/Bull/Bear, mô phỏng kịch bản, cache, accuracy |
| `/api/chat` | `backend/app/api/chat.py` | Chatbot RAG, trả lời bằng LLM hoặc fallback TimesFM + DB |
| `/api/alerts` | `backend/app/api/alerts.py` | Quản lý cảnh báo giá, kích hoạt alert |
| `/api/sap` | `backend/app/api/sap.py` | Mock SAP: warehouse, SKU, inventory, contract, sales order, bid, financing cost |
| `/api/freight` | `backend/app/api/freight.py` | Tuyến cước biển, rate snapshot theo ngày |
| `/api/ddp` | `backend/app/api/ddp.py` | Tính DDP theo lô hàng và đề xuất thị trường đích |
| `/api/hot-market` | `backend/app/api/hot_market.py` | Xếp hạng thị trường “hot” theo composite score |
| `/api/inventory` | `backend/app/api/inventory.py` | Đề xuất hành động tồn kho |

### 3.3 Luồng dữ liệu và job scheduler
- **Daily 07:00**: `job_sync_market_data` lấy Brent/FX/Freight, upsert DB; nếu có `freight_index` thì sync tuyến cước; sau đó warm forecast cache.
- **Daily 07:15**: `job_crawl_rss_market_events` crawl RSS, LLM trích xuất sự kiện -> upsert `market_events`.
- **Realtime 1 phút**: cũng chạy `job_sync_market_data`.
- **Daily 08:00**: `job_daily_accuracy_update` backfill actuals, tính MAPE, rebalance trọng số ensemble theo commodity.
- **Startup**: sync dữ liệu hôm nay nếu thiếu; warm cache; scheduler Asia/Ho_Chi_Minh.

### 3.4 Mô hình dữ liệu chính
- `price_data`: giá PP/PE/PVC, Brent, Naphtha, freight, USD/VND, CNY, resin index.
- `market_events`: sự kiện thị trường kèm region, direction, severity, source, summary.
- `documents`: tài liệu upload.
- `price_alerts`, `alert_events`: cảnh báo giá.
- `forecast_log`: log dự báo để đánh giá MAPE.
- `ensemble_weights`: trọng số model theo commodity.
- `sap_schema`: warehouse, SKU, inventory lot, contract, sales order, customer bid, financing cost.
- `freight_schema`: freight route, rate snapshot.
- `tariff_schema`: thuế nhập khẩu theo quốc gia.

### 3.5 Dự báo
- Baselines: Naive, Seasonal Naive, Exponential Smoothing, SARIMA.
- ML: XGBoost.
- Deep/time-series: TimesFM wrapper.
- Ensemble: kết hợp trên `forecast_log` và `ensemble_weights`; tự rebalance theo accuracy.
- Cache: in-memory `_FORECAST_CACHE` + persistent `forecast_cache.json` TTL 12h.
- Scenario: Base/Bull/Bear theo Brent/Freight/Sentiment/Weather.
- API `/api/forecast/simulate` nhận kịch bản tùy chỉnh 1-90 ngày.

### 3.6 Thông minh thị trường
- **DDP Engine**: `FOB + Freight + Insurance + Domestic + Tariff`, so sánh target price/margin/tariff/sensitivity -> đề xuất thị trường đích.
- **Hot Market**: 5 tiêu chí: margin, volatility, demand surge, producer cost, spread; có kiểm tra tổng trọng số = 1.
- **Inventory**: so sánh tồn kho với safety stock -> đề xuất giữ hoặc xả.
- **Chat**: RAG dùng DB context + TimesFM + LLM tùy cấu hình; có fallback không LLM.

### 3.7 Tích hợp bên ngoài
- LLM: OpenAI-compatible qua `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`. Mặc định Gemini, repo này đang dùng DeepSeek theo `.env`.
- FRED API: WPU066 plastic resin PPI.
- Yahoo Finance: Brent `BZ=F`, `VND=X`, `CNY=X`.
- EIA API: feedstock prices.
- Hugging Face: TimesFM.
- RSS crawler: `app/services/qualitative/rss_crawler.py` dùng LLM trích xuất sự kiện.

### 3.8 Seed/test
- `backend/seed_data.py`: sinh dữ liệu giá theo Yahoo + fallback, seed DB.
- `backend/scripts/`: có các script seed SAP, freight routes, documents, RSS.
- Test không dùng pytest, chạy trực tiếp: `test_api_server.py`, `test_forecasting.py`, `test_sap_api.py`, `test_freight_api.py`, `test_market_intelligence.py`.

## 4. Frontend

### 4.1 Cấu trúc chính
- Entry: `frontend/index.html` mount `src/main.jsx`.
- Root: `frontend/src/App.jsx` quản lý page state + language + alert panel + chatbot drawer.
- Pages: code-split bằng `React.lazy`:
  - `Dashboard`
  - `Intelligence`
  - `DataEntry`
- Components: `AlertPanel`, `ChatbotDrawer`, `LoadingSkeleton`, chart cards.

### 4.2 Công nghệ
- React 19, Vite 8, Tailwind 4.
- Charts: ECharts, Highcharts.
- Icons: lucide-react.
- PWA: `vite-plugin-pwa`, cache API `/api/**` 5 phút.

### 4.3 Chức năng UI chính
- Dashboard: dự báo giá, kịch bản base/bull/bear, biểu đồ lịch sử + dự báo.
- Intelligence: thông tin thị trường, ranking hot market, sự kiện, khuyến nghị.
- Data Entry: nhập/cập nhật dữ liệu giá, kích hoạt lại alert.

## 5. Môi trường & cấu hình
- `.env` nằm ở `backend/.env`; có key cho LLM, FRED, HF, EIA.
- API key đang có trong repo; nếu cần bảo mật thì nên chuyển sang secret manager hoặc `.env` ngoài git.
- OS hiện tại là Windows; backend có xử lý đặc biệt cho `c10.dll`, stdout UTF-8, kill port.
- Timezone: Asia/Ho_Chi_Minh.

## 6. Cách chạy & kiểm thử
- Chạy toàn bộ: `run_all.bat` hoặc `npm run dev` trong `frontend` và `python backend/run.py`.
- Seed dữ liệu mẫu nếu cần: `python backend/seed_data.py` và các script trong `backend/scripts/`.
- Chạy từng test: `python backend/test_forecasting.py`, `python backend/test_api_server.py`, ...

## 7. Ràng buộc / lưu ý khi chỉnh sửa
- Nhiều file có bootstrap `.env` thủ công trước `import torch`.
- Backend hiện không dùng `pytest`; các test là script đơn lẻ.
- CORS chỉ mở `5173`.
- Có cache JSON `forecast_cache.json` ở root backend; cần clear sau thay đổi logic dự báo.
- Scheduler có cả job daily và job mỗi phút; nếu thay đổi thời gian cần giữ consistency với yêu cầu “real-time polling minutes”.
- Một số endpoint SAP/Freight hiện là mock/seed; cần phân biệt rõ khi phát triển integration thật.

## 8. Thuật ngữ nội bộ
- Resin: PP, PE, PVC.
- Brent: giá dầu thô Brent dùng làm proxy feedstock/logistics.
- Freight index: chỉ số cước biển dùng tính chi phí logistics.
- DDP: giá tới tay theo thị trường đích = FOB + F + I + D + T.
- Hot Market: đánh giá thị trường tiềm năng theo composite score 5 tiêu chí.
