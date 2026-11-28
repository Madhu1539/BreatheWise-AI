"""Planner service — daily action plans using real PostgreSQL schema."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

SENSITIVITY = {
    "asthma": 1.5,
    "copd": 1.8,
    "cardiovascular": 1.6,
    "pregnancy": 1.4,
    "diabetes": 1.2,
    "none": 1.0,
}
EFFORT_SCORE = {"minimal": 4, "low": 3, "medium": 2, "high": 1}
COST_SCORE = {"zero": 4, "low": 3, "medium": 2, "high": 1}


async def generate_daily_plan(
    db: AsyncSession, household_id: UUID, naqi: int, naqi_category: str
) -> UUID:
    """Create a daily plan in real DB (plans + plan_items) and return plan UUID."""
    cat_r = await db.execute(
        text(
            """
            SELECT id, category, title, description, cost_tier, effort, applicability_rules
            FROM action_catalog
            ORDER BY created_at ASC
            """
        )
    )
    all_actions = cat_r.mappings().all()

    # Deduplicate by title and filter by min_naqi
    seen_titles: set[str] = set()
    applicable = []
    for a in all_actions:
        title = a["title"]
        if title in seen_titles:
            continue
        rules = a["applicability_rules"] or {}
        if naqi >= rules.get("min_naqi", 0):
            seen_titles.add(title)
            applicable.append(a)

    # Fallback: if NAQI is very low (<51) and few rules matched, include routine/indoor actions anyway
    if not applicable:
        for a in all_actions:
            if a["title"] not in seen_titles:
                seen_titles.add(a["title"])
                applicable.append(a)

    members_r = await db.execute(
        text("SELECT sensitive_conditions FROM household_members WHERE household_id = :hid"),
        {"hid": str(household_id)},
    )
    members_rows = members_r.mappings().all()
    max_mult = max(
        (
            SENSITIVITY.get(c, 1.0)
            for row in members_rows
            for c in (row.get("sensitive_conditions") or [])
        ),
        default=1.0,
    )

    ranked = sorted(
        applicable,
        key=lambda a: (
            (
                EFFORT_SCORE.get(a["effort"] or "medium", 2)
                + COST_SCORE.get(a["cost_tier"] or "medium", 2)
            )
            * max_mult
        ),
        reverse=True,
    )

    today = date.today()
    # Replace any existing daily plan for today
    await db.execute(
        text(
            """
            DELETE FROM plans
            WHERE household_id = :hid AND plan_type = 'daily' AND plan_date = :pdate
            """
        ),
        {"hid": str(household_id), "pdate": today},
    )

    plan_id = uuid.uuid4()
    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=24)

    await db.execute(
        text(
            """
            INSERT INTO plans (
                id, household_id, plan_type, plan_date,
                naqi_at_generation, status, generated_at, expires_at
            )
            VALUES (:id, :hid, 'daily', :pdate, :naqi, 'active', :gen_at, :exp_at)
            """
        ),
        {
            "id": str(plan_id),
            "hid": str(household_id),
            "pdate": today,
            "naqi": int(naqi),
            "gen_at": now,
            "exp_at": expires_at,
        },
    )

    for rank, action in enumerate(ranked[:5], 1):
        rationale = f"Recommended for {naqi_category} air quality (NAQI: {naqi}). {action['description'] or ''}".strip()
        await db.execute(
            text(
                """
                INSERT INTO plan_items (
                    id, plan_id, action_id, priority_rank, rationale, impact_estimate
                )
                VALUES (:id, :pid, :aid, :rank, :rationale, CAST(:imp AS jsonb))
                """
            ),
            {
                "id": str(uuid.uuid4()),
                "pid": str(plan_id),
                "aid": str(action["id"]),
                "rank": rank,
                "rationale": rationale,
                "imp": json.dumps({"naqi_category": naqi_category}),
            },
        )

    return plan_id


class PlannerService:
    @staticmethod
    async def generate_daily_plan(
        db: AsyncSession, household_id: UUID, naqi: int, naqi_category: str
    ) -> UUID:
        return await generate_daily_plan(db, household_id, naqi, naqi_category)
