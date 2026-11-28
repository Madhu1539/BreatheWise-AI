"""
SQLAlchemy ORM models — Users & Auth
Corresponds to spec Section 32 DDL.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.household import Household
    from app.models.plan import (
        AlertSubscription,
        CommunityGroup,
        CommunityGroupMember,
        Conversation,
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "auth_provider IN ('email', 'google')",
            name="users_auth_provider_check",
        ),
        CheckConstraint(
            "preferred_language IN ('en', 'hi')",
            name="users_preferred_language_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    name: Mapped[str | None] = mapped_column(String(255))
    password_hash: Mapped[str | None] = mapped_column(String)
    auth_provider: Mapped[str] = mapped_column(String(50), nullable=False, default="email")
    preferred_language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Relationships
    household: Mapped["Household | None"] = relationship(
        "Household", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    conversations: Mapped[list["Conversation"]] = relationship(
        "Conversation", back_populates="user", cascade="all, delete-orphan"
    )
    alert_subscriptions: Mapped[list["AlertSubscription"]] = relationship(
        "AlertSubscription", back_populates="user", cascade="all, delete-orphan"
    )
    created_groups: Mapped[list["CommunityGroup"]] = relationship(
        "CommunityGroup", back_populates="creator"
    )
    community_memberships: Mapped[list["CommunityGroupMember"]] = relationship(
        "CommunityGroupMember", back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email}>"

