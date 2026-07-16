"""
Intelligence Platform v2.0 - Signal Models

Models for:
- SignalSource: Nguồn dữ liệu + freshness tracking
- RawSignal: Signal thô chưa xử lý
- CorroboratedEvent: Event đã được xác nhận bởi nhiều nguồn
- Hotspot: Geopolitical hotspot tracking (chokepoints)
- IntelligenceBrief: Daily AI-generated market brief
"""

from sqlalchemy import Column, Integer, String, Float, Date, DateTime, Text, JSON, Boolean, ForeignKey, Index
from sqlalchemy.orm import relationship
from datetime import datetime, date

from app.core.database import Base


class SignalSource(Base):
    """
    Nguồn dữ liệu + freshness tracking.
    Theo dõi health status của mỗi source.
    """
    __tablename__ = "signal_sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)  # "Reuters", "EIA", "YQN"
    display_name = Column(String(200))  # "Reuters News"
    category = Column(String(50), nullable=False)  # "commodity", "freight", "geopolitics", "macro", "news"
    source_type = Column(String(20), nullable=False)  # "rss", "api", "scraper"
    endpoint = Column(String(500), nullable=True)
    
    # Refresh tracking
    last_fetch = Column(DateTime, nullable=True)
    refresh_interval_seconds = Column(Integer, default=900)  # 15 min default
    is_active = Column(Boolean, default=True)
    
    # Health
    health_status = Column(String(20), default="unknown")  # "healthy", "degraded", "down"
    error_message = Column(Text, nullable=True)
    consecutive_failures = Column(Integer, default=0)
    
    # Reliability weights (for corroboration)
    reliability_weight = Column(Float, default=1.0)  # 0.0-1.0
    is_verified = Column(Boolean, default=False)  # Verified news agency
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<SignalSource {self.name} ({self.category})>"


class RawSignal(Base):
    """
    Signal thô chưa xử lý.
    Mỗi bài viết/sự kiện từ source được ghi lại.
    """
    __tablename__ = "raw_signals"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("signal_sources.id"), nullable=False)
    
    # Signal metadata
    signal_type = Column(String(50), nullable=False)  # "price", "event", "disruption", "policy", "alert"
    headline = Column(String(500), nullable=False)
    content = Column(Text, nullable=True)  # Full content or description
    summary = Column(Text, nullable=True)  # AI-generated summary
    
    # Raw data storage
    raw_data = Column(JSON, nullable=True)  # Full payload from source
    
    # Source URL for reference
    source_url = Column(String(1000), nullable=True, index=True)
    
    # Timestamps
    event_timestamp = Column(DateTime, nullable=True)  # When the event happened
    fetched_at = Column(DateTime, default=datetime.utcnow)
    
    # Geolocation
    location = Column(String(200), nullable=True)  # "Red Sea", "Strait of Malacca"
    region = Column(String(100), nullable=True)  # "Middle East", "Southeast Asia"
    country = Column(String(100), nullable=True)
    
    # Tags for categorization
    tags = Column(JSON, nullable=True)  # ["freight", "disruption", "middle-east"]
    
    # Keywords matched
    matched_keywords = Column(JSON, nullable=True)
    
    # Processing status
    processed = Column(Boolean, default=False)
    processed_at = Column(DateTime, nullable=True)
    
    # Signal scores
    relevance_score = Column(Float, nullable=True)  # 0.0-1.0
    sentiment_score = Column(Float, nullable=True)  # -1.0 to 1.0

    # Relationships
    source = relationship("SignalSource", backref="raw_signals")

    __table_args__ = (
        Index("ix_raw_signals_event_timestamp", "event_timestamp"),
        Index("ix_raw_signals_source_processed", "source_id", "processed"),
    )

    def __repr__(self):
        return f"<RawSignal {self.signal_type}: {self.headline[:50]}...>"


class CorroboratedEvent(Base):
    """
    Event đã được xác nhận bởi nhiều nguồn độc lập.
    Core model cho Intelligence Platform.
    """
    __tablename__ = "corroborated_events"

    id = Column(Integer, primary_key=True, index=True)
    
    # Event identification (for deduplication)
    event_hash = Column(String(64), unique=True, nullable=False, index=True)  # SHA256 hash
    headline = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    
    # Timing
    event_date = Column(Date, nullable=False, index=True)
    event_date_end = Column(Date, nullable=True)  # For ongoing events
    
    # Classification
    region = Column(String(100), nullable=True)  # "Middle East", "Southeast Asia", "Global"
    event_type = Column(String(50), nullable=False)  # "disruption", "policy_change", "price_shock", "conflict"
    event_subtype = Column(String(100), nullable=True)  # More specific: "houthi_attack", "sanction"
    
    # Corroboration tracking
    total_sources = Column(Integer, default=0)
    confirming_sources = Column(Integer, default=0)
    source_names = Column(JSON, nullable=True)  # ["Reuters", "FreightWaves"]
    source_ids = Column(JSON, nullable=True)  # [1, 2, 3]
    raw_signal_ids = Column(JSON, nullable=True)  # IDs of raw signals
    confidence = Column(Float, nullable=True)  # confirming/total ratio
    
    # Status
    status = Column(String(20), default="active")  # "active", "escalating", "deescalating", "resolved"
    severity = Column(Float, nullable=False)  # 0.0-1.0
    urgency = Column(String(20), default="normal")  # "normal", "elevated", "critical"
    
    # Impact assessment
    affected_commodities = Column(JSON, nullable=True)  # ["PP", "PE", "all"]
    affected_routes = Column(JSON, nullable=True)  # ["Asia-Europe", "Middle East-Asia"]
    estimated_price_impact_low = Column(Float, nullable=True)  # $ per ton
    estimated_price_impact_high = Column(Float, nullable=True)
    price_impact_direction = Column(String(20), nullable=True)  # "bullish", "bearish", "neutral"
    impact_confidence = Column(Float, nullable=True)
    time_to_market = Column(String(50), nullable=True)  # "immediate", "1-2 weeks", "1 month"
    
    # Source data
    source_urls = Column(JSON, nullable=True)  # All source URLs
    
    # AI Analysis
    causal_mechanism = Column(Text, nullable=True)  # "Tại sao điều này ảnh hưởng giá nhựa"
    market_impact_analysis = Column(Text, nullable=True)
    recommended_actions = Column(JSON, nullable=True)  # ["HOLD inventory", "Monitor freight"]
    alternative_scenarios = Column(JSON, nullable=True)
    
    # Historical precedent
    historical_precedent = Column(JSON, nullable=True)
    
    # Resolution
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime, nullable=True)
    resolution_notes = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    first_seen_at = Column(DateTime, default=datetime.utcnow)
    last_confirmed_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("ix_corroborated_status_date", "status", "event_date"),
        Index("ix_corroborated_severity", "severity"),
    )

    def __repr__(self):
        return f"<CorroboratedEvent {self.event_type}: {self.headline[:50]}...>"


class Hotspot(Base):
    """
    Geopolitical hotspot tracking.
    Track 13 maritime chokepoints + conflict zones.
    """
    __tablename__ = "hotspots"

    id = Column(Integer, primary_key=True, index=True)
    
    # Identification
    name = Column(String(100), unique=True, nullable=False)  # "red_sea", "bab_el_mandeb"
    display_name = Column(String(200), nullable=False)  # "Red Sea / Bab el-Mandeb"
    
    # Geography
    location_coords = Column(JSON, nullable=True)  # {"lat": 15.0, "lng": 42.0}
    region = Column(String(100), nullable=False)  # "Middle East", "Southeast Asia"
    countries_affected = Column(JSON, nullable=True)  # ["Yemen", "Saudi Arabia"]
    
    # Type
    hotspot_type = Column(String(50), nullable=False)  # "chokepoint", "conflict_zone", "sanctioned_country"
    
    # Current status
    status = Column(String(20), default="normal")  # "normal", "elevated", "disrupted", "closed"
    risk_level = Column(Float, default=0.0)  # 0.0-1.0
    risk_level_previous = Column(Float, nullable=True)  # For trend
    
    # Transit data
    transit_change_pct = Column(Float, nullable=True)  # week-over-week change
    last_transit_count = Column(Integer, nullable=True)
    last_transit_date = Column(DateTime, nullable=True)
    avg_transit_daily = Column(Integer, nullable=True)
    baseline_transit = Column(Integer, nullable=True)
    
    # Disruption scoring
    disruption_score = Column(Float, default=0.0)  # 0-100
    active_incidents = Column(Integer, default=0)
    incident_types = Column(JSON, nullable=True)  # ["houthi_attack", "pirate_activity"]
    
    # Price impact
    price_impact_path = Column(String(100), nullable=True)  # "freight_cost", "feedstock_cost"
    estimated_price_impact = Column(Float, nullable=True)  # $ per ton
    affected_commodities = Column(JSON, nullable=True)  # ["all_resins"]
    
    # Current news
    current_headline = Column(Text, nullable=True)
    current_description = Column(Text, nullable=True)
    source_url = Column(String(1000), nullable=True)
    
    # Alert settings
    alert_threshold = Column(Float, default=50.0)  # Disruption score threshold
    is_alert_active = Column(Boolean, default=False)
    alert_triggered_at = Column(DateTime, nullable=True)
    
    # Historical data (for trending)
    historical_risk = Column(JSON, nullable=True)  # Last 30 days
    
    # Timestamps
    last_update = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_hotspots_status", "status"),
        Index("ix_hotspots_risk", "risk_level"),
    )

    def __repr__(self):
        return f"<Hotspot {self.name} ({self.status})>"


class IntelligenceBrief(Base):
    """
    Daily AI-generated market brief.
    Tóm tắt tất cả signals + hotspots + recommendations.
    """
    __tablename__ = "intelligence_briefs"

    id = Column(Integer, primary_key=True, index=True)
    
    # Date and language
    brief_date = Column(Date, nullable=False, index=True)
    language = Column(String(10), nullable=False, default="vi")  # "vi", "en"
    generated_at = Column(DateTime, default=datetime.utcnow)
    
    # Versioning
    version = Column(Integer, default=1)
    is_latest = Column(Boolean, default=True)
    
    # Summary sections
    executive_summary = Column(Text, nullable=False)  # Tóm tắt điều hành
    market_outlook = Column(Text, nullable=True)  # Góc nhìn thị trường
    recommendation = Column(String(20), nullable=True)  # "HOLD", "BUY", "SELL"
    recommendation_confidence = Column(Float, nullable=True)
    recommendation_rationale = Column(Text, nullable=True)
    
    # Signal breakdown
    signals_summary = Column(JSON, nullable=True)  # {"total": 45, "high_priority": 12}
    bullish_signals = Column(JSON, nullable=True)  # List of signal summaries
    bearish_signals = Column(JSON, nullable=True)
    neutral_signals = Column(JSON, nullable=True)
    
    # Top events
    top_events = Column(JSON, nullable=True)  # [{"id": 1, "headline": "...", "severity": 0.8}]
    new_alerts = Column(JSON, nullable=True)
    resolving_alerts = Column(JSON, nullable=True)
    
    # Hotspot summary
    active_hotspots = Column(JSON, nullable=True)  # Hotspot status summary
    hotspot_alerts = Column(JSON, nullable=True)
    
    # Price indicators
    price_indicators = Column(JSON, nullable=True)  # {"brent": 84.5, "naphtha": 620}
    price_indicators_change = Column(JSON, nullable=True)  # {"brent": "+1.2%", "naphtha": "-0.5%"}
    
    # Corroboration stats
    total_signals_processed = Column(Integer, default=0)
    corroborated_events = Column(Integer, default=0)
    corroboration_rate = Column(Float, default=0.0)
    
    # Evidence chain
    evidence_sources = Column(JSON, nullable=True)  # List of source IDs used
    cited_events = Column(JSON, nullable=True)  # Event IDs for citation
    cited_signals = Column(JSON, nullable=True)  # Signal IDs
    
    # Metadata
    data_freshness = Column(String(50), nullable=True)  # "All sources < 1 hour"
    data_gaps = Column(JSON, nullable=True)  # Sources that failed
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_intelligence_brief_date_lang", "brief_date", "language"),
    )

    def __repr__(self):
        return f"<IntelligenceBrief {self.brief_date} ({self.language})>"


# Helper function to create event hash
import hashlib

def create_event_hash(headline: str, event_date: date, region: str = "") -> str:
    """Create unique hash for event deduplication."""
    content = f"{headline}|{event_date}|{region}".lower()
    return hashlib.sha256(content.encode()).hexdigest()


# Default hotspots data
DEFAULT_HOTSPOTS = [
    {
        "name": "red_sea",
        "display_name": "Red Sea / Bab el-Mandeb",
        "location_coords": {"lat": 15.0, "lng": 42.0},
        "region": "Middle East",
        "countries_affected": ["Yemen", "Saudi Arabia", "Eritrea"],
        "hotspot_type": "chokepoint",
        "price_impact_path": "freight_cost",
        "affected_commodities": ["all_resins"],
        "alert_threshold": 50.0,
    },
    {
        "name": "bab_el_mandeb",
        "display_name": "Bab el-Mandeb Strait",
        "location_coords": {"lat": 12.5, "lng": 43.3},
        "region": "Middle East",
        "countries_affected": ["Yemen", "Djibouti"],
        "hotspot_type": "chokepoint",
        "price_impact_path": "freight_cost",
        "affected_commodities": ["all_resins"],
        "alert_threshold": 50.0,
    },
    {
        "name": "suez_canal",
        "display_name": "Suez Canal",
        "location_coords": {"lat": 30.0, "lng": 32.5},
        "region": "Middle East",
        "countries_affected": ["Egypt"],
        "hotspot_type": "chokepoint",
        "price_impact_path": "freight_cost",
        "affected_commodities": ["all_resins"],
        "alert_threshold": 40.0,
    },
    {
        "name": "strait_of_malacca",
        "display_name": "Strait of Malacca",
        "location_coords": {"lat": 2.5, "lng": 102.0},
        "region": "Southeast Asia",
        "countries_affected": ["Indonesia", "Malaysia", "Singapore"],
        "hotspot_type": "chokepoint",
        "price_impact_path": "freight_cost",
        "affected_commodities": ["all_resins"],
        "alert_threshold": 30.0,
    },
    {
        "name": "strait_of_hormuz",
        "display_name": "Strait of Hormuz",
        "location_coords": {"lat": 26.5, "lng": 56.3},
        "region": "Middle East",
        "countries_affected": ["Iran", "Oman", "UAE"],
        "hotspot_type": "chokepoint",
        "price_impact_path": "feedstock_cost",
        "affected_commodities": ["PE", "PP"],
        "alert_threshold": 60.0,
    },
    {
        "name": "panama_canal",
        "display_name": "Panama Canal",
        "location_coords": {"lat": 9.0, "lng": -79.5},
        "region": "Americas",
        "countries_affected": ["Panama"],
        "hotspot_type": "chokepoint",
        "price_impact_path": "freight_cost",
        "affected_commodities": ["all_resins"],
        "alert_threshold": 40.0,
    },
    {
        "name": "south_china_sea",
        "display_name": "South China Sea",
        "location_coords": {"lat": 15.0, "lng": 115.0},
        "region": "Southeast Asia",
        "countries_affected": ["China", "Vietnam", "Philippines"],
        "hotspot_type": "disputed_waters",
        "price_impact_path": "trade_route_risk",
        "affected_commodities": ["all_resins"],
        "alert_threshold": 50.0,
    },
]

# Source reliability weights for corroboration
SOURCE_WEIGHTS = {
    # Verified news agencies (highest weight)
    "Reuters": 1.0,
    "Associated Press": 1.0,
    "Bloomberg": 0.95,
    "Financial Times": 0.95,
    "Wall Street Journal": 0.9,
    "EIA": 1.0,
    "OPEC": 1.0,
    # Commodity-specific
    "ICIS": 0.9,
    "Platts": 0.9,
    "S&P Global": 0.9,
    "FreightWaves": 0.85,
    "Lloyd's List": 0.85,
    "OilPrice": 0.8,
    # Vietnamese
    "CafeF": 0.75,
    "VnExpress": 0.7,
    "TuoiTre": 0.7,
    "VietnamBiz": 0.75,
}

# Event type to price impact mapping
EVENT_IMPACT_MAP = {
    "freight_disruption": {
        "affected_commodities": ["all_resins"],
        "price_impact_range": (10, 40),  # $10-40/ton
        "direction": "bullish",
        "time_to_market": "1-2 weeks",
        "weight": 0.8,
    },
    "feedstock_price_shock": {
        "affected_commodities": ["all_resins"],
        "price_impact_range": (20, 80),
        "direction": "bullish",
        "time_to_market": "immediate",
        "weight": 0.9,
    },
    "trade_policy_change": {
        "affected_commodities": ["PP", "PE"],
        "price_impact_range": (5, 25),
        "direction": "bullish",
        "time_to_market": "2-4 weeks",
        "weight": 0.7,
    },
    "geopolitical_sanction": {
        "affected_commodities": ["PE"],
        "price_impact_range": (15, 50),
        "direction": "bullish",
        "time_to_market": "immediate",
        "weight": 0.85,
    },
    "conflict": {
        "affected_commodities": ["all_resins"],
        "price_impact_range": (5, 30),
        "direction": "bullish",
        "time_to_market": "delayed",
        "weight": 0.6,
    },
    "production_cut": {
        "affected_commodities": ["all_resins"],
        "price_impact_range": (10, 40),
        "direction": "bullish",
        "time_to_market": "1-2 weeks",
        "weight": 0.75,
    },
    "oversupply": {
        "affected_commodities": ["all_resins"],
        "price_impact_range": (-30, -10),
        "direction": "bearish",
        "time_to_market": "immediate",
        "weight": 0.8,
    },
    "demand_shock": {
        "affected_commodities": ["all_resins"],
        "price_impact_range": (-20, -5),
        "direction": "bearish",
        "time_to_market": "1-4 weeks",
        "weight": 0.7,
    },
    "fx_shock": {
        "affected_commodities": ["all_resins"],
        "price_impact_range": (5, 20),
        "direction": "bullish",
        "time_to_market": "immediate",
        "weight": 0.65,
    },
}
