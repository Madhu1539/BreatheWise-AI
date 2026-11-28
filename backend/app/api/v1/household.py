"""Household endpoints. Spec Section 49.2."""

from __future__ import annotations

from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.repositories.household_repository import HouseholdRepository
from app.schemas.household import (
    BulkMembersRequest,
    HomeDeviceCreate,
    HomeDeviceResponse,
    HouseholdMemberCreate,
    HouseholdMemberResponse,
    HouseholdMemberUpdate,
    HouseholdResponse,
    HouseholdUpdate,
    MobilityProfileCreate,
    MobilityProfileResponse,
    SavedPlaceCreate,
    SavedPlaceResponse,
)
from app.security.auth import get_current_user_id

router = APIRouter()
logger = structlog.get_logger(__name__)


@router.get("", response_model=HouseholdResponse)
async def get_household(
    uid: UUID = Depends(get_current_user_id), db: AsyncSession = Depends(get_db)
):
    hh = await HouseholdRepository(db).get_by_user_id(uid)
    if not hh:
        raise HTTPException(404, "Household not found.")
    return HouseholdResponse.model_validate(hh)


@router.patch("", response_model=HouseholdResponse)
async def update_household(
    body: HouseholdUpdate,
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    repo = HouseholdRepository(db)
    hh = await repo.update(uid, **body.model_dump(exclude_none=True))
    if not hh:
        raise HTTPException(404, "Household not found.")
    await db.commit()
    return HouseholdResponse.model_validate(hh)


@router.put("/members/bulk")
async def replace_members_bulk(
    body: BulkMembersRequest,
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    members = [m.model_dump() for m in body.members]
    saved = await HouseholdRepository(db).replace_members(uid, members)
    await db.commit()
    return {"count": len(saved)}


@router.post("/members", response_model=HouseholdMemberResponse, status_code=201)
async def add_member(
    body: HouseholdMemberCreate,
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    m = await HouseholdRepository(db).add_member(uid, **body.model_dump())
    if not m:
        raise HTTPException(404, "Household not found.")
    await db.commit()
    return HouseholdMemberResponse.model_validate(m)


@router.patch("/members/{mid}", response_model=HouseholdMemberResponse)
async def update_member(
    mid: UUID,
    body: HouseholdMemberUpdate,
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    m = await HouseholdRepository(db).update_member(uid, mid, **body.model_dump(exclude_none=True))
    if not m:
        raise HTTPException(404, "Member not found.")
    await db.commit()
    return HouseholdMemberResponse.model_validate(m)


@router.delete("/members/{mid}", status_code=204)
async def delete_member(
    mid: UUID, uid: UUID = Depends(get_current_user_id), db: AsyncSession = Depends(get_db)
):
    if not await HouseholdRepository(db).delete_member(uid, mid):
        raise HTTPException(404, "Member not found.")
    await db.commit()


@router.post("/places", response_model=SavedPlaceResponse, status_code=201)
async def add_place(
    body: SavedPlaceCreate,
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    p = await HouseholdRepository(db).add_place(uid, **body.model_dump())
    if not p:
        raise HTTPException(404, "Household not found.")
    await db.commit()
    return SavedPlaceResponse.model_validate(p)


@router.delete("/places/{pid}", status_code=204)
async def delete_place(
    pid: UUID, uid: UUID = Depends(get_current_user_id), db: AsyncSession = Depends(get_db)
):
    if not await HouseholdRepository(db).delete_place(uid, pid):
        raise HTTPException(404, "Place not found.")
    await db.commit()


@router.post("/devices", response_model=HomeDeviceResponse, status_code=201)
async def add_device(
    body: HomeDeviceCreate,
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    d = await HouseholdRepository(db).add_device(uid, **body.model_dump())
    if not d:
        raise HTTPException(404, "Household not found.")
    await db.commit()
    return HomeDeviceResponse.model_validate(d)


@router.delete("/devices/{did}", status_code=204)
async def delete_device(
    did: UUID, uid: UUID = Depends(get_current_user_id), db: AsyncSession = Depends(get_db)
):
    if not await HouseholdRepository(db).delete_device(uid, did):
        raise HTTPException(404, "Device not found.")
    await db.commit()


@router.put("/mobility", response_model=MobilityProfileResponse)
async def upsert_mobility(
    body: MobilityProfileCreate,
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    mp = await HouseholdRepository(db).upsert_mobility(uid, **body.model_dump())
    if not mp:
        raise HTTPException(404, "Household not found.")
    await db.commit()
    return MobilityProfileResponse.model_validate(mp)
