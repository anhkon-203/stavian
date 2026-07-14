"""
freight_route_adapter.py
------------------------
Real freight route provider abstraction.

Supports real external providers when credentials are configured, and
falls back to existing BDRY-based proxy when not.

Environment variables:
- FREIGHT_PROVIDER: currently supported values include `freightos`
- FREIGHTOS_API_KEY: Freightos API key
- FREIGHTOS_BASE_URL: override base URL if needed

Any provider should implement the same contract so `FreightRateProvider`
remains stable even if the source changes.
"""

import logging
import os
from typing import Any, Dict, List, Optional

import requests

from app.services.external_data.adapter_interface import FreightRateProvider

logger = logging.getLogger(__name__)


class FreightosRouteProvider(FreightRateProvider):
    """Freightos-based route provider for real container freight rates."""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None) -> None:
        self.api_key = api_key or os.getenv("FREIGHTOS_API_KEY", "")
        self.base_url = base_url or os.getenv("FREIGHTOS_BASE_URL", "https://api.freightos.com/v1")
        if not self.api_key:
            logger.warning("Freightos API key missing; freight route provider will be unavailable.")

    def name(self) -> str:
        return "freightos"

    def get_supported_routes(self) -> List[Dict[str, Any]]:
        return [{"origin_port": "*", "destination_port": "*", "container_type": "FEU"}]

    def fetch_route_rates(
        self,
        origin_port: Optional[str] = None,
        destination_port: Optional[str] = None,
        container_type: str = "FEU",
    ) -> List[Dict[str, Any]]:
        if not self.api_key:
            return []

        url = f"{self.base_url}/rates"
        params = {
            "origin_port": origin_port,
            "destination_port": destination_port,
            "container_type": container_type,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            response = requests.get(url, headers=headers, params=params, timeout=20)
            response.raise_for_status()
            data = response.json()

            if not isinstance(data, list):
                data = data.get("rates", data.get("data", []))

            results = []
            for item in data:
                results.append(
                    {
                        "origin_port": item.get("origin_port", origin_port),
                        "destination_port": item.get("destination_port", destination_port),
                        "rate_usd_per_container": item.get("rate_usd_per_container")
                        or item.get("rate"),
                        "currency": item.get("currency", "USD"),
                        "container_type": item.get("container_type", container_type),
                        "validity_start": item.get("validity_start"),
                        "validity_end": item.get("validity_end"),
                        "source": self.name(),
                    }
                )
            return results
        except Exception as exc:
            logger.warning("Freightos route fetch failed: %s", exc)
            return []
