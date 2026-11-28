"""OpenAQ v3 connector. Spec Section 25.1."""

from __future__ import annotations

import httpx
import structlog

from app.config.settings import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()
BASE = "https://api.openaq.org/v3"
PPM_TO_UGM3 = {"no2": 1912.9, "o3": 1962.0, "co": 1145.0, "so2": 2626.5}


class OpenAQConnector:
    def _headers(self):
        h = {"Accept": "application/json"}
        if settings.openaq_api_key:
            h["X-API-Key"] = settings.openaq_api_key
        return h

    async def fetch_latest_readings(
        self, lat: float, lon: float, radius_km: int = 25
    ) -> list[dict]:
        try:
            async with httpx.AsyncClient(timeout=30) as c:
                r = await c.get(
                    f"{BASE}/latest",
                    params={
                        "coordinates": f"{lat},{lon}",
                        "radius": radius_km * 1000,
                        "limit": 100,
                        "parameters_id": "2,1,5,7,10,8",
                    },
                    headers=self._headers(),
                )
                r.raise_for_status()
                return self._normalize(r.json().get("results", []))
        except Exception as e:
            logger.error("openaq_error", error=str(e))
            return []

    def _normalize(self, results: list) -> list[dict]:
        out = []
        for item in results:
            loc = item.get("location", {})
            coords = loc.get("coordinates", {})
            rd = {
                "external_id": str(item.get("locationId", "")),
                "station_name": loc.get("name", "Unknown"),
                "city": loc.get("city", ""),
                "lat": coords.get("latitude"),
                "lon": coords.get("longitude"),
                "observed_at": item.get("datetime", {}).get("utc"),
                "source": "openaq_v3",
                "pm25": None,
                "pm10": None,
                "no2": None,
                "o3": None,
                "co": None,
                "so2": None,
                "raw": item,
            }
            for m in item.get("measurements", []):
                p = m.get("parameter", "").lower()
                v = m.get("value")
                u = m.get("unit", "").lower()
                if p in ("pm25", "pm10"):
                    rd[p] = round(v, 2) if v else None
                elif p in PPM_TO_UGM3:
                    rd[p] = (
                        round(v * PPM_TO_UGM3[p], 2)
                        if v and u == "ppm"
                        else (round(v, 2) if v else None)
                    )
            out.append(rd)
        return out
