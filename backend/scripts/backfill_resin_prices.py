#!/usr/bin/env python3
"""
backfill_resin_prices.py
-------------------------
Backfill gia lich su PP/PE/PVC trong bang price_data bang gia dong cua
hop dong tuong lai chinh (DCE, Trung Quoc) qua Sina Finance, quy doi
CNY -> USD bang usd_cny da luu san cho tung ngay.

Chi UPDATE cot price_pp/price_pe/price_pvc cua bang price_data hien co.
KHONG dong den bang nao khac, KHONG drop/re-create schema.

Usage: python scripts/backfill_resin_prices.py
"""
import os
import sys
import bisect
import logging
from datetime import datetime

sys.path.append(os.path.abspath(os.path.dirname(os.path.dirname(__file__))))

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

from app.core.database import SessionLocal
from app.models.schema import PriceData
from app.services.market_data_fetcher import _dce_daily_kline, DCE_SYMBOLS


def _load_kline_series(symbol: str) -> tuple:
    """Tra ve (sorted_dates, close_by_date) tu Sina DCE kline."""
    kline = _dce_daily_kline(symbol)
    if not kline:
        raise RuntimeError(f"Khong fetch duoc kline cho symbol {symbol}")
    close_by_date = {}
    for row in kline:
        try:
            d = datetime.strptime(row["d"], "%Y-%m-%d").date()
            close_by_date[d] = float(row["c"])
        except (KeyError, ValueError):
            continue
    sorted_dates = sorted(close_by_date.keys())
    logger.info(f"{symbol}: {len(sorted_dates)} phien, {sorted_dates[0]} -> {sorted_dates[-1]}")
    return sorted_dates, close_by_date


def _closest_close(target_date, sorted_dates, close_by_date):
    """Gia dong cua phien giao dich gan nhat <= target_date (ffill cho ngay nghi)."""
    idx = bisect.bisect_right(sorted_dates, target_date) - 1
    if idx < 0:
        return None
    return close_by_date[sorted_dates[idx]]


def backfill():
    logger.info("Fetching DCE kline cho PP/PVC/PE(L proxy)...")
    series = {field: _load_kline_series(symbol) for field, symbol in DCE_SYMBOLS.items()}

    db = SessionLocal()
    try:
        rows = db.query(PriceData).order_by(PriceData.date).all()
        logger.info(f"Backfilling {len(rows)} rows trong price_data...")

        updated = 0
        skipped = 0
        for row in rows:
            if not row.usd_cny or row.usd_cny <= 0:
                skipped += 1
                continue
            for field, (sorted_dates, close_by_date) in series.items():
                cny_price = _closest_close(row.date, sorted_dates, close_by_date)
                if cny_price is not None:
                    setattr(row, field, round(cny_price / row.usd_cny, 2))
            updated += 1

        db.commit()
        logger.info(f"Da cap nhat {updated} rows, bo qua {skipped} rows (thieu usd_cny).")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    backfill()
