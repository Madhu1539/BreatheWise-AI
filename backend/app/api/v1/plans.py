"""Plans endpoints. Spec Section 49.5 — raw SQL matching real PostgreSQL schema."""

from __future__ import annotations

from uuid import UUID

import structlog
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.data_ingestion.aqi import get_naqi_category
from app.db.base import get_db
from app.repositories.air_repository import AirRepository
from app.repositories.household_repository import HouseholdRepository
from app.schemas.plans import GeneratePlanRequest
from app.security.auth import get_current_user_id
from app.services.planner_service import generate_daily_plan

router = APIRouter()
logger = structlog.get_logger(__name__)


def _rank_to_priority(rank: int, naqi: int) -> str:
    if rank == 1:
        return "URGENT" if naqi > 200 else "HIGH"
    if rank == 2:
        return "HIGH"
    if rank <= 4:
        return "MEDIUM"
    return "LOW"


def _infer_time_of_day(title: str) -> str:
    tl = title.lower()
    if "morning" in tl or "before 7 am" in tl:
        return "morning"
    if "night" in tl:
        return "night"
    if "peak" in tl:
        return "morning & evening"
    return "anytime"


def _plan_to_dict(plan_row: dict, item_rows: list[dict]) -> dict:
    naqi = int(plan_row.get("naqi_at_generation") or 100)
    cat = get_naqi_category(naqi)
    action_items = []
    for row in item_rows:
        rank = int(row.get("priority_rank") or 1)
        title = row.get("title") or ""
        action_items.append(
            {
                "id": str(row["id"]),
                "action_id": str(row["action_id"]),
                "priority_rank": rank,
                "priority": _rank_to_priority(rank, naqi),
                "time_of_day": _infer_time_of_day(title),
                "status": "DONE" if row.get("completed_at") else "SUGGESTED",
                "rationale": row.get("rationale") or "",
                "impact_estimate": row.get("impact_estimate"),
                "title": title,
                "action_category": row.get("category") or "",
                "description": row.get("description") or row.get("rationale") or "",
                "cost_tier": row.get("cost_tier"),
                "effort": row.get("effort"),
            }
        )

    gen_at = plan_row.get("generated_at")
    exp_at = plan_row.get("expires_at")
    plan_date = plan_row.get("plan_date")
    return {
        "id": str(plan_row["id"]),
        "household_id": str(plan_row["household_id"]),
        "plan_type": plan_row.get("plan_type", "daily"),
        "valid_for": plan_date.isoformat() if plan_date else None,
        "created_at": gen_at.isoformat() if gen_at else None,
        "naqi_at_generation": naqi,
        "naqi_category": cat,
        "status": plan_row.get("status", "active"),
        "title": "Today's Air Quality Action Plan",
        "summary": f"Based on current NAQI of {naqi} ({cat}), here are your personalised protective actions.",
        "generated_at": gen_at.isoformat() if gen_at else None,
        "expires_at": exp_at.isoformat() if exp_at else None,
        "action_items": action_items,
        "actions": action_items,
    }


async def _get_plan_with_items(db: AsyncSession, plan_id: UUID) -> dict:
    p_r = await db.execute(
        text(
            """
            SELECT id, household_id, plan_type, plan_date,
                   naqi_at_generation, status, generated_at, expires_at
            FROM plans
            WHERE id = :pid
            """
        ),
        {"pid": str(plan_id)},
    )
    plan_row = p_r.mappings().first()
    if not plan_row:
        raise HTTPException(404, "Plan not found.")

    items_r = await db.execute(
        text(
            """
            SELECT pi.id, pi.action_id, pi.priority_rank, pi.rationale,
                   pi.impact_estimate, pi.completed_at,
                   ac.title, ac.category, ac.description, ac.cost_tier, ac.effort
            FROM plan_items pi
            JOIN action_catalog ac ON pi.action_id = ac.id
            WHERE pi.plan_id = :pid
            ORDER BY pi.priority_rank ASC
            """
        ),
        {"pid": str(plan_id)},
    )
    return _plan_to_dict(dict(plan_row), [dict(r) for r in items_r.mappings().all()])


@router.post("/generate", status_code=201)
async def generate_plan(
    body: GeneratePlanRequest = Body(default_factory=GeneratePlanRequest),
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    lat = float(body.lat)
    lon = float(body.lon)

    # Auto-create household if missing
    hh_repo = HouseholdRepository(db)
    hh = await hh_repo.get_by_user_id(uid)
    if not hh:
        hh = await hh_repo.create(uid)
        await db.flush()

    naqi, cat = 150, "Moderate"
    air_res = await AirRepository(db).get_latest_reading_for_location(lat, lon)
    if air_res:
        _, reading = air_res
        if reading.get("naqi") is not None:
            naqi = int(reading["naqi"])
            cat = reading.get("naqi_category") or get_naqi_category(naqi)

    plan_id = await generate_daily_plan(db, hh.id, naqi, cat)
    await db.commit()
    return await _get_plan_with_items(db, plan_id)


@router.get("/current")
async def get_current_plan(
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    hh_repo = HouseholdRepository(db)
    hh = await hh_repo.get_by_user_id(uid)
    if not hh:
        raise HTTPException(404, "No plan yet. Click 'Generate My Plan' to create one.")

    r = await db.execute(
        text(
            """
            SELECT id FROM plans
            WHERE household_id = :hid AND plan_type = 'daily'
            ORDER BY plan_date DESC NULLS LAST, generated_at DESC
            LIMIT 1
            """
        ),
        {"hid": str(hh.id)},
    )
    row = r.mappings().first()
    if not row:
        raise HTTPException(404, "No plan yet. Click 'Generate My Plan' to create one.")
    return await _get_plan_with_items(db, row["id"])
