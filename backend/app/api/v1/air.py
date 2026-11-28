"""
Air quality endpoints — Phase 3.

GET /air/current?lat=&lon=    — latest AQI near coordinates
GET /air/stage?naqi=          — stage metadata and health advice
GET /air/stations/nearby      — list monitoring stations nearby
"""

from datetime import UTC

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.repositories.air_repository import AirRepository
from app.security.auth import get_current_user
from app.security.rate_limiter import RATE_LIMITS, limiter

router = APIRouter(prefix="/air", tags=["Air Quality"])

# ─────────────────────────── AQI Stage definitions ───────────────────────────
# Source: CPCB National AQI Methodology 2014
AQI_STAGES = {
    1: {
        "label": "Good",
        "color_hex": "#10b981",
        "aqi_range": "0–50",
        "health_advice": (
            "Air quality is satisfactory and poses little or no risk. "
            "Great day to enjoy outdoor activities."
        ),
        "outdoor_activity": "SAFE",
        "mask_recommendation": "Not required",
        "vulnerable_advice": "No special precautions needed.",
    },
    2: {
        "label": "Satisfactory",
        "color_hex": "#84cc16",
        "aqi_range": "51–100",
        "health_advice": (
            "Air quality is acceptable. Unusually sensitive individuals may experience "
            "minor breathing discomfort from prolonged outdoor exertion."
        ),
        "outdoor_activity": "SAFE",
        "mask_recommendation": "Optional for sensitive groups",
        "vulnerable_advice": "People with respiratory ailments may feel mild discomfort.",
    },
    3: {
        "label": "Moderate",
        "color_hex": "#facc15",
        "aqi_range": "101–200",
        "health_advice": (
            "People with lung disease, children and older adults are most at risk. "
            "Everyone may begin to experience health effects with prolonged outdoor exposure."
        ),
        "outdoor_activity": "CAUTION",
        "mask_recommendation": "Recommended for sensitive groups outdoors",
        "vulnerable_advice": "Limit prolonged outdoor exertion. Keep rescue medications handy.",
    },
    4: {
        "label": "Poor",
        "color_hex": "#f97316",
        "aqi_range": "201–300",
        "health_advice": (
            "Everyone may experience significant health effects. "
            "Avoid prolonged outdoor activity. Children and elderly should stay indoors."
        ),
        "outdoor_activity": "CAUTION",
        "mask_recommendation": "N95 strongly recommended outdoors",
        "vulnerable_advice": "Avoid all outdoor activity. Keep windows closed.",
    },
    5: {
        "label": "Very Poor",
        "color_hex": "#ef4444",
        "aqi_range": "301–400",
        "health_advice": (
            "Health alert: everyone may experience serious health effects. "
            "Avoid all outdoor activity. Use air purifiers indoors."
        ),
        "outdoor_activity": "AVOID",
        "mask_recommendation": "N95 mandatory if outdoors",
        "vulnerable_advice": "Remain indoors. Seek medical attention if breathing is difficult.",
    },
    6: {
        "label": "Severe",
        "color_hex": "#7c3aed",
        "aqi_range": "401+",
        "health_advice": (
            "Emergency conditions. Entire population is likely to be affected. "
            "Stay indoors, seal windows, run air purifiers at maximum setting."
        ),
        "outdoor_activity": "AVOID",
        "mask_recommendation": "N95 mandatory — minimize all outdoor exposure",
        "vulnerable_advice": "Medical emergency protocol. Call doctor if any respiratory symptoms.",
    },
}


def _naqi_to_stage(naqi: int) -> int:
    if naqi <= 50:
        return 1
    if naqi <= 100:
        return 2
    if naqi <= 200:
        return 3
    if naqi <= 300:
        return 4
    if naqi <= 400:
        return 5
    return 6


# ─────────────────────────── Endpoints ───────────────────────────


@router.get("/current")
@limiter.limit(RATE_LIMITS["air_current"])
async def get_current_aqi(
    request: Request,
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Return the latest NAQI reading for the nearest active monitoring station.
    Marks data stale if older than 4 hours.
    """
    repo = AirRepository(db)
    result = await repo.get_latest_reading_for_location(lat, lon)

    if not result:
        raise HTTPException(
            status_code=404,
            detail="No air quality data available near your location. Try again later.",
        )

    station, reading = result
    naqi = int(reading.get("naqi") or 0)
    stage = _naqi_to_stage(naqi)

    from datetime import datetime, timedelta

    measured_at = reading.get("observed_at")  # actual DB column name
    is_stale = False
    if measured_at:
        age = datetime.now(UTC) - (
            measured_at if measured_at.tzinfo else measured_at.replace(tzinfo=UTC)
        )
        is_stale = age > timedelta(hours=4)

    pollutants = {}
    for key in ("pm25", "pm10", "no2", "so2", "o3", "co"):
        val = reading.get(key)
        if val is not None:
            pollutants[key] = round(float(val), 2)

    # dominant_pollutant: derive from highest pollutant if not stored
    dominant = reading.get("dominant_pollutant")
    if not dominant and pollutants:
        dominant = max(pollutants, key=lambda k: pollutants[k])

    dist_km = station.get("distance_km")
    return {
        "naqi": naqi,
        "stage": stage,
        "stage_label": AQI_STAGES[stage]["label"],
        "dominant_pollutant": dominant,
        "pollutants": pollutants,
        "station_id": str(station.get("id", "")),
        "station_name": station.get("name", "Unknown Station"),
        "distance_km": round(float(dist_km), 1) if dist_km is not None else None,
        "lat": float(station.get("lat") or lat),
        "lon": float(station.get("lon") or lon),
        "timestamp": measured_at.isoformat() if measured_at else None,
        "quality_flag": reading.get("quality_flag", "good"),
        "is_stale": is_stale,
    }


@router.get("/stage")
async def get_stage_info(
    naqi: int = Query(..., ge=0, le=999),
):
    """
    Return health advice and guidance for a given NAQI value.
    Does not require a database — pure lookup from CPCB stage definitions.
    """
    stage = _naqi_to_stage(naqi)
    info = AQI_STAGES[stage]
    return {
        "stage": stage,
        "naqi": naqi,
        **info,
    }


@router.get("/stations/nearby")
async def get_nearby_stations(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(default=25.0, le=100),
    limit: int = Query(default=10, le=50),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List active monitoring stations within radius_km of given coordinates."""
    repo = AirRepository(db)
    stations = await repo.get_nearest_stations(lat, lon, radius_km=radius_km, limit=limit)
    return {
        "stations": [dict(s) for s in stations],
        "total": len(stations),
        "query": {"lat": lat, "lon": lon, "radius_km": radius_km},
    }


@router.get("/history/{station_id}")
async def get_station_history(
    station_id: str,
    hours: int = Query(default=24, ge=1, le=168),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return hourly AQI history for a station (up to 7 days)."""
    repo = AirRepository(db)
    history = await repo.get_hourly_history(station_id, hours=hours)
    return {"station_id": station_id, "hours": hours, "data": history}
