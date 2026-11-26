"""Station mapper — PostGIS ST_DWithin. Spec Section 25.4."""
from __future__ import annotations
from uuid import UUID
import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)
TIER_PREF = ["reference", "standard", "forecast"]


async def find_nearest_station(db: AsyncSession, lat: float, lon: float, radius_km: int = 25):
    """Return nearest active station row as a mapping, or None."""
    r = await db.execute(
        text("""
            SELECT id, name, city, lat, lon, tier, is_active
            FROM stations
            WHERE is_active = true
              AND ST_DWithin(
                  geom::geography,
                  ST_SetSRID(ST_MakePoint(CAST(:lon AS double precision), CAST(:lat AS double precision)), 4326)::geography,
                  :radius_m
              )
            ORDER BY geom <-> ST_SetSRID(ST_MakePoint(CAST(:lon AS double precision), CAST(:lat AS double precision)), 4326)
            LIMIT 1
        """),
        {"lat": lat, "lon": lon, "radius_m": radius_km * 1000},
    )
    row = r.mappings().first()
    if row:
        return row
    if radius_km < 100:
        return await find_nearest_station(db, lat, lon, 100)
    return None


async def get_stations_in_radius(db: AsyncSession, lat: float, lon: float, radius_km: int = 25, limit: int = 10) -> list:
    """Return list of active station rows within radius_km."""
    r = await db.execute(
        text("""
            SELECT id, name, city, lat, lon, tier, is_active
            FROM stations
            WHERE is_active = true
              AND ST_DWithin(
                  geom::geography,
                  ST_SetSRID(ST_MakePoint(CAST(:lon AS double precision), CAST(:lat AS double precision)), 4326)::geography,
                  :radius_m
              )
            ORDER BY geom <-> ST_SetSRID(ST_MakePoint(CAST(:lon AS double precision), CAST(:lat AS double precision)), 4326)
            LIMIT :limit
        """),
        {"lat": lat, "lon": lon, "radius_m": radius_km * 1000, "limit": limit},
    )
    return list(r.mappings().all())

