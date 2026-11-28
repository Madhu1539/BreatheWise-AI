"""Guidance chunk freshness checker — detects stale knowledge."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

STALE_DAYS_DEFAULT = 365  # 1 year


class FreshnessChecker:
    """Reports and marks guidance chunks as stale based on published_date."""

    async def get_stale_chunks(
        self,
        db: AsyncSession,
        max_age_days: int = STALE_DAYS_DEFAULT,
    ) -> List[dict]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        result = await db.execute(
            text("""
                SELECT id, doc_title, topic, language, published_date,
                       created_at, updated_at
                FROM   guidance_chunks
                WHERE  is_active = true
                  AND  published_date IS NOT NULL
                  AND  published_date < :cutoff
                ORDER  BY published_date ASC
            """),
            {"cutoff": cutoff},
        )
        return [dict(r) for r in result.mappings().all()]

    async def mark_stale(
        self,
        db: AsyncSession,
        chunk_ids: List[str],
    ) -> int:
        if not chunk_ids:
            return 0
        result = await db.execute(
            text("""
                UPDATE guidance_chunks
                SET    is_active = false, updated_at = now()
                WHERE  id = ANY(:ids)
            """),
            {"ids": chunk_ids},
        )
        await db.commit()
        return result.rowcount

    async def run_freshness_check(
        self,
        db: AsyncSession,
        max_age_days: int = STALE_DAYS_DEFAULT,
        auto_deactivate: bool = False,
    ) -> dict:
        stale = await self.get_stale_chunks(db, max_age_days)
        deactivated = 0
        if auto_deactivate and stale:
            ids = [str(c["id"]) for c in stale]
            deactivated = await self.mark_stale(db, ids)
            logger.info("Deactivated %d stale guidance chunks", deactivated)
        else:
            logger.info("Found %d stale guidance chunks (auto_deactivate=False)", len(stale))
        return {
            "stale_count": len(stale),
            "deactivated": deactivated,
            "stale_chunks": stale[:20],
        }


freshness_checker = FreshnessChecker()

