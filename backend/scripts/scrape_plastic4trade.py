#!/usr/bin/env python3
"""
Scrape plastic prices from plasticportal.eu (Central & Eastern Europe weekly prices).
No login required. Data delayed ~5 weeks.

Output: backend/data/plastic_prices.json

Usage: python scripts/scrape_plastic4trade.py
"""
import os
import sys
import json
import logging
import re
from datetime import datetime
from typing import List, Dict, Any, Optional

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

load_dotenv()

URL = "https://www.plasticportal.eu/price-reports"
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "plastic_prices.json")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

# Map tên polymer trên trang sang commodity chuẩn
COMMODITY_MAP = {
    "HDPE BM": "HDPE",
    "HDPE film": "HDPE",
    "HDPE IM": "HDPE",
    "HDPE pipe": "HDPE",
    "LDPE film": "LDPE",
    "LDPE GP": "LDPE",
    "LLDPE c4": "LLDPE",
    "(m)LLDPE c6": "LLDPE",
    "rLDPE": "LDPE_R",
    "PP IM": "PP",
    "PP film": "PP",
    "PP HM film": "PP",
    "PP HM IM": "PP",
    "PP HM GP": "PP",
    "PP GP": "PP",
    "PP RCP": "PP",
    "rPP IM": "PP_R",
    "PS GP": "PS",
    "PS HI": "PS",
    "PVC S": "PVC",
    "PVC P": "PVC",
    "PET bottle": "PET",
    "PET film": "PET",
}


def _identify_commodity(name: str) -> Optional[str]:
    """Map tên polymer sang commodity chuẩn."""
    name_stripped = name.strip()
    # Exact match trước
    for key, val in COMMODITY_MAP.items():
        if key.lower() in name_stripped.lower():
            return val
    # Fallback: check keyword
    upper = name_stripped.upper()
    for kw in ["PP", "HDPE", "LDPE", "LLDPE", "PVC", "PET", "PS"]:
        if kw in upper:
            return kw
    return None


def _parse_price(text: str) -> Optional[float]:
    """Parse giá từ text như '1 600 € / t' → 1600.0."""
    # Xoá tất cả ngoại trừ số và dấu chấm
    cleaned = re.sub(r"[^\d.]", "", text.replace(",", ".").replace(" ", ""))
    if not cleaned:
        return None
    try:
        price = float(cleaned)
        return price if price > 0 else None
    except ValueError:
        return None


def _parse_week_label(header_text: str) -> Optional[str]:
    """
    Lấy nhãn tuần từ header như 'Polymer price\n2026 / 25 week'.
    Trả về ISO date của ngày thứ Hai của tuần đó.
    """
    match = re.search(r"(\d{4})\s*/\s*(\d+)", header_text)
    if not match:
        return datetime.now().strftime("%Y-%m-%d")
    year, week = int(match.group(1)), int(match.group(2))
    try:
        # ISO week → Monday
        from datetime import date
        monday = date.fromisocalendar(year, week, 1)
        return monday.isoformat()
    except Exception:
        return datetime.now().strftime("%Y-%m-%d")


def scrape() -> List[Dict[str, Any]]:
    """Scrape bảng giá nhựa từ plasticportal.eu."""
    logger.info(f"Fetching {URL}...")
    try:
        r = requests.get(URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
    except requests.RequestException as e:
        logger.error(f"Request failed: {e}")
        raise

    soup = BeautifulSoup(r.content, "lxml")
    tables = soup.find_all("table")

    if not tables:
        raise RuntimeError("No tables found on page — structure may have changed")

    logger.info(f"Found {len(tables)} table(s)")

    # Table đầu tiên chứa bảng giá polymer
    price_table = tables[0]
    rows = price_table.find_all("tr")
    logger.info(f"Price table has {len(rows)} rows")

    # Lấy header để biết tuần nào
    header_row = rows[0] if rows else None
    week_date = datetime.now().strftime("%Y-%m-%d")
    if header_row:
        header_cells = header_row.find_all(["th", "td"])
        if len(header_cells) > 1:
            week_date = _parse_week_label(header_cells[1].get_text())
            logger.info(f"Data week date: {week_date}")

    prices = []
    seen_commodities = {}  # commodity → first price seen (avoid duplicate grades)

    for row in rows[1:]:
        cells = row.find_all(["td", "th"])
        if len(cells) < 2:
            continue

        name_text = cells[0].get_text(strip=True)
        price_text = cells[1].get_text(strip=True)

        commodity = _identify_commodity(name_text)
        if not commodity:
            continue

        price = _parse_price(price_text)
        if price is None:
            continue

        # Kiểm tra giá hợp lý (EUR/tonne range 200–5000)
        if not (200 <= price <= 5000):
            logger.debug(f"  Skipping {name_text}: price {price} out of range")
            continue

        # Lấy giá đầu tiên cho mỗi commodity (grade chuẩn nhất)
        if commodity not in seen_commodities:
            seen_commodities[commodity] = price
            prices.append({
                "date": week_date,
                "commodity": commodity,
                "price": price,
                "unit": "EUR/t",
                "source": "plasticportal.eu",
                "grade": name_text,
            })
            logger.info(f"  {commodity:6} ({name_text:20}) = {price} EUR/t")

    if not prices:
        raise RuntimeError("No prices extracted — table structure may have changed")

    return prices


def save_to_json(prices: List[Dict[str, Any]]):
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    existing = []
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, "r") as f:
                existing = json.load(f)
            logger.info(f"Loaded {len(existing)} existing records")
        except json.JSONDecodeError:
            logger.warning("Could not parse existing JSON, starting fresh")

    existing.extend(prices)

    with open(OUTPUT_FILE, "w") as f:
        json.dump(existing, f, indent=2)

    logger.info(f"Saved {len(prices)} new records. Total: {len(existing)}")
    logger.info(f"Output: {os.path.abspath(OUTPUT_FILE)}")


def main():
    logger.info("=" * 60)
    logger.info("SCRAPE PLASTICPORTAL.EU — PP/PE/PVC/HDPE weekly prices")
    logger.info("Source: Central & Eastern Europe | Delay: ~5 weeks")
    logger.info("=" * 60)

    try:
        prices = scrape()
    except Exception as e:
        logger.error(f"Scraping failed: {e}", exc_info=True)
        sys.exit(1)

    save_to_json(prices)

    print("\n" + "=" * 60)
    print("SCRAPED PRICES SUMMARY")
    print("=" * 60)
    for p in prices:
        print(f"  {p['commodity']:6} = {p['price']:7.0f} {p['unit']:8} | {p['grade']:25} ({p['date']})")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
