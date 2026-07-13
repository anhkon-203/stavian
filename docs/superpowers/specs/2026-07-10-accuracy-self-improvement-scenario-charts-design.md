# Design Spec: Daily Accuracy Self-Improvement + Enhanced Scenario Charts

**Date:** 2026-07-10  
**Status:** Draft  
**Scope:** Backend self-improvement loop + Frontend chart enhancements

---

## 1. Tổng quan

Ba tính năng mới cần triển khai cho Stavian Market Intelligence:

1. **Daily Accuracy Self-Improvement** — Mỗi ngày so sánh dự báo hôm qua với giá thực tế hôm nay, tính MAE/MAPE, lưu DB, tự động điều chỉnh trọng số ensemble (XGBoost/TimesFM/SARIMA) theo commodity.

2. **Enhanced Scenario Charts** — Biểu đồ phân tích sâu hơn với kịch bản tiêu cực (giá xuống = bear) và tích cực (giá tăng = bull) được định nghĩa thống nhất, hiển thị thêm metadata: magnitude, trigger factors, probability.

3. **HuggingFace Hub Skills Integration** — Thêm Stavian vào hệ sinh thái Agent Skills chuẩn (agentskills.io), để các AI agent khác có thể gọi API dự báo của Stavian như một skill.

---

## 2. Định nghĩa thống nhất Kịch bản

| Kịch bản | Tên | Màu | Định nghĩa |
|---|---|---|---|
| Tích cực | **Bull** | `#22c55e` (xanh lá) | Giá tăng: Brent +10%, Freight +15%, Sentiment +0.2, Weather +15% |
| Cơ sở | **Base** | `#a855f7` (tím) | Không thay đổi yếu tố nào |
| Tiêu cực | **Bear** | `#ef4444` (đỏ) | Giá xuống: Brent -10%, Freight -15%, Sentiment -0.2, Weather 0% |

**Quy tắc bất biến:** Trong toàn bộ codebase và UI, "tiêu cực" luôn = giá xuống = Bear = màu đỏ. "Tích cực" luôn = giá tăng = Bull = màu xanh lá.

---

## 3. Kiến trúc: Daily Accuracy Self-Improvement

### 3.1 DB Schema mới: `ForecastLog`

```sql
CREATE TABLE forecast_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    logged_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    forecast_date DATE NOT NULL,      -- ngày dự báo được tạo
    target_date   DATE NOT NULL,      -- ngày giá thực tế
    commodity     VARCHAR(10) NOT NULL, -- PP / PE / PVC
    predicted_price FLOAT NOT NULL,
    actual_price    FLOAT,            -- NULL cho đến khi có giá thực tế
    absolute_error  FLOAT,            -- |predicted - actual|
    pct_error       FLOAT,            -- |predicted - actual| / actual * 100
    horizon_days    INTEGER NOT NULL, -- 1, 7, 14, 30
    xgb_weight      FLOAT,            -- trọng số tại thời điểm dự báo
    timesfm_weight  FLOAT,
    sarima_weight   FLOAT
);

CREATE INDEX idx_forecast_log_commodity_target ON forecast_log(commodity, target_date);
```

### 3.2 DB Schema mới: `EnsembleWeights`

```sql
CREATE TABLE ensemble_weights (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    commodity   VARCHAR(10) NOT NULL,  -- PP / PE / PVC
    xgb_weight  FLOAT NOT NULL DEFAULT 0.40,
    timesfm_weight FLOAT NOT NULL DEFAULT 0.40,
    sarima_weight  FLOAT NOT NULL DEFAULT 0.20,
    window_days    INTEGER NOT NULL DEFAULT 30,  -- sliding window dùng để tính
    mape_xgb    FLOAT,   -- MAPE của từng model trong window
    mape_timesfm FLOAT,
    mape_sarima  FLOAT
);

CREATE UNIQUE INDEX idx_ensemble_weights_commodity ON ensemble_weights(commodity);
```

### 3.3 Service: `AccuracyService`

**File:** `backend/app/services/forecasting/accuracy_service.py`

Trách nhiệm:
- `log_forecast(commodity, horizon_days, predictions)` — Khi tạo forecast mới, ghi vào `ForecastLog` (predicted_price, forecast_date, target_date = forecast_date + horizon_days).
- `backfill_actuals(db, date)` — Khi có dữ liệu giá thực tế của ngày `date`, tìm các ForecastLog có `target_date == date` và `actual_price IS NULL`, điền actual_price, tính absolute_error, pct_error.
- `compute_accuracy_metrics(db, commodity, window_days=30)` — Tính MAPE của từng model (XGB/TimesFM/SARIMA) dựa trên các row đã có actual_price trong 30 ngày gần nhất.
- `rebalance_ensemble_weights(db, commodity)` — Dùng inverse-MAPE weighting để tính trọng số mới. Cập nhật `EnsembleWeights` trong DB. Fallback về trọng số mặc định nếu chưa đủ data (< 7 ngày actual).

**Công thức inverse-MAPE weighting:**
```
w_i = (1/MAPE_i) / sum(1/MAPE_j for j in models)
```
Áp dụng smoothing: `w_new = 0.7 * w_computed + 0.3 * w_current` (tránh oscillation).

### 3.4 Tích hợp vào `ensemble.py`

- `get_ensemble_forecast()` đọc trọng số từ `EnsembleWeights` DB thay vì hardcode 0.4/0.4/0.2.
- Nếu DB không có entry (lần đầu), dùng default weights.

### 3.5 Tích hợp vào Scheduler (`main.py`)

Daily job lúc 08:00 VNT (sau khi đã có giá thực tế từ job 07:00):
```python
async def job_daily_accuracy_update():
    # 1. backfill_actuals cho hôm qua
    # 2. compute_accuracy_metrics cho cả 3 commodity
    # 3. rebalance_ensemble_weights cho cả 3 commodity
    # 4. clear forecast cache (vì weights mới)
```

### 3.6 API endpoint mới: `GET /api/forecast/accuracy`

Trả về:
```json
{
  "PP": {
    "current_weights": {"xgb": 0.42, "timesfm": 0.38, "sarima": 0.20},
    "mape_by_model": {"xgb": 2.1, "timesfm": 2.3, "sarima": 3.8},
    "overall_mape_1d": 1.8,
    "overall_mape_7d": 3.2,
    "data_points": 24,
    "last_updated": "2026-07-09"
  },
  ...
}
```

---

## 4. Kiến trúc: Enhanced Scenario Charts

### 4.1 Backend: Thêm metadata vào scenario forecast

**File:** `backend/app/services/forecasting/simulation.py` — mở rộng `run_standard_scenarios()`

Mỗi scenario trả về thêm:
```json
{
  "scenario": "bear",
  "label_vi": "Kịch bản tiêu cực (giá xuống)",
  "label_en": "Bearish scenario (price decline)",
  "color": "#ef4444",
  "trigger_factors": [
    {"factor": "Brent", "change_pct": -10, "impact": "Giảm chi phí feedstock"},
    {"factor": "Freight", "change_pct": -15, "impact": "Giảm chi phí logistics"}
  ],
  "price_change_pct_30d": -8.3,
  "probability_label": "Moderate",
  "forecast": [...]
}
```

**File:** `backend/app/api/forecast.py` — endpoint `/predict` trả về enriched scenarios.

### 4.2 Frontend: ScenarioAnalysisPanel component mới

**File:** `frontend/src/components/ScenarioAnalysisPanel.jsx`

Layout:
```
┌─────────────────────────────────────────────────────────┐
│  PHÂN TÍCH KỊCH BẢN                                      │
├────────────────────┬────────────────────┬────────────────┤
│  🐻 TIÊU CỰC (ĐỎ) │  📊 CƠ SỞ (TÍM)  │  🐂 TÍCH CỰC  │
│  Giá xuống         │  Baseline           │  Giá tăng     │
│                    │                     │               │
│  Brent: -10%       │  Brent: 0%          │  Brent: +10%  │
│  Freight: -15%     │  Freight: 0%        │  Freight: +15%│
│  Sentiment: -0.2   │  Sentiment: 0       │  Sentiment:   │
│                    │                     │  +0.2         │
│  ▼ -8.3% (30d)     │  → +0.2% (30d)     │  ▲ +9.1%(30d) │
│  $1,180/tấn        │  $1,288/tấn         │  $1,405/tấn   │
└────────────────────┴────────────────────┴────────────────┘
```

### 4.3 Frontend: Chart enhancements trong Dashboard.jsx

Bổ sung vào biểu đồ Highcharts hiện tại:
- **Confidence band** cho từng kịch bản (lower/upper bounds): hiển thị `arearange` series mờ.
- **Scenario divergence annotation**: tại ngày 30, hiển thị khoảng cách giá giữa Bull và Bear.
- **Accuracy badge**: góc trên biểu đồ hiển thị "Độ chính xác 7 ngày: 96.8%" lấy từ `/api/forecast/accuracy`.
- **Legend thống nhất**: sử dụng màu và nhãn theo bảng định nghĩa ở mục 2.

---

## 5. Kiến trúc: HuggingFace Hub Skills

### 5.1 Skill file

**File:** `.agents/skills/stavian-forecast.md`

Cấu trúc theo chuẩn agentskills.io:
```markdown
---
name: stavian-forecast
description: Get AI price forecasts for plastic resins (PP/PE/PVC) with bull/bear scenarios
version: 1.0.0
---

## Usage
Call the Stavian forecast API to get 30-day price predictions for PP, PE, or PVC.

## Endpoints
- GET /api/forecast/predict?commodity={PP|PE|PVC}&lang=vi
- GET /api/forecast/accuracy

## Response format
...
```

### 5.2 Tích hợp với TimesFM qua HuggingFace

Dự án đã dùng TimesFM 2.5 qua `transformers` (HuggingFace). Bổ sung:
- `ForecastConfig` với `use_continuous_quantile_head=True` để lấy quantile forecasts (P10/P50/P90).
- P10 → lower bound Bear scenario, P90 → upper bound Bull scenario.
- Thay thế công thức `±z_score * std_resid * √h` hiện tại bằng quantile forecast thực từ TimesFM.

---

## 6. Các file sẽ tạo mới hoặc chỉnh sửa

| File | Hành động | Mô tả |
|---|---|---|
| `backend/app/models/schema.py` | Sửa | Thêm `ForecastLog`, `EnsembleWeights` ORM models |
| `backend/app/services/forecasting/accuracy_service.py` | Tạo mới | AccuracyService class |
| `backend/app/services/forecasting/ensemble.py` | Sửa | Đọc weights từ DB thay vì hardcode |
| `backend/app/services/forecasting/simulation.py` | Sửa | Thêm metadata vào scenario output |
| `backend/app/services/forecasting/timesfm_model.py` | Sửa | Bật `use_continuous_quantile_head`, expose quantiles |
| `backend/app/api/forecast.py` | Sửa | Log forecasts + endpoint `/accuracy` |
| `backend/app/main.py` | Sửa | Thêm `job_daily_accuracy_update` scheduler |
| `frontend/src/components/ScenarioAnalysisPanel.jsx` | Tạo mới | Scenario comparison cards |
| `frontend/src/pages/Dashboard.jsx` | Sửa | Tích hợp ScenarioAnalysisPanel, accuracy badge, chart enhancements |
| `frontend/src/hooks/useMarketData.js` | Sửa | Fetch `/api/forecast/accuracy` |
| `.agents/skills/stavian-forecast.md` | Tạo mới | HuggingFace Hub Skill definition |

---

## 7. Thứ tự triển khai

1. **DB + Schema** — Tạo ForecastLog, EnsembleWeights trong schema.py → migrate
2. **AccuracyService** — Viết service, unit test với mock data
3. **ensemble.py** — Đọc weights từ DB
4. **TimesFM quantile** — Bật continuous quantile head, expose P10/P50/P90
5. **simulation.py** — Thêm metadata (trigger_factors, price_change_pct, labels)
6. **forecast.py API** — Log forecasts, endpoint `/accuracy`
7. **Scheduler** — Thêm `job_daily_accuracy_update`
8. **Frontend ScenarioAnalysisPanel** — Component mới
9. **Dashboard.jsx** — Tích hợp panel, accuracy badge, chart legend
10. **HuggingFace Skill file** — .agents/skills/stavian-forecast.md

---

## 8. Edge cases & constraints

- **Không đủ data để rebalance**: Nếu < 7 ngày actual trong window → giữ nguyên weights hiện tại, không rebalance.
- **Model fail**: Nếu TimesFM hoặc XGBoost fail khi log → vẫn log với model còn lại, ghi null cho model fail.
- **Quantile crossing**: TimesFM 2.5 có `fix_quantile_crossing=True` → quantiles đảm bảo monotone.
- **Backward compatibility**: Endpoint `/predict` hiện tại giữ nguyên response shape, chỉ thêm field `metadata` vào từng scenario (additive, không breaking).
- **Cache invalidation**: Sau khi rebalance weights, phải clear `_FORECAST_CACHE` và persistent JSON cache.

---

## 9. Không nằm trong scope

- Fine-tuning TimesFM bằng LoRA/PEFT (quá tốn tài nguyên, không được yêu cầu)
- A/B testing framework cho ensemble approaches
- Export accuracy reports ra PDF/Excel
- Real-time websocket updates cho chart
