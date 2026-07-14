import logging
from typing import Optional

import yfinance as yf

from app.services.external_data.adapter_interface import ExternalMarketDataAdapter

logger = logging.getLogger(__name__)


class YfinanceFreightIndexAdapter(ExternalMarketDataAdapter):
    """Freight source chain: yfinance BDRY ETF proxy -> scaled freight index."""

    def fetch_brent_price(self) -> Optional[float]:
        raise NotImplementedError("Use FredYfinanceBrentAdapter for Brent.")

    def fetch_fx_rates(self) -> dict:
        raise NotImplementedError("Use ErApiYfinanceFxAdapter for FX.")

    def fetch_freight_index(self) -> Optional[float]:
        return self._fetch_bdry_proxy()

    def fetch_resin_prices(self, usd_cny: Optional[float]) -> dict:
        raise NotImplementedError("Use DceResinAdapter for resin prices.")

    def _fetch_bdry_proxy(self, period: str = "5d") -> Optional[float]:
        try:
            history = yf.Ticker("BDRY").history(period=period)
            close = history["Close"].dropna()
            if not close.empty:
                return round(float(close.iloc[-1]) * 150.0, 2)
        except Exception as exc:
            logger.warning("yfinance BDRY fetch failed: %s", exc)
        return None
