"""Guidance knowledge tasks stub — Phase 5."""
from workers.celery_app import celery_app
import structlog
logger = structlog.get_logger(__name__)

@celery_app.task(name="guidance_knowledge.check_freshness")
def check_guidance_freshness():
    logger.info("guidance_freshness_check")  # Phase 5
