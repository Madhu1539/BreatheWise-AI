"""Emission savings model. Spec Section 16.5."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.impact_engine.parameters import get_param

MODE_KEYS = {
    "car": "vehicle_emission_factor_car_petrol_pm25",
    "bike": "vehicle_emission_factor_two_wheeler_petrol_pm25",
    "auto": "vehicle_emission_factor_auto_cng_pm25",
    "walk": "walk_cycle_emission_factor_pm25",
    "cycle": "walk_cycle_emission_factor_pm25",
    "bus": "vehicle_emission_factor_auto_cng_pm25",
    "metro": "walk_cycle_emission_factor_pm25",
    "wfh": "walk_cycle_emission_factor_pm25",
}


@dataclass
class EmissionSavingsOutput:
    pm25_saved_g_per_trip: float
    pm25_saved_g_per_year: float
    current_emission_g: float
    new_emission_g: float
    reduction_pct: float
    parameter_version: str = "1.0"


@dataclass
class ActionEmissionResult:
    co2_saved_kg_year: float
    pm25_saved_ug_m3_annual: float
    action_code: str


def compute_action_emission_savings(
    action_code: str,
    params: dict,
    commute_km_per_day: float = 0.0,
    num_trees: int = 0,
    **kwargs,
) -> ActionEmissionResult:
    """Action-code-based emission savings calculator."""
    co2 = 0.0
    if action_code == "EV_COMMUTE" and commute_km_per_day > 0:
        factor = params.get("emission_ev_reduction_factor", 0.72)
        co2 = commute_km_per_day * 2 * 250 * factor * 0.21
    elif action_code == "PLANT_TREES" and num_trees > 0:
        abs_rate = params.get("emission_tree_absorption_kg_year", 21.0)
        co2 = num_trees * abs_rate
    return ActionEmissionResult(
        co2_saved_kg_year=round(co2, 2),
        pm25_saved_ug_m3_annual=0.0,
        action_code=action_code,
    )


def compute_emission_savings(
    mode_current: str | None = None,
    mode_new: str | None = None,
    distance_km: float | None = None,
    params: dict | None = None,
    *,
    action_code: str | None = None,
    commute_km_per_day: float = 0.0,
    num_trees: int = 0,
    **kwargs,
) -> Any:
    """
    Canonical emission savings calculator.
    Supports both commute-mode comparison (mode_current, mode_new, distance_km, params)
    and action-based estimates (action_code=..., params=...).
    """
    p = params or {}
    if action_code is not None or (
        mode_current is not None and mode_new is None and distance_km is None
    ):
        code = action_code if action_code is not None else (mode_current or "UNKNOWN")
        return compute_action_emission_savings(
            action_code=code,
            params=p,
            commute_km_per_day=commute_km_per_day,
            num_trees=num_trees,
            **kwargs,
        )

    ef_c = get_param(
        p, MODE_KEYS.get(mode_current or "", "walk_cycle_emission_factor_pm25"), "g_per_km"
    )
    ef_n = get_param(
        p, MODE_KEYS.get(mode_new or "", "walk_cycle_emission_factor_pm25"), "g_per_km"
    )
    dist = (distance_km or 0.0) * 2
    cg = ef_c * dist
    ng = ef_n * dist
    saved = max(0.0, cg - ng)
    pct = round((saved / cg) * 100, 1) if cg > 0 else 0.0
    return EmissionSavingsOutput(
        pm25_saved_g_per_trip=round(saved, 4),
        pm25_saved_g_per_year=round(saved * 250, 2),
        current_emission_g=round(cg, 4),
        new_emission_g=round(ng, 4),
        reduction_pct=pct,
    )
