import time
import numpy as np
import pandas as pd
from app.services.forecasting.baselines import sarima_forecast
from app.services.forecasting.ml_models import XGBoostForecaster, TimesFMForecaster
from app.services.forecasting.lgbm_model import LightGBMForecaster
from app.services.forecasting.prophet_model import ProphetForecaster

# In-process forecast cache: key -> (timestamp, result)
_FORECAST_CACHE: dict = {}
_FORECAST_CACHE_TTL = 300  # 5 minutes

def get_ensemble_forecast(
    commodity: str, 
    steps: int = 30, 
    brent_change_pct: float = 0.0, 
    freight_change_pct: float = 0.0,
    sentiment_shock: float = 0.0,
    weights: dict = None,
    db = None
) -> dict:
    """
    Combines forecasts from XGBoost, LightGBM, TimesFM, Prophet, and SARIMA using a weighted average.
    Supports scenario simulations by applying proportional shifts.
    
    weights: dict with keys 'xgb', 'lgbm', 'timesfm', 'prophet', 'sarima'.
             Defaults to {'xgb': 0.25, 'lgbm': 0.25, 'timesfm': 0.25, 'prophet': 0.15, 'sarima': 0.10}.
    """
    if weights is None:
        try:
            from app.services.forecasting.accuracy_service import get_current_weights
            if db is not None:
                weights = get_current_weights(db, commodity)
            else:
                from app.core.database import SessionLocal
                _db = SessionLocal()
                try:
                    weights = get_current_weights(_db, commodity)
                finally:
                    _db.close()
        except Exception as _e:
            import logging as _logging
            _logging.getLogger(__name__).warning(f"Could not load dynamic weights, using defaults: {_e}")
            weights = {"xgb": 0.25, "lgbm": 0.25, "timesfm": 0.25, "prophet": 0.15, "sarima": 0.10}
        
    commodity = commodity.lower()

    # Cache lookup
    _cache_key = (commodity, steps, round(brent_change_pct, 3), round(freight_change_pct, 3), round(sentiment_shock, 4))
    _now = time.time()
    if _cache_key in _FORECAST_CACHE:
        _ts, _cached = _FORECAST_CACHE[_cache_key]
        if _now - _ts < _FORECAST_CACHE_TTL:
            return _cached
    
    # 1. Initialize forecasters
    xgb_forecaster = XGBoostForecaster(commodity)
    lgbm_forecaster = LightGBMForecaster(commodity)
    timesfm_forecaster = TimesFMForecaster(commodity)
    prophet_forecaster = ProphetForecaster(commodity)
    
    # 2. Get historical target series
    df_price, _ = xgb_forecaster._fetch_data_from_db(db)
    target_col = f"price_{commodity}"
    history_series = df_price[target_col]
    
    # 3. Generate base forecasts for all models
    xgb_base_res = xgb_forecaster.predict(steps=steps, db=db)
    xgb_base_fc = xgb_base_res["forecast"]
    
    lgbm_base_res = lgbm_forecaster.predict(steps=steps, db=db)
    lgbm_base_fc = lgbm_base_res["forecast"]
    
    timesfm_base_res = timesfm_forecaster.predict(history_series, steps=steps)
    timesfm_base_fc = timesfm_base_res["forecast"]
    
    prophet_base_res = prophet_forecaster.predict(history_series, steps=steps)
    prophet_base_fc = prophet_base_res["forecast"]
    
    sarima_base_res = sarima_forecast(history_series, steps=steps)
    sarima_base_fc = sarima_base_res["forecast"]
    
    # 4. Generate scenario forecasts
    is_scenario = (brent_change_pct != 0.0) or (freight_change_pct != 0.0) or (sentiment_shock != 0.0)
    
    if is_scenario:
        # XGBoost scenario forecast
        xgb_scen_res = xgb_forecaster.predict(
            steps=steps, 
            brent_change_pct=brent_change_pct, 
            freight_change_pct=freight_change_pct, 
            sentiment_shock=sentiment_shock,
            db=db
        )
        xgb_fc = xgb_scen_res["forecast"]
        xgb_lower = xgb_scen_res["lower"]
        xgb_upper = xgb_scen_res["upper"]
        
        # LightGBM scenario forecast
        lgbm_scen_res = lgbm_forecaster.predict(
            steps=steps,
            brent_change_pct=brent_change_pct,
            freight_change_pct=freight_change_pct,
            sentiment_shock=sentiment_shock,
            db=db
        )
        lgbm_fc = lgbm_scen_res["forecast"]
        lgbm_lower = lgbm_scen_res["lower"]
        lgbm_upper = lgbm_scen_res["upper"]
        
        # Calculate proportional shift ratios from XGBoost scenario / base
        shift_ratios = np.where(xgb_base_fc > 0, xgb_fc / xgb_base_fc, 1.0)
        
        # Apply shift ratios to TimesFM, Prophet and SARIMA forecasts
        timesfm_fc = timesfm_base_fc * shift_ratios
        timesfm_lower = timesfm_base_res["lower"] * shift_ratios
        timesfm_upper = timesfm_base_res["upper"] * shift_ratios
        
        prophet_fc = prophet_base_fc * shift_ratios
        prophet_lower = prophet_base_res["lower"] * shift_ratios
        prophet_upper = prophet_base_res["upper"] * shift_ratios
        
        sarima_fc = sarima_base_fc * shift_ratios
        sarima_lower = sarima_base_res["lower"] * shift_ratios
        sarima_upper = sarima_base_res["upper"] * shift_ratios
    else:
        # Base case
        xgb_fc = xgb_base_fc
        xgb_lower = xgb_base_res["lower"]
        xgb_upper = xgb_base_res["upper"]
        
        lgbm_fc = lgbm_base_fc
        lgbm_lower = lgbm_base_res["lower"]
        lgbm_upper = lgbm_base_res["upper"]
        
        timesfm_fc = timesfm_base_fc
        timesfm_lower = timesfm_base_res["lower"]
        timesfm_upper = timesfm_base_res["upper"]
        
        prophet_fc = prophet_base_fc
        prophet_lower = prophet_base_res["lower"]
        prophet_upper = prophet_base_res["upper"]
        
        sarima_fc = sarima_base_fc
        sarima_lower = sarima_base_res["lower"]
        sarima_upper = sarima_base_res["upper"]
        
    # 5. Compute Weighted Ensemble
    w_xgb = weights.get("xgb", 0.25)
    w_lgb = weights.get("lgbm", 0.25)
    w_tfm = weights.get("timesfm", 0.25)
    w_pro = weights.get("prophet", 0.15)
    w_sar = weights.get("sarima", 0.10)
    
    ensemble_fc = w_xgb * xgb_fc + w_lgb * lgbm_fc + w_tfm * timesfm_fc + w_pro * prophet_fc + w_sar * sarima_fc
    ensemble_lower = w_xgb * xgb_lower + w_lgb * lgbm_lower + w_tfm * timesfm_lower + w_pro * prophet_lower + w_sar * sarima_lower
    ensemble_upper = w_xgb * xgb_upper + w_lgb * lgbm_upper + w_tfm * timesfm_upper + w_pro * prophet_upper + w_sar * sarima_upper
    
    # 6. Prepare dates list
    dates = xgb_base_res["dates"]
    
    _result = {
        "dates": dates,
        "forecast": ensemble_fc,
        "lower": np.maximum(0.0, ensemble_lower),
        "upper": ensemble_upper,
        "components": {
            "xgb": {"forecast": xgb_fc, "lower": xgb_lower, "upper": xgb_upper},
            "lgbm": {"forecast": lgbm_fc, "lower": lgbm_lower, "upper": lgbm_upper},
            "timesfm": {"forecast": timesfm_fc, "lower": timesfm_lower, "upper": timesfm_upper},
            "prophet": {"forecast": prophet_fc, "lower": prophet_lower, "upper": prophet_upper},
            "sarima": {"forecast": sarima_fc, "lower": sarima_lower, "upper": sarima_upper}
        }
    }

    # Store in cache
    _FORECAST_CACHE[_cache_key] = (time.time(), _result)

    return _result
