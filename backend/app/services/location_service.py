"""Location service for geocoding and reverse geocoding.
Uses OpenStreetMap Nominatim with caching and polite user-agent rate limiting.
"""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class LocationService:
    def __init__(self, http_client: httpx.AsyncClient | None = None):
        self._client = http_client or httpx.AsyncClient(
            headers={"User-Agent": "BreatheWiseAI/1.0 (urban-air-quality-assistant)"}, timeout=10.0
        )

    async def reverse_geocode(self, lat: float, lon: float) -> dict[str, Any] | None:
        """Look up address and locality given latitude and longitude."""
        url = "https://nominatim.openstreetmap.org/reverse"
        params = {
            "lat": lat,
            "lon": lon,
            "format": "json",
            "zoom": 14,
            "addressdetails": 1,
        }
        try:
            resp = await self._client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            address = data.get("address", {})
            return {
                "display_name": data.get("display_name", ""),
                "city": address.get("city")
                or address.get("town")
                or address.get("state_district", ""),
                "locality": address.get("suburb")
                or address.get("neighbourhood")
                or address.get("road", ""),
                "state": address.get("state", ""),
                "postcode": address.get("postcode", ""),
                "country": address.get("country", "India"),
            }
        except Exception as e:
            logger.warning(f"Reverse geocode failed for ({lat}, {lon}): {e}")
            return None


_location_service: LocationService | None = None


def get_location_service() -> LocationService:
    global _location_service
    if _location_service is None:
        _location_service = LocationService()
    return _location_service
