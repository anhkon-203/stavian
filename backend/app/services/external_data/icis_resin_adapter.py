import logging
from typing import Any, Dict, Optional

from app.services.external_data.adapter_interface import ExternalMarketDataAdapter

logger = logging.getLogger(__name__)


class IcisResinAdapter(ExternalMarketDataAdapter):
    """Placeholder for future ICIS integration.

    Replace the stub methods with actual ICIS API/client calls when the
    subscription and endpoint details are available.
    """

    def fetch_brent_price(self) -> Optional[float]:
        raise NotImplementedError("ICIS Brent adapter not implemented.")

    def fetch_fx_rates(self) -> Dict[str, Optional[float]]:
        raise NotImplementedError("ICIS FX adapter not implemented.")

    def fetch_freight_index(self) -> Optional[float]:
        raise NotImplementedError("ICIS freight adapter not implemented.")

    def fetch_resin_prices(self, usd_cny: Optional[float]) -> Dict[str, Optional[float]]:
        raise NotImplementedError("ICIS resin adapter not implemented.")
