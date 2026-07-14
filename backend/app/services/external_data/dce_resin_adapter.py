import json
import logging
import re
from typing import Any, Dict, Optional

import requests

from app.services.external_data.adapter_interface import ExternalMarketDataAdapter

logger = logging.getLogger(__name__)

DCE_SYMBOLS = {
    "price_pp": "PP0",
    "price_pvc": "V0",
    "price_pe": "L0",
}


class DceResinAdapter(ExternalMarketDataAdapter):
    """Resin source chain: DCE main-contract symbols via Sina Finance."""

    def fetch_brent_price(self) -> Optional[float]:
        raise NotImplementedError("Use FredYfinanceBrentAdapter for Brent.")

    def fetch_fx_rates(self) -> dict:
        raise NotImplementedError("Use ErApiYfinanceFxAdapter for FX.")

    def fetch_freight_index(self) -> Optional[float]:
        raise NotImplementedError("Use YfinanceFreightIndexAdapter for freight.")

    def fetch_resin_prices(self, usd_cny: Optional[float]) -> Dict[str, Optional[float]]:
        if not usd_cny or usd_cny <= 0:
            logger.warning("DCE resin adapter skipped: invalid USD/CNY rate.")
            return {}

        result: Dict[str, Optional[float]] = {}
        for field, symbol in DCE_SYMBOLS.items():
            kline = self._dce_daily_kline(symbol)
            if not kline:
                continue
            try:
                cny_price = float(kline[-1]["c"])
                result[field] = round(cny_price / float(usd_cny), 2)
            except (KeyError, ValueError, IndexError, TypeError) as exc:
                logger.warning("DCE %s parse failed: %s", symbol, exc)
        return result

    def _dce_daily_kline(self, symbol: str) -> Optional[list]:
        url = (
            "https://stock2.finance.sina.com.cn/futures/api/jsonp.php/"
            f"var%20_x=/InnerFuturesNewService.getDailyKLine?symbol={symbol}"
        )
        try:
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
