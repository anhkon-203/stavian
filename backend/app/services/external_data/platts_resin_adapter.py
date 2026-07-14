import logging
from typing import Any, Dict, Optional

from app.services.external_data.adapter_interface import ExternalMarketDataAdapter

logger = logging.getLogger(__name__)


class PlattsResinAdapter(ExternalMarketDataAdapter):
    """Placeholder for future Platts integration.

    Replace the stub methods with actual Platts API/client calls when the
    subscription and endpoint details are available.
    """

    def fetch_brent_price(self) -> Optional[float]:
        raise NotImplementedError("Platts Brent adapter not implemented.")

    def fetch_fx_rates(self) -> Dict[str, Optional[float]]:
        raise NotImplementedError("Platts FX adapter not implemented.")

    def fetch_freight_index(self) -> Optional[float]:
        raise NotImplementedError("Platts freight adapter not implemented.")

    def fetch_resin_prices(self, usd_cny: Optional[float]) -> Dict[str, Optional[float]]:
        raise NotImplementedError("Platts resin adapter not implemented.")
