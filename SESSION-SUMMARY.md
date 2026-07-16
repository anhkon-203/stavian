# Stavian — Session Summary (2026-07-15 → 2026-07-16)

> File này tóm tắt **toàn bộ context hiện tại** của dự án Stavian (Price Predictor / AI Market
> Intelligence), để một đoạn chat mới có thể tiếp tục công việc ngay mà không cần quét lại
> toàn bộ repo. Khi có thay đổi lớn (tab, schema, quy ước), hãy cập nhật lại file này.

---

## 1. Stavian là gì?

**Stavian Price Predictor / Stavian AI Market Intelligence** — hệ thống dự báo giá nhựa
(PP, PE, PVC) + dashboard AI Market Intelligence + tư vấn xuất khẩu DDP + ranking thị trường
hot + đề xuất tồn kho + cảnh báo giá + chatbot RAG với khuyến nghị tự động.

- **Stack**: Python/FastAPI (backend) + React 19/Vite 8/Tailwind 4 (frontend).
- **Commodity chính**: PP, PE, PVC (3 hạt nhựa).
- **Run local**: `run_all.bat` ở root → backend port 8000 + frontend port 5173.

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

- Entry: `backend/run.py` → chạy `uvicorn app.main:app` port 8000, kill port cũ, `reload=True`.
- App: `backend/app/main.py` đăng ký routers, lifespan/startup/shutdown.
- DB: SQLAlchemy + SQLite `backend/stavian.db`.
- Config: `backend/app/core/config.py` (pydantic-settings, đọc `.env`).
- Models: `backend/app/models/schema.py` (lõi) + `backend/app/models/{sap,freight,tariff,evidence}_schema.py`.

### 3.2 Routers chính (`backend/app/api/*.py`)

| Prefix                | File                  | Mục tiêu                                                       |
| --------------------- | --------------------- | -------------------------------------------------------------- |
| `/api/data`           | `data.py`             | Lấy giá lịch sử, recent, overview, export Excel/PDF, sync     |
| `/api/document`       | `document.py`         | Upload PDF, ingest sự kiện thị trường                          |
| `/api/forecast`       | `forecast.py`         | Dự báo Base/Bull/Bear, simulate kịch bản, accuracy             |
| `/api/chat`           | `chat.py`             | Chat RAG, DDP consultant, insights/suggestions/context/events  |
| `/api/alerts`         | `alerts.py`           | CRUD alert, mark-all-read, check trigger                       |
| `/api/sap`            | `sap.py`              | Mock SAP: warehouse, SKU, inventory, contract, sales, bid, fin |
| `/api/freight`        | `freight.py`          | Tuyến cước biển, rate snapshot theo ngày                       |
| `/api/ddp`            | `ddp.py`              | Tính DDP theo lô hàng + recommendations                        |
| `/api/hot-market`     | `hot_market.py`       | Xếp hạng composite score                                       |
| `/api/inventory`      | `inventory.py`        | Đề xuất hành động tồn kho + timing window                     |
| `/api/arbitrage`      | `arbitrage.py`        | Cross-market arbitrage                                         |
| `/api/financing-cost` | `financing_cost.py`   | Chi phí tài chính cho lô                                       |

### 3.3 Services quan trọng

```
services/
├── forecasting/ (ensemble, baselines, ML, Prophet, TimesFM, simulation, accuracy)
├── external_data/ (DCE, ICIS, Platts, FRED, Yahoo Brent/FX/Freight, freight route)
├── qualitative/ (rss_crawler + sentiment_engine)
├── ddp_engine_service.py            # FOB+F+I+Dn+T → margin + AI direction
├── inventory_recommendation_service.py  # status + timing window (SELL_NOW/HOLD/REPLENISH)
├── hot_market_service.py            # 5-thành-phần composite + rationale + evidence
├── arbitrage_service.py
├── financing_cost_service.py
├── freight_route_service.py
├── market_data_fetcher.py / sap_connector.py
└── cache_service.py                 # get_db_state_hash để invalidate cache
```

### 3.4 Luồng scheduler

- **Daily 07:00** `job_sync_market_data`: Brent/FX/Freight + sync tuyến cước + warm forecast cache.
- **Daily 07:15** `job_crawl_rss_market_events`: crawl RSS → LLM trích xuất → upsert `market_events`.
- **Realtime 1 phút**: cũng chạy `job_sync_market_data`.
- **Daily 08:00** `job_daily_accuracy_update`: backfill actuals, tính MAPE, rebalance ensemble weights.
- **Startup**: sync hôm nay nếu thiếu; warm cache; scheduler Asia/Ho_Chi_Minh.

### 3.5 Schema DB chính

- `price_data`: PP/PE/PVC, Brent, Naphtha, freight index, USD/VND, CNY, resin index.
- `market_events`: sự kiện thị trường (region, direction, severity, source, summary, commodity).
- `documents`, `price_alerts`, `alert_events`, `forecast_log`, `ensemble_weights`.
- `sap_schema`: warehouse, SKU, inventory_lot, contract, sales_order, customer_bid, financing_cost.
- `freight_schema`: freight_route, freight_rate_snapshot.
- `tariff_schema`: thuế nhập khẩu theo quốc gia & commodity.
- `evidence.py` (TypedDict): `EvidenceBundle` cho Trust & Clarity trail.

### 3.6 Dự báo

- Baselines: Naive, Seasonal Naive, ExpSmoothing, SARIMA.
- ML: XGBoost, LightGBM, Prophet.
- Deep TS: TimesFM wrapper (HuggingFace).
- Ensemble: `forecast_log` + `ensemble_weights`, tự rebalance theo accuracy.
- Cache: in-memory `_FORECAST_CACHE` + persistent `forecast_cache.json` TTL 12h.
- Scenario: Base/Bull/Bear theo Brent, Freight, Sentiment, Weather shock.

### 3.7 Quy ước nghiệp vụ đặc thù (CỰC QUAN TRỌNG)

- **DDP Engine**: `DDP = FOB + Freight + Insurance(2.0 USD/T) + Domestic(5.0 USD/T) + Tariff + Financing`.
  Trả `margin`, `margin_ci`, `sensitivity`, `ai_forecast_direction`, `ai_forecast_trend`
  (định dạng `+X%` / `-X%`).
- **Hot Market**: 5 thành phần (margin, volatility, demand, producer_cost, spread). Tổng trọng
  số bắt buộc = 1.0 (API kiểm). Scale về [40, 95]. Trả `rationale` (giải thích định lượng) +
  `evidence` (minh chứng số).
- **Inventory**: So sánh `current_stock` với `effective_safety_stock = max(safety_stock_threshold,
  statistical_safety_stock)`. Trả `status` ∈ SELL/HOLD/REPLENISH/MONITOR. `_build_timing_recommendation`
  sinh `timing_action` ∈ {SELL_NOW, HOLD_NOW, HOLD_X_YD, REPLENISH_NOW, MONITOR} kèm
  `recommended_window_days`, `confidence`, `rationale`.
- **QUY ƯỚC NGHIỆP VỤ ĐÃ THỐNG NHẤT**: SELL_NOW / HOLD_NOW / REPLENISH_NOW **chỉ** hiển thị
  trong tab **Tồn Kho (Inventory)**, KHÔNG hiển thị ở Hot Market hay các tab khác.
- **Chat RAG**: DB context + TimesFM + LLM (DeepSeek qua `.env`); có fallback không cần LLM.

### 3.8 Tích hợp bên ngoài

- **LLM**: OpenAI-compatible (`LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`). Hiện dùng **DeepSeek**.
- **FRED API**: WPU066 plastic resin PPI.
- **Yahoo Finance**: Brent `BZ=F`, VND `VND=X`, CNY `CNY=X`.
- **EIA API**: feedstock prices.
- **Hugging Face**: TimesFM.
- **RSS crawler**: `services/qualitative/rss_crawler.py` dùng LLM trích xuất sự kiện.

### 3.9 Seed/test

- `backend/seed_data.py`: sinh dữ liệu giá theo Yahoo + fallback.
- `backend/scripts/`: seed SAP, freight routes, documents, RSS.
- `backend/scripts/check_evidence.py`: E2E smoke test EvidenceBundle (yêu cầu backend port 8000).
- Test không dùng pytest, chạy trực tiếp: `test_api_server.py`, `test_forecasting.py`,
  `test_sap_api.py`, `test_freight_api.py`, `test_market_intelligence.py`.

---

## 4. Frontend

### 4.1 Cấu trúc chính

- Entry: `frontend/index.html` mount `src/main.jsx`.
- Root: `frontend/src/App.jsx` quản lý page state + language + alert + chatbot drawer + hash routing.
- Pages (lazy): `Dashboard.jsx` (label "Dự báo giá"), `Intelligence.jsx` (label "Dự báo thị trường"),
  `DataEntry.jsx`.
- Components: `AlertPanel.jsx`, `ChatbotDrawer.jsx`, `ReasoningPanel.jsx`,
  `ScenarioAnalysisPanel.jsx`, `EventCard.jsx`, `EvidenceTrail.jsx` ⭐ (Trust & Clarity),
  `LoadingSkeleton.jsx`, `SuggestedQuestions.jsx`.

### 4.2 Công nghệ

- React 19, Vite 8, Tailwind 4.
- Charts: ECharts, Highcharts.
- Icons: `lucide-react` (đã bỏ emoji động vật 🐂🐻📊 — thay bằng `TrendingUp`/`TrendingDown`/`LineChart`).
- PWA: `vite-plugin-pwa`, cache `/api/**` TTL 5 phút.

### 4.3 Intelligence tabs (`frontend/src/pages/intelligence/`)

| key           | Tab component       | Mục tiêu                                                |
| ------------- | ------------------- | ------------------------------------------------------- |
| `ddp`         | `DdpTab.jsx`        | Khuyến nghị DDP nội bộ (5 thị trường đích / lô)         |
| `arbitrage`   | `ArbitrageTab.jsx`  | Cơ hội chênh lệch giá nguồn ↔ thị trường đích          |
| `hot-market`  | `HotMarketTab.jsx`  | Ranking thị trường hot + rationale + evidence            |
| `inventory`   | `InventoryTab.jsx`  | **Quyết định SELL_NOW/HOLD/REPLENISH_NOW ở đây**        |
| `freight`     | `FreightTab.jsx`    | Bảng cước vận tải theo tuyến                            |
| `news`        | `NewsTab.jsx`       | Upload PDF + danh sách sự kiện gần đây                  |
| `chat`        | `ChatTab.jsx`       | Trợ lý AI chatbot                                       |

⚠️ `MethodologyTab.jsx` tồn tại nhưng **CHƯA** đăng ký trong `tabs.jsx` (TODO).

### 4.4 Dịch vụ API (`frontend/src/services/api.js`)

OOP class-based singleton:

```js
export const dataService = new DataService();
export const forecastService = new ForecastService();
export const documentService = new DocumentService();
export const chatService = new ChatService();
export const alertService = new AlertService();
export const marketIntelligenceService = new MarketIntelligenceService();
// gồm freight, ddp, hot-market, inventory, arbitrage, freight routes
```

`API_BASE_URL` mặc định = `http://localhost:8000/api`.

---

## 5. Quy ước ngôn ngữ (i18n VI/EN)

- `language` propagate từ `App.jsx` xuống các page/component; hầu hết dùng pattern
  `language === 'vi' ? 'Vi' : 'En'`.
- **Tên tab lớn & heading** dùng tiếng Việt:
  - Nav: "Dự báo giá" (Dashboard), **"Dự báo thị trường"** (Intelligence — đã đổi từ "Tình báo thị trường").
  - Page heading Intelligence: "Trung Tâm Dự Báo Thị Trường".
  - Subtitle: "Dự Báo Thị Trường AI".
- **Quyết định nghiệp vụ** (Inventory):
  - `SELL_NOW` → "Bán ngay"
  - `HOLD_NOW` → "Giữ hàng"
  - `HOLD_<start>_<end>D` → "Giữ trong cửa sổ"
  - `REPLENISH_NOW` → "Nhập thêm"
  - `MONITOR` → "Theo dõi"

---

## 6. Tính năng đã ship gần đây

### 6.1 Tín hiệu AI với % tăng giá (Inventory)

- Mỗi card trong InventoryTab có ô **"Tín Hiệu AI"** hiển thị **% tăng/giảm giá 30 ngày**
  (`forecastService.getForecast(commodity, lang)` → chênh giữa `forecast[0].base` và `forecast[last].base`).
- Kèm 2 số: **Spot hiện tại** ($) và **Dự báo 30d target** ($).
- Hướng map theo `changePct`: `≥ +0.5%` → up; `≤ -0.5%` → down; còn lại → flat.

### 6.2 Evidence Trail (Trust & Clarity) ⭐

- Mỗi quyết định AI (Inventory / Hot Market) có kèm `EvidenceBundle` gồm:
  `steps[]` (formula, inputs kèm source + timestamp, result, threshold) +
  `summary_vi/en` + `data_freshness` + optional `data_gaps`.
- FE render qua `<EvidenceTrail>` (collapse/expand timeline).
- Schema: `backend/app/models/evidence.py` (TypedDict, không breaking).
- Spec: `docs/superpowers/specs/2026-07-14-trust-and-clarity-evidence-trail-design.md`.
- Chat/RAG chưa áp dụng (sẽ làm ở phase tiếp theo với citation extraction).

### 6.3 Hot Market — tăng độ legit

- Mỗi dòng ranking **expandable**: bấm hiện giải thích định lượng cho 5 component.
- Sidebar liệt kê methodology + nguồn dữ liệu (TimesFM, Drewry WCI, EIA Brent, DCE PP).
- Header hiển thị **Δ30d price change %**.
- Backend bổ sung `rationale` + `evidence` vào response.

### 6.4 Bỏ icon động vật

- 🐂/🐻 trong `ReasoningPanel.jsx` → `TrendingUp`/`TrendingDown` (lucide).
- 📊 trong cùng file → `LineChart`.
- 🐂/🐻/📊 trong `ScenarioAnalysisPanel.jsx` cũng đã thay bằng lucide icons.
- Thuật ngữ "Bullish"/"Bearish" vẫn xuất hiện như text label (chuẩn tài chính).

---

## 7. Dữ liệu POC đang có

| File                                   | Nguồn          | Nội dung                              |
| -------------------------------------- | -------------- | ------------------------------------- |
| `data_cuss/Book2.xlsx`                 | Nội bộ         | Time series PP Raffia CFR FE Asia     |
| `data_cuss/Polymerscan (1) 1.pdf`      | S&P Global     | Báo cáo polymers toàn cầu (20/05/26)  |
| `data_cuss/issue-f-polyp-20260529-pdf 1.pdf` | ICIS     | Báo cáo PP Asia Pacific (29/05/26)    |

## 8. Yêu cầu POC từ BA Meeting (15/07/2026)

> **Hệ thống AI trả lời: "NÊN MUA HAY BÁN? BAO NHIÊU? LÚC NÀO?"**

| Tính năng                  | Status hiện tại                                |
| -------------------------- | ---------------------------------------------- |
| Dashboard giá              | ✅ Có (Dashboard.jsx)                          |
| AI dự báo xu hướng 3-10d   | ✅ Có (forecast + ensemble)                    |
| Phân tích kịch bản         | ✅ Có (ScenarioAnalysisPanel)                  |
| Khuyến nghị Mua/Bán/Giữ    | ✅ Có (InventoryTab + DDP)                     |
| Arbitrage                  | ✅ Có (ArbitrageTab)                           |
| Upload PDF ICIS/Platts     | ✅ Có (NewsTab + document router)              |
| Chat hỏi đáp               | ✅ Có (ChatTab + Chat RAG)                     |

**Câu hỏi còn open với khách**:
1. Index chuẩn: ICIS hay Platts?
2. PP Raffia có phải priority đầu tiên? Hay cần thêm loại PP khác?
3. Dữ liệu lịch sử cần bao xa? (3 tháng, 1 năm?)
4. Output quan trọng nhất: forecast hay khuyến nghị Mua/Bán?
5. Có cần tích hợp SAP thật không? Hay chỉ mock?

---

## 9. Môi trường & ràng buộc

- `.env` ở `backend/.env`; key cho LLM, FRED, HF, EIA.
- OS: **Windows (PowerShell)**. Backend có xử lý `c10.dll`, stdout UTF-8, kill port.
- Timezone: Asia/Ho_Chi_Minh.
- Lint: ESLint (FE), Python AST (BE).
- **Không dùng pytest**; test là script đơn lẻ.
- CORS chỉ mở `5173`.
- Cache JSON `forecast_cache.json` ở root backend (TTL 12h); clear sau khi đổi logic forecast.
- Cache `hot_market_service` dùng `get_db_state_hash(db)` — clear module-level `_CACHE` nếu đổi schema.

## 10. Cách chạy

```bash
# Toàn bộ
run_all.bat

# Riêng từng phần
cd backend && python run.py         # backend :8000
cd frontend && npm run dev          # frontend :5173

# Seed
python backend/seed_data.py
python backend/scripts/seed_freight_routes.py

# Test
python backend/test_forecasting.py
python backend/test_api_server.py
python backend/scripts/check_evidence.py   # E2E EvidenceTrail
```

## 11. Công việc đang chờ / TODO

- **Freight data từ YQN.com**: Đã đăng nhập thành công bằng `phamlequyenanh1308@gmail.com`,
  đã chọn được route SHANGHAI → LOS ANGELES trên YQN searchfreight. Cần scrape/extract
  dữ liệu rate + đưa vào backend (xem `services/external_data/freight_route_adapter.py`).
- **MethodologyTab**: đăng ký vào `tabs.jsx` nếu muốn dùng.
- **Chat RAG EvidenceTrail**: phase tiếp theo (citation extraction từ LLM response).
- **Tích hợp SAP thật** (nếu khách hàng yêu cầu).
- **Mở rộng PE, PVC** (POC hiện focus PP Raffia).

---

## 12. Thuật ngữ nội bộ

- **Resin**: PP, PE, PVC.
- **Brent**: giá dầu thô Brent (proxy feedstock/logistics).
- **Freight index**: chỉ số cước biển (proxy BDRY ETF).
- **DDP**: giá tới tay thị trường đích = FOB + F + I + D + T.
- **Hot Market**: ranking tiềm năng theo composite score 5 tiêu chí.
- **SELL_NOW / HOLD_NOW / REPLENISH_NOW**: action AI cho Inventory (luôn ở tab Tồn Kho).
- **AI Signal**: ô tín hiệu AI trong Inventory, hiển thị % tăng/giảm 30 ngày + spot + target 30d.
- **EvidenceBundle**: Trust & Clarity trail (steps[] + summary + data_freshness + data_gaps).

---

*Tóm tắt bởi assistant dựa trên `CONTEXT.md` (cập nhật 2026-07-14) và
`docs/poc-meeting-summary.md` (15/07/2026) + các file thay đổi gần đây trong repo.*