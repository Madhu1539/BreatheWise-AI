"""Normalise raw readings + compute NAQI. Spec Section 26."""

from __future__ import annotations

from datetime import UTC, datetime

from app.data_ingestion.aqi import compute_naqi
from app.data_ingestion.quality import check_reading


def _sf(v):
    try:
        return float(v) if v is not None else None
    except (ValueError, TypeError):
        return None


def _dt(v):
    if isinstance(v, datetime):
        return v.astimezone(UTC) if v.tzinfo else v.replace(tzinfo=UTC)
    try:
        parsed = datetime.fromisoformat(str(v))
        return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    except (ValueError, TypeError):
        return datetime.now(UTC)


def normalize_reading(raw: dict) -> dict:
    pm25 = _sf(raw.get("pm25"))
    pm10 = _sf(raw.get("pm10"))
    no2 = _sf(raw.get("no2"))
    o3 = _sf(raw.get("o3"))
    co = _sf(raw.get("co"))
    so2 = _sf(raw.get("so2"))
    naqi, cat, _ = compute_naqi(pm25, pm10, no2, o3, co, so2)
    r = {
        "external_id": raw.get("external_id"),
        "station_name": raw.get("station_name", ""),
        "city": raw.get("city", ""),
        "lat": _sf(raw.get("lat")),
        "lon": _sf(raw.get("lon")),
        "observed_at": _dt(raw.get("observed_at")),
        "pm25": pm25,
        "pm10": pm10,
        "no2": no2,
        "o3": o3,
        "co": co,
        "so2": so2,
        "naqi": naqi,
        "naqi_category": cat,
        "raw_data": raw.get("raw", {}),
        "source": raw.get("source", "unknown"),
    }
    r["quality_flag"] = check_reading(r)
    return r
