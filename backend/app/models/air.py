"""
SQLAlchemy ORM models — Air Quality Data Sources, Stations, Readings, Forecasts, Weather.
Corresponds to spec Section 32 DDL.
Note: air_readings uses range partitioning — the partition is managed by Alembic.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, ClassVar

from geoalchemy2 import Geography
from sqlalchemy import (
    Boolean,
    CheckConstraint,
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
    from app.models.guidance import GuidanceDocument


class DataSource(Base):
    __tablename__ = "data_sources"
    __table_args__ = (
        CheckConstraint(
            "source_kind IN ('LIVE_DATA', 'GUIDANCE')",
            name="data_sources_kind_check",
        ),
        CheckConstraint(
            "authority_level IN ('TIER_1', 'TIER_2', 'TIER_3', 'TIER_4')",
            name="data_sources_authority_level_check",
        ),
        UniqueConstraint("name", name="data_sources_name_unique"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String)
    source_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    authority: Mapped[str | None] = mapped_column(String(100))
    authority_level: Mapped[str] = mapped_column(String(10), nullable=False)
    jurisdiction: Mapped[str | None] = mapped_column(String(100))
    license_notes: Mapped[str | None] = mapped_column(String)
    rate_limit_notes: Mapped[str | None] = mapped_column(String)
    refresh_frequency: Mapped[str | None] = mapped_column(String(50))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_checked: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    stations: Mapped[list["Station"]] = relationship("Station", back_populates="source")
    forecasts: Mapped[list["AirForecast"]] = relationship("AirForecast", back_populates="source")
    guidance_documents: Mapped[list["GuidanceDocument"]] = relationship(
        "GuidanceDocument", back_populates="source"
    )

    def __repr__(self) -> str:
        return f"<DataSource name={self.name} level={self.authority_level}>"


class Station(Base):
    __tablename__ = "stations"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id", name="stations_source_external_unique"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # PostGIS Geography(POINT, 4326)
    geom = mapped_column(Geography(geometry_type="POINT", srid=4326), nullable=False)
    city: Mapped[str | None] = mapped_column(String(100))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationships
    source: Mapped["DataSource"] = relationship("DataSource", back_populates="stations")
    readings: Mapped[list["AirReading"]] = relationship("AirReading", back_populates="station")


class AirReading(Base):
    """
    Time-series table for air quality readings.
    Range-partitioned by observed_at (monthly partitions — managed by Alembic).
    Primary key is composite (id, observed_at) for PostgreSQL partitioning.
    """

    __tablename__ = "air_readings"
    __table_args__ = (
        CheckConstraint(
            "pollutant IN ('PM2_5', 'PM10', 'NO2', 'SO2', 'CO', 'O3', 'NH3')",
            name="air_readings_pollutant_check",
        ),
        CheckConstraint(
            "quality_flag IN ('OK', 'STALE', 'IMPLAUSIBLE', 'FLATLINE_SUSPECTED', 'MISSING', 'ESTIMATED')",
            name="air_readings_quality_flag_check",
        ),
        UniqueConstraint("station_id", "observed_at", "pollutant", name="air_readings_unique"),
        # Note: PostgreSQL PARTITION BY RANGE (observed_at) is handled in Alembic migration
        {"postgresql_partition_by": "RANGE (observed_at)"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, default=uuid.uuid4)
    station_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stations.id", ondelete="CASCADE"), nullable=False
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, primary_key=True
    )
    pollutant: Mapped[str] = mapped_column(String(20), nullable=False)
    value: Mapped[float] = mapped_column(Numeric, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    aqi_sub_index: Mapped[int | None] = mapped_column(Integer)
    quality_flag: Mapped[str] = mapped_column(String(30), nullable=False, default="OK")
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Composite primary key for partitioned table
    # id is the second part (observed_at is first for range partitioning)
    __mapper_args__: ClassVar[dict] = {"primary_key": [observed_at, id]}

    # Relationships
    station: Mapped["Station"] = relationship("Station", back_populates="readings")


class AirForecast(Base):
    __tablename__ = "air_forecasts"
    __table_args__ = (
        CheckConstraint(
            "confidence IN ('HIGH', 'MEDIUM', 'LOW', 'UNKNOWN')",
            name="air_forecasts_confidence_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    location_key: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pm25: Mapped[float | None] = mapped_column(Numeric)
    aqi: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[str | None] = mapped_column(String(20))
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, nullable=False, default=dict)

    # Relationships
    source: Mapped["DataSource"] = relationship("DataSource", back_populates="forecasts")


class WeatherReading(Base):
    __tablename__ = "weather_readings"
    __table_args__ = (
        CheckConstraint("humidity_pct BETWEEN 0 AND 100", name="weather_humidity_check"),
        CheckConstraint("wind_speed >= 0", name="weather_wind_speed_check"),
        CheckConstraint("wind_dir BETWEEN 0 AND 360", name="weather_wind_dir_check"),
        UniqueConstraint("location_key", "valid_at", "is_forecast", name="weather_readings_unique"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    location_key: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    valid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    temperature_c: Mapped[float | None] = mapped_column(Numeric)
    humidity_pct: Mapped[float | None] = mapped_column(Numeric)
    wind_speed: Mapped[float | None] = mapped_column(Numeric)
    wind_dir: Mapped[float | None] = mapped_column(Numeric)
    mixing_height_m: Mapped[float | None] = mapped_column(Numeric)
    is_forecast: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
