"""Indoor air quality recommendations endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.impact_engine.parameters import load_parameters
from app.repositories.air_repository import AirRepository
from app.repositories.household_repository import HouseholdRepository
from app.security.auth import get_current_user
from app.services.indoor_service import indoor_service

router = APIRouter(prefix="/indoor", tags=["Indoor Air Quality"])


@router.get("/recommendations")
async def get_indoor_recommendations(
    lat: float | None = Query(default=None),
    lon: float | None = Query(default=None),
    room_volume_m3: float = Query(default=50.0, ge=5, le=5000),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Return indoor PM2.5 estimate and actionable recommendations.
    Uses outdoor AQI from nearest station + household profile.
    """
    # Get household profile for home_type / ventilation metadata
    hh_repo = HouseholdRepository(db)
    household = await hh_repo.get_by_user_id(current_user.id)

    # Determine location
    q_lat = lat if lat is not None else 28.6139
    q_lon = lon if lon is not None else 77.2090

    # Get latest outdoor AQI (supports local stations + live Open-Meteo fallback)
    air_repo = AirRepository(db)
    station_data = await air_repo.get_latest_reading_for_location(q_lat, q_lon)

    outdoor_pm25 = 60.0  # default moderate
    naqi = 150
    if station_data:
        _, reading = station_data
        outdoor_pm25 = float(reading.get("pm25", outdoor_pm25) or outdoor_pm25)
        naqi = int(reading.get("naqi", naqi) or naqi)

    # Household-derived parameters
    home_type = "apartment"
    ventilation = "mixed"
    has_purifier = False
    household_size = 2

    if household:
        home_type = getattr(household, "home_type", "apartment") or "apartment"
        ventilation = getattr(household, "ventilation_type", "mixed") or "mixed"
        has_purifier = bool(getattr(household, "has_air_purifier", False))
        # Count members via raw SQL — ORM columns differ from real DB
        cnt_r = await db.execute(
            text("SELECT COUNT(*) FROM household_members WHERE household_id = :hid"),
            {"hid": str(household.id)},
        )
        household_size = max(1, cnt_r.scalar() or 1)

    try:
        params = await load_parameters(db)
    except Exception:
        params = None

    analysis = await indoor_service.analyse(
        outdoor_pm25=outdoor_pm25,
        naqi=naqi,
        household_size=household_size,
        home_type=home_type,
        ventilation=ventilation,
        has_purifier=has_purifier,
        room_volume_m3=room_volume_m3,
        params=params,
    )

    return {
        "indoor_pm25": analysis.indoor_pm25,
        "indoor_pm25_est": analysis.indoor_pm25,  # alias for frontend compatibility
        "outdoor_pm25": analysis.outdoor_pm25,
        "infiltration_factor": analysis.infiltration_factor,
        "purifier_recommendation": (
            {
                "cadr_required_cfm": analysis.purifier_recommendation.cadr_required_cfm,
                "min_cadr_m3h": round(
                    analysis.purifier_recommendation.cadr_required_cfm * 1.699, 1
                ),  # CFM→m³/h
                "ach_target": 4,
                "room_volume_m3": room_volume_m3,
                "note": analysis.purifier_recommendation.note,
            }
            if analysis.purifier_recommendation
            else None
        ),
        "recommendations": [
            rec
            if isinstance(rec, str)
            else f"{rec.title}: {rec.description}"
            if hasattr(rec, "title")
            else str(rec)
            for rec in (analysis.recommendations or [])
        ],
    }
