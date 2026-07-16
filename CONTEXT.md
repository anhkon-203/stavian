# Stavian — Project Context

> Mục đích: file này là **bối cảnh dự án** để một đoạn chat mới có thể bắt tay vào việc
> ngay mà không phải quét lại toàn bộ repo. Cập nhật file này khi:
> - Thêm/bớt router, service, page, tab lớn.
> - Đổi schema DB quan trọng.
> - Đổi quy ước i18n / dòng tiền / đơn vị.
> - Đổi luồng scheduler / cache.
>
> **Cập nhật lần cuối**: 2026-07-16 — sau khi nâng cấp RSS Crawler lên Intelligence Platform v2.0
> (Signal Correlation Engine, Multi-Source Corroboration, Hotspot Tracker, Daily Brief Generator).

---

## 1. Tổng quan dự án

- **Tên**: Stavian Price Predictor / Stavian AI Market Intelligence
- **Mục tiêu**: Dự báo giá nhựa PP/PE/PVC, dashboard AI Market Intelligence,
  tư vấn xuất khẩu DDP, ranking thị trường hot, đề xuất tồn kho, cảnh báo giá,
  chatbot RAG với khuyến nghị tự động.
- **Commodity**: PP, PE, PVC (3 hạt nhựa chính).
- **Stack**: Python/FastAPI + React/Vite/Tailwind 4.
- **Chạy local**: `run_all.bat` ở root khởi động backend cổng 8000 và frontend cổng 5173.

---

## 2. Kiến trúc tổng thể

```
frontend (Vite + React + Tailwind 4, hash routing)
    │  axios /api/*
    ▼
backend (FastAPI, SQLAlchemy + SQLite stavian.db)
    ├── Routers (services)
    ├── Services (business logic)
    └── External adapters (FRED, Yahoo, EIA, DCE, ICIS, Platts, RSS, TimesFM, LLM)
```

---

## 3. Backend

### 3.1 Cấu trúc chính

- Entry: `backend/run.py` → chạy `uvicorn app.main:app` cổng 8000, kill port cũ, `reload=True`.
- App: `backend/app/main.py` đăng ký routers, lifespan/startup/shutdown.
- DB: SQLAlchemy + SQLite `backend/stavian.db`.
- Config: `backend/app/core/config.py` (`pydantic-settings`, đọc `.env`).
- Models: `backend/app/models/schema.py` (lõi) + `backend/app/models/{sap,freight,tariff}_schema.py`.

### 3.2 Routers chính (`backend/app/api/*.py`)

| Prefix          | File                  | Mục tiêu chính                                                       |
| --------------- | --------------------- | -------------------------------------------------------------------- |
| `/api/data`     | `data.py`             | Lấy giá lịch sử, recent, overview, export Excel/PDF, sync marketdata |
| `/api/document` | `document.py`         | Upload PDF, ingest sự kiện thị trường                                |
| `/api/forecast` | `forecast.py`         | Dự báo Base/Bull/Bear, simulate kịch bản, accuracy                   |
| `/api/chat`     | `chat.py`             | Chat RAG, DDP consultant, insights/suggestions/context/events         |
| `/api/alerts`   | `alerts.py`           | CRUD alert, mark-all-read, check trigger                             |
| `/api/sap`      | `sap.py`              | Mock SAP: warehouse, SKU, inventory, contract, sales order, bid, fin |
| `/api/freight`  | `freight.py`          | Tuyến cước biển, rate snapshot theo ngày                             |
| `/api/ddp`      | `ddp.py`              | Tính DDP theo lô hàng + recommendations                              |
| `/api/hot-market` | `hot_market.py`     | Xếp hạng composite score                                             |
| `/api/inventory` | `inventory.py`       | Đề xuất hành động tồn kho + timing window                            |
| `/api/arbitrage` | `arbitrage.py`       | Cross-market arbitrage (inventory / contract / spot)                  |
| `/api/financing-cost` | `financing_cost.py` | Chi phí tài chính cho lô                                            |
| `/api/intelligence` | `intelligence.py`  | **NEW v2.0**: Signals, Events, Hotspots, Briefs (Geopolitical Intelligence Platform) |

### 3.3 Services chính (`backend/app/services/`)

```
services/
├── forecasting/
│   ├── ensemble.py          # gom TimesFM + baselines + ML
│   ├── baselines.py         # Naive, Seasonal, ExpSmooth, SARIMA
│   ├── ml_models.py         # XGBoost
│   ├── lgbm_model.py        # LightGBM
│   ├── prophet_model.py     # Prophet
│   ├── timesfm_model.py     # TimesFM wrapper
│   ├── simulation.py        # scenario engine
│   └── accuracy_service.py  # MAPE + ensemble rebalancing
├── external_data/
│   ├── adapter_interface.py
│   ├── dce_resin_adapter.py / icis_resin_adapter.py / platts_resin_adapter.py
│   ├── er_api_yfinance_fx_adapter.py
│   ├── fred_yfinance_brent_adapter.py / yfinance_freight_index_adapter.py
│   └── freight_route_adapter.py
├── qualitative/rss_crawler.py + sentiment_engine.py
├── intelligence/                                    # **NEW v2.0** - Geopolitical Intelligence Platform
│   ├── signal_fetcher.py         # RSS/API ingestion (15+ sources)
│   ├── correlation_engine.py      # Multi-source corroboration
│   ├── hotspot_tracker.py         # 7 geopolitical hotspots tracking
│   └── brief_generator.py         # Daily AI market brief
├── ddp_engine_service.py          # FOB+F+I+Dn+T → margin
├── inventory_recommendation_service.py   # status + timing window
├── hot_market_service.py          # 5-thành-phần composite + rationale + evidence
├── arbitrage_service.py
├── financing_cost_service.py
├── freight_route_service.py
├── market_data_fetcher.py / sap_connector.py
├── cache_service.py               # get_db_state_hash dùng để invalidate cache
└── doc_parser.py / export_service.py
```

### 3.4 Luồng dữ liệu & scheduler

- **Daily 07:00** (`job_sync_market_data`): Brent/FX/Freight + sync tuyến cước + warm forecast cache.
- **Daily 07:15** (`job_crawl_rss_market_events`): crawl RSS → LLM trích xuất sự kiện → upsert `market_events`.
- **Real-time 1 phút**: cũng chạy `job_sync_market_data`.
- **Daily 08:00** (`job_daily_accuracy_update`): backfill actuals, tính MAPE, rebalance trọng số ensemble theo commodity.
- **Every 15 min** (`job_intelligence_signal_ingestion`): ingest signals from RSS/API sources.
- **Every 30 min** (`job_intelligence_correlation`): run correlation engine for corroboration.
- **Every hour** (`job_intelligence_hotspot_update`): update hotspot status.
- **Daily 07:30** (`job_intelligence_brief`): generate AI market brief.
- **Startup**: sync dữ liệu hôm nay nếu thiếu; warm cache; scheduler Asia/Ho_Chi_Minh.

### 3.5 Schema chính

- `price_data`: PP/PE/PVC, Brent, Naphtha, freight index, USD/VND, CNY, resin index.
- `market_events`: sự kiện thị trường (region, direction, severity, source, summary, commodity).
- `documents`: tài liệu upload.
- `price_alerts`, `alert_events`: cảnh báo giá.
- `forecast_log`: log dự báo dùng đánh giá MAPE.
- `ensemble_weights`: trọng số model theo commodity.
- `sap_schema`: warehouse, SKU, inventory_lot, contract, sales_order, customer_bid, financing_cost.
- `freight_schema`: freight_route, freight_rate_snapshot.
- `tariff_schema`: thuế nhập khẩu theo quốc gia & commodity.

### 3.6 Dự báo

- Baselines: Naive, Seasonal Naive, Exponential Smoothing, SARIMA.
- ML: XGBoost, LightGBM, Prophet.
- Deep time-series: TimesFM wrapper.
- Ensemble: kết hợp `forecast_log` + `ensemble_weights`; tự rebalance theo accuracy.
- Cache: in-memory `_FORECAST_CACHE` + persistent `forecast_cache.json` TTL 12h.
- Scenario: Base / Bull / Bear theo Brent, Freight, Sentiment, Weather shock.
- `/api/forecast/simulate` nhận kịch bản tuỳ chỉnh 1-90 ngày.

### 3.7 Thông minh thị trường (các service đặc thù)

- **DDP Engine** (`ddp_engine_service.py`):
  - Công thức: `DDP = FOB + Freight + Insurance(2.0 USD/T) + Domestic(5.0 USD/T) + Tariff + Financing`
  - Trả về `margin`, `margin_ci`, `sensitivity`, `ai_forecast_direction`, `ai_forecast_trend` (định dạng `+X%` / `-X%`)
  - Quyết định LONG/SELL/HOLD/SHORT theo margin + AI prediction.
- **Hot Market** (`hot_market_service.py`):
  - 5 thành phần: margin, volatility, demand, producer_cost, spread. Tổng trọng số bắt buộc = 1.0 (API kiểm).
  - MinMaxScaler scale kết quả về [40, 95].
  - Percentile Rank dùng `scipy.stats.norm.cdf`.
  - RSI-14 tính bằng thư viện `ta.momentum`.
  - Trả về kèm `rationale` (giải thích định lượng từng thành phần) + `evidence` (minh chứng số).
- **Inventory** (`inventory_recommendation_service.py`):
  - So sánh `current_stock` với `effective_safety_stock = max(safety_stock_threshold, statistical_safety_stock)`.
  - Trả về `status` ∈ SELL/HOLD/REPLENISH/MONITOR.
  - `_build_timing_recommendation` sinh `timing_action` ∈ {SELL_NOW, HOLD_NOW, HOLD_X_YD, REPLENISH_NOW, MONITOR}
    **kèm** `recommended_window_days`, `confidence`, `rationale`.
  - **Quyết định SELL_NOW / HOLD_NOW / REPLENISH_NOW thuộc về nghiệp vụ Tồn Kho (Inventory),
    KHÔNG phải "Tình báo thị trường"** — đây là quy ước nghiệp vụ đã thống nhất với FE.
- **Arbitrage**: so sánh giá nguồn (inventory / contract / spot market) với target price các thị trường khác.
- **Chat (RAG)**: kết hợp DB context + TimesFM + LLM (DeepSeek theo `.env`); có fallback không cần LLM.

### 3.8 Tích hợp bên ngoài

- LLM: OpenAI-compatible (`LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`). Project đang dùng DeepSeek.
- FRED API: WPU066 plastic resin PPI.
- Yahoo Finance: Brent `BZ=F`, VND `VND=X`, CNY `CNY=X`.
- EIA API: feedstock prices.
- Hugging Face: TimesFM.
- RSS crawler: `services/qualitative/rss_crawler.py` dùng LLM trích xuất sự kiện.

### 3.9 Seed/test

- `backend/seed_data.py`: sinh dữ liệu giá theo Yahoo + fallback.
- `backend/scripts/`: seed SAP, freight routes, documents, RSS.
- Test không dùng pytest, chạy trực tiếp: `test_api_server.py`, `test_forecasting.py`,
  `test_sap_api.py`, `test_freight_api.py`, `test_market_intelligence.py`.

---

## 4. Frontend

### 4.1 Cấu trúc chính

- Entry: `frontend/index.html` mount `src/main.jsx`.
- Root: `frontend/src/App.jsx` quản lý page state + language + alert + chatbot drawer + hash routing.
- Pages (`lazy`):
  - `pages/Dashboard.jsx` — Dự báo giá (trang chính, label "Dự báo giá" trong nav).
  - `pages/Intelligence.jsx` — Trung tâm Dự báo Thị trường (label "Dự báo thị trường").
  - `pages/DataEntry.jsx` — Nhập liệu.
- Components:
  - `components/AlertPanel.jsx`, `components/ChatbotDrawer.jsx`,
    `components/ReasoningPanel.jsx`, `components/ScenarioAnalysisPanel.jsx`,
    `components/EventCard.jsx`, `components/LoadingSkeleton.jsx`,
    `components/SuggestedQuestions.jsx`.

### 4.2 Công nghệ

- React 19, Vite 8, Tailwind 4.
- Charts: ECharts, Highcharts.
- Icons: `lucide-react`.
- PWA: `vite-plugin-pwa`, cache `/api/**` TTL 5 phút.

### 4.3 Intelligence tabs (`frontend/src/pages/intelligence/`)

Registry trong `tabs.jsx`:

| key            | Tab component    | Mục tiêu                                                                                |
| -------------- | ---------------- | --------------------------------------------------------------------------------------- |
| `ddp`          | `DdpTab.jsx`     | Khuyến nghị DDP nội bộ (5 thị trường đích cho mỗi lô)                                  |
| `arbitrage`    | `ArbitrageTab.jsx` | Cơ hội chênh lệch giá giữa nguồn và thị trường đích                                    |
| `hot-market`   | `HotMarketTab.jsx` | Ranking thị trường hot kèm rationale + evidence (xem mục 6.3)                            |
| `inventory`    | `InventoryTab.jsx` | **Quyết định SELL_NOW/HOLD/REPLENISH_NOW thuộc về đây** (xem mục 6.2)                  |
| `freight`      | `FreightTab.jsx` | Bảng cước vận tải theo tuyến                                                            |
| `news`         | `NewsTab.jsx`    | Upload PDF + danh sách sự kiện gần đây                                                  |
| `chat`         | `ChatTab.jsx`    | Trợ lý AI chatbot                                                                       |
| `signals`      | `SignalsTab.jsx` | **NEW v2.0**: Signal correlation dashboard với corroboration matrix                        |
| `hotspots`     | `HotspotsTab.jsx` | **NEW v2.0**: Geopolitical hotspots (Red Sea, Suez, Malacca...)                          |
| `brief`        | `BriefTab.jsx`   | **NEW v2.0**: Daily AI market brief (bullish/bearish signals + recommendations)          |

Có `MethodologyTab.jsx` tồn tại trong thư mục nhưng **chưa** được đăng ký trong `tabs.jsx`.

### 4.4 Dịch vụ API (`frontend/src/services/api.js`)

Cấu trúc OOP class-based, export singleton:

```js
export const dataService = new DataService();
export const forecastService = new ForecastService();
export const documentService = new DocumentService();
export const chatService = new ChatService();
export const alertService = new AlertService();
export const marketIntelligenceService = new MarketIntelligenceService(); // Gồm freight, ddp, hot-market, inventory, arbitrage, freight routes
```

Default `API_BASE_URL` = `http://localhost:8000/api` cho dev.

---

## 5. Quy ước ngôn ngữ

- **i18n VI/EN**: cờ `language` được propagate từ `App.jsx` xuống các page/component.
  Hầu hết component dùng pattern `language === 'vi' ? 'Vi' : 'En'`.
- **Tên tab lớn & label heading** dùng tiếng Việt:
  - Nav: "Dự báo giá" (Dashboard), **"Dự báo thị trường"** (Intelligence — trước đây là "Tình báo thị trường", đã đổi).
  - Page heading Intelligence: "Trung Tâm Dự Báo Thị Trường".
  - Subtitle: "Dự Báo Thị Trường AI".
- **Quyết định nghiệp vụ** (Inventory):
  - `SELL_NOW` → "Bán ngay"
  - `HOLD_NOW` → "Giữ hàng"
  - `HOLD_<start>_<end>D` → "Giữ trong cửa sổ"
  - `REPLENISH_NOW` → "Nhập thêm"
  - `MONITOR` → "Theo dõi"

---

## 6. Quy ước nghiệp vụ & quyết định gần đây

### 6.1 Tín hiệu AI với % tăng giá

- Mỗi card trong **InventoryTab** có 1 ô "Tín Hiệu AI" hiển thị **% tăng/giảm giá 30 ngày**
  (lấy từ `forecastService.getForecast(commodity, lang)` → chênh giữa `forecast[0].base`
  và `forecast[last].base`).
- Cùng với đó là 2 số: **Spot hiện tại** ($) và **Dự báo 30d target** ($).
- Hướng được map từ `changePct`: `≥ +0.5%` → up; `≤ -0.5%` → down; còn lại → flat.

### 6.2 Tab Tồn Kho là nơi duy nhất hiển thị SELL_NOW / HOLD_NOW / REPLENISH_NOW

- Trước đây các quyết định này bị đặt nhầm trong tab "Tình Báo Thị Trường" (Hot Market).
- Quyết định nghiệp vụ: **các action này thuộc về kho hàng → Inventory**, vì nó điều khiển
  vận hành xả/giữ/nhập hàng.
- FE hiển thị rõ nhãn "Quyết định AI · Tồn Kho" trên mỗi card SKU.

### 6.3 Hot Market — tăng độ legit

- Mỗi dòng ranking **expandable**: bấm để hiện giải thích định lượng cho 5 component.
- Sidebar liệt kê methodology, nguồn dữ liệu (TimesFM, Drewry WCI, EIA Brent, DCE PP).
- Dòng header hiển thị **Δ30d price change %** để biết ngay xu hướng giá.
- Backend `hot_market_service.py` bổ sung `rationale` (giải thích từng thành phần) + `evidence`
  (số liệu minh chứng) vào response.

### 6.4 Bỏ icon động vật

- 🐂/🐻 trong `components/ReasoningPanel.jsx` được thay bằng `TrendingUp` / `TrendingDown` từ lucide.
- 📊 trong cùng file được thay bằng `LineChart`.
- 🐂/🐻/📊 trong `components/ScenarioAnalysisPanel.jsx` cũng được thay bằng lucide icons.
- Thuật ngữ "Bullish"/"Bearish" vẫn xuất hiện như text label (đây là thuật ngữ tài chính chuẩn,
  không thể thay thế mà không mất ngữ nghĩa).

### 6.5 Evidence Trail (Trust & Clarity)

- Mỗi quyết định AI (Inventory / Hot Market) có kèm `EvidenceBundle` trong response gồm:
  `steps[]` (mỗi step có formula, inputs kèm source + timestamp, result, threshold) +
  `summary_vi/en` + `data_freshness` + optional `data_gaps`.
- FE render qua component `<EvidenceTrail>` (collapse/expand timeline).
- Schema: `backend/app/models/evidence.py` (TypedDict, không breaking).
- Spec: `docs/superpowers/specs/2026-07-14-trust-and-clarity-evidence-trail-design.md`.
- Chat/RAG chưa áp dụng (sẽ làm ở phase tiếp theo với citation extraction).
- E2E smoke test: `backend/scripts/check_evidence.py` (yêu cầu backend đang chạy port 8000).

---

## 7. Môi trường & cấu hình

- `.env` nằm ở `backend/.env`; có key cho LLM, FRED, HF, EIA.
- OS: Windows (PowerShell). Backend có xử lý đặc biệt cho `c10.dll`, stdout UTF-8, kill port.
- Timezone: Asia/Ho_Chi_Minh.
- Lint: ESLint cho frontend, Python AST cho backend khi cần syntax check.

---

## 8. Cách chạy & kiểm thử

```bash
# Toàn bộ
run_all.bat

# Riêng từng phần
cd backend && python run.py         # backend :8000
cd frontend && npm run dev          # frontend :5173

# Seed nếu cần
python backend/seed_data.py
python backend/scripts/seed_freight_routes.py

# Test (không dùng pytest)
python backend/test_forecasting.py
python backend/test_api_server.py
```

---

## 9. Ràng buộc / lưu ý khi chỉnh sửa

- Nhiều file có bootstrap `.env` thủ công trước `import torch`.
- Backend **không** dùng `pytest`; test là script đơn lẻ.
- CORS chỉ mở `5173`.
- Có cache JSON `forecast_cache.json` ở root backend (TTL 12h); cần clear sau thay đổi logic dự báo.
- Cache `hot_market_service` dùng `get_db_state_hash(db)` nên thay đổi schema không tự invalidate — clear module-level `_CACHE` nếu cần.
- Scheduler có cả job daily và job mỗi phút; thay đổi thời gian phải giữ consistency với yêu cầu "real-time polling minutes".
- Một số endpoint SAP/Freight hiện là mock/seed; cần phân biệt khi phát triển integration thật.

---

## 10. Known caveats / TODOs

- `frontend/src/pages/intelligence/MethodologyTab.jsx` tồn tại nhưng **chưa** được đăng ký
  trong `tabs.jsx`. Nếu muốn dùng, thêm `import MethodologyTab` + `'methodology': MethodologyTab`
  vào registry và thêm `<TabButton>` tương ứng trong `Intelligence.jsx`.
- `Bot` icon từ lucide-react hiện còn trong một số chỗ (ChatbotDrawer, ChatTab, App.jsx).
  Đây là robot icon, không phải động vật, nhưng nếu muốn thay vì lý do thẩm mỹ có thể
  đổi sang `MessageSquare`.
- LLM provider hiện đang là DeepSeek theo `.env`; chuyển sang Gemini hay OpenAI chỉ cần đổi env vars.

---

## 11. Thuật ngữ nội bộ

- **Resin**: PP, PE, PVC.
- **Brent**: giá dầu thô Brent dùng làm proxy feedstock/logistics.
- **Freight index**: chỉ số cước biển dùng tính chi phí logistics (proxy BDRY ETF).
- **DDP**: giá tới tay theo thị trường đích = FOB + F + I + D + T.
- **Hot Market**: đánh giá thị trường tiềm năng theo composite score 5 tiêu chí.
- **SELL_NOW / HOLD_NOW / REPLENISH_NOW**: hành động AI gợi ý cho nghiệp vụ tồn kho,
  **luôn** hiển thị trong tab "Tồn Kho" (Inventory), không hiển thị ở các tab khác.
- **AI Signal**: ô tín hiệu AI thống nhất trong Inventory, hiển thị % tăng/giảm giá dự báo 30 ngày
  kèm spot hiện tại và target 30d.
