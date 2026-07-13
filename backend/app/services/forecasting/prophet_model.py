import logging
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class ProphetForecaster:
    def __init__(self, commodity: str):
        self.commodity = commodity.lower()
        self.model = None
        self.has_prophet = False
        self._check_library()

    def _check_library(self):
        try:
            from prophet import Prophet
            self.has_prophet = True
        except ImportError:
            logger.warning("[ProphetForecaster] prophet library not installed. Falling back to auto-ARIMA/SARIMAX.")
            self.has_prophet = False

    def predict(self, history: pd.Series, steps: int = 30) -> dict:
        """
        Dự báo sử dụng Facebook Prophet.
        Nếu thư viện chưa sẵn sàng, fallback về auto-ARIMA (pmdarima) hoặc Exponential Smoothing.
        """
        if not self.has_prophet:
            return self._predict_fallback(history, steps)

        try:
            from prophet import Prophet
            
            # Chuẩn bị DataFrame cho Prophet: ds (date) và y (value)
            df = pd.DataFrame({
                'ds': history.index,
                'y': history.values
            })
            
            # Reset index để ds là cột
            df['ds'] = pd.to_datetime(df['ds'])
            
            # Huấn luyện mô hình Prophet (không in log)
            logging.getLogger('prophet').setLevel(logging.WARNING)
            m = Prophet(
                daily_seasonality=False,
                weekly_seasonality=True,
                yearly_seasonality=True,
                uncertainty_samples=100
            )
            m.fit(df)
            
            # Tạo khung thời gian tương lai
            future = m.make_future_dataframe(periods=steps, freq='D', include_history=False)
            forecast = m.predict(future)
            
            # Trích xuất kết quả
            fc = forecast['yhat'].values
            lower = forecast['yhat_lower'].values
            upper = forecast['yhat_upper'].values
            
            return {
                "forecast": fc,
                "lower": np.maximum(0.0, lower),
                "upper": upper
            }
        except Exception as e:
            logger.error(f"[ProphetForecaster] Prophet forecast failed: {e}. Falling back to ARIMA...")
            return self._predict_fallback(history, steps)

    def _predict_fallback(self, history: pd.Series, steps: int = 30) -> dict:
        """Fallback sang auto_arima (pmdarima) hoặc Holt-Winters."""
        try:
            import pmdarima as pm
            # Lấy tối đa 120 điểm dữ liệu gần nhất và tắt seasonal grid search để tăng tốc độ huấn luyện gấp 10 lần
            train_data = history.iloc[-120:] if len(history) > 120 else history
            model = pm.auto_arima(
                train_data,
                seasonal=False,
                error_action='ignore',
                suppress_warnings=True,
                stepwise=True
            )
            fc, conf_int = model.predict(n_periods=steps, return_conf_int=True, alpha=0.05)
            return {
                "forecast": fc.values,
                "lower": np.maximum(0.0, conf_int[:, 0]),
                "upper": conf_int[:, 1]
            }
        except Exception as e:
            logger.warning(f"[ProphetForecaster] pmdarima fallback failed: {e}. Using Exponential Smoothing.")
            # Holt-Winters fallback từ statsmodels
            from app.services.forecasting.baselines import exponential_smoothing_forecast
            return exponential_smoothing_forecast(history, steps)
