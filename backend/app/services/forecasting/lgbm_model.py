from sqlalchemy.orm import Session
import logging
import numpy as np
import pandas as pd
import lightgbm as lgb
from datetime import datetime, timedelta
from app.core.database import SessionLocal
from app.models.schema import PriceData, MarketEvent
from app.services.forecasting.ml_models import self_generate_synthetic_data

logger = logging.getLogger(__name__)

class LightGBMForecaster:
    def __init__(self, commodity: str):
        """
        commodity: 'pp' or 'pe' or 'pvc' (case-insensitive)
        """
        self.commodity = commodity.lower()
        self.model = None
        self.feature_names = ["lag_1", "lag_7", "lag_14", "brent", "naphtha", "freight_index", "price_resin_idx", "event_score"]
        
    def _fetch_data_from_db(self, db: Session = None) -> tuple[pd.DataFrame, pd.Series]:
        """
        Fetches price data and market events from DB.
        Falls back to synthetic data if DB is empty.
        """
        db_created = False
        if db is None:
            db = SessionLocal()
            db_created = True
        try:
            prices_query = db.query(PriceData).order_by(PriceData.date).all()
            events_query = db.query(MarketEvent).all()
            
            if not prices_query:
                return self_generate_synthetic_data()
                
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
            
            # Event Scores
            daily_scores = pd.Series(0.0, index=df_price.index)
            for ev in events_query:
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
                        direction_val = 0.0
                        if ev.direction == "bullish_price":
                            direction_val = 1.0
                        elif ev.direction == "bearish_price":
                            direction_val = -1.0
                        
                        score = direction_val * getattr(ev, "severity", 0.5) * getattr(ev, "confidence", 1.0)
                        daily_scores.loc[ev_date] += score
            
            event_score_series = daily_scores.rolling(window=7, min_periods=1).mean().fillna(0.0)
            return df_price, event_score_series
            
        finally:
            if db_created:
                db.close()
            
    def prepare_features(self, df_price: pd.DataFrame, event_scores: pd.Series) -> pd.DataFrame:
        target_col = f"price_{self.commodity}"
        df = df_price.copy()
        
        df["lag_1"] = df[target_col].shift(1)
        df["lag_7"] = df[target_col].shift(7)
        df["lag_14"] = df[target_col].shift(14)
        df["event_score"] = event_scores
        
        df.dropna(subset=["lag_1", "lag_7", "lag_14"], inplace=True)
        return df

    def train(self, db: Session = None):
        """
        Trains the LightGBM model.
        """
        df_price, event_scores = self._fetch_data_from_db(db)
        df_features = self.prepare_features(df_price, event_scores)
        
        target_col = f"price_{self.commodity}"
        X = df_features[self.feature_names]
        y = df_features[target_col]
        
        # Cấu hình LightGBM Regressor siêu tốc với monotonic constraints
        constraints = [1 if name in ["lag_1", "lag_7", "lag_14"] else 0 for name in self.feature_names]
        self.model = lgb.LGBMRegressor(
            n_estimators=80,
            learning_rate=0.05,
            max_depth=4,
            random_state=42,
            monotone_constraints=constraints,
            verbose=-1
        )
        self.model.fit(X, y)
        logger.info(f"LightGBM model trained successfully for {self.commodity}.")
        
    def predict(
        self, 
        steps: int = 30, 
        brent_change_pct: float = 0.0, 
        freight_change_pct: float = 0.0,
        sentiment_shock: float = 0.0,
        db: Session = None
    ) -> dict:
        if self.model is None:
            self.train(db)
            
        df_price, event_scores = self._fetch_data_from_db(db)
        last_date = df_price.index[-1]
        target_col = f"price_{self.commodity}"
        
        recent_prices = df_price[target_col].iloc[-15:].tolist()
        
        last_brent = float(df_price["brent"].iloc[-1])
        last_naphtha = float(df_price["naphtha"].iloc[-1])
        last_freight = float(df_price["freight_index"].iloc[-1])
        last_resin_idx = float(df_price["price_resin_idx"].iloc[-1])
        
        future_brent = last_brent * (1.0 + brent_change_pct / 100.0)
        future_freight = last_freight * (1.0 + freight_change_pct / 100.0)
        future_naphtha = last_naphtha * (1.0 + (brent_change_pct * 0.8) / 100.0)
        future_resin_idx = last_resin_idx * (1.0 + (brent_change_pct * 0.9) / 100.0)
        
        last_event_score = float(event_scores.iloc[-1])
        
        forecast = []
        dates = []
        
        current_date = last_date
        for h in range(1, steps + 1):
            current_date += timedelta(days=1)
            dates.append(current_date)
            
            lag_1 = recent_prices[-1]
            lag_7 = recent_prices[-7]
            lag_14 = recent_prices[-14]
            
            if h < 7:
                w_hist = (7 - h) / 7.0
                w_fut = h / 7.0
                step_event_score = last_event_score * w_hist + sentiment_shock * w_fut
            else:
                step_event_score = sentiment_shock
                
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
            
            pred = float(self.model.predict(features)[0])
            pred = max(0.0, pred)
            
            forecast.append(pred)
            recent_prices.append(pred)
            
        forecast = np.array(forecast)
        
        # Residuals standard deviation for confidence intervals
        df_features = self.prepare_features(df_price, event_scores)
        train_preds = self.model.predict(df_features[self.feature_names])
        residuals = df_features[target_col] - train_preds
        std_resid = residuals.std()
        if pd.isna(std_resid) or std_resid < 1e-4:
            std_resid = df_price[target_col].std() * 0.05
            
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
