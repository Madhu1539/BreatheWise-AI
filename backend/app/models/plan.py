"""
SQLAlchemy ORM models — Impact Engine, Plans, Alerts, Conversations, Community.
Corresponds to spec Section 32 DDL.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from geoalchemy2 import Geography
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.household import Household, SavedPlace
    from app.models.user import User

# ================================================================
# IMPACT ENGINE
# ================================================================


class ImpactParameter(Base):
    """Versioned, sourced parameters for the Impact Engine. Must never be hard-coded."""

    __tablename__ = "impact_parameters"
    __table_args__ = (
        UniqueConstraint("parameter_key", "version", name="impact_parameters_key_version_unique"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parameter_key: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    value: Mapped[dict] = mapped_column(JSONB, nullable=False)
    unit: Mapped[str | None] = mapped_column(String(50))
    source_citation: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(String(100))


# ================================================================
# ACTION CATALOG & PLANS
# ================================================================


class ActionCatalog(Base):
    __tablename__ = "action_catalog"
    __table_args__ = (
        CheckConstraint(
            "category IN ('ROUTINE', 'INDOOR', 'SUSTAINABLE', 'COMMUNITY')",
            name="action_catalog_category_check",
        ),
        CheckConstraint(
            "cost_tier IN ('zero', 'low', 'medium', 'high')",
            name="action_catalog_cost_tier_check",
        ),
        CheckConstraint(
            "effort IN ('minimal', 'low', 'medium', 'high')",
            name="action_catalog_effort_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    cost_tier: Mapped[str | None] = mapped_column(String(20))
    effort: Mapped[str | None] = mapped_column(String(20))
    applicability_rules: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    impact_model_key: Mapped[str | None] = mapped_column(String(100))
    guidance_chunk_ids: Mapped[list] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, default=list
    )

    # Relationships
    plan_items: Mapped[list["PlanItem"]] = relationship("PlanItem", back_populates="action")


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (
        CheckConstraint(
            "plan_type IN ('DAILY', 'WEEKLY', 'INDOOR', 'COMMUTE')",
            name="plans_plan_type_check",
        ),
        UniqueConstraint(
            "household_id", "plan_type", "valid_for", name="plans_household_type_date_unique"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    household_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("households.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    plan_type: Mapped[str] = mapped_column(String(10), nullable=False)
    valid_for: Mapped[date] = mapped_column(Date, nullable=False)
    content: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    data_snapshot_ids: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    household: Mapped["Household"] = relationship("Household", back_populates="plans")
    items: Mapped[list["PlanItem"]] = relationship(
        "PlanItem", back_populates="plan", cascade="all, delete-orphan"
    )


class PlanItem(Base):
    __tablename__ = "plan_items"
    __table_args__ = (
        CheckConstraint(
            "status IN ('SUGGESTED', 'ACCEPTED', 'DONE', 'SKIPPED')",
            name="plan_items_status_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("action_catalog.id", ondelete="RESTRICT"), nullable=False
    )
    scheduled_window: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    impact: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="SUGGESTED")

    # Relationships
    plan: Mapped["Plan"] = relationship("Plan", back_populates="items")
    action: Mapped["ActionCatalog"] = relationship("ActionCatalog", back_populates="plan_items")


class ImpactLog(Base):
    __tablename__ = "impact_log"
    __table_args__ = (
        UniqueConstraint("household_id", "date", name="impact_log_household_date_unique"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    household_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("households.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    estimated_exposure_avoided: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    estimated_emissions_saved: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    parameter_version: Mapped[str] = mapped_column(String(50), nullable=False)

    # Relationships
    household: Mapped["Household"] = relationship("Household", back_populates="impact_logs")


# ================================================================
# ALERTS
# ================================================================


class AlertSubscription(Base):
    __tablename__ = "alerts_subscriptions"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('in_app', 'push', 'email')",
            name="alerts_subscriptions_channel_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    place_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("saved_places.id", ondelete="CASCADE"), nullable=False
    )
    threshold: Mapped[dict] = mapped_column(JSONB, nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False, default="in_app")
    quiet_hours: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="alert_subscriptions")
    place: Mapped["SavedPlace"] = relationship("SavedPlace", back_populates="alert_subscriptions")


# ================================================================
# CONVERSATIONS & MESSAGES
# ================================================================


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    household_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("households.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'assistant', 'system')",
            name="messages_role_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    retrieval_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    impact_refs: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    conversation: Mapped["Conversation"] = relationship("Conversation", back_populates="messages")


# ================================================================
# COMMUNITY (Secondary Features)
# ================================================================


class CommunityGroup(Base):
    __tablename__ = "community_groups"
    __table_args__ = (
        CheckConstraint(
            "type IN ('SOCIETY', 'SCHOOL', 'NEIGHBORHOOD', 'OTHER')",
            name="community_groups_type_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    geom = mapped_column(Geography(geometry_type="POINT", srid=4326), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    creator: Mapped["User"] = relationship("User", back_populates="created_groups")
    members: Mapped[list["CommunityGroupMember"]] = relationship(
        "CommunityGroupMember", back_populates="group", cascade="all, delete-orphan"
    )
    actions: Mapped[list["CommunityAction"]] = relationship(
        "CommunityAction", back_populates="group", cascade="all, delete-orphan"
    )


class CommunityGroupMember(Base):
    __tablename__ = "community_group_members"
    __table_args__ = (
        CheckConstraint(
            "role IN ('admin', 'member')",
            name="community_group_members_role_check",
        ),
    )

    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("community_groups.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="member")
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    group: Mapped["CommunityGroup"] = relationship("CommunityGroup", back_populates="members")
    user: Mapped["User"] = relationship("User", back_populates="community_memberships")


class CommunityAction(Base):
    __tablename__ = "community_actions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PROPOSED', 'ACTIVE', 'COMPLETED', 'CANCELLED')",
            name="community_actions_status_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("community_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PROPOSED")
    aggregate_impact: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    # Relationships
    group: Mapped["CommunityGroup"] = relationship("CommunityGroup", back_populates="actions")
