"""
Database engine, session factory, and base model.
Uses SQLAlchemy 2.0 async API with asyncpg driver.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config.settings import get_settings


settings = get_settings()

# ------------------------------------------------------------------ #
# Engine — created once at module import
# ------------------------------------------------------------------ #
engine = create_async_engine(
    settings.database_url,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
    pool_timeout=settings.db_pool_timeout,
    pool_recycle=300,
    pool_pre_ping=True,  # Verify connections before use (important for Supabase)
    echo=not settings.is_production,  # Log SQL in dev; disable in prod
    connect_args={
        "statement_cache_size": 0,
        "prepared_statement_cache_size": 0,
        "timeout": 15,
    },
)

# ------------------------------------------------------------------ #
# Session factory
# ------------------------------------------------------------------ #
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


# ------------------------------------------------------------------ #
# Declarative base for ORM models
# ------------------------------------------------------------------ #
class Base(DeclarativeBase):
    """All SQLAlchemy ORM models inherit from this."""
    pass


# ------------------------------------------------------------------ #
# Dependency for FastAPI routes
# ------------------------------------------------------------------ #
async def get_db() -> AsyncSession:
    """
    FastAPI dependency that yields an async database session.
    Automatically closes the session after the request.

    Usage:
        @router.get("/")
        async def handler(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

