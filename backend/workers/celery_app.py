"""Celery app. Spec Section 60."""

from celery import Celery

from app.config.settings import get_settings

settings = get_settings()
celery_app = Celery(
    "breathewise",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.data_ingestion.tasks", "app.guidance_knowledge.tasks"],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=300,
    task_time_limit=600,
)
