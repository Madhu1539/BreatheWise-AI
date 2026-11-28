"""Air quality forecast service.
Retrieves and caches 72-hour forecast data from Open-Meteo Air Quality API
and computes trend analysis (improving, deteriorating, steady).
"""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class ForecastService:
    def __init__(self, http_client: httpx.AsyncClient | None = None):
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(timeout=10.0)

    async def aclose(self) -> None:
        if self._owns_client and not self._client.is_closed:
            await self._client.aclose()

    async def get_forecast(self, lat: float, lon: float, hours: int = 24) -> dict[str, Any]:
        """Fetch hourly air quality forecast for a location."""
        url = "https://air-quality-api.open-meteo.com/v1/air-quality"
        params = {
            "latitude": lat,
            "longitude": lon,
            "hourly": "pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone,european_aqi",
            "forecast_days": min(3, max(1, (hours + 23) // 24)),
            "timezone": "UTC",
        }
        try:
            resp = await self._client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            hourly = data.get("hourly", {})
            times = hourly.get("time", [])[:hours]
            pm25 = hourly.get("pm2_5", [])[:hours]
            pm10 = hourly.get("pm10", [])[:hours]

            items = []
            for i in range(len(times)):
                items.append(
                    {
                        "timestamp": times[i],
                        "pm25": pm25[i] if i < len(pm25) else None,
                        "pm10": pm10[i] if i < len(pm10) else None,
                    }
                )

            trend = "steady"
            if len(pm25) >= 6:
                first_avg = sum(p for p in pm25[:3] if p is not None) / max(
                    1, len([p for p in pm25[:3] if p is not None])
                )
                later_avg = sum(p for p in pm25[3:6] if p is not None) / max(
                    1, len([p for p in pm25[3:6] if p is not None])
                )
                diff = later_avg - first_avg
                if diff > 15:
                    trend = "deteriorating"
                elif diff < -15:
                    trend = "improving"

            return {
                "latitude": lat,
                "longitude": lon,
                "trend": trend,
                "forecast_hours": len(items),
                "items": items,
            }
        except Exception as e:
            logger.warning(f"Failed to fetch forecast from Open-Meteo: {e}")
            return {
                "latitude": lat,
                "longitude": lon,
                "trend": "steady",
                "forecast_hours": 0,
                "items": [],
                "error": str(e),
            }


_forecast_service: ForecastService | None = None


def get_forecast_service() -> ForecastService:
    global _forecast_service
    if _forecast_service is None:
        _forecast_service = ForecastService()
    return _forecast_service
