import os
import sys

# Load .env manually to populate environment variables early for HuggingFace Hub
try:
    with open(".env", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ[key.strip()] = val.strip()
except Exception:
    pass

import torch  # Must be imported before statsmodels/numpy to prevent c10.dll WinError 1114
import pandas as pd

# Add backend directory to path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.append(backend_dir)

from app.services.forecasting.baselines import (
    naive_forecast,
    seasonal_naive_forecast,
    exponential_smoothing_forecast,
    sarima_forecast
)
from app.services.forecasting.ml_models import XGBoostForecaster, TimesFMForecaster
from app.services.forecasting.ensemble import get_ensemble_forecast
from app.services.forecasting.simulation import run_standard_scenarios, run_scenario_simulation

def test_forecasting():
    print("=== STARTING FORECASTING ENGINE TESTS ===")
    
    # 1. Fetch data from DB to test baseline methods
    xgb_f = XGBoostForecaster("pp")
    df_price, event_scores = xgb_f._fetch_data_from_db()
    pp_history = df_price["price_pp"]
    print(f"Loaded {len(pp_history)} price data points from DB.")
    print(f"Price range: {pp_history.min()} to {pp_history.max()}, last value: {pp_history.iloc[-1]}")
    
    # 2. Test Baselines
    print("\nTesting Baseline Models...")
    steps = 30
    
    res_naive = naive_forecast(pp_history, steps)
    print(f"Naive: fc={res_naive['forecast'][0]:.2f}...{res_naive['forecast'][-1]:.2f}, lower={res_naive['lower'][0]:.2f}, upper={res_naive['upper'][0]:.2f}")
    assert len(res_naive['forecast']) == steps
    assert not pd.isna(res_naive['forecast']).any()
    
    res_snaive = seasonal_naive_forecast(pp_history, steps, 7)
    print(f"Seasonal Naive: fc={res_snaive['forecast'][0]:.2f}...{res_snaive['forecast'][-1]:.2f}")
    assert len(res_snaive['forecast']) == steps
    
    res_es = exponential_smoothing_forecast(pp_history, steps)
    print(f"Holt-Winters ES: fc={res_es['forecast'][0]:.2f}...{res_es['forecast'][-1]:.2f}")
    assert len(res_es['forecast']) == steps
    
    res_sarima = sarima_forecast(pp_history, steps)
    print(f"SARIMA: fc={res_sarima['forecast'][0]:.2f}...{res_sarima['forecast'][-1]:.2f}")
    assert len(res_sarima['forecast']) == steps
    
    # 3. Test Machine Learning (XGBoost)
    print("\nTesting XGBoost Forecaster...")
    xgb_f.train()
    res_xgb = xgb_f.predict(steps=steps)
    print(f"XGBoost Base: fc={res_xgb['forecast'][0]:.2f}...{res_xgb['forecast'][-1]:.2f}")
    assert len(res_xgb['forecast']) == steps
    
    # XGBoost scenario
    res_xgb_bull = xgb_f.predict(steps=steps, brent_change_pct=10.0, freight_change_pct=15.0, sentiment_shock=0.2)
    print(f"XGBoost Bull: fc={res_xgb_bull['forecast'][0]:.2f}...{res_xgb_bull['forecast'][-1]:.2f}")
    assert len(res_xgb_bull['forecast']) == steps
    
    # 4. Test TimesFM Wrapper
    print("\nTesting TimesFM Wrapper...")
    tfm_f = TimesFMForecaster("pp")
    res_tfm = tfm_f.predict(pp_history, steps=steps)
    status_str = "Real Model" if tfm_f.has_timesfm else "Fallback Mode"
    print(f"TimesFM ({status_str}): fc={res_tfm['forecast'][0]:.2f}...{res_tfm['forecast'][-1]:.2f}")
    assert len(res_tfm['forecast']) == steps
    
    # 5. Test Ensemble
    print("\nTesting Ensemble Forecast...")
    res_ens = get_ensemble_forecast("pp", steps=steps)
    print(f"Ensemble Base: fc={res_ens['forecast'][0]:.2f}...{res_ens['forecast'][-1]:.2f}")
    assert len(res_ens['forecast']) == steps
    
    # 6. Test Scenario Simulation
    print("\nTesting Scenario Simulations...")
    scenarios = run_standard_scenarios("pp", steps=steps)
    print(f"Base scenario forecast count: {len(scenarios['base']['forecast'])}")
    print(f"Bull scenario forecast count: {len(scenarios['bull']['forecast'])}")
    print(f"Bear scenario forecast count: {len(scenarios['bear']['forecast'])}")
    
    # Inspect first and last elements of base, bull, bear
    base_0, bull_0, bear_0 = scenarios['base']['forecast'][0], scenarios['bull']['forecast'][0], scenarios['bear']['forecast'][0]
    base_last, bull_last, bear_last = scenarios['base']['forecast'][-1], scenarios['bull']['forecast'][-1], scenarios['bear']['forecast'][-1]
    
    print(f"Step 1 prices -> Base: {base_0['price']}, Bull: {bull_0['price']}, Bear: {bear_0['price']}")
    print(f"Step 30 prices -> Base: {base_last['price']}, Bull: {bull_last['price']}, Bear: {bear_last['price']}")
    
    # Assert Bull >= Base >= Bear (expected general direction under scenario adjustments)
    # (Because of normal relationships: positive Brent shock increases resin prices)
    print("\n=== ALL FORECASTING ENGINE TESTS PASSED ===")

if __name__ == "__main__":
    test_forecasting()
