import logging
import os
import json
import time
import concurrent.futures
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from app.core.config import settings
from app.services.forecasting.simulation import (
    run_standard_scenarios,
    run_scenario_simulation,
    generate_scenario_reasoning,
    format_forecast_points
)
from app.services.forecasting.ml_models import XGBoostForecaster

logger = logging.getLogger(__name__)
router = APIRouter()

CACHE_FILE = os.path.join(settings.BASE_DIR, "forecast_cache.json")
CACHE_TTL = 12 * 3600  # 12 hours in seconds (limit to 2 times a day)

def load_persistent_cache() -> dict:
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to read persistent forecast cache: {e}")
    return {}

def save_persistent_cache(cache_data: dict):
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning(f"Failed to write persistent forecast cache: {e}")

def get_cached_predict(commodity: str, lang: str) -> Optional[dict]:
    cache = load_persistent_cache()
    key = f"{commodity}:{lang}"
    if key in cache:
        entry = cache[key]
        cached_time = entry.get("timestamp", 0)
        # Check if cache is still fresh
        if time.time() - cached_time < CACHE_TTL:
            return entry.get("data")
    return None

def set_cached_predict(commodity: str, lang: str, data: dict):
    cache = load_persistent_cache()
    key = f"{commodity}:{lang}"
    cache[key] = {
        "timestamp": time.time(),
        "data": data
    }
    save_persistent_cache(cache)

def clear_predict_cache():
    if os.path.exists(CACHE_FILE):
        try:
            os.remove(CACHE_FILE)
            logger.info("Persistent forecast cache file deleted.")
        except Exception as e:
            logger.warning(f"Failed to delete persistent forecast cache: {e}")
    try:
        from app.services.forecasting.ensemble import clear_ensemble_persistent_cache
        clear_ensemble_persistent_cache()
        logger.info("Persistent ensemble forecast cache file deleted.")
    except Exception as e:
        logger.warning(f"Failed to delete persistent ensemble forecast cache: {e}")
    try:
        from app.services.forecasting.timesfm_model import TimesFMModelWrapper
        TimesFMModelWrapper().clear_cache()
    except Exception as e:
        logger.warning(f"Failed to clear TimesFM wrapper cache: {e}")

class SimulationRequest(BaseModel):
    commodity: str = Field(default="pp", description="Commodity resin code, e.g. 'pp' or 'pe'")
    brent_change_pct: float = Field(default=0.0, description="Percentage change in Brent Crude Price (e.g. 10.0 for +10%)")
    freight_change_pct: float = Field(default=0.0, description="Percentage change in Freight Index (e.g. -5.0 for -5%)")
    sentiment_shock: float = Field(default=0.0, description="Sentiment/event score shock (e.g. 0.2 for bullish, -0.2 for bearish)")
    weather_shock: float = Field(default=0.0, description="Typhoon/weather disruption percentage (e.g. 15.0 for +15% disruption)")
    steps: int = Field(default=7, ge=1, le=90, description="Number of days to forecast (1 to 90)")
    lang: str = Field(default="vi", description="Language of generated explanation: 'vi' or 'en'")

class ForecastResponse(BaseModel):
    commodity: str
    historical: list[dict]
    forecast: dict
    reasoning: dict[str, str]

class SimulationResponse(BaseModel):
    commodity: str
    brent_change_pct: float
    freight_change_pct: float
    sentiment_shock: float
    weather_shock: float
    forecast: list[dict]
    reasoning: str

def compute_forecast_and_reasoning(commodity: str, lang: str) -> ForecastResponse:
    # 1. Fetch historical prices (last 15 days)
    xgb_forecaster = XGBoostForecaster(commodity)
    df_price, _ = xgb_forecaster._fetch_data_from_db()
    recent_df = df_price.tail(15)
    
    historical_points = []
    target_col = f"price_{commodity}"
    for idx, row in recent_df.iterrows():
        historical_points.append({
            "date": idx.strftime("%Y-%m-%d"),
            "price": round(float(row[target_col]), 2)
        })
        
    # 2. Run standard scenarios (Base, Bull, Bear) - 30 days
    scenarios = run_standard_scenarios(commodity, steps=30)

    # Log forecast for accuracy tracking
    try:
        from app.services.forecasting.accuracy_service import log_forecast, get_current_weights
        from app.core.database import SessionLocal as _SessionLocal
        from datetime import date as _date
        _db = _SessionLocal()
        try:
            _weights = get_current_weights(_db, commodity.upper())
            # Log base scenario forecasts for horizons 1, 7, 14, 30
            _base_points = scenarios.get("base", {}).get("forecast", []) if isinstance(scenarios.get("base"), dict) else []
            _horizon_map = {1: None, 7: None, 14: None, 30: None}
            for pt in _base_points:
                d = pt.get("days_ahead") or pt.get("horizon")
                p = pt.get("price")
                if d in _horizon_map and p:
                    _horizon_map[d] = p
            _predictions = [(h, p) for h, p in _horizon_map.items() if p is not None]
            if _predictions:
                log_forecast(_db, commodity.upper(), _date.today(), _predictions, _weights)
        finally:
            _db.close()
    except Exception as _log_err:
        import logging as _log
        _log.getLogger(__name__).warning(f"Could not log forecast: {_log_err}")

    # 3. Generate reasoning text for each scenario in parallel (using precomputed forecasts)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        # scenarios[key] là enriched dict sau Task 4 — cần lấy ["forecast"] để truyền vào precomputed_forecast
        def _get_fc(s): return s["forecast"] if isinstance(s, dict) and "forecast" in s else s
        future_base = executor.submit(generate_scenario_reasoning, commodity, 0.0, 0.0, 0.0, 0.0, lang, _get_fc(scenarios["base"]))
        future_bull = executor.submit(generate_scenario_reasoning, commodity, 10.0, 15.0, 0.2, 10.0, lang, _get_fc(scenarios["bull"]))
        future_bear = executor.submit(generate_scenario_reasoning, commodity, -10.0, -15.0, -0.2, -10.0, lang, _get_fc(scenarios["bear"]))
        
        base_reasoning = future_base.result()
        bull_reasoning = future_bull.result()
        bear_reasoning = future_bear.result()
        
    return ForecastResponse(
        commodity=commodity,
        historical=historical_points,
        forecast=scenarios,
        reasoning={
            "base": base_reasoning,
            "bull": bull_reasoning,
            "bear": bear_reasoning
        }
    )

def warm_predict_cache_for_all():
    """
    Precomputes standard forecasts and reasoning texts for all commodities and languages.
    Only computes if cache is expired or missing.
    """
    logger.info("[WarmCache] Pre-computing predict responses for all commodities and languages...")
    commodities = ["pp", "pe", "pvc"]
    langs = ["vi", "en"]
    
    def warm_single(commodity, lang):
        try:
            cached_res = get_cached_predict(commodity, lang)
            if cached_res is None:
                logger.info(f"[WarmCache] Cache miss/expired for {commodity.upper()} ({lang}). Computing...")
                res = compute_forecast_and_reasoning(commodity, lang)
                set_cached_predict(commodity, lang, res.model_dump())
                logger.info(f"[WarmCache] Successfully pre-computed forecast for {commodity.upper()} ({lang})")
            else:
                logger.info(f"[WarmCache] Cache is fresh for {commodity.upper()} ({lang}), skipping.")
        except Exception as e:
            logger.error(f"[WarmCache] Failed to pre-compute forecast for {commodity.upper()} ({lang}): {e}", exc_info=True)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        futures = [executor.submit(warm_single, c, l) for c in commodities for l in langs]
        concurrent.futures.wait(futures)

@router.get("/predict", response_model=ForecastResponse)
def get_predict(
    commodity: str = Query(default="pp", regex="^(pp|pe|pvc|PP|PE|PVC)$", description="Resin commodity type: 'pp', 'pe', or 'pvc'"),
    lang: str = Query(default="vi", description="Explanation language: 'vi' or 'en'")
):
    """
    Returns the 15-day historical prices and 30-day forecasts for three standard scenarios:
    - **base**: Default forecast
    - **bull**: Bullish forecast (+10% Brent, +15% Freight, positive sentiment +0.2, weather +10%)
    - **bear**: Bearish forecast (-10% Brent, -15% Freight, negative sentiment -0.2, weather -10%)
    Includes professional reasoning texts in Vietnamese or English.
    """
    commodity_lower = commodity.lower()
    
    cached_res = get_cached_predict(commodity_lower, lang)
    if cached_res:
        logger.info(f"Persistent cache hit for {commodity_lower} ({lang})")
        return ForecastResponse(**cached_res)
        
    logger.info(f"Persistent cache miss for {commodity_lower} ({lang}). Computing on demand...")
    try:
        res = compute_forecast_and_reasoning(commodity_lower, lang)
        set_cached_predict(commodity_lower, lang, res.model_dump())
        return res
    except Exception as e:
        logger.error(f"Forecasting engine failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Forecasting engine failed: {str(e)}")


from app.services.forecasting.ensemble import get_ensemble_forecast

@router.post("/simulate", response_model=SimulationResponse)
def post_simulate(request: SimulationRequest):
    """
    Simulates a 30-day forecast for the given commodity under custom scenario adjustments.
    Allows testing 'what-if' assumptions on:
    - Brent Crude price changes
    - Shipping freight index changes
    - Geopolitical/sentiment shocks
    - Weather / Typhoon disruptions
    """
    commodity_lower = request.commodity.lower()
    if commodity_lower not in ["pp", "pe", "pvc"]:
        raise HTTPException(status_code=400, detail="Commodity must be 'pp', 'pe', or 'pvc'")
        
    try:
        # Tính toán weather-adjusted inputs (cùng logic với run_scenario_simulation)
        adjusted_freight_pct = request.freight_change_pct + (request.weather_shock * 1.2)
        adjusted_sentiment = request.sentiment_shock + (request.weather_shock / 100.0) * 0.4

        # Chạy ensemble MỘT LẦN DUY NHẤT, dùng chung cho cả forecast list và reasoning text
        ensemble_res = get_ensemble_forecast(
            commodity=commodity_lower,
            steps=request.steps,
            brent_change_pct=request.brent_change_pct,
            freight_change_pct=adjusted_freight_pct,
            sentiment_shock=adjusted_sentiment
        )

        # Format forecast points
        simulated_forecast = format_forecast_points(
            dates=ensemble_res["dates"],
            forecast=ensemble_res["forecast"],
            lower=ensemble_res["lower"],
            upper=ensemble_res["upper"]
        )

        # Generate reasoning, tái dùng fc_prices đã có — KHÔNG gọi ensemble thêm lần nữa
        reasoning = generate_scenario_reasoning(
            commodity=commodity_lower,
            brent=request.brent_change_pct,
            freight=request.freight_change_pct,
            sentiment=request.sentiment_shock,
            weather=request.weather_shock,
            lang=request.lang,
            precomputed_forecast=ensemble_res["forecast"]
        )
        
        return SimulationResponse(
            commodity=commodity_lower,
            brent_change_pct=request.brent_change_pct,
            freight_change_pct=request.freight_change_pct,
            sentiment_shock=request.sentiment_shock,
            weather_shock=request.weather_shock,
            forecast=simulated_forecast,
            reasoning=reasoning
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Simulation failed: {str(e)}")


@router.post("/cache/clear")
def clear_all_caches():
    """Xóa tất cả forecast caches: persistent JSON, in-memory ensemble, TimesFM."""
    try:
        from app.services.forecasting.ensemble import _FORECAST_CACHE
        _FORECAST_CACHE.clear()
        clear_predict_cache()
        logger.info("[CacheClear] All forecast caches cleared successfully.")
        return {"status": "cleared", "message": "All forecast caches cleared"}
    except Exception as e:
        logger.error(f"[CacheClear] Failed to clear caches: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to clear caches: {str(e)}")


@router.get("/accuracy")
def get_accuracy_report():
    """Return ensemble accuracy metrics and current weights per commodity."""
    from app.services.forecasting.accuracy_service import get_current_weights, compute_accuracy_metrics
    from app.core.database import SessionLocal
    result = {}
    commodities = ["PP", "PE", "PVC"]
    db = SessionLocal()
    try:
        for comm in commodities:
            weights = get_current_weights(db, comm)
            metrics = compute_accuracy_metrics(db, comm, window_days=30)
            result[comm] = {
                "current_weights": weights,
                "overall_mape": metrics.get("overall_mape"),
                "data_points": metrics.get("data_points", 0),
                "by_horizon": metrics.get("by_horizon", {}),
                "last_updated": None,
            }
    finally:
        db.close()
    return result
