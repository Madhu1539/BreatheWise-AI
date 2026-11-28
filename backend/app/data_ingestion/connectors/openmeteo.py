"""Open-Meteo weather + AQ forecast connector. Spec Section 25.2."""

from __future__ import annotations

import httpx
import structlog

logger = structlog.get_logger(__name__)
WEATHER_BASE = "https://api.open-meteo.com/v1"
AQ_BASE = "https://air-quality-api.open-meteo.com/v1"


class OpenMeteoConnector:
    async def fetch_weather(self, lat: float, lon: float) -> dict | None:
        try:
            async with httpx.AsyncClient(timeout=30) as c:
                r = await c.get(
                    f"{WEATHER_BASE}/forecast",
                    params={
                        "latitude": lat,
                        "longitude": lon,
                        "timezone": "Asia/Kolkata",
                        "forecast_days": 7,
                        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,precipitation",
                        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m",
                    },
                )
                r.raise_for_status()
                return r.json()
        except Exception as e:
            logger.error("openmeteo_weather_error", error=str(e))
            return None

    async def fetch_air_quality_forecast(self, lat: float, lon: float) -> dict | None:
        try:
            async with httpx.AsyncClient(timeout=30) as c:
                r = await c.get(
                    f"{AQ_BASE}/air-quality",
                    params={
                        "latitude": lat,
                        "longitude": lon,
                        "timezone": "Asia/Kolkata",
                        "forecast_days": 5,
                        "hourly": "pm2_5,pm10,nitrogen_dioxide,ozone,carbon_monoxide,sulphur_dioxide",
                    },
                )
                r.raise_for_status()
                return r.json()
        except Exception as e:
            logger.error("openmeteo_aq_error", error=str(e))
            return None

    def normalize_air_quality_forecast(self, raw: dict) -> list[dict]:
        h = raw.get("hourly", {})
        times = h.get("time", [])
        pm25v = h.get("pm2_5", [])
        pm10v = h.get("pm10", [])
        no2v = h.get("nitrogen_dioxide", [])
        o3v = h.get("ozone", [])
        cov = h.get("carbon_monoxide", [])
        so2v = h.get("sulphur_dioxide", [])
        return [
            {
                "lat": raw.get("latitude"),
                "lon": raw.get("longitude"),
                "valid_from": times[i],
                "valid_to": None,
                "pm25": pm25v[i] if i < len(pm25v) else None,
                "pm10": pm10v[i] if i < len(pm10v) else None,
                "no2": no2v[i] if i < len(no2v) else None,
                "o3": o3v[i] if i < len(o3v) else None,
                "co": cov[i] if i < len(cov) else None,
                "so2": so2v[i] if i < len(so2v) else None,
                "source": "open_meteo_cams",
            }
            for i, _ in enumerate(times)
        ]
