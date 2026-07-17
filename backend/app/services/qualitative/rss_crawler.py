import os
import sys
import json
import urllib.request
import xml.etree.ElementTree as ET
import logging
from datetime import datetime, date
import email.utils
from openai import OpenAI

# Add the backend directory to python path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(backend_dir)

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.schema import MarketEvent

logger = logging.getLogger(__name__)

DEFAULT_FEEDS = [
    # International Sources (verified active)
    "https://oilprice.com/rss/main",
    "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines",  # MarketWatch
    "https://www.cnbc.com/id/10000664/device/rss/rss.html",   # CNBC Finance
    "https://feeds.reuters.com/reuters/businessNews",           # Reuters Business
    "https://splash247.com/feed/",                            # Splash247 Shipping
    # EIA (U.S. Energy Information Administration)
    "https://www.eia.gov/rss/todayinenergy.xml",
    "https://www.eia.gov/petroleum/gasdiesel/includes/gas_diesel_rss.xml",
    "https://www.eia.gov/rss/press_rss.xml",
    # Vietnamese Sources (verified active)
    "https://vneconomy.vn/rss/kinh-te-vi-mo.rss",             # VnEconomy Macro (replacement for broken CafeF RSS)
    "https://cafef.vn/thi-truong.rss",
    "https://vnexpress.net/rss/kinh-doanh.rss",
    "https://tuoitre.vn/rss/kinh-te.rss",
    # VietnamBiz
    "https://vietnambiz.vn/kinh-doanh.rss",
    "https://vietnambiz.vn/doanh-nghiep.rss",
    "https://vietnambiz.vn/thoi-su.rss",
    "https://vietnambiz.vn/hang-hoa.rss",
]

KEYWORDS = [
    # English keywords (7 categories)
    "plastic", "resin", "polyethylene", "polypropylene", "pvc", "petrochemical",
    "crude", "brent", "freight", "shipping", "naphtha", "opec", "ethylene",
    "propylene", "tariffs", "anti-dumping", "polymer", "monomer", "refinery",
    "lockdown", "tax", "suez", "panama", "carbon tax", "epr", "esg", "recycling",
    "recycled", "biodegradable", "plastics treaty", "exchange rate", "usd/vnd",
    "geopolitical", "sanction", "opec+", "capacity expansion", "oversupply",
    # EIA / energy-specific
    "petroleum", "gasoline", "diesel", "fuel", "natural gas", "lng", "energy price",
    "oil price", "crude oil", "barrel", "refinery", "crack spread", "feedstock",
    "petrochemical", "chemical", "inventory", "storage", "production cut",
    # Vietnamese keywords (7 categories)
    "hạt nhựa", "nhựa nguyên sinh", "nhựa tái sinh", "dầu thô", "xăng dầu",
    "naphtha", "cước tàu", "vận chuyển", "logistics", "vận tải biển", "biển đỏ",
    "chống bán phá giá", "thuế nhập khẩu", "mfn", "tỷ giá", "usd/vnd", "tái chế",
    "nhựa sinh học", "công suất nhà máy", "dư cung", "nhu cầu tiêu thụ",
    "địa chính trị", "cấm vận", "phong tỏa",
    # VietnamBiz / Vietnamese market-specific
    "xuất khẩu", "nhập khẩu", "giá hàng hóa", "nguyên liệu", "sản xuất",
    "thị trường", "doanh nghiệp", "kinh tế", "lạm phát", "fed", "lãi suất",
    "trung quốc", "thương mại", "chuỗi cung ứng", "kho bãi", "cảng biển",
    "opec", "năng lượng", "xăng dầu", "giá dầu", "hóa chất", "polymer",
]

def _fetch_with_retry(url, timeout=20, retries=2):
    """Fetch URL bytes với retry, trả về bytes hoặc raise."""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'application/rss+xml, application/xml, text/xml, */*',
    }
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as e:
            last_err = e
    raise last_err


def _safe_parse_xml(raw_bytes):
    """Parse XML bytes, tự động xử lý lỗi encoding declaration (hay gặp ở VietnamBiz)."""
    try:
        return ET.fromstring(raw_bytes)
    except ET.ParseError:
        # Strip XML declaration để tránh encoding mismatch rồi decode thủ công
        text = raw_bytes.decode("utf-8", errors="replace")
        if text.startswith("<?xml"):
            text = text[text.index("?>") + 2:].lstrip()
        return ET.fromstring(text.encode("utf-8"))


import html

def parse_rss_feed(url):
    logger.info(f"[RSSCrawler] Fetching and parsing feed: {url}")
    try:
        xml_data = _fetch_with_retry(url)
        root = _safe_parse_xml(xml_data)
        items = []
        
        # Support RSS 2.0 (channel/item)
        channel = root.find("channel")
        if channel is not None:
            source_title = channel.findtext("title", "RSS Feed")
            for item in channel.findall("item"):
                title = html.unescape(item.findtext("title", ""))
                link = item.findtext("link", "")
                description = html.unescape(item.findtext("description", ""))
                pub_date = item.findtext("pubDate", "")
                items.append({
                    "title": title,
                    "link": link,
                    "description": description,
                    "pub_date": pub_date,
                    "feed_source": source_title
                })
        else:
            # Support Atom format (entry)
            source_title = root.findtext("{http://www.w3.org/2005/Atom}title", "Atom Feed")
            for entry in root.findall("{http://www.w3.org/2005/Atom}entry"):
                title = html.unescape(entry.findtext("{http://www.w3.org/2005/Atom}title", ""))
                link_el = entry.find("{http://www.w3.org/2005/Atom}link")
                link = link_el.attrib.get("href", "") if link_el is not None else ""
                description = html.unescape(entry.findtext("{http://www.w3.org/2005/Atom}summary", "") or entry.findtext("{http://www.w3.org/2005/Atom}content", ""))
                pub_date = entry.findtext("{http://www.w3.org/2005/Atom}published", "") or entry.findtext("{http://www.w3.org/2005/Atom}updated", "")
                items.append({
                    "title": title,
                    "link": link,
                    "description": description,
                    "pub_date": pub_date,
                    "feed_source": source_title
                })
        
        logger.info(f"[RSSCrawler] Successfully parsed {len(items)} items from {url}")
        return items
    except Exception as e:
        logger.error(f"[RSSCrawler] Failed to parse feed {url}: {e}")
        return []

def parse_date_str(date_str):
    try:
        dt = email.utils.parsedate_to_datetime(date_str)
        return dt.date()
    except Exception:
        try:
            dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            return dt.date()
        except Exception:
            return date.today()

def is_relevant(item):
    text = (item["title"] + " " + item["description"]).lower()
    return any(kw in text for kw in KEYWORDS)

def analyze_article_with_llm(title, description, source_name, article_url=""):
    # If no LLM configured, return None to signal failure/skip
    if not settings.LLM_API_KEY:
        logger.warning("[RSSCrawler] LLM_API_KEY is missing. Skipping LLM analysis.")
        return None

    client = OpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL
    )

    prompt = (
        "You are a professional petrochemical market analyst. Analyze the following news article title and description.\n"
        "Determine if this news represents a significant qualitative market event that could directly or indirectly affect plastic resin prices (PP, PE, PVC, PET) or their upstream feedstocks (Brent Crude, Naphtha, Ethylene, Propylene, Freight rates) based on these 7 major factors:\n"
        "1. Feedstock & Energy Prices (Brent, Naphtha, Monomers, cracker capacities, utility costs)\n"
        "2. Global Supply & Demand (New plant capacities, industry demand like packaging/construction, cyclicality)\n"
        "3. Trade Policies & Environment (Anti-dumping duties, carbon tax, EPR, import tariffs, quotas)\n"
        "4. Exchange Rates (USD/VND fluctuations impacting import costs)\n"
        "5. Logistics & Supply Chain (Ocean freight rates, canal disruptions like Suez/Panama, trade lane congestions, inventories)\n"
        "6. Recycling & ESG Trends (Recycled resin prices like rPET/rHDPE, brand ESG pressures, plastics treaties)\n"
        "7. Geopolitics & Sanctions (OPEC production changes, Middle East/Red Sea conflicts, US-China trade tensions)\n\n"
        f"Title: {title}\n"
        f"Description: {description}\n"
        f"Source: {source_name}\n"
    )
    if article_url:
        prompt += f"URL: {article_url}\n"
    prompt += "\n"
    prompt += (
        "Respond ONLY with a JSON object in this exact format (no markdown formatting, no code block backticks, just raw JSON):\n"
        "{\n"
        '  "is_market_event": true/false,\n'
        '  "event_date": "YYYY-MM-DD" (extracted date of the event or today\'s date if not specified),\n'
        '  "commodity": ["PP", "PE", "PVC", "PET" or "all" (if affecting all resins)],\n'
        '  "region": "Global/Vietnam/China/Asia/EU/US",\n'
        '  "event_type": "feedstock_price_shock" / "capacity_change" / "demand_shift" / "trade_policy" / "anti_dumping_duty" / "fx_shock" / "logistics_disruption" / "recycling_policy" / "geopolitical_sanction" / "conflict",\n'
        '  "direction": "bullish_price" (if it tends to increase prices), "bearish_price" (if it decreases prices), or "neutral",\n'
        '  "severity": 0.3 (low), 0.5 (medium), 0.7 (high), or 0.9 (critical),\n'
        '  "confidence": 0.7, 0.8, or 0.9,\n'
        '  "source": "Name of the source news publisher",\n'
        '  "summary": "A concise summary of the event and its logical mechanism of impact on plastic resin prices, written in Vietnamese (1-2 sentences).",\n'
        '  "time_impact": "immediate" / "delayed"\n'
        "}"
    )
    
    try:
        response = client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": "You are a professional JSON generator. Only return a valid JSON object."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1
        )
        content = response.choices[0].message.content.strip()
        # Clean markdown code blocks if the model ignored instructions
        if content.startswith("```"):
            lines = content.split("\n")
            if lines[0].startswith("```json") or lines[0].startswith("```"):
                content = "\n".join(lines[1:-1])
        
        data = json.loads(content)
        return data
    except Exception as e:
        logger.error(f"[RSSCrawler] Failed to analyze article with LLM: {e}")
        return None

def sync_rss_market_events(db=None):
    logger.info("[RSSCrawler] Starting RSS crawl daily task...")

    db_created = False
    if db is None:
        db = SessionLocal()
        db_created = True

    try:
        all_items = []
        for url in DEFAULT_FEEDS:
            all_items.extend(parse_rss_feed(url))

        relevant_items = [item for item in all_items if is_relevant(item)]
        logger.info(f"[RSSCrawler] Filtered {len(relevant_items)} relevant articles out of {len(all_items)} fetched articles.")

        # Nhóm theo source rồi lấy đều từ mỗi source (round-robin) để tránh một nguồn chiếm hết
        from collections import defaultdict
        import random

        by_source = defaultdict(list)
        for item in relevant_items:
            by_source[item["feed_source"]].append(item)

        # Round-robin: lấy lần lượt từng source
        balanced_items = []
        sources = list(by_source.keys())
        random.shuffle(sources)  # shuffle thứ tự source
        max_rounds = 4  # tối đa 4 bài/source
        for round_idx in range(max_rounds):
            for src in sources:
                if round_idx < len(by_source[src]):
                    balanced_items.append(by_source[src][round_idx])
                if len(balanced_items) >= 20:
                    break
            if len(balanced_items) >= 20:
                break

        logger.info(f"[RSSCrawler] Balanced items by source: {dict((s, len(v)) for s, v in by_source.items())}")

        inserted = 0
        skipped = 0

        for item in balanced_items:
            article_url = item.get("link", "")
            # Run LLM extraction
            result = analyze_article_with_llm(item["title"], item["description"], item["feed_source"], article_url)

            # Bổ sung phân tích định lượng (VADER / Custom Lexicon)
            from app.services.qualitative.sentiment_engine import analyze_sentiment_quantitative
            q_analysis = analyze_sentiment_quantitative(item["title"], item["description"])

            # Nếu LLM chạy thành công, quyết định dựa trên LLM
            if result is not None:
                if not result.get("is_market_event", False):
                    continue
            else:
                # Logic fallback nếu LLM không chạy hoặc bị lỗi (result is None)
                # Fallback rule-based: nếu tin tức có tác động giá rõ rệt (severity >= 0.5)
                if q_analysis["direction"] != "neutral" and q_analysis["severity"] >= 0.5:
                    text_lower = (item["title"] + " " + item["description"]).lower()
                    
                    # Xác định commodity
                    comms = []
                    for c in ["pp", "pe", "pvc", "pet"]:
                        if c in text_lower or (c == "pe" and "polyethylene" in text_lower) or (c == "pp" and "polypropylene" in text_lower):
                            comms.append(c.upper())
                    if not comms:
                        comms = ["all"]
                        
                    # Xác định region
                    region = "Global"
                    for reg in ["vietnam", "china", "asia", "eu", "us", "europe"]:
                        if reg in text_lower:
                            region = reg.capitalize()
                            break
                            
                    # Xác định event_type
                    event_type = "market_event"
                    type_mapping = {
                        "logistics_disruption": ["freight", "shipping", "port", "canal", "vessel", "cước", "biển đỏ", "red sea"],
                        "trade_policy": ["tariff", "tax", "quota", "anti-dumping", "thuế"],
                        "geopolitical_sanction": ["sanction", "opec", "war", "conflict", "cấm vận"],
                        "feedstock_price_shock": ["brent", "crude", "oil", "naphtha", "ethylene", "dầu thô"],
                        "capacity_change": ["shutdown", "maintenance", "refinery", "outage", "bảo dưỡng"]
                    }
                    for etype, kws in type_mapping.items():
                        if any(kw in text_lower for kw in kws):
                            event_type = etype
                            break
                            
                    result = {
                        "is_market_event": True,
                        "event_date": str(date.today()),
                        "commodity": comms,
                        "region": region,
                        "event_type": event_type,
                        "direction": q_analysis["direction"],
                        "severity": q_analysis["severity"],
                        "confidence": q_analysis["confidence"],
                        "source": item["feed_source"],
                        "summary": f"{item['title']}. [Phân tích định lượng: {q_analysis['method']}]",
                        "time_impact": "immediate"
                    }
                else:
                    continue

            # Parse date object
            event_date_val = parse_date_str(result.get("event_date", item["pub_date"]))
            if event_date_val > date.today():
                logger.warning(f"[RSSCrawler] Overriding future event_date {event_date_val} to today {date.today()} for article: {item['title']}")
                event_date_val = date.today()

            # Idempotency check: kiểm tra URL trước (đáng tin cậy nhất), rồi fallback
            if article_url:
                exists = db.query(MarketEvent).filter(
                    MarketEvent.source_url == article_url
                ).first()
            else:
                exists = db.query(MarketEvent).filter(
                    MarketEvent.event_date == event_date_val,
                    MarketEvent.event_type == result.get("event_type"),
                ).first()

            if exists:
                skipped += 1
                continue

            db_event = MarketEvent(
                event_date=event_date_val,
                commodity=result.get("commodity", ["all"]),
                region=result.get("region", "Global"),
                event_type=result.get("event_type", "market_event"),
                direction=result.get("direction", "neutral"),
                severity=float(result.get("severity", 0.5)),
                confidence=float(result.get("confidence", 0.8)),
                source=result.get("source", item["feed_source"]),
                summary=result.get("summary", item["title"]),
                time_impact=result.get("time_impact", "immediate"),
                source_url=article_url
            )
            db.add(db_event)
            inserted += 1

        db.commit()
        logger.info(f"[RSSCrawler] Seeding completed: {inserted} events inserted, {skipped} events skipped.")

        # If new events were inserted, invalidate forecast caches
        if inserted > 0:
            try:
                from app.api.forecast import clear_predict_cache
                clear_predict_cache()
                from app.services.forecasting.ensemble import _FORECAST_CACHE
                _FORECAST_CACHE.clear()
                logger.info("[RSSCrawler] Invalidated forecast caches due to new crawled market events.")
            except Exception as e:
                logger.error(f"[RSSCrawler] Failed to clear forecast caches: {e}")

        return {"inserted": inserted, "skipped": skipped}
    except Exception as e:
        logger.error(f"[RSSCrawler] Error running RSS crawler: {e}", exc_info=True)
        if db_created:
            db.rollback()
        return {"inserted": 0, "skipped": 0, "error": str(e)}
    finally:
        if db_created:
            db.close()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    sync_rss_market_events()
