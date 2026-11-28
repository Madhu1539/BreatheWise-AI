"""Celery data ingestion tasks. Spec Section 60."""

from __future__ import annotations

import asyncio

import structlog

from app.data_ingestion.connectors.firms import FIRMSConnector
from app.data_ingestion.connectors.openaq import OpenAQConnector
from app.data_ingestion.connectors.openmeteo import OpenMeteoConnector
from app.data_ingestion.normalizer import normalize_reading
from workers.celery_app import celery_app

logger = structlog.get_logger(__name__)
CITIES = [
    {"name": "Delhi", "lat": 28.6139, "lon": 77.2090},
    {"name": "Mumbai", "lat": 19.0760, "lon": 72.8777},
    {"name": "Bangalore", "lat": 12.9716, "lon": 77.5946},
    {"name": "Chennai", "lat": 13.0827, "lon": 80.2707},
    {"name": "Hyderabad", "lat": 17.3850, "lon": 78.4867},
    {"name": "Pune", "lat": 18.5204, "lon": 73.8567},
]


@celery_app.task(name="data_ingestion.fetch_openaq", bind=True, max_retries=3)
def fetch_openaq_readings(self):
    try:
        asyncio.run(_openaq())
    except Exception as e:
        raise self.retry(exc=e, countdown=60) from e


async def _openaq():
    c = OpenAQConnector()
    for city in CITIES:
        try:
            readings = await c.fetch_latest_readings(city["lat"], city["lon"])
            normalized = [normalize_reading(r) for r in readings]
            logger.info("openaq_fetched", city=city["name"], count=len(normalized))
        except Exception as e:
            logger.error("openaq_city_failed", city=city["name"], error=str(e))


@celery_app.task(name="data_ingestion.fetch_weather", bind=True, max_retries=3)
def fetch_weather_data(self):
    try:
        asyncio.run(_weather())
    except Exception as e:
        raise self.retry(exc=e, countdown=120) from e


async def _weather():
    c = OpenMeteoConnector()
    for city in CITIES:
        try:
            aq = await c.fetch_air_quality_forecast(city["lat"], city["lon"])
            if aq:
                logger.info(
                    "weather_fetched",
                    city=city["name"],
                    hours=len(c.normalize_air_quality_forecast(aq)),
                )
        except Exception as e:
            logger.error("weather_failed", city=city["name"], error=str(e))


@celery_app.task(name="data_ingestion.fetch_firms", bind=True, max_retries=2)
def fetch_firms_data(self):
    try:
        asyncio.run(FIRMSConnector().fetch_fires_near(20.5937, 78.9629, 3000))
    except Exception as e:
        raise self.retry(exc=e, countdown=300) from e


@celery_app.task(name="data_ingestion.check_alerts")
def check_alerts():
    logger.info("check_alerts_running")  # Phase 9
