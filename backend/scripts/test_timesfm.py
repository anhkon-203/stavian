#!/usr/bin/env python3
"""
Test TimesFM 2.5 end-to-end với PP price data.
Load model từ HuggingFace, feed data thực, in kết quả forecast.

Usage: python scripts/test_timesfm.py
"""
import os
import sys
import json
import logging
import time
import sqlite3
from datetime import datetime, timedelta
from typing import Optional, List

import pandas as pd
import numpy as np
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

load_dotenv()

# Thêm backend vào path để import app modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
JSON_FILE = os.path.join(DATA_DIR, "plastic_prices.json")
DB_FILE = os.path.join(os.path.dirname(__file__), "..", "stavian.db")

MIN_DATA_POINTS = 10


def load_pp_from_json() -> Optional[pd.Series]:
    """Load chuỗi giá PP từ JSON file (output của scraper/fetcher)."""
    if not os.path.exists(JSON_FILE):
        logger.warning(f"Không tìm thấy JSON file: {JSON_FILE}")
        logger.info("Chạy fetch_eia_feedstock.py trước để tạo file này")
        return None

    try:
        with open(JSON_FILE, "r") as f:
            data = json.load(f)

        pp_records = [r for r in data if r.get("commodity") in ("PP", "RESIN_IDX")]
        if not pp_records:
            logger.warning("Không có records PP trong JSON")
            return None

        df = pd.DataFrame(pp_records)
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").drop_duplicates("date")

        series = pd.Series(df["price"].values, index=df["date"], name="PP_price")
        logger.info(f"JSON: {len(series)} PP/RESIN records ({series.index[0].date()} → {series.index[-1].date()})")
        return series

    except Exception as e:
        logger.error(f"Lỗi đọc JSON: {e}")
        return None


def load_pp_from_db() -> Optional[pd.Series]:
    """Load lịch sử giá PP từ stavian.db (seed data)."""
    if not os.path.exists(DB_FILE):
        logger.warning(f"Không tìm thấy DB: {DB_FILE}")
        return None

    try:
        conn = sqlite3.connect(DB_FILE)
        df = pd.read_sql_query(
            "SELECT date, price_pp FROM price_data WHERE price_pp > 0 ORDER BY date",
            conn,
            parse_dates=["date"],
        )
        conn.close()

        if df.empty:
            logger.warning("price_data trong DB rỗng hoặc price_pp = 0")
            return None

        series = pd.Series(df["price_pp"].values, index=df["date"], name="PP_price")
        logger.info(f"DB: {len(series)} records ({series.index[0].date()} → {series.index[-1].date()})")
        return series

    except Exception as e:
        logger.error(f"Lỗi đọc DB: {e}")
        return None


def combine(json_s: Optional[pd.Series], db_s: Optional[pd.Series]) -> Optional[pd.Series]:
    """Gộp hai series, ưu tiên JSON (data mới hơn) khi trùng ngày."""
    if json_s is None and db_s is None:
        return None
    if json_s is None:
        return db_s
    if db_s is None:
        return json_s

    combined = pd.concat([db_s, json_s])
    combined = combined[~combined.index.duplicated(keep="last")]
    combined = combined.sort_index()
    logger.info(f"Sau khi gộp: {len(combined)} records tổng")
    return combined


def load_model():
    """
    Load TimesFMModelWrapper từ app.services.forecasting.timesfm_model.
    Raise rõ ràng nếu import fail hoặc model không enable được.
    """
    try:
        logger.info("Import TimesFMModelWrapper...")
        from app.services.forecasting.timesfm_model import TimesFMModelWrapper
    except ImportError as e:
        logger.error(f"ImportError: {e}")
        logger.error("Hãy chắc chắn đã: pip install timesfm[torch]")
        raise

    logger.info("Khởi tạo TimesFMModelWrapper (có thể mất vài phút lần đầu)...")
    t0 = time.time()

    try:
        model = TimesFMModelWrapper()
    except RuntimeError as e:
        logger.error(f"TimesFM không load được: {e}")
        logger.error("Kiểm tra: HF_TOKEN trong .env, kết nối internet, RAM/GPU đủ không")
        raise
    except Exception as e:
        logger.error(f"Lỗi không mong đợi khi load model: {e}", exc_info=True)
        raise

    elapsed = time.time() - t0
    logger.info(f"Model loaded trong {elapsed:.1f}s | enabled={model.enabled}")

    if not model.enabled:
        raise RuntimeError("TimesFMModelWrapper.enabled = False sau khi khởi tạo")

    return model, elapsed


def run_forecast(model, series: pd.Series, steps: int = 28) -> np.ndarray:
    """Gọi model.forecast() và trả về array."""
    logger.info(f"Forecasting {steps} steps với {len(series)} history points...")
    t0 = time.time()

    forecast = model.forecast(series, steps=steps)

    elapsed = time.time() - t0
    logger.info(f"Forecast xong trong {elapsed:.1f}s | shape={forecast.shape}")
    return forecast


def print_results(series: pd.Series, forecast: np.ndarray, load_time: float):
    last_date = series.index[-1]
    last_price = series.iloc[-1]

    print("\n" + "=" * 70)
    print("TIMESFM 2.5 - FORECAST RESULTS")
    print("=" * 70)
    print(f"Model load time    : {load_time:.1f}s")
    print(f"History points     : {len(series)}")
    print(f"Latest price       : {last_price:.2f} (date: {last_date.date()})")
    print(f"Forecast horizon   : {len(forecast)} days")
    print("-" * 70)
    print(f"{'Day':>5}  {'Date':>12}  {'Forecast':>10}  {'Change':>10}")
    print("-" * 70)

    for day in [1, 7, 14, 21, 28]:
        if day <= len(forecast):
            fc_date = last_date + timedelta(days=day)
            fc_price = forecast[day - 1]
            change_pct = ((fc_price - last_price) / last_price * 100) if last_price else 0
            sign = "+" if change_pct >= 0 else ""
            print(f"{day:>5}  {str(fc_date.date()):>12}  {fc_price:>10.2f}  {sign}{change_pct:>8.2f}%")

    print("=" * 70)

    # Kiểm tra sanity: forecast không nên toàn NaN hay 0
    if np.all(np.isnan(forecast)):
        logger.error("CẢNH BÁO: Toàn bộ forecast là NaN!")
    elif np.all(forecast == 0):
        logger.error("CẢNH BÁO: Toàn bộ forecast là 0!")
    else:
        print(f"\nStatus: OK — forecast valid\n")


def main():
    logger.info("=" * 70)
    logger.info("TEST TIMESFM 2.5 END-TO-END")
    logger.info("=" * 70)

    # Bước 1: Load data
    logger.info("\n--- Bước 1: Load PP price series ---")
    json_s = load_pp_from_json()
    db_s = load_pp_from_db()
    series = combine(json_s, db_s)

    if series is None or len(series) < MIN_DATA_POINTS:
        count = len(series) if series is not None else 0
        logger.error(f"Không đủ data: có {count} points, cần ít nhất {MIN_DATA_POINTS}")
        logger.info("Hãy chạy: python scripts/fetch_eia_feedstock.py để lấy thêm data")
        sys.exit(1)

    # Bước 2: Load model
    logger.info("\n--- Bước 2: Load TimesFM model ---")
    try:
        model, load_time = load_model()
    except Exception:
        sys.exit(1)

    # Bước 3: Forecast
    logger.info("\n--- Bước 3: Forecast ---")
    try:
        forecast = run_forecast(model, series, steps=28)
    except Exception as e:
        logger.error(f"Forecast thất bại: {e}", exc_info=True)
        sys.exit(1)

    # Bước 4: In kết quả
    logger.info("\n--- Bước 4: Kết quả ---")
    print_results(series, forecast, load_time)

    logger.info("TEST HOÀN TẤT")


if __name__ == "__main__":
    main()
