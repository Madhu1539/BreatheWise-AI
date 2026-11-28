"""Privacy & GDPR — data export and account deletion."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.security.auth import get_current_user

router = APIRouter(prefix="/privacy", tags=["Privacy"])
logger = logging.getLogger(__name__)


@router.get("/export")
async def export_user_data(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Export all user data as JSON (GDPR Article 20 / India DPDP Act).
    Returns a downloadable JSON archive.
    """
    uid = str(current_user.id)

    async def fetch(q: str, params: dict | None = None) -> list:
        try:
            result = await db.execute(text(q), params or {"uid": uid})
            return [dict(r) for r in result.mappings().all()]
        except Exception as exc:
            logger.warning("Export subquery skipped: %s", exc)
            return []

    household_rows = await fetch(
        "SELECT id, user_id, city, lat, lon, floor_number, building_type, ventilation_type, home_type, floor, cooking_fuel, heating_method, budget_tier, created_at FROM households WHERE user_id = :uid LIMIT 1"
    )
    household_row = household_rows[0] if household_rows else None
    hid = str(household_row["id"]) if household_row else None

    data = {
        "export_metadata": {
            "exported_at": datetime.now(UTC).isoformat(),
            "user_id": uid,
            "format_version": "1.1",
        },
        "profile": {
            "id": uid,
            "email": current_user.email,
            "name": current_user.name,
            "preferred_language": current_user.preferred_language,
            "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
        },
        "household": household_row,
        "household_members": await fetch(
            "SELECT id, name, age_group, sensitive_conditions, created_at FROM household_members WHERE household_id = :hid",
            {"hid": hid},
        )
        if hid
        else [],
        "saved_places": await fetch(
            "SELECT id, label, lat, lon, created_at FROM saved_places WHERE household_id = :hid",
            {"hid": hid},
        )
        if hid
        else [],
        "questions": await fetch(
            "SELECT id, session_id, question_text, response_text, language, safety_level, created_at FROM user_questions WHERE user_id = :uid ORDER BY created_at DESC LIMIT 500"
        ),
        "plans": await fetch(
            "SELECT id, plan_type, plan_date, naqi_at_generation, status, generated_at FROM plans WHERE household_id = :hid ORDER BY generated_at DESC LIMIT 100",
            {"hid": hid},
        )
        if hid
        else [],
        "alerts": await fetch(
            "SELECT id, naqi_threshold, lat, lon, notification_channels, is_active, created_at FROM alert_subscriptions WHERE user_id = :uid"
        ),
    }

    json_str = json.dumps(data, default=str, indent=2)
    return Response(
        content=json_str,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="breathewise-data-{uid[:8]}.json"'},
    )


@router.delete("/account", status_code=204)
async def delete_account(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Permanently delete the user account and all associated data.
    Deletes in FK-dependency order without leaking internal exceptions.
    """
    uid = str(current_user.id)
    try:
        await db.execute(text("DELETE FROM user_questions WHERE user_id = :uid"), {"uid": uid})
        await db.execute(text("DELETE FROM alert_subscriptions WHERE user_id = :uid"), {"uid": uid})
        await db.execute(
            text("DELETE FROM community_group_members WHERE user_id = :uid"), {"uid": uid}
        )
        await db.execute(
            text("DELETE FROM community_actions WHERE created_by_id = :uid"), {"uid": uid}
        )
        await db.execute(text("DELETE FROM conversations WHERE user_id = :uid"), {"uid": uid})

        # Delete household-scoped records before households
        hh_sub = "(SELECT id FROM households WHERE user_id = :uid)"
        await db.execute(
            text(
                f"DELETE FROM plan_items WHERE plan_id IN (SELECT id FROM plans WHERE household_id IN {hh_sub})"
            ),
            {"uid": uid},
        )
        await db.execute(text(f"DELETE FROM plans WHERE household_id IN {hh_sub}"), {"uid": uid})
        await db.execute(
            text(f"DELETE FROM impact_logs WHERE household_id IN {hh_sub}"), {"uid": uid}
        )
        await db.execute(
            text(f"DELETE FROM household_members WHERE household_id IN {hh_sub}"), {"uid": uid}
        )
        await db.execute(
            text(f"DELETE FROM saved_places WHERE household_id IN {hh_sub}"), {"uid": uid}
        )
        await db.execute(
            text(f"DELETE FROM home_devices WHERE household_id IN {hh_sub}"), {"uid": uid}
        )
        await db.execute(
            text(f"DELETE FROM mobility_profiles WHERE household_id IN {hh_sub}"), {"uid": uid}
        )
        await db.execute(text("DELETE FROM households WHERE user_id = :uid"), {"uid": uid})
        await db.execute(text("DELETE FROM community_groups WHERE creator_id = :uid"), {"uid": uid})
        await db.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": uid})
        await db.commit()
    except Exception as exc:
        await db.rollback()
        logger.error("Account deletion failed for user %s: %s", uid, exc)
        raise HTTPException(
            status_code=500, detail="Account deletion failed. Please try again."
        ) from exc
