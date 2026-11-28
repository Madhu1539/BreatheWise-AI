"""Data quality checks. Spec Section 27."""

PLAUSIBLE = {
    "pm25": (0, 999),
    "pm10": (0, 1500),
    "no2": (0, 3000),
    "o3": (0, 1500),
    "co": (0, 150000),
    "so2": (0, 5000),
}


def check_reading(r: dict) -> str:
    for pol, (lo, hi) in PLAUSIBLE.items():
        v = r.get(pol)
        if v is None:
            continue
        if v > hi:
            return "IMPLAUSIBLE_HIGH"
        if v < lo:
            return "IMPLAUSIBLE_LOW"
    if r.get("pm25") is None and r.get("pm10") is None:
        return "MISSING_PRIMARY"
    return "VALID"


def detect_flatline(vals: list, threshold: int = 6) -> bool:
    nv = [v for v in vals if v is not None]
    return len(nv) >= threshold and len(set(nv[-threshold:])) == 1
