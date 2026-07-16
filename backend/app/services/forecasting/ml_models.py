import logging
import numpy as np
import pandas as pd
import xgboost as xgb
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.schema import PriceData, MarketEvent
from app.services.forecasting.baselines import sarima_forecast
from app.services.forecasting.timesfm_model import TimesFMModelWrapper

logger = logging.getLogger(__name__)

class XGBoostForecaster:
    def __init__(self, commodity: str):
        """
        commodity: 'pp' or 'pe' (case-insensitive)
        """
        self.commodity = commodity.lower()
        self.model = None
        self.feature_names = ["lag_1", "lag_7", "lag_14", "brent", "naphtha", "freight_index", "price_resin_idx", "event_score"]
        
    def _fetch_data_from_db(self, db: Session = None) -> tuple[pd.DataFrame, pd.Series]:
        """
        Fetches price data and market events from DB.
        If database is empty, returns synthetic data for robust operation.
        """
        db_created = False
        if db is None:
            db = SessionLocal()
            db_created = True
        try:
            prices_query = db.query(PriceData).order_by(PriceData.date).all()
            events_query = db.query(MarketEvent).all()
            
            if not prices_query:
                # Generate synthetic data if DB is empty
                return self_generate_synthetic_data()
                
            # Convert PriceData to DataFrame
            price_list = []
            for p in prices_query:
                price_list.append({
                    "date": p.date,
                    "price_pp": p.price_pp,
                    "price_pe": p.price_pe,
                    "price_pvc": p.price_pvc,
                    "brent": p.price_brent,
                    "naphtha": p.price_naphtha,
                    "freight_index": p.freight_index,
                    "price_resin_idx": p.price_resin_idx
                })
            df_price = pd.DataFrame(price_list)
            df_price["date"] = pd.to_datetime(df_price["date"])
            df_price.set_index("date", inplace=True)
            df_price.sort_index(inplace=True)
            
            # Construct Event Scores
            daily_scores = pd.Series(0.0, index=df_price.index)
            for ev in events_query:
                # Check if event affects this commodity
                affected_commodities = ev.commodity
                if isinstance(affected_commodities, list):
                    affected_commodities = [c.lower() for c in affected_commodities]
                elif isinstance(affected_commodities, str):
                    import json
                    try:
                        affected_commodities = [c.lower() for c in json.loads(affected_commodities)]
                    except Exception:
                        affected_commodities = [affected_commodities.lower()]
                else:
                    affected_commodities = []
                
                if self.commodity in affected_commodities or "all" in affected_commodities:
                    ev_date = pd.to_datetime(ev.event_date)
                    if ev_date in daily_scores.index:
                        # Direction multiplier
                        direction_val = 0.0
                        if ev.direction == "bullish_price":
                            direction_val = 1.0
                        elif ev.direction == "bearish_price":
                            direction_val = -1.0
                        
                        score = direction_val * getattr(ev, "severity", 0.5) * getattr(ev, "confidence", 1.0)
                        daily_scores.loc[ev_date] += score
            
            # Compute 7-day rolling average of event scores
            event_score_series = daily_scores.rolling(window=7, min_periods=1).mean().fillna(0.0)
            
            return df_price, event_score_series
            
        finally:
            if db_created:
                db.close()
            
    def prepare_features(self, df_price: pd.DataFrame, event_scores: pd.Series) -> pd.DataFrame:
        """
        Prepares lag features and combines them with exogenous and event score features.
        """
        target_col = f"price_{self.commodity}"
        df = df_price.copy()
        
        # Create target lags
        df["lag_1"] = df[target_col].shift(1)
        df["lag_7"] = df[target_col].shift(7)
        df["lag_14"] = df[target_col].shift(14)
        
        # Add event score
        df["event_score"] = event_scores
        
        # Drop rows with NaNs (due to lagging)
        df.dropna(subset=["lag_1", "lag_7", "lag_14"], inplace=True)
        return df

    def train(self, db: Session = None):
        """
        Trains the XGBoost model.
        """
        df_price, event_scores = self._fetch_data_from_db(db)
        df_features = self.prepare_features(df_price, event_scores)
        
        target_col = f"price_{self.commodity}"
        X = df_features[self.feature_names]
        y = df_features[target_col]
        
        constraints = {name: 1 for name in self.feature_names}
        self.model = xgb.XGBRegressor(
            n_estimators=100,
            learning_rate=0.05,
            max_depth=5,
            random_state=42,
            monotone_constraints=constraints
        )
        self.model.fit(X, y)
        
    def predict(
        self, 
        steps: int = 30, 
        brent_change_pct: float = 0.0, 
        freight_change_pct: float = 0.0,
        sentiment_shock: float = 0.0,
        db: Session = None
    ) -> dict:
        """
        Performs recursive forecasting for `steps` days.
        Applies changes to exogenous variables:
        - brent_change_pct: e.g. 10.0 for +10%
        - freight_change_pct: e.g. -5.0 for -5%
        - sentiment_shock: added to future event scores (e.g. +0.2 for bullish, -0.2 for bearish)
        """
        if self.model is None:
            self.train(db)
            
        df_price, event_scores = self._fetch_data_from_db(db)
        
        # We need the last date of history to start predicting
        last_date = df_price.index[-1]
        target_col = f"price_{self.commodity}"
        
        # Get historical target values to support initial lag creation
        # We need at least the last 14 days of prices
        recent_prices = df_price[target_col].iloc[-15:].tolist()
        
        # Get the last known exogenous variables
        last_brent = float(df_price["brent"].iloc[-1])
        last_naphtha = float(df_price["naphtha"].iloc[-1])
        last_freight = float(df_price["freight_index"].iloc[-1])
        last_resin_idx = float(df_price["price_resin_idx"].iloc[-1])
        
        # Calculate adjusted future exogenous values
        future_brent = last_brent * (1.0 + brent_change_pct / 100.0)
        future_freight = last_freight * (1.0 + freight_change_pct / 100.0)
        # Naphtha scales somewhat with Brent as a fallback rule of thumb
        future_naphtha = last_naphtha * (1.0 + (brent_change_pct * 0.8) / 100.0)
        # Resin Index scales with Brent crude
        future_resin_idx = last_resin_idx * (1.0 + (brent_change_pct * 0.9) / 100.0)
        
        # Event scores: start with the rolling average of the last 7 days, 
        # and as we step forward, past events slide out (replaced by 0 + sentiment_shock).
        recent_daily_event_scores = []
        # Get the daily event scores for the last 7 days of history
        # (We can reconstruct daily event scores from our event_scores series by backward calculation, 
        # or just query them. Let's do a simple decay representation).
        last_event_score = float(event_scores.iloc[-1])
        
        forecast = []
        dates = []
        
        current_date = last_date
        for h in range(1, steps + 1):
            current_date += timedelta(days=1)
            dates.append(current_date)
            
            # Lag values
            lag_1 = recent_prices[-1]
            lag_7 = recent_prices[-7]
            lag_14 = recent_prices[-14]
            
            # Event score calculation for step h.
            # In a rolling window of 7 days, we have:
            # - (7 - h) days from history (if h < 7)
            # - h days from future (having value `sentiment_shock`)
            if h < 7:
                w_hist = (7 - h) / 7.0
                w_fut = h / 7.0
                step_event_score = last_event_score * w_hist + sentiment_shock * w_fut
            else:
                step_event_score = sentiment_shock
                
            # Create feature row
            features = pd.DataFrame([{
                "lag_1": lag_1,
                "lag_7": lag_7,
                "lag_14": lag_14,
                "brent": future_brent,
                "naphtha": future_naphtha,
                "freight_index": future_freight,
                "price_resin_idx": future_resin_idx,
                "event_score": step_event_score
            }], columns=self.feature_names)
            
            # Predict
            pred = float(self.model.predict(features)[0])
            # Ensure price is positive
            pred = max(0.0, pred)
            
            forecast.append(pred)
            recent_prices.append(pred)
            
        forecast = np.array(forecast)
        
        # Standard deviation of training residuals for confidence interval
        df_features = self.prepare_features(df_price, event_scores)
        train_preds = self.model.predict(df_features[self.feature_names])
        residuals = df_features[target_col] - train_preds
        std_resid = residuals.std()
        if pd.isna(std_resid) or std_resid < 1e-4:
            std_resid = df_price[target_col].std() * 0.05
            
        # Confidence interval: width increases with step h
        z_score = 1.96
        lower = []
        upper = []
        for h in range(1, steps + 1):
            margin = z_score * std_resid * np.sqrt(h)
            lower.append(forecast[h - 1] - margin)
            upper.append(forecast[h - 1] + margin)
            
        return {
            "dates": dates,
            "forecast": forecast,
            "lower": np.maximum(0.0, np.array(lower)),
            "upper": np.array(upper)
        }

def self_generate_synthetic_data() -> tuple[pd.DataFrame, pd.Series]:
    """
    Generates synthetic historical data for PP/PE/PVC, Brent, Naphtha, Freight
    from 2023-01-01 to 2026-07-01.
    """
    start_date = datetime(2023, 1, 1)
    end_date = datetime(2026, 7, 1)
    dates = pd.date_range(start=start_date, end=end_date, freq="D")
    n = len(dates)

    # Simple deterministic random walks
    np.random.seed(42)

    # Brent Crude Oil starting at 80
    brent = 80.0 + np.cumsum(np.random.normal(0, 0.5, n))

    # Naphtha starts at 600, highly correlated with Brent
    naphtha = 500.0 + 3.5 * brent + np.cumsum(np.random.normal(0, 3, n))

    # Freight Index starting at 1500
    freight = 1500.0 + np.cumsum(np.random.normal(0, 10, n))

    # PP resin price starting at 1000, correlated with Brent, Naphtha, and Freight
    price_pp = 400.0 + 4.0 * brent + 0.5 * naphtha + 0.05 * freight + np.cumsum(np.random.normal(0, 4, n))

    # PE resin price starting at 1050
    price_pe = 450.0 + 3.8 * brent + 0.6 * naphtha + 0.04 * freight + np.cumsum(np.random.normal(0, 4, n))

    # PVC resin price: Brent * 2.8 + Naphtha * 0.3 + Freight * 0.03 + noise
    price_pvc = 700.0 + 2.8 * brent + 0.3 * naphtha + 0.03 * freight + np.cumsum(np.random.normal(0, 5, n))

    # Synthetic Resin index: Brent * 1.5 + 200 + noise
    price_resin_idx = brent * 1.5 + 200.0 + np.cumsum(np.random.normal(0, 0.5, n))

    df = pd.DataFrame({
        "price_pp": price_pp,
        "price_pe": price_pe,
        "price_pvc": price_pvc,
        "brent": brent,
        "naphtha": naphtha,
        "freight_index": freight,
        "price_resin_idx": price_resin_idx
    }, index=dates)
    df.index.name = "date"

    # Neutral event score for synthetic data
    event_scores = pd.Series(0.0, index=dates)

    return df, event_scores


class TimesFMForecaster:
    def __init__(self, commodity: str):
        self.commodity = commodity.lower()
        self.wrapper = TimesFMModelWrapper()
        self.has_timesfm = self.wrapper.enabled
            
    def predict(self, history: pd.Series, steps: int = 30) -> dict:
        """
        TimesFM projection.
        Falls back to a smart combination of SARIMA + random walk with drift if not enabled.
        """
        if not self.has_timesfm:
            logger.warning("TimesFM model is not active. Falling back to SARIMA forecast.")
            try:
                sarima_res = sarima_forecast(history, steps=steps)
                return {
                    "forecast": sarima_res["forecast"],
                    "lower": sarima_res["lower"],
                    "upper": sarima_res["upper"]
                }
            except Exception as se:
                logger.error(f"SARIMA fallback forecast failed: {se}. Using last value drift.")
                last_val = history.ffill().bfill().values[-1] if len(history) > 0 else 1000.0
                fc = np.linspace(last_val, last_val, steps)
                return {
                    "forecast": fc,
                    "lower": np.maximum(0.0, fc * 0.95),
                    "upper": fc * 1.05
                }

        try:
            logger.info(f"Generating forecast using Google TimesFM for {self.commodity}...")
            fc = self.wrapper.forecast(history, steps)
            # Compute bounds based on historical volatility
            std_resid = history.std() * 0.05
            z_score = 1.96
            lower = []
            upper = []
            for h in range(1, steps + 1):
                margin = z_score * std_resid * np.sqrt(h)
                lower.append(fc[h - 1] - margin)
                upper.append(fc[h - 1] + margin)
            return {
                "forecast": fc,
                "lower": np.maximum(0.0, np.array(lower)),
                "upper": np.array(upper)
            }
        except Exception as e:
            logger.warning(f"TimesFM prediction error: {e}. Falling back to SARIMA forecast.")
            try:
                sarima_res = sarima_forecast(history, steps=steps)
                return {
                    "forecast": sarima_res["forecast"],
                    "lower": sarima_res["lower"],
                    "upper": sarima_res["upper"]
                }
            except Exception as se:
                logger.error(f"SARIMA fallback forecast failed: {se}. Using last value drift.")
                last_val = history.ffill().bfill().values[-1] if len(history) > 0 else 1000.0
                fc = np.linspace(last_val, last_val, steps)
                return {
                    "forecast": fc,
                    "lower": np.maximum(0.0, fc * 0.95),
                    "upper": fc * 1.05
                }
