"""Build ImpactOutputObject. Spec Section 16.6."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from app.impact_engine.emissions import compute_emission_savings
from app.impact_engine.exposure import ExposureInput, compute_exposure
from app.impact_engine.indoor_model import IndoorModelInput, compute_indoor_pm25


@dataclass
class ImpactOutputObject:
    calculation_type: str
    outdoor_pm25: float | None
    indoor_pm25: float | None
    exposure: dict | None
    indoor_model: dict | None
    emission_savings: dict | None
    summary: str
    parameter_version: str
    engine_version: str = "1.0"


def build_full_impact(
    outdoor_pm25,
    ventilation_type,
    has_purifier,
    cadr_m3_per_hr,
    room_area_m2,
    hours_outdoor,
    age_group,
    commute_mode_current,
    commute_mode_new,
    commute_distance_km,
    params,
) -> ImpactOutputObject:
    vol = (room_area_m2 * 2.7) if room_area_m2 else None
    indoor = compute_indoor_pm25(
        IndoorModelInput(
            outdoor_pm25=outdoor_pm25,
            ventilation_type=ventilation_type,
            has_purifier=has_purifier,
            cadr_m3_per_hr=cadr_m3_per_hr,
            room_volume_m3=vol,
        ),
        params,
    )
    exposure = compute_exposure(
        ExposureInput(
            outdoor_pm25=outdoor_pm25,
            indoor_pm25=indoor.indoor_pm25,
            hours_outdoor=hours_outdoor,
            age_group=age_group,
        ),
        params,
    )
    emission = None
    if commute_mode_current and commute_mode_new and commute_distance_km:
        emission = compute_emission_savings(
            commute_mode_current, commute_mode_new, commute_distance_km, params
        )
    summary = (
        f"Outdoor PM2.5: {outdoor_pm25:.1f} µg/m³. "
        f"Indoor PM2.5: {indoor.indoor_pm25:.1f} µg/m³ (I/O ratio {indoor.indoor_outdoor_ratio:.2f}). "
        f"Daily dose: {exposure.total_dose_ug:.1f} µg."
    )
    if emission:
        summary += f" Mode switch saves {emission.pm25_saved_g_per_year:.1f} g PM2.5/year ({emission.reduction_pct}% reduction)."
    return ImpactOutputObject(
        calculation_type="full",
        outdoor_pm25=outdoor_pm25,
        indoor_pm25=indoor.indoor_pm25,
        exposure=asdict(exposure),
        indoor_model=asdict(indoor),
        emission_savings=asdict(emission) if emission else None,
        summary=summary,
        parameter_version="1.0",
    )
