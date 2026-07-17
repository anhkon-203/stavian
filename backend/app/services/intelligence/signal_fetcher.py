"""
Intelligence Platform v2.0 - Signal Ingestion

Extended signal sources for intelligence platform:
- Commodity prices (EIA, OilPrice, ICIS)
- Freight rates (Freightos, YQN)
- Maritime (AIS data when available)
- Geopolitics (Reuters, AP, Bloomberg)
- Trade policy (WTO, EU Commission)
"""

import os
import sys
import json
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Optional, Tuple
import urllib.request
import xml.etree.ElementTree as ET
import html
import email.utils
import random

# Add backend to path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(backend_dir)

from app.core.database import SessionLocal
from app.models.intelligence_schema import (
    SignalSource,
    RawSignal,
    DEFAULT_HOTSPOTS,
    SOURCE_WEIGHTS,
)
from app.core.config import settings

logger = logging.getLogger(__name__)


# =============================================================================
# SIGNAL SOURCES DEFINITION
# =============================================================================

class SignalSources:
    """Define all available signal sources."""
    
    # Commodity Sources
    COMMODITY_SOURCES = [
        {
            "name": "EIA",
            "display_name": "U.S. Energy Information Administration",
            "category": "commodity",
            "source_type": "api",
            "endpoint": "https://api.eia.gov/v2/",
            "refresh_interval": 1800,  # 30 min
            "reliability_weight": 1.0,
            "is_verified": True,
            "feeds": [
                "https://www.eia.gov/rss/todayinenergy.xml",
                "https://www.eia.gov/petroleum/gasdiesel/includes/gas_diesel_rss.xml",
                "https://www.eia.gov/rss/press_rss.xml",
            ]
        },
        {
            "name": "OilPrice",
            "display_name": "OilPrice.com",
            "category": "commodity",
            "source_type": "rss",
            "endpoint": "https://oilprice.com/rss/main",
            "refresh_interval": 900,  # 15 min
            "reliability_weight": 0.8,
            "is_verified": False,
            "feeds": ["https://oilprice.com/rss/main"]
        },
        {
            "name": "Reuters",
            "display_name": "Reuters News",
            "category": "geopolitics",
            "source_type": "rss",
            "endpoint": "https://feeds.reuters.com/reuters/businessNews",
            "refresh_interval": 900,
            "reliability_weight": 1.0,
            "is_verified": True,
            "feeds": [
                "https://feeds.reuters.com/reuters/businessNews",
                "https://feeds.reuters.com/reuters/companyNews",
                "https://feeds.reuters.com/reuters/marketsNews",
            ]
        },
        {
            "name": "Associated Press",
            "display_name": "Associated Press",
            "category": "news",
            "source_type": "rss",
            "endpoint": "https://rsshub.app/apnews/topics/business",
            "refresh_interval": 900,
            "reliability_weight": 1.0,
            "is_verified": True,
            "feeds": ["https://rsshub.app/apnews/topics/business"]
        },
        {
            "name": "Bloomberg",
            "display_name": "Bloomberg",
            "category": "news",
            "source_type": "rss",
            "endpoint": "https://feeds.bloomberg.com/markets/news.rss",
            "refresh_interval": 900,
            "reliability_weight": 0.95,
            "is_verified": True,
            "feeds": ["https://feeds.bloomberg.com/markets/news.rss"]
        },
        {
            "name": "MarketWatch",
            "display_name": "MarketWatch",
            "category": "news",
            "source_type": "rss",
            "endpoint": "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines",
            "refresh_interval": 900,
            "reliability_weight": 0.85,
            "is_verified": True,
            "feeds": ["https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines"]
        },
        {
            "name": "CNBC",
            "display_name": "CNBC Finance",
            "category": "news",
            "source_type": "rss",
            "endpoint": "https://www.cnbc.com/id/10000664/device/rss/rss.html",
            "refresh_interval": 900,
            "reliability_weight": 0.9,
            "is_verified": True,
            "feeds": ["https://www.cnbc.com/id/10000664/device/rss/rss.html"]
        },
        {
            "name": "Financial Times",
            "display_name": "Financial Times",
            "category": "news",
            "source_type": "rss",
            "endpoint": "https://www.ft.com/markets?format=rss",
            "refresh_interval": 1800,
            "reliability_weight": 0.95,
            "is_verified": True,
            "feeds": ["https://www.ft.com/markets?format=rss"]
        },
        {
            "name": "FreightWaves",
            "display_name": "FreightWaves",
            "category": "freight",
            "source_type": "rss",
            "endpoint": "https://www.freightwaves.com/feed/",
            "refresh_interval": 1800,
            "reliability_weight": 0.85,
            "is_verified": False,
            "feeds": ["https://www.freightwaves.com/feed/"]
        },
        {
            "name": "Lloyd's List",
            "display_name": "Lloyd's List",
            "category": "freight",
            "source_type": "rss",
            "endpoint": "https://lloydslist.com/rss/",
            "refresh_interval": 1800,
            "reliability_weight": 0.85,
            "is_verified": True,
            "feeds": ["https://lloydslist.com/rss/"]
        },
        # Vietnamese Sources
        {
            "name": "CafeF",
            "display_name": "CafeF",
            "category": "news",
            "source_type": "rss",
            "endpoint": "https://cafef.vn",
            "refresh_interval": 900,
            "reliability_weight": 0.75,
            "is_verified": False,
            "feeds": [
                "https://cafef.vn/kinh-te-vi-mo-dau-tu.rss",
                "https://cafef.vn/thi-truong.rss",
                "https://cafef.vn/hang-hoa.rss",
            ]
        },
        {
            "name": "VnExpress",
            "display_name": "VnExpress",
            "category": "news",
            "source_type": "rss",
            "endpoint": "https://vnexpress.net",
            "refresh_interval": 900,
            "reliability_weight": 0.7,
            "is_verified": False,
            "feeds": ["https://vnexpress.net/rss/kinh-doanh.rss"]
        },
        {
            "name": "TuoiTre",
            "display_name": "Tuổi Trẻ",
            "category": "news",
            "source_type": "rss",
            "endpoint": "https://tuoitre.vn",
            "refresh_interval": 900,
            "reliability_weight": 0.7,
            "is_verified": False,
            "feeds": ["https://tuoitre.vn/rss/kinh-te.rss"]
        },
        {
            "name": "VietnamBiz",
            "display_name": "VietnamBiz",
            "category": "news",
            "source_type": "rss",
            "endpoint": "https://vietnambiz.vn",
            "refresh_interval": 900,
            "reliability_weight": 0.75,
            "is_verified": False,
            "feeds": [
                "https://vietnambiz.vn/kinh-doanh.rss",
                "https://vietnambiz.vn/hang-hoa.rss",
            ]
        },
    ]
    
    # Keywords for filtering relevant signals
    KEYWORDS = {
        # English
        "en": [
            # Plastics and resins
            "plastic", "resin", "polyethylene", "polypropylene", "pvc", "petrochemical",
            "ethylene", "propylene", "naphtha", "monomer", "polymer",
            # Feedstock
            "crude", "brent", "oil price", " feedstock",
            # Freight and logistics
            "freight", "shipping", "container", "vessel", "ship", "port", "canal",
            "suez", "panama", "malacca", "hormuz", "red sea", "bab el-mandeb",
            "cargo", "logistics", "supply chain",
            # Trade and tariffs
            "tariff", "quota", "anti-dumping", "duty", "trade war", "import", "export",
            "wto", "asean", "fta", "rcep",
            # Geopolitics
            "sanction", "embargo", "opec", "opec+", "geopolitics", "conflict", "war",
            "iran", "china", "us china", "middle east", "taiwan",
            # Economy
            "inflation", "interest rate", "fed", "gdp", "recession", "dollar", "usd/vnd",
            "exchange rate", "currency",
            # Industry
            "capacity", "plant", "refinery", "cracker", "shutdown", "maintenance",
            "production", "output", "inventory", "stock",
            # ESG
            "recycling", "esg", "carbon", "plastic waste", "biodegradable",
        ],
        # Vietnamese
        "vi": [
            # Nhựa
            "hạt nhựa", "nhựa nguyên sinh", "polyethylene", "polypropylene",
            "dầu thô", "brent", "naphtha", "nguyên liệu",
            # Vận tải
            "cước tàu", "vận chuyển", "biển đỏ", "kênh đào", "cảng",
            "suez", "panama", "malacca", "vận tải biển",
            # Thương mại
            "chống bán phá giá", "thuế nhập khẩu", "xuất khẩu", "nhập khẩu",
            "thương mại", "wto", "fta",
            # Địa chính trị
            "cấm vận", "opec", "trung quốc", "chiến tranh", "xung đột",
            "iran", "trung đông",
            # Kinh tế
            "tỷ giá", "usd/vnd", "lạm phát", "lãi suất", "fed",
            # Công nghiệp
            "công suất", "nhà máy", "sản xuất", "dư cung", "thiếu cung",
        ]
    }
    
    # Location mapping for geotagging
    LOCATION_KEYWORDS = {
        "Red Sea": ["red sea", "bab el-mandeb", "houthis", "yemen", "saudi"],
        "Strait of Malacca": ["malacca", "malaysia", "indonesia", "singapore"],
        "Suez Canal": ["suez", "egypt"],
        "Strait of Hormuz": ["hormuz", "oman", "uae", "iran"],
        "Panama Canal": ["panama"],
        "South China Sea": ["south china sea", "spratly", "paracel", "china sea"],
        "Taiwan Strait": ["taiwan", "taiwan strait"],
        "Mediterranean": ["mediterranean", "greece", "turkey", "syria"],
        "Gulf of Oman": ["gulf of oman", "oman"],
        "Middle East": ["middle east", "gcc", "gulf states", "saudi arabia"],
        "Southeast Asia": ["southeast asia", "sea", "vietnam", "philippines", "indonesia"],
        "East Africa": ["east africa", "kenya", "tanzania", "mozambique"],
    }


# =============================================================================
# SIGNAL FETCHER
# =============================================================================

class SignalFetcher:
    """Fetch signals from various sources."""
    
    def __init__(self, db=None):
        self.db = db
        self.session = None
    
    def _get_session(self):
        """Get HTTP session with retries."""
        if self.session is None:
            self.session = urllib.request.Session()
        return self.session
    
    def _fetch_url(self, url: str, timeout: int = 20) -> Optional[bytes]:
        """Fetch URL with retry logic."""
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/rss+xml, application/xml, text/xml, */*',
        }
        
        for attempt in range(2):
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return resp.read()
            except Exception as e:
                logger.warning(f"[SignalFetcher] Failed to fetch {url}: {e}")
        
        return None
    
    def _parse_rss_feed(self, xml_data: bytes, source_name: str) -> List[Dict]:
        """Parse RSS/Atom feed into signal dicts."""
        try:
            root = ET.fromstring(xml_data)
            items = []
            
            # RSS 2.0
            channel = root.find("channel")
            if channel is not None:
                for item in channel.findall("item"):
                    title = html.unescape(item.findtext("title", ""))
                    link = item.findtext("link", "")
                    description = html.unescape(item.findtext("description", ""))
                    pub_date = item.findtext("pubDate", "")
                    
                    items.append({
                        "title": title,
                        "link": link,
                        "description": description[:500] if description else "",
                        "pub_date": pub_date,
                        "source": source_name
                    })
            else:
                # Atom
                for entry in root.findall("{http://www.w3.org/2005/Atom}entry"):
                    title = html.unescape(entry.findtext("{http://www.w3.org/2005/Atom}title", ""))
                    link_el = entry.find("{http://www.w3.org/2005/Atom}link")
                    link = link_el.attrib.get("href", "") if link_el is not None else ""
                    content = entry.findtext("{http://www.w3.org/2005/Atom}content", "") or \
                              entry.findtext("{http://www.w3.org/2005/Atom}summary", "")
                    pub_date = entry.findtext("{http://www.w3.org/2005/Atom}published", "") or \
                               entry.findtext("{http://www.w3.org/2005/Atom}updated", "")
                    
                    items.append({
                        "title": title,
                        "link": link,
                        "description": html.unescape(content)[:500] if content else "",
                        "pub_date": pub_date,
                        "source": source_name
                    })
            
            return items
        except Exception as e:
            logger.error(f"[SignalFetcher] Failed to parse feed: {e}")
            return []
    
    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Parse various date formats."""
        if not date_str:
            return None
        
        try:
            dt = email.utils.parsedate_to_datetime(date_str)
            return dt
        except Exception:
            pass
        
        try:
            dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            return dt
        except Exception:
            pass
        
        return None
    
    def _is_relevant(self, title: str, description: str) -> bool:
        """Check if article is relevant to plastics market."""
        text = (title + " " + description).lower()
        all_keywords = SignalSources.KEYWORDS["en"] + SignalSources.KEYWORDS["vi"]
        return any(kw in text for kw in all_keywords)
    
    def _detect_location(self, title: str, description: str) -> Optional[str]:
        """Detect location from text."""
        text = (title + " " + description).lower()
        
        for location, keywords in SignalSources.LOCATION_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                return location
        
        return None
    
    def _detect_region(self, location: Optional[str]) -> Optional[str]:
        """Map location to region."""
        if not location:
            return None
        
        region_map = {
            "Red Sea": "Middle East",
            "Strait of Malacca": "Southeast Asia",
            "Suez Canal": "Middle East",
            "Strait of Hormuz": "Middle East",
            "Panama Canal": "Americas",
            "South China Sea": "Southeast Asia",
            "Taiwan Strait": "East Asia",
            "Mediterranean": "Europe",
            "Gulf of Oman": "Middle East",
            "Middle East": "Middle East",
            "Southeast Asia": "Southeast Asia",
            "East Africa": "Africa",
        }
        
        return region_map.get(location)
    
    def _detect_tags(self, title: str, description: str) -> List[str]:
        """Detect tags/categories from text."""
        text = (title + " " + description).lower()
        tags = []
        
        tag_keywords = {
            "freight": ["freight", "shipping", "container", "vessel", "port", "canal", "cargo"],
            "commodity": ["crude", "oil", "brent", "naphtha", "feedstock"],
            "trade": ["tariff", "trade", "import", "export", "quota", "duty"],
            "geopolitics": ["sanction", "war", "conflict", "opec", "geopolitics"],
            "supply": ["supply", "production", "capacity", "plant", "refinery"],
            "demand": ["demand", "consumption", "inventory", "stock"],
            "macro": ["inflation", "interest", "fed", "gdp", "dollar"],
        }
        
        for tag, keywords in tag_keywords.items():
            if any(kw in text for kw in keywords):
                tags.append(tag)
        
        return tags
    
    def fetch_source(self, source_def: Dict) -> List[RawSignal]:
        """Fetch signals from a single source."""
        signals = []
        
        for feed_url in source_def.get("feeds", [source_def.get("endpoint")]):
            try:
                raw_data = self._fetch_url(feed_url)
                if not raw_data:
                    continue
                
                items = self._parse_rss_feed(raw_data, source_def["name"])
                
                for item in items:
                    # Check relevance
                    if not self._is_relevant(item["title"], item["description"]):
                        continue
                    
                    # Detect location
                    location = self._detect_location(item["title"], item["description"])
                    region = self._detect_region(location)
                    tags = self._detect_tags(item["title"], item["description"])
                    
                    # Parse timestamp
                    timestamp = self._parse_date(item["pub_date"])
                    
                    # Create raw signal
                    signal = RawSignal(
                        source_id=0,  # Will be set later
                        signal_type="event",
                        headline=item["title"],
                        content=item["description"],
                        source_url=item["link"],
                        event_timestamp=timestamp,
                        location=location,
                        region=region,
                        tags=tags,
                        matched_keywords=[kw for kw in SignalSources.KEYWORDS["en"] + SignalSources.KEYWORDS["vi"] 
                                        if kw.lower() in (item["title"] + " " + item["description"]).lower()],
                    )
                    signals.append(signal)
                
                logger.info(f"[SignalFetcher] Fetched {len(items)} items from {source_def['name']}")
                
            except Exception as e:
                logger.error(f"[SignalFetcher] Error fetching {feed_url}: {e}")
        
        return signals
    
    def fetch_all_sources(self) -> List[RawSignal]:
        """Fetch signals from all configured sources."""
        all_signals = []
        
        for source_def in SignalSources.COMMODITY_SOURCES:
            signals = self.fetch_source(source_def)
            all_signals.extend(signals)
        
        # Deduplicate by URL
        seen_urls = set()
        unique_signals = []
        for signal in all_signals:
            if signal.source_url and signal.source_url not in seen_urls:
                seen_urls.add(signal.source_url)
                unique_signals.append(signal)
        
        logger.info(f"[SignalFetcher] Total unique signals: {len(unique_signals)}")
        return unique_signals
    
    def save_signals(self, signals: List[RawSignal], db=None) -> int:
        """Save signals to database."""
        db_created = False
        if db is None:
            db = self.db or SessionLocal()
            db_created = True
        
        try:
            saved = 0
            
            for signal in signals:
                # Get or create source
                source_name = signal.source.name if hasattr(signal, 'source') and signal.source else None
                source_def = None
                if source_name:
                    source_def = next(
                        (s for s in SignalSources.COMMODITY_SOURCES if s["name"] == source_name),
                        None
                    )
                
                if not source_def:
                    continue
                
                # Check if already exists
                if signal.source_url:
                    exists = db.query(RawSignal).filter(
                        RawSignal.source_url == signal.source_url
                    ).first()
                    if exists:
                        continue
                
                db.add(signal)
                saved += 1
            
            db.commit()
            logger.info(f"[SignalFetcher] Saved {saved} signals")
            return saved
            
        except Exception as e:
            logger.error(f"[SignalFetcher] Error saving signals: {e}")
            db.rollback()
            return 0
        finally:
            if db_created:
                db.close()


def initialize_sources(db=None) -> int:
    """Initialize signal sources in database."""
    db_created = False
    if db is None:
        db = SessionLocal()
        db_created = True
    
    try:
        saved = 0
        
        for source_def in SignalSources.COMMODITY_SOURCES:
            exists = db.query(SignalSource).filter(
                SignalSource.name == source_def["name"]
            ).first()
            
            if not exists:
                source = SignalSource(
                    name=source_def["name"],
                    display_name=source_def["display_name"],
                    category=source_def["category"],
                    source_type=source_def["source_type"],
                    endpoint=source_def["endpoint"],
                    refresh_interval_seconds=source_def["refresh_interval"],
                    reliability_weight=source_def["reliability_weight"],
                    is_verified=source_def["is_verified"],
                    is_active=True,
                )
                db.add(source)
                saved += 1
        
        db.commit()
        logger.info(f"[SignalSources] Initialized {saved} sources")
        return saved
        
    except Exception as e:
        logger.error(f"[SignalSources] Error initializing sources: {e}")
        db.rollback()
        return 0
    finally:
        if db_created:
            db.close()


def initialize_hotspots(db=None) -> int:
    """Initialize hotspots in database."""
    db_created = False
    if db is None:
        db = SessionLocal()
        db_created = True
    
    try:
        from app.models.intelligence_schema import Hotspot
        
        saved = 0
        
        for hotspot_def in DEFAULT_HOTSPOTS:
            exists = db.query(Hotspot).filter(
                Hotspot.name == hotspot_def["name"]
            ).first()
            
            if not exists:
                hotspot = Hotspot(
                    name=hotspot_def["name"],
                    display_name=hotspot_def["display_name"],
                    location_coords=hotspot_def.get("location_coords"),
                    region=hotspot_def["region"],
                    countries_affected=hotspot_def.get("countries_affected"),
                    hotspot_type=hotspot_def["hotspot_type"],
                    price_impact_path=hotspot_def.get("price_impact_path"),
                    affected_commodities=hotspot_def.get("affected_commodities"),
                    alert_threshold=hotspot_def.get("alert_threshold", 50.0),
                    status="normal",
                    risk_level=0.0,
                    disruption_score=0.0,
                )
                db.add(hotspot)
                saved += 1
        
        db.commit()
        logger.info(f"[Hotspots] Initialized {saved} hotspots")
        return saved
        
    except Exception as e:
        logger.error(f"[Hotspots] Error initializing: {e}")
        db.rollback()
        return 0
    finally:
        if db_created:
            db.close()


def run_signal_ingestion(db=None) -> Dict:
    """
    Run full signal ingestion pipeline.
    Called by scheduler.
    
    Returns:
        Dict with ingestion results
    """
    db_created = False
    if db is None:
        db = SessionLocal()
        db_created = True
    
    try:
        logger.info("[SignalIngestion] Starting signal ingestion pipeline...")
        
        # Initialize sources if needed
        initialize_sources(db)
        initialize_hotspots(db)
        
        # Create source lookup
        sources = {s.name: s for s in db.query(SignalSource).all()}
        
        # Fetch signals
        fetcher = SignalFetcher(db)
        signals = fetcher.fetch_all_sources()
        
        # Assign source IDs
        for signal in signals:
            source_def = next(
                (s for s in SignalSources.COMMODITY_SOURCES if signal.source.name == s["name"]),
                None
            )
            if source_def and source_def["name"] in sources:
                signal.source_id = sources[source_def["name"]].id
                signal.source = sources[source_def["name"]]
        
        # Save signals
        saved = fetcher.save_signals(signals, db)
        
        logger.info(f"[SignalIngestion] Completed: {saved} signals saved")
        
        return {
            "fetched": len(signals),
            "saved": saved,
        }
        
    except Exception as e:
        logger.error(f"[SignalIngestion] Error: {e}", exc_info=True)
        return {"error": str(e)}
    finally:
        if db_created:
            db.close()


async def _fetch_news_async() -> List['RawSignal']:
    """Fetch news from scrapers and convert to RawSignal format."""
    from app.services.external_data.news_scraper import NewsAggregator
    
    aggregator = NewsAggregator()
    news_items = await aggregator.fetch_all()
    
    signals = []
    for item in news_items:
        # Create raw signal with source info
        signal = RawSignal(
            source_id=0,
            signal_type="event",
            headline=item.title,
            content=item.summary,
            source_url=item.url,
            event_timestamp=item.published_at,
            location=item.location,
            region=item.region,
            tags=item.tags,
            relevance_score=0.8,
        )
        # Store source name for later lookup
        signal._source_name = item.source
        signal.raw_data = {
            "source_display": item.source_display,
            "category": item.category,
        }
        signals.append(signal)
    
    return signals


async def run_news_ingestion(db=None) -> Dict:
    """
    Run news ingestion using web scrapers.
    Fetches from Vietnamese (CafeF, VnExpress, VietnamBiz) and 
    International (Reuters, Bloomberg, CNBC) sources.
    
    Returns:
        Dict with ingestion results
    """
    db_created = False
    if db is None:
        db = SessionLocal()
        db_created = True
    
    try:
        logger.info("[NewsIngestion] Starting news ingestion pipeline...")
        
        # Initialize sources
        initialize_sources(db)
        
        # Create source lookup
        sources = {s.name: s for s in db.query(SignalSource).all()}
        
        # Fetch news asynchronously
        signals = await _fetch_news_async()
        
        # Assign source IDs and mark source relationship
        saved = 0
        for signal in signals:
            # Get source name from the raw signal's raw_data or use a lookup
            # The source name is stored in raw_data during creation
            source_name = getattr(signal, '_source_name', None)
            
            # Find matching source in DB
            if source_name and source_name in sources:
                signal.source_id = sources[source_name].id
                signal.source = sources[source_name]
            
            # Check for duplicates
            if signal.source_url:
                exists = db.query(RawSignal).filter(
                    RawSignal.source_url == signal.source_url
                ).first()
                if exists:
                    continue
            
            db.add(signal)
            saved += 1
        
        db.commit()
        logger.info(f"[NewsIngestion] Completed: {saved} news signals saved")
        
        return {
            "fetched": len(signals),
            "saved": saved,
        }
        
    except Exception as e:
        logger.error(f"[NewsIngestion] Error: {e}", exc_info=True)
        if db_created:
            db.rollback()
        return {"error": str(e)}
    finally:
        if db_created:
            db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = run_signal_ingestion()
    print(f"Result: {result}")
