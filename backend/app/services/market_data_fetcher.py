"""
market_data_fetcher.py
-----------------------
Standardized external market data fetcher using provider adapters.

Current provider coverage:
- Brent: FRED -> yfinance
- FX: open.er-api.com -> yfinance
- Freight proxy: yfinance BDRY ETF
- Resin: DCE main contracts via Sina Finance -> convert CNY->USD

When Platts/ICIS/route freight integrations are ready, they can be added
as adapters in app/services/external_data and registered here without
changing downstream services.
"""

import logging
from datetime import date
from typing import Optional

from app.services.external_data.fred_yfinance_brent_adapter import FredYfinanceBrentAdapter
from app.services.external_data.er_api_yfinance_fx_adapter import ErApiYfinanceFxAdapter
from app.services.external_data.yfinance_freight_index_adapter import YfinanceFreightIndexAdapter
from app.services.external_data.dce_resin_adapter import DceResinAdapter

logger = logging.getLogger(__name__)

DCE_SYMBOLS = {
    "price_pvc": "V0",
    "price_pe": "L0",
}

brent_adapter = FredYfinanceBrentAdapter()
fx_adapter = ErApiYfinanceFxAdapter()
freight_adapter = YfinanceFreightIndexAdapter()
resin_adapter = DceResinAdapter()


def fetch_brent_price() -> Optional[float]:
    """USD/barrel via registered Brent adapter."""
    return brent_adapter.fetch_brent_price()


def fetch_fx_rates() -> dict:
    """USD/VND and USD/CNY via registered FX adapter."""
    return fx_adapter.fetch_fx_rates() or {}


def fetch_freight_index() -> Optional[float]:
    """Freight proxy via registered freight adapter."""
    return freight_adapter.fetch_freight_index()


def fetch_naphtha_proxy(brent_price: Optional[float] = None) -> Optional[float]:
    """Naphtha proxy derived from FRED or Brent fallback."""
    val = _fred_latest("WPU0551", limit=5)
    if val:
        return val
    if brent_price and brent_price > 0:
        return round(brent_price * 0.87 * 8.5, 2)
    return None


def _fred_latest(series_id: str, limit: int = 10) -> Optional[float]:
    try:
        from app.core.config import settings
        import requests

        base_url = "https://api.stlouisfed.org/fred/series/observations"
        params = {
            "series_id": series_id,
            "api_key": settings.FRED_API_KEY,
            "file_type": "json",
            "sort_order": "desc",
            "limit": limit,
        }
        response = requests.get(base_url, params=params, timeout=12)
        response.raise_for_status()
        observations = [o for o in response.json().get("observations", []) if o["value"] != "."]
        if observations:
            return float(observations[0]["value"])
    except Exception as exc:
        logger.warning("FRED %s fetch failed: %s", series_id, exc)
    return None


def _dce_daily_kline(symbol: str) -> Optional[list]:
    import json
    import re

    url = (
        "https://stock2.finance.sina.com.cn/futures/api/jsonp.php/"
        f"var%20_x=/InnerFuturesNewService.getDailyKLine?symbol={symbol}"
    )
    try:
        import requests

        response = requests.get(
            url,
            headers={"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        response.raise_for_status()
        match = re.search(r"\((\[.*\])\)", response.text)
        if not match:
            return None
        return json.loads(match.group(1))
    except Exception as exc:
        logger.warning("Sina DCE kline %s fetch failed: %s", symbol, exc)
        return None


def fetch_resin_prices_cny() -> dict:
    """Return resin prices from DCE in CNY."""
    result = {}
    for field, symbol in DCE_SYMBOLS.items():
        kline = _dce_daily_kline(symbol)
        if not kline:
            continue
        try:
            result[field] = float(kline[-1]["c"])
        except (KeyError, ValueError, IndexError, TypeError):
            pass
    return result


def sync_today_market_data(db) -> dict:
    """Fetch all market data and upsert into DB for today."""
    from app.models.schema import PriceData

    today = date.today()
    errors = []
    values = {}

    existing = db.query(PriceData).filter(PriceData.date == today).first()
    last = (
        existing
        or db.query(PriceData).filter(PriceData.date < today).order_by(PriceData.date.desc()).first()
    )

    try:
        brent = fetch_brent_price()
        if brent:
            values["price_brent"] = round(brent, 2)
    except Exception as exc:
        errors.append(f"brent: {exc}")

    try:
        fx = fetch_fx_rates()
        if fx.get("usd_vnd"):
            values["usd_vnd"] = round(float(fx["usd_vnd"]), 0)
        if fx.get("usd_cny"):
            values["usd_cny"] = round(float(fx["usd_cny"]), 4)
    except Exception as exc:
        errors.append(f"fx_rates: {exc}")

    try:
        freight = fetch_freight_index()
        if freight:
            values["freight_index"] = round(freight, 4)
    except Exception as exc:
        errors.append(f"freight: {exc}")

    try:
        naphtha = fetch_naphtha_proxy(values.get("price_brent"))
        if naphtha:
            values["price_naphtha"] = round(naphtha, 2)
    except Exception as exc:
        errors.append(f"naphtha: {exc}")

    # Lấy giá PP từ Excel Book2.xlsx
    try:
        import os
        import pandas as pd
        from datetime import datetime, timedelta
        excel_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "Book2.xlsx"))
        if os.path.exists(excel_path):
            excel_df = pd.read_excel(excel_path, sheet_name='Sheet1', skiprows=2)
            excel_df.columns = ['Date', 'Price']
            excel_df = excel_df[excel_df['Date'].notna()]
            excel_df = excel_df[excel_df['Date'] != 'AssessDate']
            
            def parse_excel_date(val):
                try:
                    val = float(val)
                    return (datetime(1899, 12, 30) + timedelta(days=val)).date()
                except Exception:
                    try:
                        return pd.to_datetime(val).date()
                    except Exception:
                        return None
                        
            excel_df['Date'] = excel_df['Date'].apply(parse_excel_date)
            excel_df['Price'] = pd.to_numeric(excel_df['Price'], errors='coerce')
            excel_df = excel_df.dropna().sort_values(by='Date')
            
            # Lấy giá PP của ngày hôm nay hoặc gần nhất trước đó
            price_val = None
            for _, row in excel_df.iterrows():
                if row['Date'] <= today:
                    price_val = float(row['Price'])
                else:
                    break
            if price_val:
                values["price_pp"] = price_val
                logger.info(f"[ExcelPP] Synced price_pp = {price_val} for {today}")
        else:
            logger.warning(f"Excel file not found at {excel_path}, price_pp will fallback to last value")
    except Exception as exc:
        errors.append(f"excel_pp: {exc}")

    usd_cny = values.get("usd_cny") or (last.usd_cny if last else None)
    if usd_cny:
        try:
            resin_cny = fetch_resin_prices_cny()
            for field, cny_price in resin_cny.items():
                values[field] = round(cny_price / float(usd_cny), 2)
        except Exception as exc:
            errors.append(f"resin_prices: {exc}")

    if not values:
        return {"date": str(today), "fields_updated": [], "values": {}, "errors": errors or ["All fetches failed"]}

    if existing:
        for k, v in values.items():
            setattr(existing, k, v)
        db.commit()
        db.refresh(existing)
    else:
        new_row = PriceData(
            date=today,
            price_pp=values.get("price_pp", last.price_pp if last else 0.0),
            price_pe=values.get("price_pe", last.price_pe if last else 0.0),
            price_pvc=values.get("price_pvc", last.price_pvc if last else 0.0),
            price_brent=values.get("price_brent", 0.0),
            price_naphtha=values.get("price_naphtha", 0.0),
            freight_index=values.get("freight_index", 0.0),
            usd_vnd=values.get("usd_vnd", 0.0),
            usd_cny=values.get("usd_cny", 0.0),
            price_resin_idx=last.price_resin_idx if last else 0.0,
        )
        db.add(new_row)
        db.commit()

    logger.info("Market data synced for %s: %s", today, values)
    return {"date": str(today), "fields_updated": list(values.keys()), "values": values, "errors": errors}
