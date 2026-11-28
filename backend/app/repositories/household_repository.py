"""Household repository — raw SQL aligned with live PostgreSQL schema."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.household import Household


class HouseholdRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_user_id(self, user_id: UUID):
        r = await self.db.execute(
            text(
                """
                SELECT id, user_id, city, lat, lon, floor_number,
                       building_type, ventilation_type, created_at, updated_at
                FROM households
                WHERE user_id = :uid
                LIMIT 1
                """
            ),
            {"uid": str(user_id)},
        )
        row = r.mappings().first()
        if not row:
            return None
        return SimpleNamespace(**dict(row))

    async def create(self, user_id: UUID) -> Household:
        hh = Household(user_id=user_id)
        self.db.add(hh)
        await self.db.flush()
        return hh

    async def _get_id(self, user_id: UUID) -> UUID | None:
        r = await self.db.execute(select(Household.id).where(Household.user_id == user_id))
        return r.scalar_one_or_none()

    async def update(self, user_id: UUID, **kw):
        hid = await self._get_id(user_id)
        if not hid:
            hh = await self.create(user_id)
            hid = hh.id

        allowed = {"city", "lat", "lon", "floor_number", "building_type", "ventilation_type"}
        updates = {k: v for k, v in kw.items() if k in allowed and v is not None}
        if updates:
            set_clauses = ", ".join(f"{k} = :{k}" for k in updates)
            updates["hid"] = str(hid)
            await self.db.execute(
                text(f"UPDATE households SET {set_clauses}, updated_at = now() WHERE id = :hid"),
                updates,
            )
            if "lat" in updates and "lon" in updates:
                await self.db.execute(
                    text(
                        "UPDATE households SET geom = ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) WHERE id = :hid"
                    ),
                    {"lon": float(updates["lon"]), "lat": float(updates["lat"]), "hid": str(hid)},
                )
        return await self.get_by_user_id(user_id)

    async def add_member(self, user_id: UUID, **kw):
        hid = await self._get_id(user_id)
        if not hid:
            hh = await self.create(user_id)
            hid = hh.id
        mid = str(uuid.uuid4())
        r = await self.db.execute(
            text(
                """
                INSERT INTO household_members (id, household_id, name, age_group, sensitive_conditions)
                VALUES (:id, :hid, :name, :age_group, :conds)
                RETURNING id, household_id, name, age_group, sensitive_conditions, created_at
                """
            ),
            {
                "id": mid,
                "hid": str(hid),
                "name": kw.get("name", "Member"),
                "age_group": kw.get("age_group", "adult"),
                "conds": kw.get("sensitive_conditions") or [],
            },
        )
        return SimpleNamespace(**dict(r.mappings().first()))

    async def replace_members(self, user_id: UUID, members: list[dict]) -> list:
        hid = await self._get_id(user_id)
        if not hid:
            hh = await self.create(user_id)
            hid = hh.id
        await self.db.execute(
            text("DELETE FROM household_members WHERE household_id = :hid"),
            {"hid": str(hid)},
        )
        saved = []
        for idx, m in enumerate(members, 1):
            age_group = m.get("age_group") or m.get("role") or "adult"
            name = m.get("name") or f"{age_group.capitalize()} {idx}"
            conds = m.get("sensitive_conditions")
            if conds is None:
                conds = ["asthma"] if m.get("has_respiratory_condition") else []
            saved.append(
                await self.add_member(
                    user_id, name=name, age_group=age_group, sensitive_conditions=conds
                )
            )
        return saved

    async def update_member(self, user_id: UUID, mid: UUID, **kw):
        hid = await self._get_id(user_id)
        if not hid:
            return None
        allowed = {"name", "age_group", "sensitive_conditions"}
        updates = {k: v for k, v in kw.items() if k in allowed and v is not None}
        if updates:
            set_clauses = ", ".join(f"{k} = :{k}" for k in updates)
            updates["mid"] = str(mid)
            updates["hid"] = str(hid)
            r = await self.db.execute(
                text(
                    f"UPDATE household_members SET {set_clauses} "
                    "WHERE id = :mid AND household_id = :hid "
                    "RETURNING id, household_id, name, age_group, sensitive_conditions, created_at"
                ),
                updates,
            )
            row = r.mappings().first()
            return SimpleNamespace(**dict(row)) if row else None
        return None

    async def delete_member(self, user_id: UUID, mid: UUID) -> bool:
        hid = await self._get_id(user_id)
        if not hid:
            return False
        r = await self.db.execute(
            text("DELETE FROM household_members WHERE id = :mid AND household_id = :hid"),
            {"mid": str(mid), "hid": str(hid)},
        )
        return r.rowcount > 0

    async def add_place(self, user_id: UUID, **kw):
        hid = await self._get_id(user_id)
        if not hid:
            return None
        pid = str(uuid.uuid4())
        r = await self.db.execute(
            text(
                """
                INSERT INTO saved_places (id, household_id, label, lat, lon, geom)
                VALUES (:id, :hid, :label, :lat, :lon, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326))
                RETURNING id, household_id, label, lat, lon, created_at
                """
            ),
            {
                "id": pid,
                "hid": str(hid),
                "label": kw["label"],
                "lat": float(kw["lat"]),
                "lon": float(kw["lon"]),
            },
        )
        return SimpleNamespace(**dict(r.mappings().first()))

    async def delete_place(self, user_id: UUID, pid: UUID) -> bool:
        hid = await self._get_id(user_id)
        if not hid:
            return False
        r = await self.db.execute(
            text("DELETE FROM saved_places WHERE id = :pid AND household_id = :hid"),
            {"pid": str(pid), "hid": str(hid)},
        )
        return r.rowcount > 0

    async def add_device(self, user_id: UUID, **kw):
        hid = await self._get_id(user_id)
        if not hid:
            return None
        did = str(uuid.uuid4())
        r = await self.db.execute(
            text(
                """
                INSERT INTO home_devices (id, household_id, device_type, brand_model, cadr_m3_per_hr, room_area_m2)
                VALUES (:id, :hid, :dtype, :bm, :cadr, :area)
                RETURNING id, household_id, device_type, brand_model, cadr_m3_per_hr, room_area_m2, created_at
                """
            ),
            {
                "id": did,
                "hid": str(hid),
                "dtype": kw["device_type"],
                "bm": kw.get("brand_model"),
                "cadr": kw.get("cadr_m3_per_hr"),
                "area": kw.get("room_area_m2"),
            },
        )
        return SimpleNamespace(**dict(r.mappings().first()))

    async def delete_device(self, user_id: UUID, did: UUID) -> bool:
        hid = await self._get_id(user_id)
        if not hid:
            return False
        r = await self.db.execute(
            text("DELETE FROM home_devices WHERE id = :did AND household_id = :hid"),
            {"did": str(did), "hid": str(hid)},
        )
        return r.rowcount > 0

    async def upsert_mobility(self, user_id: UUID, **kw):
        hid = await self._get_id(user_id)
        if not hid:
            return None
        r_ex = await self.db.execute(
            text("SELECT id FROM mobility_profiles WHERE household_id = :hid LIMIT 1"),
            {"hid": str(hid)},
        )
        ex = r_ex.first()
        if ex:
            r = await self.db.execute(
                text(
                    """
                    UPDATE mobility_profiles
                    SET commute_mode = :mode, commute_duration_min = :dur, owns_vehicle = :owns, vehicle_type = :vtype
                    WHERE id = :id
                    RETURNING id, household_id, commute_mode, commute_duration_min, owns_vehicle, vehicle_type, created_at
                    """
                ),
                {
                    "id": str(ex[0]),
                    "mode": kw["commute_mode"],
                    "dur": kw.get("commute_duration_min"),
                    "owns": bool(kw.get("owns_vehicle", False)),
                    "vtype": kw.get("vehicle_type"),
                },
            )
        else:
            r = await self.db.execute(
                text(
                    """
                    INSERT INTO mobility_profiles (id, household_id, commute_mode, commute_duration_min, owns_vehicle, vehicle_type)
                    VALUES (:id, :hid, :mode, :dur, :owns, :vtype)
                    RETURNING id, household_id, commute_mode, commute_duration_min, owns_vehicle, vehicle_type, created_at
                    """
                ),
                {
                    "id": str(uuid.uuid4()),
                    "hid": str(hid),
                    "mode": kw["commute_mode"],
                    "dur": kw.get("commute_duration_min"),
                    "owns": bool(kw.get("owns_vehicle", False)),
                    "vtype": kw.get("vehicle_type"),
                },
            )
        return SimpleNamespace(**dict(r.mappings().first()))
