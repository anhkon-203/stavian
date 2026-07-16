from sqlalchemy import Column, Integer, String, Float, Date, DateTime, JSON, Boolean
from datetime import datetime, date, timedelta
import random
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy import create_engine
from app.core.database import Base


def init_db(url: str = ":memory:") -> Session:
    """
    Khởi tạo SQLite DB (mặc định :memory:) với schema tối thiểu + seed data
    để các test/integration script có thể chạy độc lập không cần seed trước.

    Returns:
        Session: SQLAlchemy Session bound to engine mới.

    Note:
        - Chỉ import lazily các model ngoài để tránh circular import khi app start.
        - Đảm bảo tất cả schema (schema, sap_schema, freight_schema, tariff_schema)
          đã được import vào Base.metadata trước khi create_all.
    """
    from app.models import sap_schema  # noqa: F401 — đăng ký tables
    from app.models import freight_schema  # noqa: F401
    from app.models import tariff_schema  # noqa: F401
    from app.models import platt_schema  # noqa: F401 — Platt price reports
    from app.models import price_unified  # noqa: F401 — multi-source price_unified + alert_log

    engine = create_engine(
        url,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)

    Session_ = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = Session_()

    _seed_minimal_data(db)

    return db


def _seed_minimal_data(db: Session) -> None:
    """
    Seed data tối thiểu để get_inventory_recommendations, calculate_hot_market_ranking
    trả về > 0 recs. Số lượng nhỏ để test chạy nhanh.
    """
    from app.models.sap_schema import (
        Warehouse,
        Sku,
        InventoryLot,
        CustomerBid,
        SalesOrder,
        FinancingCost,
    )
    from app.models.freight_schema import FreightRoute, FreightRateSnapshot
    from app.models.tariff_schema import Tariff

    # Nếu DB đã có warehouse rồi thì thôi (idempotent)
    if db.query(Warehouse).count() > 0:
        return

    today = date.today()

    warehouses = [
        Warehouse(code="HCM01", name="Kho Ho Chi Minh 01", country="Vietnam", region="Southeast Asia"),
        Warehouse(code="HPH01", name="Kho Hai Phong 01", country="Vietnam", region="Southeast Asia"),
    ]
    db.add_all(warehouses)
    db.flush()

    skus = [
        Sku(sku_code="PP-J340-HOMO", commodity="pp", grade_name="PP Homopolymer Injection J340", description="Test SKU"),
        Sku(sku_code="PE-2426H-LD", commodity="pe", grade_name="LDPE Film 2426H", description="Test SKU"),
    ]
    db.add_all(skus)
    db.flush()

    lots = []
    for wh in warehouses:
        for sku in skus:
            lots.append(
                InventoryLot(
                    lot_number=f"LOT-{wh.code}-{sku.sku_code}",
                    sku_id=sku.id,
                    warehouse_id=wh.id,
                    quantity_tons=500.0,
                    quantity_remaining_tons=350.0,
                    fob_cost_usd_per_ton=900.0,
                    import_date=today - timedelta(days=30),
                    status="active",
                )
            )
    db.add_all(lots)
    db.flush()

    bids = []
    for sku in skus:
        bids.append(
            CustomerBid(
                sku_id=sku.id,
                customer_name=f"Customer-{sku.sku_code}",
                market_country="Philippines",
                bid_price_usd_per_ton=1050.0,
                bid_date=today,
                valid_until=today + timedelta(days=30),
                status="open",
            )
        )
    db.add_all(bids)

    # Sales orders + tariff + freight route cho DDP service
    for sku in skus:
        db.add(
            SalesOrder(
                order_number=f"SO-{sku.sku_code}-01",
                sku_id=sku.id,
                customer_name=f"Customer-{sku.sku_code}",
                market_country="Philippines",
                sale_price_usd_per_ton=1010.0,
                quantity_tons=100.0,
                order_date=today - timedelta(days=10),
                status="confirmed",
            )
        )

    countries = ["Philippines", "Indonesia", "Thailand", "Bangladesh", "China"]
    for wh in warehouses:
        for country in countries:
            db.add(
                FreightRoute(
                    origin_warehouse_code=wh.code,
                    origin_country=wh.country,
                    destination_country=country,
                    is_active=True,
                    multiplier=1.0,
                )
            )

    db.flush()
    # Snapshot cước
    route_id_to_snapshots: dict = {}
    for route in db.query(FreightRoute).all():
        for d in range(5):
            db.add(
                FreightRateSnapshot(
                    route_id=route.id,
                    snapshot_date=today - timedelta(days=d),
                    computed_rate_usd_per_feu=1500.0 + d * 10.0,
                )
            )

    # Tariff cho mỗi commodity + country
    for sku in skus:
        for country in countries:
            db.add(
                Tariff(
                    commodity=sku.commodity,
                    destination_country=country,
                    tariff_pct=0.05,
                )
            )

    db.commit()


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
