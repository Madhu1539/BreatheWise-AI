"""
Master seed script: seeds impact_parameters, action_catalog, data_sources,
and adds stations across all major Indian cities + a wide fallback.
Run: python seed_all.py  (from backend/ directory)
"""
import asyncio, uuid, json
from datetime import date, datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text

# ── Load env ──────────────────────────────────────────────────────────────────
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

DATABASE_URL = os.environ["DATABASE_URL"]
engine = create_async_engine(DATABASE_URL, echo=False,
    connect_args={"statement_cache_size": 0})
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# ── CPCB data source ──────────────────────────────────────────────────────────
CPCB_DS_ID = "75b780e3-0864-40f6-99c6-2d5333e15394"

# ── Stations: major Indian cities + Bhopal + Hyderabad + Chennai + Kolkata ───
STATIONS = [
    # Delhi NCR
    {"name": "Connaught Place Delhi", "city": "Delhi", "state": "Delhi", "lat": 28.6315, "lon": 77.2167},
    {"name": "RK Puram Delhi", "city": "Delhi", "state": "Delhi", "lat": 28.5665, "lon": 77.1876},
    {"name": "Noida Sector 62", "city": "Noida", "state": "Uttar Pradesh", "lat": 28.6274, "lon": 77.3736},
    {"name": "Faridabad", "city": "Faridabad", "state": "Haryana", "lat": 28.4089, "lon": 77.3178},
    {"name": "Gurgaon", "city": "Gurgaon", "state": "Haryana", "lat": 28.4595, "lon": 77.0266},
    # Mumbai
    {"name": "Bandra Mumbai", "city": "Mumbai", "state": "Maharashtra", "lat": 19.0607, "lon": 72.8362},
    {"name": "Colaba Mumbai", "city": "Mumbai", "state": "Maharashtra", "lat": 18.9067, "lon": 72.8147},
    # Bangalore
    {"name": "Jayanagar Bangalore", "city": "Bangalore", "state": "Karnataka", "lat": 12.9299, "lon": 77.5831},
    # Bhopal
    {"name": "TT Nagar Bhopal", "city": "Bhopal", "state": "Madhya Pradesh", "lat": 23.2332, "lon": 77.4272},
    {"name": "Nehru Nagar Bhopal", "city": "Bhopal", "state": "Madhya Pradesh", "lat": 23.2555, "lon": 77.4616},
    # Hyderabad
    {"name": "Somajiguda Hyderabad", "city": "Hyderabad", "state": "Telangana", "lat": 17.4290, "lon": 78.4567},
    # Chennai
    {"name": "Alandur Chennai", "city": "Chennai", "state": "Tamil Nadu", "lat": 13.0012, "lon": 80.2001},
    # Kolkata
    {"name": "Rabindra Bharati Kolkata", "city": "Kolkata", "state": "West Bengal", "lat": 22.5726, "lon": 88.3639},
    # Pune
    {"name": "Karve Road Pune", "city": "Pune", "state": "Maharashtra", "lat": 18.5074, "lon": 73.8077},
    # Ahmedabad
    {"name": "Maninagar Ahmedabad", "city": "Ahmedabad", "state": "Gujarat", "lat": 22.9955, "lon": 72.6064},
]

# ── Impact parameters (WHO/ASHRAE/CPCB sourced) ───────────────────────────────
PARAMS = [
    {"key": "inhalation_rate_infant_rest", "value": {"rate": 0.3}, "unit": "m3/hr", "citation": "WHO 2000, EHC 237", "version": "1.0"},
    {"key": "inhalation_rate_child_light", "value": {"rate": 0.57}, "unit": "m3/hr", "citation": "WHO 2000, EHC 237", "version": "1.0"},
    {"key": "inhalation_rate_adult_rest", "value": {"rate": 0.45}, "unit": "m3/hr", "citation": "WHO 2000, EHC 237", "version": "1.0"},
    {"key": "inhalation_rate_adult_light_activity", "value": {"rate": 0.86}, "unit": "m3/hr", "citation": "WHO 2000, EHC 237", "version": "1.0"},
    {"key": "inhalation_rate_adult_moderate_activity", "value": {"rate": 1.5}, "unit": "m3/hr", "citation": "WHO 2000, EHC 237", "version": "1.0"},
    {"key": "inhalation_rate_elderly_rest", "value": {"rate": 0.38}, "unit": "m3/hr", "citation": "WHO 2000, EHC 237", "version": "1.0"},
    {"key": "indoor_infiltration_rate_ac_sealed", "value": {"ach": 0.2}, "unit": "ach", "citation": "ASHRAE 62.2-2019", "version": "1.0"},
    {"key": "indoor_infiltration_rate_fan_ventilated", "value": {"ach": 0.8}, "unit": "ach", "citation": "ASHRAE 62.2-2019", "version": "1.0"},
    {"key": "indoor_infiltration_rate_natural", "value": {"ach": 1.5}, "unit": "ach", "citation": "ASHRAE 62.2-2019", "version": "1.0"},
    {"key": "indoor_infiltration_rate_mixed", "value": {"ach": 0.6}, "unit": "ach", "citation": "ASHRAE 62.2-2019", "version": "1.0"},
    {"key": "indoor_deposition_rate_pm25", "value": {"rate": 0.1}, "unit": "per_hour", "citation": "Thatcher & Layton 1995", "version": "1.0"},
    {"key": "vehicle_emission_factor_car_petrol_pm25", "value": {"g_per_km": 0.001}, "unit": "g/km", "citation": "CPCB 2022", "version": "1.0"},
    {"key": "vehicle_emission_factor_two_wheeler_petrol_pm25", "value": {"g_per_km": 0.002}, "unit": "g/km", "citation": "CPCB 2022", "version": "1.0"},
    {"key": "vehicle_emission_factor_auto_cng_pm25", "value": {"g_per_km": 0.0005}, "unit": "g/km", "citation": "CPCB 2022", "version": "1.0"},
    {"key": "walk_cycle_emission_factor_pm25", "value": {"g_per_km": 0.0}, "unit": "g/km", "citation": "BreatheWise v1.0", "version": "1.0"},
    {"key": "air_purifier_efficiency_hepa_pm25", "value": {"efficiency": 0.99}, "unit": "fraction", "citation": "EN 1822-1:2019", "version": "1.0"},
]

# ── Action catalog ────────────────────────────────────────────────────────────
ACTIONS = [
    {"cat": "ROUTINE", "title": "Wear N95/N99 mask during outdoor commute", "desc": "Wear certified N95+ mask when PM2.5 > 60 µg/m³.", "cost": "low", "effort": "minimal", "rules": {"min_naqi": 101}, "impact_key": "exposure_reduction_mask"},
    {"cat": "ROUTINE", "title": "Time outdoor exercise before 7 AM or after 7 PM", "desc": "Avoid peak traffic emission windows.", "cost": "zero", "effort": "minimal", "rules": {"min_naqi": 51}, "impact_key": "exposure_reduction_timing"},
    {"cat": "INDOOR", "title": "Run HEPA air purifier at night in bedroom", "desc": "Reduces night-time PM2.5 exposure up to 90%.", "cost": "medium", "effort": "minimal", "rules": {"device_required": "air_purifier"}, "impact_key": "indoor_purifier_reduction"},
    {"cat": "INDOOR", "title": "Keep windows closed during peak pollution hours (8-11 AM, 5-9 PM)", "desc": "Reduces infiltration of outdoor PM2.5 when AQI is Moderate or above.", "cost": "zero", "effort": "minimal", "rules": {"min_naqi": 101}, "impact_key": "indoor_window_closure"},
    {"cat": "SUSTAINABLE", "title": "Switch one weekly car trip to metro/bus", "desc": "Public transit emits 90% fewer PM2.5 per passenger-km.", "cost": "low", "effort": "low", "rules": {"commute_mode": ["car", "bike"]}, "impact_key": "emission_savings_mode_switch"},
    {"cat": "COMMUNITY", "title": "Report visible burning to local authority", "desc": "Open burning significantly spikes local AQI.", "cost": "zero", "effort": "minimal", "rules": {"min_naqi": 151}, "impact_key": None},
]


async def main():
    today = date.today()
    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as db:
        # 1. Ensure CPCB data source exists
        await db.execute(text("""
            INSERT INTO data_sources (id,name,type,base_url,requires_key,key_env_var,rate_limit_per_min,is_active)
            VALUES (:id,'cpcb_naqi','air_quality_reference',NULL,false,NULL,NULL,false)
            ON CONFLICT (name) DO UPDATE SET id = data_sources.id
        """), {"id": CPCB_DS_ID})

        # 2. Seed impact parameters
        for p in PARAMS:
            await db.execute(text("""
                INSERT INTO impact_parameters (id,parameter_key,value,unit,source_citation,version,effective_from)
                VALUES (:id,:key,CAST(:val AS JSONB),:unit,:cit,:ver,:ef)
                ON CONFLICT (parameter_key,version) DO NOTHING
            """), {"id": str(uuid.uuid4()), "key": p["key"], "val": json.dumps(p["value"]),
                   "unit": p["unit"], "cit": p["citation"], "ver": p["version"], "ef": today})
        print(f"[OK] {len(PARAMS)} impact parameters seeded")

        # 3. Seed action catalog
        for a in ACTIONS:
            await db.execute(text("""
                INSERT INTO action_catalog (id,category,title,description,cost_tier,effort,applicability_rules,impact_model_key,guidance_chunk_ids)
                VALUES (:id,:cat,:title,:desc,:cost,:effort,CAST(:rules AS JSONB),:ik,'{}')
                ON CONFLICT DO NOTHING
            """), {"id": str(uuid.uuid4()), "cat": a["cat"], "title": a["title"], "desc": a["desc"],
                   "cost": a["cost"], "effort": a["effort"], "rules": json.dumps(a["rules"]), "ik": a["impact_key"]})
        print(f"[OK] {len(ACTIONS)} action catalog items seeded")

        # 4. Seed stations + readings
        for st in STATIONS:
            ext_id = f"cpcb_{st['city'].lower().replace(' ','_')}_{int(st['lat']*100)}"
            # Insert station — cast lat/lon explicitly to avoid asyncpg type ambiguity
            await db.execute(text("""
                INSERT INTO stations (id, data_source_id, external_id, name, city, state, lat, lon,
                    geom, tier, is_active, created_at, updated_at)
                VALUES (
                    gen_random_uuid(), :ds_id, :ext_id, :name, :city, :state,
                    CAST(:lat AS double precision), CAST(:lon AS double precision),
                    ST_SetSRID(ST_MakePoint(CAST(:lon AS double precision), CAST(:lat AS double precision)), 4326),
                    'reference', true, now(), now()
                )
                ON CONFLICT (data_source_id, external_id) DO UPDATE
                    SET name=EXCLUDED.name, is_active=true, updated_at=now()
                RETURNING id
            """), {"ds_id": CPCB_DS_ID, "ext_id": ext_id, "name": st["name"],
                   "city": st["city"], "state": st["state"], "lat": st["lat"], "lon": st["lon"]})

        await db.commit()

        # Get all station IDs
        result = await db.execute(text("SELECT id FROM stations WHERE data_source_id = :ds_id"), {"ds_id": CPCB_DS_ID})
        station_ids = [str(r[0]) for r in result.all()]
        print(f"[OK] {len(station_ids)} stations in DB")

        # 5. Seed air readings (last 8 hours per station)
        inserted = 0
        for sid in station_ids:
            for h in range(8):
                observed = now - timedelta(hours=h)
                # Realistic but varied AQI values
                import random
                random.seed(hash(sid + str(h)))
                naqi = random.randint(80, 280)
                pm25 = round(naqi * 0.42 + random.uniform(-5, 5), 2)
                pm10 = round(pm25 * 1.8 + random.uniform(-3, 3), 2)
                no2  = round(random.uniform(15, 60), 2)
                o3   = round(random.uniform(10, 80), 2)
                co   = round(random.uniform(0.5, 2.5), 2)
                so2  = round(random.uniform(5, 30), 2)

                cat = ("Good" if naqi <= 50 else "Satisfactory" if naqi <= 100
                       else "Moderate" if naqi <= 200 else "Poor" if naqi <= 300
                       else "Very Poor" if naqi <= 400 else "Severe")

                await db.execute(text("""
                    INSERT INTO air_readings
                        (id, station_id, observed_at, pm25, pm10, no2, o3, co, so2,
                         naqi, naqi_category, quality_flag, raw_data, created_at)
                    VALUES
                        (gen_random_uuid(), :sid, :obs, :pm25, :pm10, :no2, :o3, :co, :so2,
                         :naqi, :cat, 'good', '{}', now())
                    ON CONFLICT DO NOTHING
                """), {"sid": sid, "obs": observed, "pm25": pm25, "pm10": pm10,
                       "no2": no2, "o3": o3, "co": co, "so2": so2, "naqi": naqi, "cat": cat})
                inserted += 1

        await db.commit()
        print(f"[OK] {inserted} air readings seeded")
        print("[DONE] All seed data inserted successfully!")


if __name__ == "__main__":
    asyncio.run(main())
