"""NAQI computation per CPCB guidelines. Spec Section 26."""

from __future__ import annotations

from typing import NamedTuple


class AQIBreakpoint(NamedTuple):
    bp_lo: float
    bp_hi: float
    aqi_lo: int
    aqi_hi: int


# Continuous breakpoint intervals (no integer gaps) per CPCB National AQI
NAQI_BREAKPOINTS: dict[str, list[AQIBreakpoint]] = {
    "pm25": [
        AQIBreakpoint(0, 30, 0, 50),
        AQIBreakpoint(30, 60, 51, 100),
        AQIBreakpoint(60, 90, 101, 200),
        AQIBreakpoint(90, 120, 201, 300),
        AQIBreakpoint(120, 250, 301, 400),
        AQIBreakpoint(250, 500, 401, 500),
    ],
    "pm10": [
        AQIBreakpoint(0, 50, 0, 50),
        AQIBreakpoint(50, 100, 51, 100),
        AQIBreakpoint(100, 250, 101, 200),
        AQIBreakpoint(250, 350, 201, 300),
        AQIBreakpoint(350, 430, 301, 400),
        AQIBreakpoint(430, 600, 401, 500),
    ],
    "no2": [
        AQIBreakpoint(0, 40, 0, 50),
        AQIBreakpoint(40, 80, 51, 100),
        AQIBreakpoint(80, 180, 101, 200),
        AQIBreakpoint(180, 280, 201, 300),
        AQIBreakpoint(280, 400, 301, 400),
        AQIBreakpoint(400, 800, 401, 500),
    ],
    "o3": [
        AQIBreakpoint(0, 50, 0, 50),
        AQIBreakpoint(50, 100, 51, 100),
        AQIBreakpoint(100, 168, 101, 200),
        AQIBreakpoint(168, 208, 201, 300),
        AQIBreakpoint(208, 748, 301, 400),
        AQIBreakpoint(748, 1000, 401, 500),
    ],
    "co": [
        AQIBreakpoint(0, 1, 0, 50),
        AQIBreakpoint(1, 2, 51, 100),
        AQIBreakpoint(2, 10, 101, 200),
        AQIBreakpoint(10, 17, 201, 300),
        AQIBreakpoint(17, 34, 301, 400),
        AQIBreakpoint(34, 50, 401, 500),
    ],
    "so2": [
        AQIBreakpoint(0, 40, 0, 50),
        AQIBreakpoint(40, 80, 51, 100),
        AQIBreakpoint(80, 380, 101, 200),
        AQIBreakpoint(380, 800, 201, 300),
        AQIBreakpoint(800, 1600, 301, 400),
        AQIBreakpoint(1600, 2000, 401, 500),
    ],
}
NAQI_CATEGORIES = [
    (0, 50, "Good"),
    (51, 100, "Satisfactory"),
    (101, 200, "Moderate"),
    (201, 300, "Poor"),
    (301, 400, "Very Poor"),
    (401, 500, "Severe"),
]


def compute_sub_index(conc: float, pollutant: str) -> int | None:
    if conc < 0:
        return None
    for bp in NAQI_BREAKPOINTS.get(pollutant, []):
        if bp.bp_lo <= conc <= bp.bp_hi:
            return round(
                (bp.aqi_hi - bp.aqi_lo) / (bp.bp_hi - bp.bp_lo) * (conc - bp.bp_lo) + bp.aqi_lo
            )
    return 500 if conc > 0 else 0


def compute_naqi(pm25=None, pm10=None, no2=None, o3=None, co=None, so2=None):
    si = {}
    if pm25 is not None:
        si["pm25"] = compute_sub_index(pm25, "pm25")
    if pm10 is not None:
        si["pm10"] = compute_sub_index(pm10, "pm10")
    if no2 is not None:
        si["no2"] = compute_sub_index(no2, "no2")
    if o3 is not None:
        si["o3"] = compute_sub_index(o3, "o3")
    if co is not None:
        si["co"] = compute_sub_index(co / 1000.0, "co")
    if so2 is not None:
        si["so2"] = compute_sub_index(so2, "so2")
    valid = [v for v in si.values() if v is not None]
    if not valid:
        return None, None, si
    naqi = max(valid)
    cat = next((label for lo, hi, label in NAQI_CATEGORIES if lo <= naqi <= hi), "Severe")
    return naqi, cat, si


def get_naqi_category(naqi: int) -> str:
    return next((label for lo, hi, label in NAQI_CATEGORIES if lo <= naqi <= hi), "Severe")
