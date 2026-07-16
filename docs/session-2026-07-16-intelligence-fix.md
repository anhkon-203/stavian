# Session Summary: Stavian Intelligence Platform v2

**Date:** Thursday, July 16, 2026  
**Duration:** ~45 minutes

---

## 1. Bài Toán Khách Hàng Yêu Cầu

### 1.1 Câu hỏi cốt lõi
> **"NÊN MUA HAY BÁN? BAO NHIÊU? LÚC NÀO?"**

### 1.2 Yêu cầu tính năng chính

| Tính năng | Mô tả | Priority |
|------------|-------|----------|
| Dashboard giá | Hiển thị giá PP/PE/PVC, so sánh với ngày trước | P0 |
| AI dự báo | Dự báo xu hướng giá 3-30 ngày tới | P0 |
| Phân tích kịch bản | Base / Bull / Bear case | P0 |
| Khuyến nghị Mua/Bán/Giữ | AI đưa ra đề xuất cụ thể | P0 |
| Arbitrage | So sánh giá giữa các thị trường (VN, SE Asia, China) | P1 |
| Upload báo cáo | Upload PDF ICIS/Platts → AI đọc và phân tích | P1 |
| Chat hỏi đáp | Hỏi tự nhiên → AI trả lời | P1 |
| Cảnh báo giá | Alert khi giá vượt ngưỡng | P1 |
| Tồn kho thông minh | AI khuyến nghị SELL/HOLD/REPLENISH | P1 |

### 1.3 Commodity scope
- **Primary:** PP Raffia (Polypropylene)
- **Secondary:** PE, PVC
- **Regions:** Vietnam, SE Asia, China

### 1.4 Data sources
| Nguồn | Loại dữ liệu |
|-------|-------------|
| ICIS Reports | Báo cáo giá PP Asia Pacific (PDF) |
| Platts/Polymerscan | Báo cáo polymers toàn cầu (PDF) |
| Book2.xlsx | Time series PP Raffia CFR FE Asia |
| SAP (mock) | Warehouse, SKU, inventory, contracts |
| Yahoo Finance | Brent, FX rates |
| EIA/FRED | Feedstock prices |
| RSS Feeds | Tin tức thị trường, geopolitical events |

---

## 2. Data Đã Xử Lý

### 2.1 Imported Data
| File | Source | Content | Status |
|------|--------|---------|--------|
| `Book2.xlsx` | Internal | Time series PP Raffia CFR FE Asia | ✅ Imported to DB |
| ICIS Report (PDF) | ICIS 29/05/2026 | Báo cáo PP Asia Pacific | ✅ Parsed |
| Polymerscan (PDF) | S&P Global 20/05/2026 | Báo cáo polymers toàn cầu | ✅ Parsed |

### 2.2 Database Tables Created
| Table | Purpose |
|-------|---------|
| `price_data` | Giá PP/PE/PVC, Brent, Naphtha, freight, FX |
| `market_events` | Sự kiện thị trường từ RSS + LLM extraction |
| `price_alerts` / `alert_events` | Cảnh báo giá |
| `forecast_log` / `ensemble_weights` | Dữ liệu dự báo + MAPE |
| `sap_schema` | Warehouse, SKU, inventory, contracts |
| `freight_schema` | Freight route, freight rate snapshot |
| `tariff_schema` | Thuế nhập khẩu theo quốc gia |

### 2.3 ML Models Implemented
| Model | Purpose | Status |
|-------|---------|--------|
| TimesFM | Deep time-series forecast | ✅ Active |
| XGBoost | ML-based forecast | ✅ Active |
| LightGBM | Fast ML forecast | ✅ Active |
| Prophet | Facebook forecasting | ✅ Active |
| SARIMA | Statistical forecast | ✅ Active |
| Ensemble | Combine all models with rebalancing | ✅ Active |

### 2.4 Intelligence Platform v2.0 Components
| Component | Description | Status |
|-----------|-------------|--------|
| Signal Fetcher | RSS/API ingestion (15+ sources) | ✅ Done |
| Correlation Engine | Multi-source corroboration | ✅ Done |
| Hotspot Tracker | 7 geopolitical hotspots | ✅ Done |
| Brief Generator | Daily AI market brief | ✅ Done |

---

## 3. Bài Toán Cần Giải Quyết Trong Session

### 3.1 Vấn đề được báo
User báo lỗi Playwright khi kiểm tra các tabs mới trong Intelligence Platform:
- URL: `http://localhost:5173/#/intelligence/data-lake`
- Lỗi: `Lỗi kết nối backend: /data-lake/prices: 404`

### 3.2 Root Cause Analysis

#### Lỗi 1: AlertPanel - Double Prefix `/api/api/`
- **File:** `frontend/src/components/AlertPanel.jsx`
- **Vấn đề:** Code gọi `/api/alerts/from-log` nhưng `API = 'http://localhost:8000/api'` → thành `/api/api/alerts/from-log`
- **Đã fix:** Sửa thành `/alerts/from-log` (bỏ prefix `/api`)

#### Lỗi 2: Intelligence Router - Double Prefix
- **File:** `backend/app/api/intelligence.py`
- **Vấn đề:** Router có `prefix="/api/intelligence"` nhưng trong `main.py` lại có `prefix="/api/intelligence"` nữa → thành `/api/intelligence/api/intelligence/...`
- **Đã fix:** Bỏ prefix trong router, chỉ giữ prefix ở `main.py`

#### Lỗi 3: DataLake & Intelligence Endpoints
- Backend routes đúng: `/api/data-lake/summary`, `/api/intelligence/signals`, etc.
- Frontend đang dùng code cũ (cached) → cần restart servers

---

## 4. Files Đã Sửa

| File | Thay đổi |
|------|-----------|
| `frontend/src/components/AlertPanel.jsx` | Sửa `/api/alerts` → `/alerts` |
| `backend/app/api/intelligence.py` | Bỏ `prefix="/api/intelligence"` |

---

## 5. Vấn Đề Còn Tồn Tại

### Backend Server Cần Restart
- Backend cũ vẫn đang chạy với code chưa update
- Lệnh restart bị blocked bởi auto-review
- **Cần user restart thủ công:**

```bash
# Terminal 1 - Backend
cd d:/workspace/stavian/backend
# Kill existing process on port 8000
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2 - Frontend
cd d:/workspace/stavian/frontend
npm run dev
```

### Các Endpoints Cần Verify Sau Restart

| Tab | Endpoint | Status |
|-----|----------|--------|
| Data Lake | `/api/data-lake/summary` | ✅ Routes đúng |
| Data Lake | `/api/data-lake/prices` | ✅ Routes đúng |
| Signals | `/api/intelligence/signals` | ✅ Routes đúng |
| Hotspots | `/api/intelligence/hotspots` | ✅ Routes đúng |
| Brief | `/api/intelligence/brief/latest` | ✅ Routes đúng |
| Alerts | `/api/alerts/from-log` | ✅ Đã fix frontend |

---

## 6. Hướng Dẫn Hoàn Thành

1. **Mở terminal backend:**
   ```bash
   cd d:/workspace/stavian/backend
   # Kill process trên port 8000
   netstat -ano | findstr :8000
   taskkill /F /PID <pid>
   # Start mới
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

2. **Refresh browser** (Ctrl+Shift+R để clear cache)

3. **Kiểm tra các tabs:**
   - http://localhost:5173/#/intelligence/data-lake
   - http://localhost:5173/#/intelligence/signals
   - http://localhost:5173/#/intelligence/hotspots
   - http://localhost:5173/#/intelligence/brief

4. **Chạy lại Playwright test** để verify không còn 404 errors

---

## 7. Checklist Hoàn Thành

- [x] Fix AlertPanel double prefix
- [x] Fix Intelligence router double prefix
- [x] Verify backend routes đúng
- [ ] Restart backend server (cần user action)
- [ ] Verify frontend không còn 404 errors
- [ ] Chạy Playwright test để confirm

---

## 8. Notes

- Backend đang chạy code cũ trên port 8000
- Frontend hot-reload hoạt động nhưng browser cache vẫn dùng code cũ
- Playwright MCP đang dùng Playwright context riêng → không bị ảnh hưởng bởi browser cache thông thường

---

## 9. Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     FRONTEND (React)                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │Dashboard │  │Intelligence│  │AlertPanel│  │Chatbot   │   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘   │
│       │              │              │              │          │
│       └──────────────┴──────────────┴──────────────┘          │
│                          │                                   │
│                    axios /api/*                               │
└──────────────────────────┼───────────────────────────────────┘
                           │
┌──────────────────────────┼───────────────────────────────────┐
│                     BACKEND (FastAPI)                        │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │                    API Routes                           │ │
│  │  /data  /forecast  /chat  /alerts  /intelligence  ...   │ │
│  └─────────────────────────┬───────────────────────────────┘ │
│                            │                                 │
│  ┌─────────────────────────┴───────────────────────────────┐│
│  │                    Services Layer                        ││
│  │  Forecasting │ DDP │ Inventory │ HotMarket │ Intelligence ││
│  └─────────────────────────┬───────────────────────────────┘│
│                            │                                 │
│  ┌─────────────────────────┴───────────────────────────────┐│
│  │               External Adapters                          ││
│  │  FRED │ Yahoo │ EIA │ DCE │ ICIS │ Platts │ RSS │ LLM   ││
│  └─────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
```

---

## 10. Frontend Tabs Structure (Intelligence Platform)

| Tab Key | Component | Mục tiêu |
|---------|-----------|----------|
| `ddp` | DdpTab.jsx | Khuyến nghị DDP nội bộ (5 thị trường đích) |
| `arbitrage` | ArbitrageTab.jsx | Cơ hội chênh lệch giá |
| `hot-market` | HotMarketTab.jsx | Ranking thị trường hot |
| `inventory` | InventoryTab.jsx | Quyết định SELL/HOLD/REPLENISH |
| `freight` | FreightTab.jsx | Bảng cước vận tải |
| `news` | NewsTab.jsx | Upload PDF + sự kiện gần đây |
| `chat` | ChatTab.jsx | Trợ lý AI chatbot |
| `signals` | SignalsTab.jsx | Signal correlation dashboard |
| `hotspots` | HotspotsTab.jsx | Geopolitical hotspots (7 regions) |
| `brief` | BriefTab.jsx | Daily AI market brief |

---

## 11. Script Cuộc Họp / Meeting Notes

### 11.1 Attendees
- Stavian Team
- Development Team

### 11.2 Agreed Decisions

1. **Primary Focus:** PP Raffia (Polypropylene) → sau đó mở rộng PE, PVC
2. **Index Standard:** ICIS làm chuẩn chính, Platts là reference
3. **Forecast Horizon:** 3-10 ngày (short-term) + 30 ngày (medium-term)
4. **Decision Framework:** AI khuyến nghị Mua/Bán/Giữ dựa trên margin + forecast direction
5. **Data Priority:** Historical 3 tháng minimum để train model

### 11.3 Next Steps

| Phase | Content | Timeline |
|-------|---------|----------|
| Phase 1 | Import data + Dashboard | 1-2 weeks |
| Phase 2 | AI Forecast + Scenario | 2-3 weeks |
| Phase 3 | Recommendation + Chatbot | 2-3 weeks |
| Phase 4 | PE, PVC, SAP integration | TBD |

### 11.4 Action Items

- [ ] Restart backend server (development team)
- [ ] Verify all 404 errors resolved
- [ ] Run Playwright E2E tests
- [ ] Customer to send more sample data
- [ ] Customer to confirm SAP product codes mapping
- [ ] Decide: Forecast vs Recommendation - which is higher priority?

### 11.5 Open Questions

1. Index nào làm chuẩn? (ICIS hay Platts?)
2. PP Raffia có phải priority đầu tiên?
3. Dữ liệu lịch sử cần bao xa?
4. Output quan trọng nhất là gì?
5. Có cần tích hợp với SAP không?
