#!/usr/bin/env python3
"""
Fetch feedstock prices from FRED API and EIA API v2.
Appends to backend/data/plastic_prices.json

Usage: python scripts/fetch_eia_feedstock.py
"""
import os
import sys
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

import requests
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

load_dotenv()

FRED_API_KEY = os.getenv("FRED_API_KEY")
EIA_API_KEY = os.getenv("EIA_API_KEY")

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "plastic_prices.json")

# FRED series liên quan đến feedstock nhựa
FRED_SERIES = {
    "WPU0551": {"name": "NAPHTHA", "unit": "index"},
    "WPU0553": {"name": "ETHYLENE", "unit": "index"},
    "WPU066": {"name": "RESIN_IDX", "unit": "index"},       # Plastic resins PPI
    "DCOILBRENTEU": {"name": "BRENT", "unit": "USD/barrel"},
}


def fetch_fred_series(series_id: str, limit: int = 10) -> Optional[Dict]:
    """Lấy observation mới nhất của 1 FRED series."""
    url = "https://api.stlouisfed.org/fred/series/observations"
    params = {
        "series_id": series_id,
        "api_key": FRED_API_KEY,
        "file_type": "json",
        "sort_order": "desc",
        "limit": limit,
    }
    try:
        r = requests.get(url, params=params, timeout=12)
        r.raise_for_status()
        obs = [o for o in r.json().get("observations", []) if o["value"] != "."]
        if obs:
            return obs[0]
    except Exception as e:
        logger.warning(f"  FRED {series_id} failed: {e}")
    return None


def fetch_all_fred() -> List[Dict[str, Any]]:
    """Fetch tất cả FRED series và trả về list price records."""
    if not FRED_API_KEY:
        logger.error("FRED_API_KEY không có trong .env — không thể fetch FRED")
        raise ValueError("FRED_API_KEY missing")

    prices = []
    for series_id, meta in FRED_SERIES.items():
        logger.info(f"Fetching FRED {series_id} ({meta['name']})...")
        obs = fetch_fred_series(series_id)
        if obs:
            try:
                price = float(obs["value"])
                prices.append({
                    "date": obs["date"],
                    "commodity": meta["name"],
                    "price": round(price, 4),
                    "unit": meta["unit"],
                    "source": f"fred_{series_id}",
                })
                logger.info(f"  {meta['name']} = {price} ({obs['date']})")
            except ValueError:
                logger.warning(f"  Giá trị không hợp lệ: {obs['value']}")
        else:
            logger.warning(f"  Không lấy được data cho {series_id}")

    return prices


def fetch_eia_petroleum() -> List[Dict[str, Any]]:
    """
    Fetch giá propane weekly từ EIA API v2.
    Bỏ qua nếu EIA_API_KEY không có.
    """
    if not EIA_API_KEY:
        logger.warning("EIA_API_KEY không có trong .env — bỏ qua EIA data")
        return []

    prices = []

    # EIA API v2: giá propane weekly (proxy feedstock)
    url = "https://api.eia.gov/v2/petroleum/pri/wfr/data/"
    params = {
        "api_key": EIA_API_KEY,
        "frequency": "weekly",
        "data[0]": "value",
        "facets[product][]": "EPLLPA",
        "facets[duoarea][]": "NUS",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": 1,
    }

    try:
        logger.info("Fetching EIA propane price (weekly)...")
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        data = r.json().get("response", {}).get("data", [])
        if data:
            row = data[0]
            prices.append({
                "date": row.get("period", datetime.now().strftime("%Y-%m-%d")),
                "commodity": "PROPANE",
                "price": round(float(row.get("value", 0)), 4),
                "unit": "USD/gal",
                "source": "eia_v2",
            })
            logger.info(f"  PROPANE = {row.get('value')} USD/gal ({row.get('period')})")
        else:
            logger.warning("  EIA trả về data rỗng")
    except Exception as e:
        logger.warning(f"  EIA fetch failed (non-critical): {e}")

    return prices


def load_existing() -> List[Dict[str, Any]]:
    if not os.path.exists(OUTPUT_FILE):
        return []
    try:
        with open(OUTPUT_FILE, "r") as f:
            return json.load(f)
    except json.JSONDecodeError:
        logger.warning("Không parse được JSON hiện tại, bắt đầu lại")
        return []


def save_to_json(prices: List[Dict[str, Any]]):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    existing = load_existing()
    existing.extend(prices)
    with open(OUTPUT_FILE, "w") as f:
        json.dump(existing, f, indent=2)
    logger.info(f"Đã lưu {len(prices)} records mới. Tổng: {len(existing)}")
    logger.info(f"Output: {os.path.abspath(OUTPUT_FILE)}")


def main():
    logger.info("=" * 60)
    logger.info("FETCH EIA + FRED FEEDSTOCK PRICES")
    logger.info("=" * 60)

    all_prices = []

    # FRED — bắt buộc
    try:
        fred_prices = fetch_all_fred()
        all_prices.extend(fred_prices)
    except Exception as e:
        logger.error(f"FRED fetch failed: {e}", exc_info=True)
        sys.exit(1)

    # EIA — tùy chọn
    eia_prices = fetch_eia_petroleum()
    all_prices.extend(eia_prices)

    if all_prices:
        save_to_json(all_prices)
        print("\n" + "=" * 60)
        print("FETCHED FEEDSTOCK PRICES SUMMARY")
        print("=" * 60)
        for p in all_prices:
            print(f"  {p['commodity']:12} = {p['price']:10.4f} {p['unit']:15} ({p['source']:25} {p['date']})")
        print("=" * 60 + "\n")
    else:
        logger.warning("Không lấy được giá nào")
        sys.exit(1)


if __name__ == "__main__":
    main()
