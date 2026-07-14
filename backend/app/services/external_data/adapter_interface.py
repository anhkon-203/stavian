from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class ExternalMarketDataAdapter(ABC):
    """Standardized interface for external market data providers."""

    @abstractmethod
    def fetch_brent_price(self) -> Optional[float]:
        """Return latest Brent price in USD/barrel."""

    @abstractmethod
    def fetch_fx_rates(self) -> Dict[str, Optional[float]]:
        """Return FX rates dict, typically including usd_vnd and usd_cny."""

    @abstractmethod
    def fetch_freight_index(self) -> Optional[float]:
        """Return freight index value suitable for route scaling."""

    @abstractmethod
    def fetch_resin_prices(self, usd_cny: Optional[float]) -> Dict[str, Optional[float]]:
        """Return resin prices dict, typically price_pp/pe/pvc in USD/ton.

        Implementations may need a USD/CNY rate to convert CNY quotes.
        """


class FreightRateProvider(ABC):
    """Provider for route-specific freight rate data."""

    @abstractmethod
    def get_supported_routes(self) -> List[Dict[str, Any]]:
        """Return list of routes this provider can supply."""

    @abstractmethod
    def fetch_route_rates(
        self,
        origin_port: Optional[str] = None,
        destination_port: Optional[str] = None,
        container_type: str = "FEU",
    ) -> List[Dict[str, Any]]:
        """Return freight rate records for matching routes.

        Each record should contain:
        - origin_port / destination_port
        - rate_usd_per_container
        - currency, container_type, validity_start/end
        - source/provider name
        """

    @abstractmethod
    def name(self) -> str:
        """Provider name for audit/traceability."""
