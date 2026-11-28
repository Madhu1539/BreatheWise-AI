"""Impact schemas. Spec Section 49.7."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ImpactCompareRequest(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    ventilation_type: str = Field(pattern="^(ac|fan|natural|mixed)$")
    has_purifier: bool = False
    cadr_m3_per_hr: float | None = None
    room_area_m2: float | None = None
    hours_outdoor: float = Field(default=4.0, ge=0, le=24)
    age_group: str = Field(default="adult", pattern="^(infant|child|adult|elderly)$")
    commute_mode_current: str | None = None
    commute_mode_new: str | None = None
    commute_distance_km: float | None = None


class ImpactCompareResponse(BaseModel):
    calculation_type: str
    outdoor_pm25: float | None
    indoor_pm25: float | None
    exposure: dict | None
    indoor_model: dict | None
    emission_savings: dict | None
    summary: str
    parameter_version: str
    engine_version: str
