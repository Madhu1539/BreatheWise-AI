"""Exposure model. Spec Section 16.3."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.impact_engine.parameters import get_param

IR_KEYS = {
    ("infant", "rest"): "inhalation_rate_infant_rest",
    ("infant", "light"): "inhalation_rate_infant_rest",
    ("infant", "moderate"): "inhalation_rate_infant_rest",
    ("child", "rest"): "inhalation_rate_child_light",
    ("child", "light"): "inhalation_rate_child_light",
    ("child", "moderate"): "inhalation_rate_child_light",
    ("adult", "rest"): "inhalation_rate_adult_rest",
    ("adult", "light"): "inhalation_rate_adult_light_activity",
    ("adult", "moderate"): "inhalation_rate_adult_moderate_activity",
    ("elderly", "rest"): "inhalation_rate_elderly_rest",
    ("elderly", "light"): "inhalation_rate_elderly_rest",
    ("elderly", "moderate"): "inhalation_rate_elderly_rest",
}


@dataclass
class ExposureInput:
    outdoor_pm25: float
    indoor_pm25: float
    hours_outdoor: float
    age_group: str = "adult"
    activity: str = "light"


@dataclass
class ExposureOutput:
    total_dose_ug: float
    outdoor_dose_ug: float
    indoor_dose_ug: float
    inhalation_rate_m3_hr: float
    hours_indoor: float
    hours_outdoor: float
    outdoor_pm25: float
    indoor_pm25: float
    parameter_version: str = "1.0"


@dataclass
class SimpleExposureOutput:
    total_exposure_ug_m3_h: float


def compute_simple_exposure(
    outdoor_pm25: float,
    duration_hours: float,
    params: dict,
    wearing_mask: bool = False,
    indoor_fraction: float = 0.0,
) -> SimpleExposureOutput:
    """Simplified exposure calculator supporting duration, mask, and indoor fraction."""
    if duration_hours <= 0:
        return SimpleExposureOutput(total_exposure_ug_m3_h=0.0)
    infiltration = params.get("infiltration_apartment_mixed", 0.35)
    indoor_pm25 = outdoor_pm25 * infiltration
    outdoor_frac = 1.0 - indoor_fraction
    effective_outdoor = outdoor_pm25
    if wearing_mask:
        mask_eff = params.get("mask_n95_filtration_efficiency", 0.95)
        effective_outdoor = outdoor_pm25 * (1 - mask_eff)
    exposure = (
        effective_outdoor * outdoor_frac * duration_hours
        + indoor_pm25 * indoor_fraction * duration_hours
    )
    return SimpleExposureOutput(total_exposure_ug_m3_h=round(exposure, 4))


def compute_exposure(
    inp: ExposureInput | None = None,
    params: dict | None = None,
    *,
    outdoor_pm25: float | None = None,
    duration_hours: float = 8.0,
    wearing_mask: bool = False,
    indoor_fraction: float = 0.0,
) -> Any:
    """
    Canonical exposure calculator.
    Supports both ExposureInput (used by build_full_impact) and keyword args
    (outdoor_pm25, duration_hours, params, wearing_mask, indoor_fraction).
    """
    p = params or {}
    if isinstance(inp, ExposureInput):
        ho = min(max(inp.hours_outdoor, 0.0), 24.0)
        hi = 24.0 - ho
        ir_key = IR_KEYS.get((inp.age_group, inp.activity), "inhalation_rate_adult_light_activity")
        ir = get_param(p, ir_key)
        od = inp.outdoor_pm25 * ir * ho
        id_ = inp.indoor_pm25 * ir * hi
        return ExposureOutput(
            total_dose_ug=round(od + id_, 2),
            outdoor_dose_ug=round(od, 2),
            indoor_dose_ug=round(id_, 2),
            inhalation_rate_m3_hr=ir,
            hours_indoor=hi,
            hours_outdoor=ho,
            outdoor_pm25=inp.outdoor_pm25,
            indoor_pm25=inp.indoor_pm25,
        )

    pm_val = outdoor_pm25 if outdoor_pm25 is not None else 0.0
    return compute_simple_exposure(
        outdoor_pm25=pm_val,
        duration_hours=duration_hours,
        params=p,
        wearing_mask=wearing_mask,
        indoor_fraction=indoor_fraction,
    )
