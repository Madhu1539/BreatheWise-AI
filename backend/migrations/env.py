"""Alembic migration environment."""
from __future__ import annotations
import asyncio, os
from logging.config import fileConfig
from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from dotenv import load_dotenv
load_dotenv()

from app.config.settings import get_settings
from app.models import *  # noqa
from app.db.base import Base

config = context.config
settings = get_settings()
database_url_sync = settings.database_url_sync
if database_url_sync.startswith("postgresql://"):
    database_url_sync = database_url_sync.replace("postgresql://", "postgresql+psycopg://", 1)
elif "+psycopg2" in database_url_sync:
    database_url_sync = database_url_sync.replace("+psycopg2", "+psycopg")
config.set_main_option("sqlalchemy.url", database_url_sync)
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata

def run_migrations_offline():
    context.configure(url=database_url_sync, target_metadata=target_metadata,
        literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()

def do_run_migrations(connection: Connection):
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online():
    from sqlalchemy import engine_from_config
    sync_url = database_url_sync
    if "+asyncpg" in sync_url:
        sync_url = sync_url.replace("+asyncpg", "+psycopg")
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        url=sync_url,
    )
    with connectable.connect() as connection:
        do_run_migrations(connection)

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
