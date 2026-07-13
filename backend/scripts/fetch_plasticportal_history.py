#!/usr/bin/env python3
"""
Fetch historical plastic prices from plasticportal.eu.
URL pattern: /price-reports/YEAR/WEEK  (e.g. /price-reports/2022/10)
Returns actual historical data for each week — no Livewire AJAX needed.

Writes weekly PP/PE/PVC prices to stavian.db (price_data table).

Usage:
    python scripts/fetch_plasticportal_history.py
    python scripts/fetch_plasticportal_history.py --dry-run
    python scripts/fetch_plasticportal_history.py --from-year 2020
    python scripts/fetch_plasticportal_history.py --from-year 2020 --delay 1.5
"""
import os
import sys
import re
import time
import logging
import sqlite3
import argparse
from datetime import date
from typing import Optional, Dict, List

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

load_dotenv()

BASE_URL = "https://www.plasticportal.eu/price-reports"
DB_FILE = os.path.join(os.path.dirname(__file__), "..", "stavian.db")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}

# Grade priority per DB column — tên polymer thực tế trên plasticportal.eu
PRIORITY_GRADES = {
    "price_pp":  ["pph im", "ppc", "pph raffia", "ppr", "pp im", "pp gp", "pp rcp", "pp film"],
    "price_pe":  ["hdpe bm", "hdpe im", "hdpe film", "hdpe pipe (100)", "hdpe pipe", "lldpe c4", "(m)lldpe c6", "ldpe film", "ldpe gp"],
    "price_pvc": ["s pvc", "pvc s", "p pvc", "pvc p"],
}


def _week_to_date(year: int, week: int) -> Optional[date]:
    try:
        return date.fromisocalendar(year, week, 1)
    except ValueError:
        return None


def _parse_price(text: str) -> Optional[float]:
    cleaned = re.sub(r"[^\d.]", "", text.replace(",", ".").replace("\xa0", "").replace(" ", ""))
    if not cleaned:
        return None
    try:
        v = float(cleaned)
        return v if 100.0 <= v <= 8000.0 else None
    except ValueError:
        return None


def _parse_html_table(html: bytes) -> Dict[str, Optional[float]]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table")
    if not table:
        return {}

    rows: Dict[str, float] = {}
    for row in table.find_all("tr"):
        cells = row.find_all(["td", "th"])
        if len(cells) < 2:
            continue
        name = cells[0].get_text(strip=True).lower()
        price = _parse_price(cells[1].get_text(strip=True))
        if name and price:
            rows[name] = price

    result: Dict[str, Optional[float]] = {}
    for col, grades in PRIORITY_GRADES.items():
        result[col] = next((rows[g] for g in grades if g in rows), None)

    return result


def fetch_week(session: requests.Session, year: int, week: int, retries: int = 3) -> Optional[Dict[str, Optional[float]]]:
    url = f"{BASE_URL}/{year}/{week}"
    for attempt in range(retries):
        try:
            resp = session.get(url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            return _parse_html_table(resp.content)
        except requests.RequestException as e:
            logger.warning("  %d-%d attempt %d: %s", year, week, attempt + 1, e)
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    return None


def get_available_weeks(from_year: int) -> List[tuple]:
    """
    Lay danh sach (year, week) tu select tren trang chinh, hoac generate thu cong.
    Tra ve list sap xep tang dan (cu nhat truoc).
    """
    try:
        r = requests.get(BASE_URL, headers=HEADERS, timeout=15)
        r.raise_for_status()
        soup = BeautifulSoup(r.content, "lxml")
        select = soup.find("select", attrs={"wire:model": "filterWeek"})
        if select:
            pairs = []
            for opt in select.find_all("option"):
                val = opt.get("value", "")
                m = re.match(r"^(\d{4})-(\d+)$", val)
                if m:
                    y, w = int(m.group(1)), int(m.group(2))
                    if y >= from_year:
                        pairs.append((y, w))
            pairs.sort()
            logger.info("Tim thay %d weeks tren trang (tu %d)", len(pairs), from_year)
            return pairs
    except Exception as e:
        logger.warning("Khong lay duoc select list: %s — generate thu cong", e)

    # Fallback: generate tat ca cac tuan tu from_year den nam hien tai
    pairs = []
    current_year = date.today().year
    for year in range(from_year, current_year + 1):
        max_week = date(year, 12, 28).isocalendar()[1]
        for week in range(1, max_week + 1):
            pairs.append((year, week))
    return pairs


def update_db(conn: sqlite3.Connection, row_date: date, prices: Dict[str, Optional[float]]) -> bool:
    """
    Chi UPDATE rows da ton tai trong DB — khong INSERT moi.
    DB da co day du cac ngay tu Yahoo Finance (price_brent, usd_vnd, v.v.),
    nhung gia nhua la du lieu uoc tinh. Ta chi cap nhat cac cot nhua bang gia thuc.
    Tra ve True neu row duoc update, False neu ngay chua co trong DB.
    """
    updates = {k: v for k, v in prices.items() if v is not None}
    if not updates:
        return False

    date_str = row_date.isoformat()
    existing = conn.execute("SELECT id FROM price_data WHERE date = ?", (date_str,)).fetchone()
    if not existing:
        return False

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    conn.execute(
        f"UPDATE price_data SET {set_clause} WHERE date = ?",
        list(updates.values()) + [date_str],
    )
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Fetch nhung khong ghi DB")
    parser.add_argument("--from-year", type=int, default=2022, help="Lay tu nam nay (default: 2022)")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay giua requests (giay, default: 1.0)")
    args = parser.parse_args()

    logger.info("=" * 65)
    logger.info("FETCH PLASTICPORTAL.EU HISTORICAL DATA")
    logger.info("From year: %d | Dry run: %s | Delay: %.1fs", args.from_year, args.dry_run, args.delay)
    logger.info("URL pattern: %s/YEAR/WEEK", BASE_URL)
    logger.info("=" * 65)

    weeks = get_available_weeks(args.from_year)
    if not weeks:
        logger.error("Khong co week nao de fetch")
        sys.exit(1)

    logger.info("Se fetch %d weeks: %d/%d -> %d/%d",
                len(weeks), weeks[0][0], weeks[0][1], weeks[-1][0], weeks[-1][1])

    conn = None
    if not args.dry_run:
        conn = sqlite3.connect(DB_FILE)
        logger.info("Connected DB: %s", os.path.abspath(DB_FILE))

    session = requests.Session()
    success = skip = fail = 0

    for i, (year, week) in enumerate(weeks):
        row_date = _week_to_date(year, week)
        if not row_date:
            skip += 1
            continue

        prices = fetch_week(session, year, week)

        if prices is None:
            logger.warning("  FAIL %d/%d", year, week)
            fail += 1
        elif not any(prices.values()):
            logger.debug("  EMPTY %d/%d", year, week)
            skip += 1
        else:
            if conn:
                update_db(conn, row_date, prices)
            success += 1

            if i < 5 or success % 10 == 0:
                pp = prices.get("price_pp")
                pe = prices.get("price_pe")
                pvc = prices.get("price_pvc")
                logger.info(
                    "  [%d/%d] %d/%d (%s): PP=%s PE=%s PVC=%s",
                    i + 1, len(weeks), year, week, row_date,
                    f"{pp:.0f}" if pp else "-",
                    f"{pe:.0f}" if pe else "-",
                    f"{pvc:.0f}" if pvc else "-",
                )

        if conn and success > 0 and success % 50 == 0:
            conn.commit()
            logger.info("  Committed %d rows...", success)

        time.sleep(args.delay)

    if conn:
        conn.commit()
        conn.close()

    print("\n" + "=" * 65)
    print("FETCH COMPLETE")
    print("=" * 65)
    print(f"  Total weeks  : {len(weeks)}")
    print(f"  Success      : {success}")
    print(f"  Skipped/empty: {skip}")
    print(f"  Failed       : {fail}")
    if not args.dry_run:
        print(f"  DB           : {DB_FILE}")
    else:
        print("  DRY RUN — DB not modified")
    print("=" * 65)


if __name__ == "__main__":
    main()
