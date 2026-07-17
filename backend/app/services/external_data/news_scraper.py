"""
news_scraper.py
---------------
Web scraper for news sources:
- Vietnamese: CafeF, VnExpress, VnTrading, Vietnambiz
- International: Reuters, Bloomberg, CNBC

Integrates with SignalFetcher to populate raw_signals table.
"""

from __future__ import annotations

import asyncio
import html
import logging
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

# Add backend to path
BACKEND_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(BACKEND_ROOT))

logger = logging.getLogger(__name__)


@dataclass
class NewsItem:
    """Normalized news item from any source."""
    title: str
    url: str
    source: str
    source_display: str
    published_at: Optional[datetime]
    summary: str
    category: str
    region: Optional[str] = None
    location: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    raw_data: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# Vietnamese News Sources
# ============================================================================

class CafeFScraper:
    """Scraper for CafeF.vn - Vietnamese financial news."""
    
    BASE_URL = "https://cafef.vn"
    # Updated RSS URLs (older ones return 404)
    RSS_URLS = [
        "https://cafef.vn/kinh-te-vi-mo-dau-tu.rss",
        "https://cafef.vn/thi-truong-chung-khoan.rss",
        "https://cafef.vn/thi-truong.rss",
    ]
    
    SOURCE_NAME = "CafeF"
    SOURCE_DISPLAY = "CafeF.vn"
    
    CATEGORIES = {
        "kinh-te": "macro",
        "thi-truong": "market",
        "hang-hoa": "commodity",
    }
    
    async def fetch(self, client: httpx.AsyncClient) -> List[NewsItem]:
        items = []
        for rss_url in self.RSS_URLS:
            try:
                resp = await client.get(rss_url, timeout=15.0, follow_redirects=True)
                resp.raise_for_status()
                items.extend(self._parse_rss(resp.text))
            except Exception as e:
                logger.warning(f"[CafeF] Failed to fetch {rss_url}: {e}")
        return items
    
    def _parse_rss(self, xml_text: str) -> List[NewsItem]:
        import xml.etree.ElementTree as ET
        items = []
        try:
            root = ET.fromstring(xml_text)
            channel = root.find("channel")
            if channel is None:
                return items
            
            for item in channel.findall("item"):
                title = html.unescape(item.findtext("title", "") or "")
                link = item.findtext("link", "") or ""
                description = html.unescape(item.findtext("description", "") or "")
                pub_date = item.findtext("pubDate", "") or ""
                
                # Parse date
                published_at = None
                try:
                    from email.utils import parsedate_to_datetime
                    published_at = parsedate_to_datetime(pub_date)
                except Exception:
                    pass
                
                # Clean summary
                summary = re.sub(r'<[^>]+>', '', description)[:500]
                summary = html.unescape(summary).strip()
                
                # Detect location
                location = self._detect_location(title + " " + summary)
                region = self._detect_region(location)
                tags = self._detect_tags(title + " " + summary)
                
                if title and link:
                    items.append(NewsItem(
                        title=title,
                        url=link,
                        source=self.SOURCE_NAME,
                        source_display=self.SOURCE_DISPLAY,
                        published_at=published_at,
                        summary=summary,
                        category="market",
                        region=region,
                        location=location,
                        tags=tags,
                    ))
        except Exception as e:
            logger.error(f"[CafeF] RSS parse error: {e}")
        return items
    
    def _detect_location(self, text: str) -> Optional[str]:
        text = text.lower()
        locations = {
            "Biển Đỏ": ["biển đỏ", "red sea", "bab el-mandeb", "houthis"],
            "Kênh Suez": ["suez", "kênh suez"],
            "Eo Biển Malacca": ["malacca", "eo biển malacca"],
            "Eo Biển Hormuz": ["hormuz", "eo biển hormuz"],
            "Kênh Panama": ["panama", "kênh panama"],
            "Trung Đông": ["trung đông", "middle east", "iran", "saudi", "yemen"],
            "Đông Nam Á": ["đông nam á", "southeast asia", "việt nam", "indonesia"],
            "Trung Quốc": ["trung quốc", "china", "beijing"],
            "Mỹ": ["mỹ", "america", "us ", "united states"],
            "Châu Âu": ["europe", "eu", "châu âu", "germany", "france"],
        }
        for loc, keywords in locations.items():
            if any(kw in text for kw in keywords):
                return loc
        return None
    
    def _detect_region(self, location: Optional[str]) -> Optional[str]:
        if not location:
            return None
        region_map = {
            "Biển Đỏ": "Middle East",
            "Kênh Suez": "Middle East",
            "Eo Biển Malacca": "Southeast Asia",
            "Eo Biển Hormuz": "Middle East",
            "Kênh Panama": "Americas",
            "Trung Đông": "Middle East",
            "Đông Nam Á": "Southeast Asia",
            "Trung Quốc": "East Asia",
            "Mỹ": "Americas",
            "Châu Âu": "Europe",
        }
        return region_map.get(location)
    
    def _detect_tags(self, text: str) -> List[str]:
        tags = []
        text = text.lower()
        
        tag_map = {
            "dầu thô": ["dầu thô", "brent", "crude", "oil price"],
            "nhựa": ["nhựa", "hạt nhựa", "polyethylene", "polypropylene", "resin"],
            "cước tàu": ["cước tàu", "vận chuyển", "freight", "shipping"],
            "naphtha": ["naphtha", "nguyên liệu"],
            "thương mại": ["thương mại", "xuất khẩu", "nhập khẩu", "trade"],
            "chứng khoán": ["chứng khoán", "stock", "index"],
            "tỷ giá": ["tỷ giá", "usd/vnd", "exchange rate"],
        }
        
        for tag, keywords in tag_map.items():
            if any(kw in text for kw in keywords):
                tags.append(tag)
        return tags


class VnExpressScraper:
    """Scraper for VnExpress.net - Vietnamese news."""
    
    RSS_URLS = [
        "https://vnexpress.net/rss/kinh-doanh.rss",
    ]
    
    SOURCE_NAME = "VnExpress"
    SOURCE_DISPLAY = "VnExpress.net"
    
    async def fetch(self, client: httpx.AsyncClient) -> List[NewsItem]:
        items = []
        for rss_url in self.RSS_URLS:
            try:
                resp = await client.get(rss_url, timeout=15.0, follow_redirects=True)
                resp.raise_for_status()
                items.extend(self._parse_rss(resp.text))
            except Exception as e:
                logger.warning(f"[VnExpress] Failed to fetch {rss_url}: {e}")
        return items
    
    def _parse_rss(self, xml_text: str) -> List[NewsItem]:
        import xml.etree.ElementTree as ET
        items = []
        try:
            root = ET.fromstring(xml_text)
            channel = root.find("channel")
            if channel is None:
                return items
            
            for item in channel.findall("item"):
                title = html.unescape(item.findtext("title", "") or "")
                link = item.findtext("link", "") or ""
                description = html.unescape(item.findtext("description", "") or "")
                pub_date = item.findtext("pubDate", "") or ""
                
                published_at = None
                try:
                    from email.utils import parsedate_to_datetime
                    published_at = parsedate_to_datetime(pub_date)
                except Exception:
                    pass
                
                summary = re.sub(r'<[^>]+>', '', description)[:500]
                summary = html.unescape(summary).strip()
                
                cafe_f = CafeFScraper()
                location = cafe_f._detect_location(title + " " + summary)
                region = cafe_f._detect_region(location)
                
                if title and link:
                    items.append(NewsItem(
                        title=title,
                        url=link,
                        source=self.SOURCE_NAME,
                        source_display=self.SOURCE_DISPLAY,
                        published_at=published_at,
                        summary=summary,
                        category="news",
                        region=region,
                        location=location,
                    ))
        except Exception as e:
            logger.error(f"[VnExpress] RSS parse error: {e}")
        return items


class VietnambizScraper:
    """Scraper for Vietnambiz.vn - Vietnamese business news."""
    
    RSS_URLS = [
        "https://vietnambiz.vn/kinh-doanh.rss",
        "https://vietnambiz.vn/hang-hoa.rss",
    ]
    
    SOURCE_NAME = "VietnamBiz"
    SOURCE_DISPLAY = "Vietnambiz.vn"
    
    async def fetch(self, client: httpx.AsyncClient) -> List[NewsItem]:
        items = []
        for rss_url in self.RSS_URLS:
            try:
                resp = await client.get(rss_url, timeout=15.0, follow_redirects=True)
                resp.raise_for_status()
                items.extend(self._parse_rss(resp.text))
            except Exception as e:
                logger.warning(f"[VietnamBiz] Failed to fetch {rss_url}: {e}")
        return items
    
    def _parse_rss(self, xml_text: str) -> List[NewsItem]:
        import xml.etree.ElementTree as ET
        items = []
        try:
            root = ET.fromstring(xml_text)
            channel = root.find("channel")
            if channel is None:
                return items
            
            for item in channel.findall("item"):
                title = html.unescape(item.findtext("title", "") or "")
                link = item.findtext("link", "") or ""
                description = html.unescape(item.findtext("description", "") or "")
                pub_date = item.findtext("pubDate", "") or ""
                
                published_at = None
                try:
                    from email.utils import parsedate_to_datetime
                    published_at = parsedate_to_datetime(pub_date)
                except Exception:
                    pass
                
                summary = re.sub(r'<[^>]+>', '', description)[:500]
                summary = html.unescape(summary).strip()
                
                cafe_f = CafeFScraper()
                location = cafe_f._detect_location(title + " " + summary)
                region = cafe_f._detect_region(location)
                tags = cafe_f._detect_tags(title + " " + summary)
                
                if title and link:
                    items.append(NewsItem(
                        title=title,
                        url=link,
                        source=self.SOURCE_NAME,
                        source_display=self.SOURCE_DISPLAY,
                        published_at=published_at,
                        summary=summary,
                        category="business",
                        region=region,
                        location=location,
                        tags=tags,
                    ))
        except Exception as e:
            logger.error(f"[VietnamBiz] RSS parse error: {e}")
        return items


# ============================================================================
# International News Sources
# ============================================================================

class ReutersScraper:
    """Scraper for Reuters News."""
    
    # Reuters RSS feeds - using alternative paths
    RSS_URLS = [
        "https://feeds.reuters.com/reuters/businessNews",
        "https://feeds.reuters.com/reuters/marketsNews",
    ]
    
    SOURCE_NAME = "Reuters"
    SOURCE_DISPLAY = "Reuters News"
    
    async def fetch(self, client: httpx.AsyncClient) -> List[NewsItem]:
        items = []
        for rss_url in self.RSS_URLS:
            try:
                resp = await client.get(rss_url, timeout=20.0, follow_redirects=True)
                resp.raise_for_status()
                items.extend(self._parse_rss(resp.text))
            except Exception as e:
                logger.warning(f"[Reuters] Failed to fetch {rss_url}: {e}")
        return items
    
    def _parse_rss(self, xml_text: str) -> List[NewsItem]:
        import xml.etree.ElementTree as ET
        items = []
        try:
            root = ET.fromstring(xml_text)
            channel = root.find("channel")
            if channel is None:
                return items
            
            for item in channel.findall("item"):
                title = html.unescape(item.findtext("title", "") or "")
                link = item.findtext("link", "") or ""
                description = html.unescape(item.findtext("description", "") or "")
                pub_date = item.findtext("pubDate", "") or ""
                category = item.findtext("category", "") or "business"
                
                published_at = None
                try:
                    from email.utils import parsedate_to_datetime
                    published_at = parsedate_to_datetime(pub_date)
                except Exception:
                    pass
                
                summary = re.sub(r'<[^>]+>', '', description)[:500]
                summary = html.unescape(summary).strip()
                
                location = self._detect_location(title + " " + summary)
                region = self._detect_region(location)
                tags = self._detect_tags(title + " " + summary)
                
                if title and link:
                    items.append(NewsItem(
                        title=title,
                        url=link,
                        source=self.SOURCE_NAME,
                        source_display=self.SOURCE_DISPLAY,
                        published_at=published_at,
                        summary=summary,
                        category=self._map_category(category),
                        region=region,
                        location=location,
                        tags=tags,
                    ))
        except Exception as e:
            logger.error(f"[Reuters] RSS parse error: {e}")
        return items
    
    def _map_category(self, category: str) -> str:
        mapping = {
            "markets": "market",
            "business": "business",
            "technology": "tech",
            "energy": "commodity",
            "companies": "corporate",
        }
        return mapping.get(category.lower(), "news")
    
    def _detect_location(self, text: str) -> Optional[str]:
        text = text.lower()
        locations = {
            "Red Sea": ["red sea", "bab el-mandeb", "houthis", "yemen"],
            "Suez Canal": ["suez canal", "egypt"],
            "Strait of Malacca": ["malacca", "malaysia", "singapore"],
            "Strait of Hormuz": ["hormuz", "oman", "uae", "iran"],
            "Panama Canal": ["panama canal", "panama"],
            "South China Sea": ["south china sea", "spratly"],
            "Middle East": ["middle east", "gcc", "saudi arabia", "yemen"],
            "Southeast Asia": ["southeast asia", "vietnam", "thailand"],
            "China": ["china", "beijing", "chinese"],
            "USA": ["united states", "usa", " u.s.", "america"],
            "Europe": ["europe", "eu", "germany", "france", "uk"],
        }
        for loc, keywords in locations.items():
            if any(kw in text for kw in keywords):
                return loc
        return None
    
    def _detect_region(self, location: Optional[str]) -> Optional[str]:
        if not location:
            return None
        region_map = {
            "Red Sea": "Middle East",
            "Suez Canal": "Middle East",
            "Strait of Malacca": "Southeast Asia",
            "Strait of Hormuz": "Middle East",
            "Panama Canal": "Americas",
            "South China Sea": "Southeast Asia",
            "Middle East": "Middle East",
            "Southeast Asia": "Southeast Asia",
            "China": "East Asia",
            "USA": "Americas",
            "Europe": "Europe",
        }
        return region_map.get(location)
    
    def _detect_tags(self, text: str) -> List[str]:
        tags = []
        text = text.lower()
        
        tag_map = {
            "oil": ["oil", "crude", "brent", "wti"],
            "plastic": ["plastic", "resin", "polyethylene", "polypropylene", "pvc"],
            "freight": ["freight", "shipping", "container", "vessel", "cargo"],
            "trade": ["trade", "tariff", "export", "import"],
            "sanction": ["sanction", "embargo", "iran", "russia"],
            "opec": ["opec", "opec+"],
            "economy": ["economy", "gdp", "inflation", "recession"],
            "fx": ["dollar", "usd", "currency", "exchange rate"],
        }
        
        for tag, keywords in tag_map.items():
            if any(kw in text for kw in keywords):
                tags.append(tag)
        return tags


class BloombergScraper:
    """Scraper for Bloomberg Markets."""
    
    RSS_URLS = [
        "https://feeds.bloomberg.com/markets/news.rss",
        "https://feeds.bloomberg.com/companies/news.rss",
    ]
    
    SOURCE_NAME = "Bloomberg"
    SOURCE_DISPLAY = "Bloomberg"
    
    async def fetch(self, client: httpx.AsyncClient) -> List[NewsItem]:
        items = []
        for rss_url in self.RSS_URLS:
            try:
                resp = await client.get(rss_url, timeout=20.0, follow_redirects=True)
                resp.raise_for_status()
                items.extend(self._parse_rss(resp.text))
            except Exception as e:
                logger.warning(f"[Bloomberg] Failed to fetch {rss_url}: {e}")
        return items
    
    def _parse_rss(self, xml_text: str) -> List[NewsItem]:
        import xml.etree.ElementTree as ET
        items = []
        try:
            root = ET.fromstring(xml_text)
            channel = root.find("channel")
            if channel is None:
                return items
            
            for item in channel.findall("item"):
                title = html.unescape(item.findtext("title", "") or "")
                link = item.findtext("link", "") or ""
                description = html.unescape(item.findtext("description", "") or "")
                pub_date = item.findtext("pubDate", "") or ""
                
                published_at = None
                try:
                    from email.utils import parsedate_to_datetime
                    published_at = parsedate_to_datetime(pub_date)
                except Exception:
                    pass
                
                summary = re.sub(r'<[^>]+>', '', description)[:500]
                summary = html.unescape(summary).strip()
                
                reuters = ReutersScraper()
                location = reuters._detect_location(title + " " + summary)
                region = reuters._detect_region(location)
                tags = reuters._detect_tags(title + " " + summary)
                
                if title and link:
                    items.append(NewsItem(
                        title=title,
                        url=link,
                        source=self.SOURCE_NAME,
                        source_display=self.SOURCE_DISPLAY,
                        published_at=published_at,
                        summary=summary,
                        category="market",
                        region=region,
                        location=location,
                        tags=tags,
                    ))
        except Exception as e:
            logger.error(f"[Bloomberg] RSS parse error: {e}")
        return items


class CNBCScraper:
    """Scraper for CNBC."""
    
    RSS_URLS = [
        "https://www.cnbc.com/id/10000664/device/rss/rss.html",
        "https://www.cnbc.com/id/100003114/device/rss/rss.html",  # Energy
    ]
    
    SOURCE_NAME = "CNBC"
    SOURCE_DISPLAY = "CNBC"
    
    async def fetch(self, client: httpx.AsyncClient) -> List[NewsItem]:
        items = []
        for rss_url in self.RSS_URLS:
            try:
                resp = await client.get(rss_url, timeout=20.0, follow_redirects=True)
                resp.raise_for_status()
                items.extend(self._parse_rss(resp.text))
            except Exception as e:
                logger.warning(f"[CNBC] Failed to fetch {rss_url}: {e}")
        return items
    
    def _parse_rss(self, xml_text: str) -> List[NewsItem]:
        import xml.etree.ElementTree as ET
        items = []
        try:
            root = ET.fromstring(xml_text)
            channel = root.find("channel")
            if channel is None:
                return items
            
            for item in channel.findall("item"):
                title = html.unescape(item.findtext("title", "") or "")
                link = item.findtext("link", "") or ""
                description = html.unescape(item.findtext("description", "") or "")
                pub_date = item.findtext("pubDate", "") or ""
                
                published_at = None
                try:
                    from email.utils import parsedate_to_datetime
                    published_at = parsedate_to_datetime(pub_date)
                except Exception:
                    pass
                
                summary = re.sub(r'<[^>]+>', '', description)[:500]
                summary = html.unescape(summary).strip()
                
                reuters = ReutersScraper()
                location = reuters._detect_location(title + " " + summary)
                region = reuters._detect_region(location)
                tags = reuters._detect_tags(title + " " + summary)
                
                if title and link:
                    items.append(NewsItem(
                        title=title,
                        url=link,
                        source=self.SOURCE_NAME,
                        source_display=self.SOURCE_DISPLAY,
                        published_at=published_at,
                        summary=summary,
                        category="news",
                        region=region,
                        location=location,
                        tags=tags,
                    ))
        except Exception as e:
            logger.error(f"[CNBC] RSS parse error: {e}")
        return items


# ============================================================================
# International News Sources - Extended
# ============================================================================

class Splash247Scraper:
    """Scraper for Splash247.com - Shipping & Logistics news."""
    
    RSS_URLS = [
        "https://splash247.com/feed/",
    ]
    
    SOURCE_NAME = "Splash247"
    SOURCE_DISPLAY = "Splash247"
    
    async def fetch(self, client: httpx.AsyncClient) -> List[NewsItem]:
        items = []
        for rss_url in self.RSS_URLS:
            try:
                resp = await client.get(rss_url, timeout=20.0, follow_redirects=True)
                resp.raise_for_status()
                items.extend(self._parse_rss(resp.text))
            except Exception as e:
                logger.warning(f"[Splash247] Failed to fetch {rss_url}: {e}")
        return items
        
    def _parse_rss(self, xml_text: str) -> List[NewsItem]:
        import xml.etree.ElementTree as ET
        items = []
        try:
            root = ET.fromstring(xml_text.encode('utf-8'))
            channel = root.find("channel")
            if channel is None:
                return items
            
            reuters = ReutersScraper()
            for item in channel.findall("item"):
                title = html.unescape(item.findtext("title", "") or "")
                link = item.findtext("link", "") or ""
                description = html.unescape(item.findtext("description", "") or "")
                pub_date = item.findtext("pubDate", "") or ""
                
                published_at = None
                try:
                    from email.utils import parsedate_to_datetime
                    published_at = parsedate_to_datetime(pub_date)
                except Exception:
                    pass
                
                summary = re.sub(r'<[^>]+>', '', description)[:500]
                summary = html.unescape(summary).strip()
                
                location = reuters._detect_location(title + " " + summary)
                region = reuters._detect_region(location)
                tags = reuters._detect_tags(title + " " + summary)
                if "freight" not in tags:
                    tags.append("freight")  # Splash247 is always freight related
                
                if title and link:
                    items.append(NewsItem(
                        title=title,
                        url=link,
                        source=self.SOURCE_NAME,
                        source_display=self.SOURCE_DISPLAY,
                        published_at=published_at,
                        summary=summary,
                        category="market",
                        region=region,
                        location=location,
                        tags=tags,
                    ))
        except Exception as e:
            logger.error(f"[Splash247] RSS parse error: {e}")
        return items


class GoogleNewsInternationalScraper:
    """Scraper for Google News RSS Search - International legit news in 30 days."""
    
    # 3 categories of queries with when:30d filter
    QUERIES = {
        "resin": 'polypropylene OR polyethylene OR "PVC resin" OR "plastic resin" when:30d',
        "energy": '"crude oil" OR "Brent crude" OR naphtha when:30d',
        "logistics": '"ocean freight" OR "shipping rates" OR "Suez Canal" OR "Red Sea shipping" when:30d',
    }
    
    BASE_RSS_URL = "https://news.google.com/rss/search"
    
    SOURCE_NAME = "GoogleNews"
    SOURCE_DISPLAY = "Google News (Legit)"
    
    async def fetch(self, client: httpx.AsyncClient) -> List[NewsItem]:
        import urllib.parse
        items = []
        
        for category, query in self.QUERIES.items():
            encoded_query = urllib.parse.quote(query)
            rss_url = f"{self.BASE_RSS_URL}?q={encoded_query}&hl=en-US&gl=US&ceid=US:en"
            try:
                resp = await client.get(rss_url, timeout=25.0, follow_redirects=True)
                resp.raise_for_status()
                items.extend(self._parse_rss(resp.text, category))
            except Exception as e:
                logger.warning(f"[GoogleNews] Failed to fetch query '{query}': {e}")
        return items
        
    def _parse_rss(self, xml_text: str, category: str) -> List[NewsItem]:
        import xml.etree.ElementTree as ET
        items = []
        try:
            root = ET.fromstring(xml_text.encode('utf-8'))
            channel = root.find("channel")
            if channel is None:
                return items
                
            reuters = ReutersScraper()
            for item in channel.findall("item"):
                title = html.unescape(item.findtext("title", "") or "")
                link = item.findtext("link", "") or ""
                description = html.unescape(item.findtext("description", "") or "")
                pub_date = item.findtext("pubDate", "") or ""
                
                # Extract original source name if available
                source_el = item.find("source")
                orig_source = source_el.text if source_el is not None else self.SOURCE_NAME
                
                published_at = None
                try:
                    from email.utils import parsedate_to_datetime
                    published_at = parsedate_to_datetime(pub_date)
                except Exception:
                    pass
                
                summary = re.sub(r'<[^>]+>', '', description)[:500]
                summary = html.unescape(summary).strip()
                if not summary and title:
                    summary = title # Fallback
                
                location = reuters._detect_location(title + " " + summary)
                region = reuters._detect_region(location)
                tags = reuters._detect_tags(title + " " + summary)
                
                # Add default tags based on Google News category
                if category == "resin" and "plastic" not in tags:
                    tags.append("plastic")
                elif category == "energy" and "oil" not in tags:
                    tags.append("oil")
                elif category == "logistics" and "freight" not in tags:
                    tags.append("freight")
                
                if title and link:
                    items.append(NewsItem(
                        title=title,
                        url=link,
                        source=orig_source, # Use the original publisher name (e.g. Reuters, Bloomberg)
                        source_display=f"{orig_source} via Google News",
                        published_at=published_at,
                        summary=summary,
                        category="news" if category == "resin" else "market",
                        region=region,
                        location=location,
                        tags=tags,
                    ))
        except Exception as e:
            logger.error(f"[GoogleNews] RSS parse error: {e}")
        return items


# ============================================================================
# News Aggregator
# ============================================================================

class NewsAggregator:
    """Fetch news from all configured sources."""
    
    # Vietnamese scrapers
    VIETNAMESE_SCRAPERS = [
        CafeFScraper(),
        VnExpressScraper(),
        VietnambizScraper(),
    ]
    
    # International scrapers
    INTERNATIONAL_SCRAPERS = [
        ReutersScraper(),
        BloombergScraper(),
        CNBCScraper(),
        Splash247Scraper(),
        GoogleNewsInternationalScraper(),
    ]
    
    ALL_SCRAPERS = VIETNAMESE_SCRAPERS + INTERNATIONAL_SCRAPERS
    
    async def fetch_all(self) -> List[NewsItem]:
        """Fetch news from all sources concurrently."""
        async with httpx.AsyncClient(
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "application/rss+xml, application/xml, text/xml, */*",
            },
            timeout=30.0,
        ) as client:
            tasks = [scraper.fetch(client) for scraper in self.ALL_SCRAPERS]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        
        all_items = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"[NewsAggregator] Scraper {i} failed: {result}")
            elif isinstance(result, list):
                all_items.extend(result)
        
        # Deduplicate by URL
        seen_urls = set()
        unique_items = []
        for item in all_items:
            if item.url and item.url not in seen_urls:
                seen_urls.add(item.url)
                unique_items.append(item)
        
        logger.info(f"[NewsAggregator] Fetched {len(all_items)} items, {len(unique_items)} unique")
        return unique_items
    
    async def fetch_vietnamese(self) -> List[NewsItem]:
        """Fetch only Vietnamese news."""
        async with httpx.AsyncClient(
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "application/rss+xml, application/xml, text/xml, */*",
            },
            timeout=30.0,
        ) as client:
            tasks = [scraper.fetch(client) for scraper in self.VIETNAMESE_SCRAPERS]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        
        all_items = []
        for result in results:
            if isinstance(result, list):
                all_items.extend(result)
        return all_items
    
    async def fetch_international(self) -> List[NewsItem]:
        """Fetch only international news."""
        async with httpx.AsyncClient(
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "application/rss+xml, application/xml, text/xml, */*",
            },
            timeout=30.0,
        ) as client:
            tasks = [scraper.fetch(client) for scraper in self.INTERNATIONAL_SCRAPERS]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        
        all_items = []
        for result in results:
            if isinstance(result, list):
                all_items.extend(result)
        return all_items


# ============================================================================
# CLI
# ============================================================================

async def main():
    """Test scraper."""
    import argparse
    import sys
    
    # Ensure UTF-8 output
    if sys.stdout.encoding != 'utf-8':
        sys.stdout.reconfigure(encoding='utf-8')
    
    parser = argparse.ArgumentParser(description="News Scraper Test")
    parser.add_argument("--source", choices=["all", "vietnamese", "international"], default="all")
    args = parser.parse_args()
    
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    
    aggregator = NewsAggregator()
    
    if args.source == "vietnamese":
        items = await aggregator.fetch_vietnamese()
    elif args.source == "international":
        items = await aggregator.fetch_international()
    else:
        items = await aggregator.fetch_all()
    
    print(f"\n=== Fetched {len(items)} news items ===\n")
    for item in items[:10]:
        print(f"[{item.source}] {item.title[:80]}")
        print(f"  Location: {item.location or 'N/A'}, Region: {item.region or 'N/A'}")
        print(f"  Tags: {', '.join(item.tags) if item.tags else 'N/A'}")
        print()


if __name__ == "__main__":
    asyncio.run(main())
