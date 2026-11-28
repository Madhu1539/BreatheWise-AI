"""
SQLAlchemy ORM models — Guidance Knowledge Base.
Corresponds to spec Section 32 DDL.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config.settings import get_settings
from app.db.base import Base

if TYPE_CHECKING:
    from app.models.air import DataSource

settings = get_settings()
VECTOR_DIM = settings.embedding_dimensions  # 1536 for text-embedding-3-small


class GuidanceDocument(Base):
    __tablename__ = "guidance_documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('CURRENT', 'SUPERSEDED', 'WITHDRAWN', 'UNKNOWN')",
            name="guidance_documents_status_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    document_type: Mapped[str] = mapped_column(String(50), nullable=False)
    jurisdiction: Mapped[str | None] = mapped_column(String(100))
    authority: Mapped[str | None] = mapped_column(String(100))
    publication_date: Mapped[date | None] = mapped_column(Date)
    effective_from: Mapped[date | None] = mapped_column(Date, index=True)
    effective_until: Mapped[date | None] = mapped_column(Date)
    version: Mapped[str | None] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="CURRENT", index=True)
    audience_tags: Mapped[list] = mapped_column(ARRAY(String), nullable=False, default=list)
    topic_tags: Mapped[list] = mapped_column(ARRAY(String), nullable=False, default=list)
    aqi_applicability: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    source_url: Mapped[str | None] = mapped_column(Text)
    last_verified: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    source: Mapped["DataSource"] = relationship("DataSource", back_populates="guidance_documents")
    chunks: Mapped[list["GuidanceChunk"]] = relationship(
        "GuidanceChunk", back_populates="document", cascade="all, delete-orphan"
    )


class GuidanceChunk(Base):
    """
    Individual semantic chunks from guidance documents.
    Stores pgvector embeddings for similarity search.
    """

    __tablename__ = "guidance_chunks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    guidance_document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("guidance_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    section: Mapped[str | None] = mapped_column(String(255))
    heading: Mapped[str | None] = mapped_column(String(500))
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    # pgvector column — dimension must match EMBEDDING_DIMENSIONS setting
    embedding: Mapped[list[float] | None] = mapped_column(Vector(VECTOR_DIM))
    embedding_model: Mapped[str | None] = mapped_column(String(100))
    embedding_version: Mapped[str | None] = mapped_column(String(50))
    aqi_applicability: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    effective_from: Mapped[date | None] = mapped_column(Date)
    effective_until: Mapped[date | None] = mapped_column(Date)
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    document: Mapped["GuidanceDocument"] = relationship("GuidanceDocument", back_populates="chunks")
