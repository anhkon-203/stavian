from sqlalchemy import Column, Integer, String, Float, Date, DateTime, JSON, Boolean
from datetime import datetime
from app.core.database import Base

class PriceData(Base):
    __tablename__ = "price_data"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, unique=True, index=True, nullable=False)
    price_pp = Column(Float, nullable=False)        # Target resin PP
    price_pe = Column(Float, nullable=False)        # Target resin PE
    price_pvc = Column(Float, nullable=False, server_default="0.0")  # Target resin PVC
    price_brent = Column(Float, nullable=False)     # Crude Oil Brent
    price_naphtha = Column(Float, nullable=False)   # Feedstock Naphtha
    freight_index = Column(Float, nullable=False)   # Shipping cost
    usd_vnd = Column(Float, nullable=False)         # Exchange rate VND
    usd_cny = Column(Float, nullable=False)         # Exchange rate CNY
    price_resin_idx = Column(Float, nullable=False) # FRED Plastic resins and materials index (WPU066)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class MarketEvent(Base):
    __tablename__ = "market_events"

    id = Column(Integer, primary_key=True, index=True)
    event_date = Column(Date, index=True, nullable=False)
    commodity = Column(JSON, nullable=False)        # List of affected commodities e.g. ["PP", "ethylene"]
    region = Column(String, nullable=False)         # e.g. "Northeast Asia", "Global"
    event_type = Column(String, nullable=False)     # e.g. "production_run_rate_reduction"
    direction = Column(String, nullable=False)      # "bullish_price", "bearish_price", "neutral"
    severity = Column(Float, nullable=False)        # scale 0 to 1
    confidence = Column(Float, nullable=False)      # scale 0 to 1
    source = Column(String, nullable=False)         # e.g. "ICIS", "Platts"
    summary = Column(String, nullable=False)
    time_impact = Column(String, nullable=False)    # e.g. "1-4 weeks", "immediate"
    source_url = Column(String, nullable=True, index=True)  # URL từ RSS feed để kiểm tra idempotency chính xác

class Document(Base):
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    upload_date = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="pending")      # "pending", "processed", "failed"

class PriceAlert(Base):
    __tablename__ = "price_alerts"

    id = Column(Integer, primary_key=True, index=True)
    commodity = Column(String, nullable=False)        # 'pp', 'pe', 'pvc'
    alert_type = Column(String, nullable=False)       # 'above', 'below', 'change_pct'
    threshold_value = Column(Float, nullable=False)   # giá ngưỡng hoặc % thay đổi
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    label = Column(String, nullable=True)             # tên gợi nhớ do user đặt

class AlertEvent(Base):
    __tablename__ = "alert_events"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(Integer, nullable=False)
    triggered_at = Column(DateTime, default=datetime.utcnow)
    price_at_trigger = Column(Float, nullable=False)
    commodity = Column(String, nullable=False)
    message = Column(String, nullable=False)
    is_read = Column(Boolean, default=False)


class ForecastLog(Base):
    __tablename__ = "forecast_log"

    id              = Column(Integer, primary_key=True, index=True)
    logged_at       = Column(DateTime, default=datetime.utcnow)
    forecast_date   = Column(Date, nullable=False)
    target_date     = Column(Date, nullable=False, index=True)
    commodity       = Column(String(10), nullable=False, index=True)
    predicted_price = Column(Float, nullable=False)
    actual_price    = Column(Float, nullable=True)
    absolute_error  = Column(Float, nullable=True)
    pct_error       = Column(Float, nullable=True)
    horizon_days    = Column(Integer, nullable=False)
    xgb_weight      = Column(Float, nullable=True)
    timesfm_weight  = Column(Float, nullable=True)
    sarima_weight   = Column(Float, nullable=True)


class EnsembleWeights(Base):
    __tablename__ = "ensemble_weights"

    id             = Column(Integer, primary_key=True, index=True)
    updated_at     = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    commodity      = Column(String(10), nullable=False, unique=True, index=True)
    xgb_weight     = Column(Float, nullable=False, default=0.40)
    timesfm_weight = Column(Float, nullable=False, default=0.40)
    sarima_weight  = Column(Float, nullable=False, default=0.20)
    window_days    = Column(Integer, nullable=False, default=30)
    mape_xgb       = Column(Float, nullable=True)
    mape_timesfm   = Column(Float, nullable=True)
    mape_sarima    = Column(Float, nullable=True)
