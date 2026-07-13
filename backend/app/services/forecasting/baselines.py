import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

def calculate_residuals_std(history: pd.Series, residuals: pd.Series) -> float:
    """Helper to calculate standard deviation of residuals, fallback to series std if too small."""
    std = residuals.std()
    if pd.isna(std) or std < 1e-4:
        std = history.std()
    if pd.isna(std) or std < 1e-4:
        std = history.mean() * 0.05 if history.mean() > 0 else 1.0
    return float(std)

def get_confidence_bounds(forecast: np.ndarray, std_resid: float, steps: int, confidence_level: float = 0.95) -> tuple[np.ndarray, np.ndarray]:
    """
    Helper to calculate lower and upper bounds.
    For step h, the variance increases by h under a random walk assumption:
    std(h) = std_resid * sqrt(h)
    """
    z_score = 1.96  # approx 95% confidence
    lower = []
    upper = []
    for h in range(1, steps + 1):
        margin = z_score * std_resid * np.sqrt(h)
        lower.append(forecast[h - 1] - margin)
        upper.append(forecast[h - 1] + margin)
    return np.array(lower), np.array(upper)

def naive_forecast(history: pd.Series, steps: int = 30) -> dict:
    """
    Naive Forecast: projects the last known value forward.
    """
    if len(history) == 0:
        return {"forecast": np.zeros(steps), "lower": np.zeros(steps), "upper": np.zeros(steps)}
    
    last_value = float(history.iloc[-1])
    forecast = np.full(steps, last_value)
    
    # Calculate historical 1-step-ahead residuals
    residuals = history.diff().dropna()
    std_resid = calculate_residuals_std(history, residuals)
    
    lower, upper = get_confidence_bounds(forecast, std_resid, steps)
    return {
        "forecast": forecast,
        "lower": np.maximum(0.0, lower),  # Prices cannot be negative
        "upper": upper
    }

def seasonal_naive_forecast(history: pd.Series, steps: int = 30, seasonal_period: int = 7) -> dict:
    """
    Seasonal Naive Forecast: projects the value from seasonal_period days ago.
    Default seasonal_period is 7 days.
    """
    n = len(history)
    if n < seasonal_period:
        # Fallback to naive forecast if history is too short
        return naive_forecast(history, steps)
    
    # Construct forecast by repeating the last cycle
    last_cycle = history.iloc[-seasonal_period:].values
    forecast = np.array([last_cycle[i % seasonal_period] for i in range(steps)])
    
    # Calculate residuals: history[t] - history[t - seasonal_period]
    residuals = history.diff(seasonal_period).dropna()
    std_resid = calculate_residuals_std(history, residuals)
    
    lower, upper = get_confidence_bounds(forecast, std_resid, steps)
    return {
        "forecast": forecast,
        "lower": np.maximum(0.0, lower),
        "upper": upper
    }

def exponential_smoothing_forecast(history: pd.Series, steps: int = 30) -> dict:
    """
    Exponential Smoothing Forecast: uses Holt-Winters (additive/multiplicative or simple ES fallback).
    """
    # Chỉ sử dụng 90 ngày gần nhất để tăng tốc độ tính toán và tập trung vào xu hướng gần
    if len(history) > 90:
        history = history.iloc[-90:]
        
    n = len(history)
    if n < 5:
        # Fallback to naive forecast if history is too short for fitting
        return naive_forecast(history, steps)
    
    # Fill any NaNs
    history_filled = history.ffill().bfill()
    
    try:
        # Try Holt-Winters Exponential Smoothing with additive trend
        # We check seasonal components. If we have enough data (at least 2 full cycles), we can try seasonality.
        if n >= 14:
            model = ExponentialSmoothing(
                history_filled,
                trend="add",
                seasonal="add",
                seasonal_periods=7,
                initialization_method="estimated"
            )
        else:
            model = ExponentialSmoothing(
                history_filled,
                trend="add",
                seasonal=None,
                initialization_method="estimated"
            )
        
        fit = model.fit()
        forecast = fit.forecast(steps).values
        
        # Calculate residuals std
        residuals = fit.resid
        std_resid = calculate_residuals_std(history_filled, residuals)
        
        lower, upper = get_confidence_bounds(forecast, std_resid, steps)
        
    except Exception:
        # Fallback to simple exponential smoothing or naive
        try:
            model = ExponentialSmoothing(history_filled, trend=None, seasonal=None)
            fit = model.fit()
            forecast = fit.forecast(steps).values
            residuals = fit.resid
            std_resid = calculate_residuals_std(history_filled, residuals)
            lower, upper = get_confidence_bounds(forecast, std_resid, steps)
        except Exception:
            return naive_forecast(history, steps)
            
    return {
        "forecast": forecast,
        "lower": np.maximum(0.0, lower),
        "upper": upper
    }

def sarima_forecast(history: pd.Series, steps: int = 30) -> dict:
    """
    SARIMA Forecast: fits a SARIMAX model.
    """
    # Chỉ sử dụng 90 ngày gần nhất để tăng tốc độ fit mô hình (giảm từ ~15s xuống <0.1s)
    if len(history) > 90:
        history = history.iloc[-90:]
        
    n = len(history)
    if n < 10:
        return naive_forecast(history, steps)
    
    history_filled = history.ffill().bfill()
    
    # Try different configurations, fallback if fail
    # We use a simple SARIMA(1, 1, 1)x(0, 1, 1)_7 or similar.
    # If seasonal is not possible due to size, use ARIMA(1, 1, 1).
    try:
        if n >= 20:
            model = SARIMAX(
                history_filled,
                order=(1, 1, 1),
                seasonal_order=(0, 1, 1, 7),
                enforce_stationarity=False,
                enforce_invertibility=False
            )
        else:
            model = SARIMAX(
                history_filled,
                order=(1, 1, 1),
                enforce_stationarity=False,
                enforce_invertibility=False
            )
        
        fit = model.fit(disp=False, maxiter=50, method='lbfgs')
        forecast_res = fit.get_forecast(steps)
        forecast = forecast_res.predicted_mean.values
        
        # Get confidence intervals from statsmodels
        conf_int = forecast_res.conf_int(alpha=0.05)
        lower = conf_int.iloc[:, 0].values
        upper = conf_int.iloc[:, 1].values
        
    except Exception:
        # Fallback to Holt-Winters or naive if SARIMA fails
        return exponential_smoothing_forecast(history, steps)
        
    return {
        "forecast": forecast,
        "lower": np.maximum(0.0, lower),
        "upper": upper
    }
