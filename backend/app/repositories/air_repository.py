"""Air readings repository — async CRUD for air_readings & live Open-Meteo fallback."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

import httpx
from sqlalchemy import and_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.data_ingestion.aqi import compute_naqi
from app.models.air import AirReading, Station

logger = logging.getLogger(__name__)


class AirRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ------------------------------------------------------------------
    # Station helpers
    # ------------------------------------------------------------------

    async def get_nearest_stations(
        self,
        lat: float,
        lon: float,
        radius_km: float = 25.0,
        limit: int = 5,
    ) -> List[Station]:
        """Return stations within radius_km ordered by distance (PostGIS)."""
        result = await self.db.execute(
            text(
                """
                SELECT s.*,
                       ST_Distance(
                           s.geom::geography,
                           ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography
                       ) / 1000 AS distance_km
                FROM   stations s
                WHERE  ST_DWithin(
                           s.geom::geography,
                           ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
                           :radius_m
                       )
                   AND s.is_active = true
                ORDER  BY distance_km ASC
                LIMIT  :limit
                """
            ),
            {"lat": lat, "lon": lon, "radius_m": radius_km * 1000, "limit": limit},
        )
        return result.mappings().all()  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # Latest reading for a station
    # ------------------------------------------------------------------

    async def get_latest_reading(
        self,
        station_id: str,
        max_age_hours: int = 4,
    ) -> Optional[AirReading]:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        result = await self.db.execute(
            select(AirReading)
            .where(
                and_(
                    AirReading.station_id == station_id,
                    AirReading.measured_at >= cutoff,
                )
            )
            .order_by(AirReading.measured_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_latest_reading_near(
        self,
        lat: float,
        lon: float,
        radius_km: float = 25.0,
        max_age_hours: Optional[int] = 4,
    ) -> Optional[Tuple[dict, dict]]:
        """Return (station_row, reading_row) for the nearest station with data."""
        stations = await self.get_nearest_stations(lat, lon, radius_km=radius_km, limit=10)
        cutoff = (
            datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
            if max_age_hours is not None
            else datetime(2000, 1, 1, tzinfo=timezone.utc)
        )
        for station in stations:
            result = await self.db.execute(
                text(
                    """
                    SELECT * FROM air_readings
                    WHERE  station_id = :sid
                      AND  observed_at >= :cutoff
                    ORDER  BY observed_at DESC
                    LIMIT  1
                    """
                ),
                {"sid": station["id"], "cutoff": cutoff},
            )
            row = result.mappings().first()
            if row:
                return dict(station), dict(row)
        return None

    async def _fetch_open_meteo(self, lat: float, lon: float) -> Optional[Tuple[dict, dict]]:
        """Live fallback via Open-Meteo Air Quality API when no local station is within 50km."""
        url = (
            "https://air-quality-api.open-meteo.com/v1/air-quality"
            f"?latitude={lat:.4f}&longitude={lon:.4f}"
            "&current=pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone"
        )
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return None
                data = resp.json().get("current") or {}
        except Exception as exc:
            logger.warning("Open-Meteo fallback failed: %s", exc)
            return None

        pm25 = data.get("pm2_5")
        pm10 = data.get("pm10")
        no2 = data.get("nitrogen_dioxide")
        so2 = data.get("sulphur_dioxide")
        o3 = data.get("ozone")
        co_ug = data.get("carbon_monoxide")  # Open-Meteo returns CO in ug/m3
        co_mg = round(co_ug / 1000.0, 2) if co_ug is not None else None

        naqi, cat, sub_idx = compute_naqi(
            pm25=pm25, pm10=pm10, no2=no2, o3=o3, co=co_ug, so2=so2
        )
        if naqi is None:
            return None

        dominant = max(sub_idx, key=lambda k: sub_idx[k] or 0) if sub_idx else "pm25"
        station = {
            "id": f"open-meteo-{lat:.2f}-{lon:.2f}",
            "name": f"Live Satellite Estimate ({lat:.2f}, {lon:.2f})",
            "lat": lat,
            "lon": lon,
            "distance_km": 0.0,
        }
        reading = {
            "naqi": naqi,
            "naqi_category": cat,
            "dominant_pollutant": dominant,
            "pm25": pm25,
            "pm10": pm10,
            "no2": no2,
            "so2": so2,
            "o3": o3,
            "co": co_mg,
            "observed_at": datetime.now(timezone.utc),
            "quality_flag": "modelled",
        }
        return station, reading

    async def get_latest_reading_for_location(
        self,
        lat: float,
        lon: float,
    ) -> Optional[Tuple[dict, dict]]:
        """
        Resolve best air quality reading for any coordinates:
          1. Local DB station within 25km (<=6h)
          2. Local DB station within 50km (<=72h)
          3. Live Open-Meteo Air Quality API for exact lat/lon
          4. Nearest active DB station anywhere (latest reading regardless of age)
        """
        res = await self.get_latest_reading_near(lat, lon, radius_km=25.0, max_age_hours=6)
        if res:
            return res

        res = await self.get_latest_reading_near(lat, lon, radius_km=50.0, max_age_hours=72)
        if res:
            return res

        live = await self._fetch_open_meteo(lat, lon)
        if live:
            return live

        return await self.get_latest_reading_near(lat, lon, radius_km=5000.0, max_age_hours=None)

    # ------------------------------------------------------------------
    # Historical
    # ------------------------------------------------------------------

    async def get_hourly_history(
        self,
        station_id: str,
        hours: int = 24,
    ) -> List[dict]:
        result = await self.db.execute(
            text(
                """
                SELECT date_trunc('hour', observed_at) AS hour,
                       round(avg(naqi))::int             AS avg_naqi,
                       max(naqi)                         AS max_naqi
                FROM   air_readings
                WHERE  station_id  = :sid
                  AND  observed_at >= now() - make_interval(hours => :hours)
                GROUP  BY hour
                ORDER  BY hour ASC
                """
            ),
            {"sid": station_id, "hours": hours},
        )
        return [dict(r) for r in result.mappings().all()]

    async def save_reading(self, reading: AirReading) -> AirReading:
        self.db.add(reading)
        await self.db.flush()
        await self.db.refresh(reading)
        return reading
