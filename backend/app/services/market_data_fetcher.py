"""
market_data_fetcher.py
-----------------------
Tu dong fetch du lieu thi truong tu cac nguon mien phi:
  - Brent Crude:  FRED API (primary) -> yfinance BZ=F (fallback)
  - USD/VND, USD/CNY: open.er-api.com (1 call) -> yfinance fallback
  - Freight proxy: yfinance BDRY ETF (proxy Baltic Dry Index)
  - Naphtha proxy: Brent x coefficient (khong co free API thuc)
  - PP/PE/PVC: hop dong tuong lai chinh (main contract) tren San Giao dich
    Hang hoa Dai Lien (DCE, Trung Quoc) qua Sina Finance, quy doi CNY -> USD
    bang ty gia usd_cny cung ngay. PE khong co future rieng o TQ nen dung
    L0 (LLDPE) lam proxy. Day la gia futures noi dia TQ, KHONG phai gia
    spot nhap khau khu vuc DNA -> chi mang tinh tham chieu xu huong.
"""

import json
import logging
import re
from datetime import date
from typing import Optional

import yfinance as yf
import requests

from app.core.config import settings

logger = logging.getLogger(__name__)

FRED_BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

# DCE main-contract symbols (Sina Finance) dung lam nguon gia PP/PE/PVC
DCE_SYMBOLS = {
    "price_pp": "PP0",   # Polypropylene
    "price_pvc": "V0",   # PVC
    "price_pe": "L0",    # LLDPE - proxy cho PE (TQ khong co future PE thuan)
}


def _fred_latest(series_id: str, limit: int = 10) -> Optional[float]:
    try:
        params = {
            "series_id": series_id,
            "api_key": settings.FRED_API_KEY,
            "file_type": "json",
            "sort_order": "desc",
            "limit": limit,
        }
        r = requests.get(FRED_BASE_URL, params=params, timeout=12)
        r.raise_for_status()
        obs = [o for o in r.json().get("observations", []) if o["value"] != "."]
        if obs:
            return float(obs[0]["value"])
    except Exception as e:
        logger.warning(f"FRED {series_id} fetch failed: {e}")
    return None


def _yf_close(ticker: str, period: str = "5d") -> Optional[float]:
    try:
        hist = yf.Ticker(ticker).history(period=period)
        close = hist["Close"].dropna()
        if not close.empty:
            return float(close.iloc[-1])
    except Exception as e:
        logger.warning(f"yfinance {ticker} fetch failed: {e}")
    return None


def _er_api_rates() -> Optional[dict]:
    try:
        r = requests.get("https://open.er-api.com/v6/latest/USD", timeout=10)
        r.raise_for_status()
        d = r.json()
        rates = d.get("rates", {})
        return {"usd_vnd": rates.get("VND"), "usd_cny": rates.get("CNY")}
    except Exception as e:
        logger.warning(f"open.er-api.com fetch failed: {e}")
    return None


def fetch_brent_price() -> Optional[float]:
    """USD/barrel — FRED primary, yfinance fallback."""
    val = _fred_latest("DCOILBRENTEU")
    if val:
        return val
    return _yf_close("BZ=F")


def fetch_fx_rates() -> dict:
    """USD/VND and USD/CNY — open.er-api.com primary, yfinance fallback."""
    result = _er_api_rates()
    if result and result.get("usd_vnd") and result.get("usd_cny"):
        return result
    return {"usd_vnd": _yf_close("USDVND=X"), "usd_cny": _yf_close("USDCNY=X")}


def fetch_freight_index() -> Optional[float]:
    """BDRY ETF as Baltic Dry Index proxy, scaled to represent freight index in USD/FEU."""
    val = _yf_close("BDRY")
    if val:
        return round(val * 150.0, 2)
    return None


def fetch_naphtha_proxy(brent_price: Optional[float] = None) -> Optional[float]:
    val = _fred_latest("WPU0551", limit=5)
    if val:
        return val
    if brent_price and brent_price > 0:
        return round(brent_price * 0.87 * 8.5, 2)
    return None


def _dce_daily_kline(symbol: str) -> Optional[list]:
    """Daily OHLC kline cho hop dong tuong lai chinh DCE, qua Sina Finance."""
    url = (
        "https://stock2.finance.sina.com.cn/futures/api/jsonp.php/"
        f"var%20_x=/InnerFuturesNewService.getDailyKLine?symbol={symbol}"
    )
    try:
        r = requests.get(
            url,
            headers={"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        r.raise_for_status()
        m = re.search(r"\((\[.*\])\)", r.text)
        if not m:
            return None
        return json.loads(m.group(1))
    except Exception as e:
        logger.warning(f"Sina DCE kline {symbol} fetch failed: {e}")
        return None


def fetch_resin_prices_cny() -> dict:
    """
    Gia dong cua gan nhat (CNY/ton) cua hop dong tuong lai chinh PP/PVC/PE(proxy L)
    tren San Giao dich Hang hoa Dai Lien (DCE), qua Sina Finance.
    """
    result = {}
    for field, symbol in DCE_SYMBOLS.items():
        kline = _dce_daily_kline(symbol)
        if kline:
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
    except Exception as e:
        errors.append(f"brent: {e}")

    try:
        fx = fetch_fx_rates()
        if fx.get("usd_vnd"):
            values["usd_vnd"] = round(float(fx["usd_vnd"]), 0)
        if fx.get("usd_cny"):
            values["usd_cny"] = round(float(fx["usd_cny"]), 4)
    except Exception as e:
        errors.append(f"fx_rates: {e}")

    try:
        freight = fetch_freight_index()
        if freight:
            values["freight_index"] = round(freight, 4)
    except Exception as e:
        errors.append(f"freight: {e}")

    try:
        naphtha = fetch_naphtha_proxy(values.get("price_brent"))
        if naphtha:
            values["price_naphtha"] = round(naphtha, 2)
    except Exception as e:
        errors.append(f"naphtha: {e}")

    # PP/PE/PVC: hop dong tuong lai DCE (CNY/ton) -> quy doi USD/ton bang usd_cny.
    # Neu ty gia moi khong fetch duoc, fallback ve ty gia gan nhat da luu trong DB.
    usd_cny = values.get("usd_cny") or (last.usd_cny if last else None)
    if usd_cny:
        try:
            resin_cny = fetch_resin_prices_cny()
            for field, cny_price in resin_cny.items():
                values[field] = round(cny_price / usd_cny, 2)
        except Exception as e:
            errors.append(f"resin_prices: {e}")

    if not values:
        return {"date": str(today), "fields_updated": [], "values": {}, "errors": errors or ["All fetches failed"]}

    if existing:
        for k, v in values.items():
            setattr(existing, k, v)
        db.commit()
        db.refresh(existing)
    else:
        # Carry forward resin prices khi khong fetch duoc gia moi (VD: ty gia CNY thieu).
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

    logger.info(f"Market data synced for {today}: {values}")
    return {"date": str(today), "fields_updated": list(values.keys()), "values": values, "errors": errors}
