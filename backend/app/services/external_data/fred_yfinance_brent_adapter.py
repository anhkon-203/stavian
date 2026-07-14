import logging
from typing import Optional

import requests
import yfinance as yf

from app.services.external_data.adapter_interface import ExternalMarketDataAdapter

logger = logging.getLogger(__name__)


class FredYfinanceBrentAdapter(ExternalMarketDataAdapter):
    """Brent source chain: FRED primary -> yfinance BZ=F fallback."""

    def fetch_brent_price(self) -> Optional[float]:
        return self._fred_latest("DCOILBRENTEU") or self._yf_close("BZ=F")

    def fetch_fx_rates(self) -> dict:
        raise NotImplementedError("Use ErApiYfinanceFxAdapter for FX.")

    def fetch_freight_index(self) -> Optional[float]:
        raise NotImplementedError("Use YfinanceFreightIndexAdapter for freight.")

    def fetch_resin_prices(self, usd_cny: Optional[float]) -> dict:
        raise NotImplementedError("Use DceResinAdapter for resin prices.")

    def _fred_latest(self, series_id: str, limit: int = 10) -> Optional[float]:
        try:
            base_url = "https://api.stlouisfed.org/fred/series/observations"
            params = {
                "series_id": series_id,
                "api_key": self._fred_api_key(),
                "file_type": "json",
                "sort_order": "desc",
                "limit": limit,
            }
            response = requests.get(base_url, params=params, timeout=12)
            response.raise_for_status()
            observations = [
                o for o in response.json().get("observations", []) if o["value"] != "."
            ]
            if observations:
                return float(observations[0]["value"])
        except Exception as exc:
            logger.warning("FRED %s fetch failed: %s", series_id, exc)
        return None

    def _yf_close(self, ticker: str, period: str = "5d") -> Optional[float]:
        try:
            history = yf.Ticker(ticker).history(period=period)
            close = history["Close"].dropna()
            if not close.empty:
                return float(close.iloc[-1])
        except Exception as exc:
            logger.warning("yfinance %s fetch failed: %s", ticker, exc)
        return None

    @staticmethod
    def _fred_api_key() -> str:
        try:
            from app.core.config import settings
            return settings.FRED_API_KEY
        except Exception:
            return ""
