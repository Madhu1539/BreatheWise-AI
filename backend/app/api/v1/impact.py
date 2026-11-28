"""Impact Engine endpoints. Spec Section 49.7."""

from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.impact_engine.explain import build_full_impact
from app.impact_engine.parameters import load_parameters
from app.repositories.air_repository import AirRepository
from app.schemas.impact import ImpactCompareRequest, ImpactCompareResponse
from app.security.auth import get_current_user_id
from app.security.rate_limiter import RATE_LIMITS, limiter

router = APIRouter()
logger = structlog.get_logger(__name__)


@router.post("/compare", response_model=ImpactCompareResponse)
@limiter.limit(RATE_LIMITS["impact_compare"])
async def compare_impact(
    request: Request,
    body: ImpactCompareRequest,
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        params = await load_parameters(db)
    except ValueError as e:
        raise HTTPException(503, str(e)) from e

    outdoor_pm25 = 60.0
    reading_res = await AirRepository(db).get_latest_reading_for_location(body.lat, body.lon)
    if reading_res:
        _, reading = reading_res
        if reading.get("pm25") is not None:
            outdoor_pm25 = float(reading["pm25"])

    try:
        impact = build_full_impact(
            outdoor_pm25=outdoor_pm25,
            ventilation_type=body.ventilation_type,
            has_purifier=body.has_purifier,
            cadr_m3_per_hr=body.cadr_m3_per_hr,
            room_area_m2=body.room_area_m2,
            hours_outdoor=body.hours_outdoor,
            age_group=body.age_group,
            commute_mode_current=body.commute_mode_current,
            commute_mode_new=body.commute_mode_new,
            commute_distance_km=body.commute_distance_km,
            params=params,
        )
    except KeyError as e:
        raise HTTPException(500, f"Impact parameter missing: {e}. Run seed.") from e

    return ImpactCompareResponse(
        calculation_type=impact.calculation_type,
        outdoor_pm25=impact.outdoor_pm25,
        indoor_pm25=impact.indoor_pm25,
        exposure=impact.exposure,
        indoor_model=impact.indoor_model,
        emission_savings=impact.emission_savings,
        summary=impact.summary,
        parameter_version=impact.parameter_version,
        engine_version=impact.engine_version,
    )
