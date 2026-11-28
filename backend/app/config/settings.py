"""
BreatheWise AI — Application Settings
Loaded from environment variables via Pydantic BaseSettings.
All settings with defaults can be overridden in .env.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------ #
    # ENVIRONMENT
    # ------------------------------------------------------------------ #
    environment: Literal["development", "staging", "production"] = "development"
    log_level: str = "INFO"

    # ------------------------------------------------------------------ #
    # DATABASE (Supabase PostgreSQL)
    # ------------------------------------------------------------------ #
    # Async URL (asyncpg) — used by the FastAPI app
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/breathewise",
        description="Async PostgreSQL connection string (asyncpg driver)",
    )
    # Sync URL (psycopg) — used by Alembic for schema migrations
    database_url_sync: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/breathewise",
        description="Sync PostgreSQL connection string for Alembic",
    )
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30

    @field_validator("database_url", mode="before")
    @classmethod
    def ensure_asyncpg_scheme(cls, v: str) -> str:
        if isinstance(v, str):
            if v.startswith("postgresql://"):
                return v.replace("postgresql://", "postgresql+asyncpg://", 1)
            elif "+psycopg" in v:
                return v.replace("+psycopg2", "+asyncpg").replace("+psycopg", "+asyncpg")
        return v

    @field_validator("database_url_sync", mode="before")
    @classmethod
    def ensure_sync_scheme(cls, v: str) -> str:
        if isinstance(v, str):
            if v.startswith("postgresql://"):
                return v.replace("postgresql://", "postgresql+psycopg://", 1)
            elif "+psycopg2" in v:
                return v.replace("+psycopg2", "+psycopg")
        return v

    # ------------------------------------------------------------------ #
    # REDIS & CELERY
    # ------------------------------------------------------------------ #
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # ------------------------------------------------------------------ #
    # AUTHENTICATION (JWT RS256 / HS256)
    # ------------------------------------------------------------------ #
    secret_key: str = "breathewise-secret-key-32-chars-minimum-prod"
    jwt_secret_key: str = "breathewise-jwt-secret-key-32-chars-prod"
    jwt_algorithm: str = "HS256"
    jwt_private_key: str = ""  # Base64-encoded PEM; decoded at startup
    jwt_public_key: str = ""  # Base64-encoded PEM; decoded at startup
    google_client_id: str = ""  # Optional OAuth client ID
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    internal_api_key: str = ""  # For /internal/ routes

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.environment == "production":
            insecure = {
                "breathewise-secret-key-32-chars-minimum-prod",
                "breathewise-jwt-secret-key-32-chars-prod",
            }
            if self.secret_key in insecure or self.jwt_secret_key in insecure:
                raise ValueError(
                    "Production deployment requires custom SECRET_KEY and JWT_SECRET_KEY."
                )
            if len(self.secret_key) < 32 or len(self.jwt_secret_key) < 32:
                raise ValueError(
                    "Production SECRET_KEY and JWT_SECRET_KEY must be at least 32 characters."
                )
            if self.jwt_algorithm == "RS256" and (
                not self.jwt_private_key or not self.jwt_public_key
            ):
                raise ValueError(
                    "RS256 mode in production requires JWT_PRIVATE_KEY and JWT_PUBLIC_KEY."
                )
        return self

    # ------------------------------------------------------------------ #
    # AI PROVIDERS
    # ------------------------------------------------------------------ #
    ai_provider: Literal["openai", "gemini", "anthropic"] = "gemini"
    ai_model: str = "gemini-1.5-flash"
    ai_api_key: str = ""
    gemini_api_key: str = ""

    embedding_provider: str = "openai"
    embedding_model: str = "text-embedding-3-small"
    embedding_api_key: str = ""
    embedding_dimensions: int = 1536  # Must match VECTOR(n) in DB schema

    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # ------------------------------------------------------------------ #
    # DATA SOURCES
    # ------------------------------------------------------------------ #
    air_data_api_keys: dict = Field(default_factory=dict)
    firms_api_key: str = ""
    geocoding_api_key: str = ""  # Google Places; Nominatim used if blank

    @field_validator("air_data_api_keys", mode="before")
    @classmethod
    def parse_air_data_keys(cls, v: str | dict) -> dict:
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return {}
        return v or {}

    # ------------------------------------------------------------------ #
    # NOTIFICATIONS (Web Push)
    # ------------------------------------------------------------------ #
    vapid_private_key: str = ""
    vapid_public_key: str = ""
    vapid_contact_email: str = "admin@breathewise.app"

    # Email (alerts, optional)
    resend_api_key: str = ""
    email_from: str = "alerts@breathewise.app"

    # ------------------------------------------------------------------ #
    # CORS
    # ------------------------------------------------------------------ #
    cors_origins: list[str] | str = Field(default=["http://localhost:3000"])
    cors_origin_regex: str = ""

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors(cls, v: str | list) -> list[str]:
        if isinstance(v, str):
            s = v.strip()
            if not s:
                return []
            if s.startswith("["):
                try:
                    parsed = json.loads(s)
                    if isinstance(parsed, list):
                        return [str(o).strip().rstrip("/") for o in parsed if str(o).strip()]
                except json.JSONDecodeError:
                    pass
            return [origin.strip().rstrip("/") for origin in s.split(",") if origin.strip()]
        return v

    # ------------------------------------------------------------------ #
    # OPERATIONAL CONFIGURATION (spec Section 88)
    # ------------------------------------------------------------------ #
    station_search_radius_km: float = 25.0
    data_staleness_hours: int = 3
    flatline_threshold_readings: int = 6
    plan_cache_hours: int = 24

    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2

    context_max_tokens: int = 32_000
    guidance_chunk_min_tokens: int = 300
    guidance_chunk_max_tokens: int = 800
    guidance_retrieve_candidates: int = 25
    guidance_top_k_after_rerank: int = 7

    air_readings_retention_years: int = 2
    chat_retention_days: int = 90

    # ------------------------------------------------------------------ #
    # CONVENIENCE
    # ------------------------------------------------------------------ #
    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def openaq_api_key(self) -> str:
        return self.air_data_api_keys.get("openaq", "")


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton. Use as a FastAPI dependency."""
    return Settings()


settings: Settings = get_settings()
