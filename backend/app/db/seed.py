"""Seed initial data. Run: python -m app.db.seed"""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import date

from sqlalchemy import text

from app.db.base import AsyncSessionLocal

DATA_SOURCES = [
    {
        "name": "openaq_v3",
        "type": "air_quality",
        "base_url": "https://api.openaq.org/v3",
        "requires_key": True,
        "key_env_var": "OPENAQ_API_KEY",
        "rate_limit_per_min": 60,
        "is_active": True,
    },
    {
        "name": "open_meteo",
        "type": "weather_forecast",
        "base_url": "https://api.open-meteo.com/v1",
        "requires_key": False,
        "key_env_var": None,
        "rate_limit_per_min": 600,
        "is_active": True,
    },
    {
        "name": "open_meteo_air_quality",
        "type": "air_quality_forecast",
        "base_url": "https://air-quality-api.open-meteo.com/v1",
        "requires_key": False,
        "key_env_var": None,
        "rate_limit_per_min": 600,
        "is_active": True,
    },
    {
        "name": "nasa_firms",
        "type": "fire_data",
        "base_url": "https://firms.modaps.eosdis.nasa.gov",
        "requires_key": True,
        "key_env_var": "NASA_FIRMS_API_KEY",
        "rate_limit_per_min": 10,
        "is_active": True,
    },
    {
        "name": "cpcb_naqi",
        "type": "air_quality_reference",
        "base_url": None,
        "requires_key": False,
        "key_env_var": None,
        "rate_limit_per_min": None,
        "is_active": False,
    },
]

PARAMS = [
    {
        "key": "inhalation_rate_infant_rest",
        "value": {"rate": 0.3},
        "unit": "m3/hr",
        "citation": "WHO 2000, EHC 237",
        "version": "1.0",
    },
    {
        "key": "inhalation_rate_child_light",
        "value": {"rate": 0.57},
        "unit": "m3/hr",
        "citation": "WHO 2000, EHC 237",
        "version": "1.0",
    },
    {
        "key": "inhalation_rate_adult_rest",
        "value": {"rate": 0.45},
        "unit": "m3/hr",
        "citation": "WHO 2000, EHC 237",
        "version": "1.0",
    },
    {
        "key": "inhalation_rate_adult_light_activity",
        "value": {"rate": 0.86},
        "unit": "m3/hr",
        "citation": "WHO 2000, EHC 237",
        "version": "1.0",
    },
    {
        "key": "inhalation_rate_adult_moderate_activity",
        "value": {"rate": 1.5},
        "unit": "m3/hr",
        "citation": "WHO 2000, EHC 237",
        "version": "1.0",
    },
    {
        "key": "inhalation_rate_elderly_rest",
        "value": {"rate": 0.38},
        "unit": "m3/hr",
        "citation": "WHO 2000, EHC 237",
        "version": "1.0",
    },
    {
        "key": "indoor_infiltration_rate_ac_sealed",
        "value": {"ach": 0.2},
        "unit": "ach",
        "citation": "ASHRAE 62.2-2019",
        "version": "1.0",
    },
    {
        "key": "indoor_infiltration_rate_fan_ventilated",
        "value": {"ach": 0.8},
        "unit": "ach",
        "citation": "ASHRAE 62.2-2019",
        "version": "1.0",
    },
    {
        "key": "indoor_infiltration_rate_natural",
        "value": {"ach": 1.5},
        "unit": "ach",
        "citation": "ASHRAE 62.2-2019",
        "version": "1.0",
    },
    {
        "key": "indoor_deposition_rate_pm25",
        "value": {"rate": 0.1},
        "unit": "per_hour",
        "citation": "Thatcher & Layton 1995",
        "version": "1.0",
    },
    {
        "key": "vehicle_emission_factor_car_petrol_pm25",
        "value": {"g_per_km": 0.001},
        "unit": "g/km",
        "citation": "CPCB 2022",
        "version": "1.0",
    },
    {
        "key": "vehicle_emission_factor_two_wheeler_petrol_pm25",
        "value": {"g_per_km": 0.002},
        "unit": "g/km",
        "citation": "CPCB 2022",
        "version": "1.0",
    },
    {
        "key": "vehicle_emission_factor_auto_cng_pm25",
        "value": {"g_per_km": 0.0005},
        "unit": "g/km",
        "citation": "CPCB 2022",
        "version": "1.0",
    },
    {
        "key": "walk_cycle_emission_factor_pm25",
        "value": {"g_per_km": 0.0},
        "unit": "g/km",
        "citation": "BreatheWise v1.0",
        "version": "1.0",
    },
    {
        "key": "air_purifier_efficiency_hepa_pm25",
        "value": {"efficiency": 0.99},
        "unit": "fraction",
        "citation": "EN 1822-1:2019",
        "version": "1.0",
    },
]

ACTIONS = [
    {
        "cat": "ROUTINE",
        "title": "Wear N95/N99 mask during outdoor commute",
        "desc": "Wear certified N95+ mask when PM2.5 > 60 µg/m³.",
        "cost": "low",
        "effort": "minimal",
        "rules": {"min_naqi": 101},
        "impact_key": "exposure_reduction_mask",
    },
    {
        "cat": "ROUTINE",
        "title": "Time outdoor exercise before 7 AM or after 7 PM",
        "desc": "Avoid peak traffic emission windows.",
        "cost": "zero",
        "effort": "minimal",
        "rules": {"min_naqi": 51},
        "impact_key": "exposure_reduction_timing",
    },
    {
        "cat": "INDOOR",
        "title": "Run HEPA air purifier at night in bedroom",
        "desc": "Reduces night-time PM2.5 exposure up to 90%.",
        "cost": "medium",
        "effort": "minimal",
        "rules": {"device_required": "air_purifier"},
        "impact_key": "indoor_purifier_reduction",
    },
    {
        "cat": "INDOOR",
        "title": "Keep windows closed during peak pollution hours (8-11 AM, 5-9 PM)",
        "desc": "Reduces infiltration of outdoor PM2.5 when AQI is Moderate or above.",
        "cost": "zero",
        "effort": "minimal",
        "rules": {"min_naqi": 101},
        "impact_key": "indoor_window_closure",
    },
    {
        "cat": "SUSTAINABLE",
        "title": "Switch one weekly car trip to metro/bus",
        "desc": "Public transit emits 90% fewer PM2.5 per passenger-km.",
        "cost": "low",
        "effort": "low",
        "rules": {"commute_mode": ["car", "bike"]},
        "impact_key": "emission_savings_mode_switch",
    },
    {
        "cat": "COMMUNITY",
        "title": "Report visible burning to local authority",
        "desc": "Open burning significantly spikes local AQI.",
        "cost": "zero",
        "effort": "minimal",
        "rules": {"min_naqi": 151},
        "impact_key": None,
    },
]


async def seed():
    today = date.today()
    async with AsyncSessionLocal() as db:
        for ds in DATA_SOURCES:
            await db.execute(
                text("""
                INSERT INTO data_sources (id,name,type,base_url,requires_key,key_env_var,rate_limit_per_min,is_active)
                VALUES (:id,:name,:type,:url,:rk,:kev,:rl,:ia) ON CONFLICT (name) DO NOTHING"""),
                {
                    "id": str(uuid.uuid4()),
                    "name": ds["name"],
                    "type": ds["type"],
                    "url": ds["base_url"],
                    "rk": ds["requires_key"],
                    "kev": ds["key_env_var"],
                    "rl": ds["rate_limit_per_min"],
                    "ia": ds["is_active"],
                },
            )
        for p in PARAMS:
            await db.execute(
                text("""
                INSERT INTO impact_parameters (id,parameter_key,value,unit,source_citation,version,effective_from)
                VALUES (:id,:key,CAST(:val AS JSONB),:unit,:cit,:ver,:ef) ON CONFLICT (parameter_key,version) DO NOTHING"""),
                {
                    "id": str(uuid.uuid4()),
                    "key": p["key"],
                    "val": json.dumps(p["value"]),
                    "unit": p["unit"],
                    "cit": p["citation"],
                    "ver": p["version"],
                    "ef": today,
                },
            )
        for a in ACTIONS:
            await db.execute(
                text("""
                INSERT INTO action_catalog (id,category,title,description,cost_tier,effort,applicability_rules,impact_model_key,guidance_chunk_ids)
                VALUES (:id,:cat,:title,:desc,:cost,:effort,CAST(:rules AS JSONB),:ik,'{}') ON CONFLICT DO NOTHING"""),
                {
                    "id": str(uuid.uuid4()),
                    "cat": a["cat"],
                    "title": a["title"],
                    "desc": a["desc"],
                    "cost": a["cost"],
                    "effort": a["effort"],
                    "rules": json.dumps(a["rules"]),
                    "ik": a["impact_key"],
                },
            )
        await db.commit()
        print("Seed completed.")


if __name__ == "__main__":
    asyncio.run(seed())
