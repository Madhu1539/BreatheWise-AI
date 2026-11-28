"""Community groups and actions endpoints — aligned with real PostgreSQL schema."""

from __future__ import annotations

import uuid
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.security.auth import get_current_user

router = APIRouter(prefix="/community", tags=["Community"])


class GroupCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default="Bhopal", max_length=100)


class ActionCreate(BaseModel):
    title: str = Field(..., min_length=5, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    action_type: str = Field(default="carpool", max_length=60)
    group_id: str | None = None


@router.get("/groups")
async def list_groups(
    limit: int = Query(default=20, ge=1, le=100),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List active community clean-air groups."""
    result = await db.execute(
        text(
            """
            SELECT g.id, g.name, g.description, g.city, g.member_count, g.created_at,
                   EXISTS (
                       SELECT 1 FROM community_group_members gm
                       WHERE gm.group_id = g.id AND gm.user_id = :uid
                   ) AS is_member
            FROM community_groups g
            WHERE g.is_active = true
            ORDER BY g.member_count DESC, g.created_at DESC
            LIMIT :limit
            """
        ),
        {"uid": str(current_user.id), "limit": limit},
    )
    groups = [dict(r) for r in result.mappings().all()]
    return {"groups": groups, "total": len(groups)}


@router.post("/groups", status_code=201)
async def create_group(
    body: GroupCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    gid = str(uuid.uuid4())
    uid = str(current_user.id)
    result = await db.execute(
        text(
            """
            INSERT INTO community_groups (id, creator_id, name, city, description, member_count, is_active)
            VALUES (:id, :uid, :name, :city, :desc, 1, true)
            RETURNING id, name, description, city, member_count, created_at
            """
        ),
        {
            "id": gid,
            "uid": uid,
            "name": body.name,
            "city": body.city or "India",
            "desc": body.description,
        },
    )
    await db.execute(
        text(
            """
            INSERT INTO community_group_members (id, group_id, user_id, role)
            VALUES (:mid, :gid, :uid, 'admin')
            """
        ),
        {"mid": str(uuid.uuid4()), "gid": gid, "uid": uid},
    )
    await db.commit()
    row = dict(result.mappings().first())
    row["is_member"] = True
    return row


@router.post("/groups/{group_id}/join", status_code=204)
async def join_group(
    group_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    gid = str(group_id)
    uid = str(current_user.id)
    exists_r = await db.execute(
        text("SELECT id FROM community_group_members WHERE group_id = :gid AND user_id = :uid"),
        {"gid": gid, "uid": uid},
    )
    if exists_r.first():
        await db.execute(
            text("DELETE FROM community_group_members WHERE group_id = :gid AND user_id = :uid"),
            {"gid": gid, "uid": uid},
        )
        await db.execute(
            text(
                "UPDATE community_groups SET member_count = GREATEST(0, member_count - 1) WHERE id = :gid"
            ),
            {"gid": gid},
        )
    else:
        await db.execute(
            text(
                """
                INSERT INTO community_group_members (id, group_id, user_id, role)
                VALUES (:mid, :gid, :uid, 'member')
                """
            ),
            {"mid": str(uuid.uuid4()), "gid": gid, "uid": uid},
        )
        await db.execute(
            text("UPDATE community_groups SET member_count = member_count + 1 WHERE id = :gid"),
            {"gid": gid},
        )
    await db.commit()


@router.get("/actions")
async def list_actions(
    limit: int = Query(default=20, ge=1, le=100),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        text(
            """
            SELECT ca.id, ca.group_id, ca.title, ca.description,
                   ca.participant_count AS endorsements_count,
                   ca.status, ca.created_at,
                   COALESCE(g.city, 'Community') AS action_type
            FROM community_actions ca
            LEFT JOIN community_groups g ON g.id = ca.group_id
            ORDER BY ca.participant_count DESC, ca.created_at DESC
            LIMIT :limit
            """
        ),
        {"limit": limit},
    )
    rows = [dict(r) for r in result.mappings().all()]
    return {"actions": rows, "total": len(rows)}


@router.post("/actions", status_code=201)
async def create_action(
    body: ActionCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    uid = str(current_user.id)
    gid = body.group_id
    if not gid:
        grp_r = await db.execute(
            text(
                "SELECT id FROM community_groups WHERE is_active = true ORDER BY created_at ASC LIMIT 1"
            )
        )
        grp = grp_r.first()
        if grp:
            gid = str(grp[0])
        else:
            gid = str(uuid.uuid4())
            await db.execute(
                text(
                    """
                    INSERT INTO community_groups (id, creator_id, name, city, description, member_count, is_active)
                    VALUES (:id, :uid, 'Clean Air Neighborhood Circle', 'India', 'Community clean-air initiative group', 1, true)
                    """
                ),
                {"id": gid, "uid": uid},
            )

    result = await db.execute(
        text(
            """
            INSERT INTO community_actions (id, group_id, created_by_id, title, description, participant_count, status)
            VALUES (:id, :gid, :uid, :title, :desc, 1, 'planned')
            RETURNING id, group_id, title, description, participant_count AS endorsements_count, status, created_at
            """
        ),
        {
            "id": str(uuid.uuid4()),
            "gid": gid,
            "uid": uid,
            "title": body.title,
            "desc": body.description,
        },
    )
    await db.commit()
    row = dict(result.mappings().first())
    row["action_type"] = body.action_type
    return row


@router.post("/actions/{action_id}/endorse", status_code=200)
async def endorse_action(
    action_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    r = await db.execute(
        text(
            """
            UPDATE community_actions
            SET participant_count = participant_count + 1
            WHERE id = :aid
            RETURNING id, participant_count AS endorsements_count
            """
        ),
        {"aid": str(action_id)},
    )
    row = r.mappings().first()
    if not row:
        raise HTTPException(404, "Action not found.")
    await db.commit()
    return dict(row)
