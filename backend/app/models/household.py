"""
SQLAlchemy ORM models — Household & related tables.
Corresponds to spec Section 32 DDL.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from geoalchemy2 import Geography
from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.plan import AlertSubscription, ImpactLog, Plan
    from app.models.user import User


class Household(Base):
    __tablename__ = "households"
    __table_args__ = (
        CheckConstraint(
            "home_type IN ('flat', 'house', 'room', 'other')",
            name="households_home_type_check",
        ),
        CheckConstraint(
            "cooking_fuel IN ('lpg', 'png', 'induction', 'wood', 'coal', 'kerosene', 'other')",
            name="households_cooking_fuel_check",
        ),
        CheckConstraint(
            "heating_method IN ('none', 'electric', 'gas', 'wood', 'coal', 'other')",
            name="households_heating_method_check",
        ),
        CheckConstraint(
            "budget_tier IN ('zero', 'low', 'medium', 'high')",
            name="households_budget_tier_check",
        ),
        CheckConstraint("floor >= 0 AND floor <= 100", name="households_floor_check"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str | None] = mapped_column(String(255))
    home_type: Mapped[str | None] = mapped_column(String(50))
    floor: Mapped[int | None] = mapped_column(Integer)
    cooking_fuel: Mapped[str | None] = mapped_column(String(50))
    heating_method: Mapped[str | None] = mapped_column(String(50))
    budget_tier: Mapped[str] = mapped_column(String(20), nullable=False, default="low")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="household")
    members: Mapped[list["HouseholdMember"]] = relationship(
        "HouseholdMember", back_populates="household", cascade="all, delete-orphan"
    )
    saved_places: Mapped[list["SavedPlace"]] = relationship(
        "SavedPlace", back_populates="household", cascade="all, delete-orphan"
    )
    devices: Mapped[list["HomeDevice"]] = relationship(
        "HomeDevice", back_populates="household", cascade="all, delete-orphan"
    )
    mobility_profile: Mapped["MobilityProfile | None"] = relationship(
        "MobilityProfile",
        back_populates="household",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="noload",
    )
    plans: Mapped[list["Plan"]] = relationship(
        "Plan", back_populates="household", cascade="all, delete-orphan"
    )
    impact_logs: Mapped[list["ImpactLog"]] = relationship(
        "ImpactLog", back_populates="household", cascade="all, delete-orphan"
    )


class HouseholdMember(Base):
    __tablename__ = "household_members"
    __table_args__ = (
        CheckConstraint(
            "age_band IN ('infant', 'child', 'teen', 'adult', 'elderly')",
            name="household_members_age_band_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    household_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("households.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    age_band: Mapped[str] = mapped_column(String(20), nullable=False)
    sensitivity_flags: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    outdoor_pattern: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    # Relationships
    household: Mapped["Household"] = relationship("Household", back_populates="members")


class SavedPlace(Base):
    __tablename__ = "saved_places"
    __table_args__ = (
        CheckConstraint(
            "type IN ('HOME', 'SCHOOL', 'WORK', 'OTHER')",
            name="saved_places_type_check",
        ),
        CheckConstraint(
            "precision_level IN ('exact', 'locality', 'city')",
            name="saved_places_precision_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    household_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("households.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    label: Mapped[str | None] = mapped_column(String(100))
    # PostGIS Geography(POINT, 4326)
    geom = mapped_column(Geography(geometry_type="POINT", srid=4326), nullable=False)
    precision_level: Mapped[str] = mapped_column(String(20), nullable=False, default="locality")

    # Relationships
    household: Mapped["Household"] = relationship("Household", back_populates="saved_places")
    alert_subscriptions: Mapped[list["AlertSubscription"]] = relationship(
        "AlertSubscription", back_populates="place"
    )


class HomeDevice(Base):
    __tablename__ = "home_devices"
    __table_args__ = (
        CheckConstraint(
            "device_type IN ('PURIFIER', 'MONITOR', 'OTHER')",
            name="home_devices_type_check",
        ),
        CheckConstraint("cadr_m3h > 0", name="home_devices_cadr_check"),
        CheckConstraint("room_volume_m3 > 0", name="home_devices_volume_check"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    household_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("households.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    device_type: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str | None] = mapped_column(String(255))
    cadr_m3h: Mapped[float | None] = mapped_column(Numeric)
    room_volume_m3: Mapped[float | None] = mapped_column(Numeric)
    filter_installed_on: Mapped[date | None] = mapped_column(Date)

    # Relationships
    household: Mapped["Household"] = relationship("Household", back_populates="devices")


class MobilityProfile(Base):
    __tablename__ = "mobility_profiles"
    __table_args__ = (
        CheckConstraint(
            "mode IN ('petrol_2w', 'diesel_2w', 'ev_2w', 'petrol_car', 'diesel_car', 'ev_car', 'cng_auto', 'bus', 'metro', 'cycle', 'walk', 'other')",
            name="mobility_profiles_mode_check",
        ),
        CheckConstraint(
            "flexibility IN ('none', 'low', 'medium', 'high')",
            name="mobility_profiles_flexibility_check",
        ),
        CheckConstraint("distance_km >= 0", name="mobility_profiles_distance_check"),
        UniqueConstraint("household_id", name="mobility_profiles_household_unique"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    household_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("households.id", ondelete="CASCADE"), nullable=False
    )
    mode: Mapped[str] = mapped_column(String(50), nullable=False)
    distance_km: Mapped[float | None] = mapped_column(Numeric)
    schedule: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    flexibility: Mapped[str | None] = mapped_column(String(20))
    alternatives_available: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)

    # Relationships
    household: Mapped["Household"] = relationship("Household", back_populates="mobility_profile")
