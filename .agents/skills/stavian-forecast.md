---
name: stavian-forecast
description: Get AI price forecasts for plastic resins (PP/PE/PVC) with bull/bear/base scenarios, ensemble accuracy metrics, and 30-day outlook
version: 1.0.0
author: Stavian Market Intelligence
tags:
  - forecasting
  - commodities
  - plastics
  - vietnam
  - market-intelligence
---

# Stavian Forecast Skill

Get 30-day AI price forecasts for plastic resin commodities (PP, PE, PVC) traded in Vietnam. Returns base, bull, and bear scenario forecasts with trigger factor analysis, ensemble model weights, and accuracy metrics.

## Endpoints

### GET /api/forecast/predict

Get full forecast with scenario analysis for a commodity.

**Parameters:**
- `commodity` (required): `PP` | `PE` | `PVC`
- `lang` (optional, default `vi`): `vi` | `en` — response language

**Response:**
```json
{
  "commodity": "PP",
  "forecast": [
    {"date": "2026-07-11", "base": 1288.5, "bull": 1350.2, "bear": 1210.0, "days_ahead": 1}
  ],
  "scenarios": {
    "base": {
      "scenario": "base",
      "label_vi": "Kịch bản cơ sở",
      "label_en": "Base scenario",
      "color": "#a855f7",
      "trigger_factors": [],
      "price_change_pct_30d": 0.2,
      "forecast": [{"date": "...", "price": 1288.5, "days_ahead": 1}]
    },
    "bull": {
      "scenario": "bull",
      "label_vi": "Kịch bản tích cực (giá tăng)",
      "label_en": "Bullish scenario (price increase)",
      "color": "#22c55e",
      "trigger_factors": [
        {"factor": "Brent", "change_pct": 10, "impact_vi": "Tăng chi phí feedstock Naphtha"},
        {"factor": "Freight", "change_pct": 15, "impact_vi": "Tăng chi phí logistics nhập khẩu"},
        {"factor": "Sentiment", "delta": 0.2, "impact_vi": "Tâm lý thị trường tích cực"}
      ],
      "price_change_pct_30d": 9.1,
      "forecast": [{"date": "...", "price": 1350.2, "days_ahead": 1}]
    },
    "bear": {
      "scenario": "bear",
      "label_vi": "Kịch bản tiêu cực (giá xuống)",
      "label_en": "Bearish scenario (price decline)",
      "color": "#ef4444",
      "trigger_factors": [
        {"factor": "Brent", "change_pct": -10, "impact_vi": "Giảm chi phí feedstock Naphtha"},
        {"factor": "Freight", "change_pct": -15, "impact_vi": "Giảm chi phí logistics nhập khẩu"},
        {"factor": "Sentiment", "delta": -0.2, "impact_vi": "Tâm lý thị trường tiêu cực"}
      ],
      "price_change_pct_30d": -8.3,
      "forecast": [{"date": "...", "price": 1210.0, "days_ahead": 1}]
    }
  },
  "reasoning": "Phân tích dựa trên xu hướng giá dầu Brent, chỉ số cước vận tải, và các yếu tố định tính thị trường...",
  "model_info": {
    "ensemble": ["XGBoost", "TimesFM 2.5", "SARIMA"],
    "weights": {"xgb": 0.40, "timesfm": 0.40, "sarima": 0.20}
  }
}
```

### GET /api/forecast/accuracy

Get ensemble model accuracy metrics and current weights per commodity.

**Response:**
```json
{
  "PP": {
    "current_weights": {"xgb": 0.42, "timesfm": 0.38, "sarima": 0.20},
    "overall_mape": 2.1,
    "data_points": 24,
    "by_horizon": {"1": 1.8, "7": 2.3, "14": 2.8, "30": 3.2},
    "last_updated": null
  },
  "PE": { ... },
  "PVC": { ... }
}
```

## Scenario Color Standard

| Scenario | Vietnamese | Color |
|---|---|---|
| Bear (giá xuống / tiêu cực) | Kịch bản tiêu cực | `#ef4444` (red) |
| Base (cơ sở) | Kịch bản cơ sở | `#a855f7` (purple) |
| Bull (giá tăng / tích cực) | Kịch bản tích cực | `#22c55e` (green) |

## Ensemble Models

The forecast combines three models using inverse-MAPE weighting (auto-updated daily):
- **XGBoost**: Gradient boosting with macroeconomic features (Brent, freight, sentiment)
- **TimesFM 2.5**: Google Research foundation time-series model (HuggingFace)
- **SARIMA**: Statistical seasonal ARIMA for trend/seasonality decomposition

Weights are rebalanced daily at 08:00 VNT based on 30-day rolling MAPE performance.

## Commodities

| Code | Name | Unit |
|---|---|---|
| `PP` | Polypropylene | USD/ton |
| `PE` | Polyethylene (HDPE/LLDPE) | USD/ton |
| `PVC` | Polyvinyl Chloride | USD/ton |

## Usage Example

```python
import httpx

# Get PP forecast in Vietnamese
resp = httpx.get("http://localhost:8000/api/forecast/predict", params={"commodity": "PP", "lang": "vi"})
forecast = resp.json()

# Access bear scenario price change
bear_change = forecast["scenarios"]["bear"]["price_change_pct_30d"]  # e.g. -8.3

# Get accuracy metrics
acc = httpx.get("http://localhost:8000/api/forecast/accuracy").json()
pp_accuracy = 100 - acc["PP"]["overall_mape"]  # e.g. 97.9%
```

## Notes

- Prices are in USD per metric ton (CIF Vietnam)
- Forecasts are updated when new market data arrives (typically daily at 07:00 VNT)
- Ensemble weights are rebalanced daily at 08:00 VNT
- Historical data spans 2+ years with daily granularity
- The `bear` scenario does NOT include weather disruption factor (unlike `bull`)
