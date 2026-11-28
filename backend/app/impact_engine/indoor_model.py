"""Indoor air mass-balance model. Spec Section 16.4."""

from __future__ import annotations

from dataclasses import dataclass

from app.impact_engine.parameters import get_param

ACH_KEYS = {
    "ac": "indoor_infiltration_rate_ac_sealed",
    "fan": "indoor_infiltration_rate_fan_ventilated",
    "natural": "indoor_infiltration_rate_natural",
    "mixed": "indoor_infiltration_rate_fan_ventilated",
}


@dataclass
class IndoorModelInput:
    outdoor_pm25: float
    ventilation_type: str = "natural"
    has_purifier: bool = False
    cadr_m3_per_hr: float | None = None
    room_volume_m3: float | None = None


@dataclass
class IndoorModelOutput:
    indoor_pm25: float
    indoor_outdoor_ratio: float
    ach_infiltration: float
    ach_purifier: float
    k_deposition: float
    parameter_version: str = "1.0"


def compute_indoor_pm25(inp: IndoorModelInput, params: dict) -> IndoorModelOutput:
    ach = get_param(
        params, ACH_KEYS.get(inp.ventilation_type, "indoor_infiltration_rate_natural"), "ach"
    )
    kd = get_param(params, "indoor_deposition_rate_pm25", "rate")
    ach_p = 0.0
    if inp.has_purifier and inp.cadr_m3_per_hr and inp.room_volume_m3 and inp.room_volume_m3 > 0:
        eff = get_param(params, "air_purifier_efficiency_hepa_pm25", "efficiency")
        ach_p = (inp.cadr_m3_per_hr * eff) / inp.room_volume_m3
    total = max(ach + kd + ach_p, kd)
    indoor = max(0.0, round(inp.outdoor_pm25 * (ach / total), 2))
    ratio = round(indoor / inp.outdoor_pm25, 3) if inp.outdoor_pm25 > 0 else 0.0
    return IndoorModelOutput(
        indoor_pm25=indoor,
        indoor_outdoor_ratio=ratio,
        ach_infiltration=ach,
        ach_purifier=ach_p,
        k_deposition=kd,
    )


def recommend_purifier_cadr(room_area_m2: float, ceiling_m: float = 2.7) -> float:
    return round(room_area_m2 * ceiling_m * 5.0, 1)


# ---------------------------------------------------------------------------
# Class-based facade used by indoor_service.py
# ---------------------------------------------------------------------------

INFILTRATION_TABLE: dict[tuple[str, str], float] = {
    ("apartment", "sealed"): 0.15,
    ("apartment", "mechanical"): 0.25,
    ("apartment", "mixed"): 0.35,
    ("apartment", "natural"): 0.55,
    ("house", "sealed"): 0.20,
    ("house", "mechanical"): 0.30,
    ("house", "mixed"): 0.45,
    ("house", "natural"): 0.65,
    ("villa", "sealed"): 0.18,
    ("villa", "mechanical"): 0.28,
    ("villa", "mixed"): 0.40,
    ("villa", "natural"): 0.60,
}
DEFAULT_INFILTRATION = 0.40


class IndoorModel:
    """Object-oriented wrapper used by IndoorService."""

    def compute_infiltration_factor(
        self,
        home_type: str,
        ventilation: str,
        air_changes_per_hour: float = 0.5,
    ) -> float:
        return INFILTRATION_TABLE.get(
            (home_type.lower(), ventilation.lower()), DEFAULT_INFILTRATION
        )

    def compute_indoor_pm25(
        self,
        outdoor_pm25: float,
        infiltration_factor: float,
        has_purifier: bool,
        purifier_cadr_cfm: float,
        room_volume_m3: float,
    ) -> float:
        if outdoor_pm25 <= 0:
            return 0.0
        raw_indoor = outdoor_pm25 * infiltration_factor
        if has_purifier and purifier_cadr_cfm > 0 and room_volume_m3 > 0:
            # Convert CFM -> m3/hr then compute ACH_purifier
            cadr_m3_hr = purifier_cadr_cfm * 1.699  # 1 CFM = 1.699 m3/hr
            hepa_eff = 0.90
            ach_purifier = (cadr_m3_hr * hepa_eff) / room_volume_m3
            # Simple first-order removal: I_final = I_raw / (1 + ach_purifier/ach_infiltration)
            ach_infiltration = max(infiltration_factor * 0.5, 0.1)
            removal_factor = 1.0 / (1.0 + ach_purifier / ach_infiltration)
            raw_indoor = raw_indoor * removal_factor
        return max(0.0, round(raw_indoor, 2))
