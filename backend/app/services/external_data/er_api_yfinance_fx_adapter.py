import logging
from typing import Any, Dict, Optional

import yfinance as yf

from app.services.external_data.adapter_interface import ExternalMarketDataAdapter

logger = logging.getLogger(__name__)


class ErApiYfinanceFxAdapter(ExternalMarketDataAdapter):
    """FX source chain: open.er-api.com primary -> yfinance fallback."""

    def fetch_brent_price(self) -> Optional[float]:
        raise NotImplementedError("Use FredYfinanceBrentAdapter for Brent.")

    def fetch_fx_rates(self) -> Dict[str, Optional[float]]:
        return self._er_api_rates() or self._yf_fallback()

    def fetch_freight_index(self) -> Optional[float]:
        raise NotImplementedError("Use YfinanceFreightIndexAdapter for freight.")

    def fetch_resin_prices(self, usd_cny: Optional[float]) -> Dict[str, Optional[float]]:
        raise NotImplementedError("Use DceResinAdapter for resin prices.")

    def _er_api_rates(self) -> Optional[Dict[str, Optional[float]]]:
        try:
            response = requests_get("https://open.er-api.com/v6/latest/USD", timeout=10)
            response.raise_for_status()
            rates = response.json().get("rates", {})
            return {
                "usd_vnd": rates.get("VND"),
                "usd_cny": rates.get("CNY"),
            }
        except Exception as exc:
            logger.warning("open.er-api.com fetch failed: %s", exc)
        return None

    def _yf_fallback(self) -> Dict[str, Optional[float]]:
        usd_vnd = self._yf_close("USDVND=X")
        usd_cny = self._yf_close("USDCNY=X")
        return {"usd_vnd": usd_vnd, "usd_cny": usd_cny}

    @staticmethod
    def _yf_close(ticker: str, period: str = "5d") -> Optional[float]:
        try:
            history = yf.Ticker(ticker).history(period=period)
            close = history["Close"].dropna()
            if not close.empty:
                return float(close.iloc[-1])
        except Exception as exc:
            logger.warning("yfinance %s fetch failed: %s", ticker, exc)
        return None


try:  # pragma: no cover - tiny wrapper for testability
    from requests import get as requests_get  # type: ignore
except ImportError:  # pragma: no cover
    import urllib.request

    def requests_get(url, timeout=10):  # type: ignore
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return type("Resp", (), {"json": lambda self=response: __import__("json").loads(self.read().decode("utf-8")), "raise_for_status": lambda self: None})()
