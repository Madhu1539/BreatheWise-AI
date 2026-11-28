"""Celery Beat schedule. Spec Section 60."""

from celery.schedules import crontab

from workers.celery_app import celery_app

celery_app.conf.beat_schedule = {
    "openaq-15min": {"task": "data_ingestion.fetch_openaq", "schedule": crontab(minute="*/15")},
    "weather-1hr": {"task": "data_ingestion.fetch_weather", "schedule": crontab(minute=0)},
    "firms-3hr": {"task": "data_ingestion.fetch_firms", "schedule": crontab(minute=0, hour="*/3")},
    "alerts-20min": {"task": "data_ingestion.check_alerts", "schedule": crontab(minute="*/20")},
}
