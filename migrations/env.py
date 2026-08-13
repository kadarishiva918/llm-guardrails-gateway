"""
Alembic environment configuration for async SQLAlchemy.

Uses asyncio to run migrations against the asyncpg driver — no psycopg2 required.

Usage:
  # Apply all pending migrations:
  alembic upgrade head

  # Auto-generate a migration from model changes:
  alembic revision --autogenerate -m "describe the change"

  # Rollback last migration:
  alembic downgrade -1

  # Show migration history:
  alembic history
"""
from __future__ import annotations

import asyncio
import os
import sys
from logging.config import fileConfig
from pathlib import Path

# Ensure the project root is on sys.path so "app" package is importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

# ── Load all models so their tables are registered on Base.metadata ──────────
from app.db.base import Base
from app.db import models as _models  # noqa: F401 – side-effect import

# ── Alembic config object ─────────────────────────────────────────────────────
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_url() -> str:
    """Read DATABASE_URL from the environment (respects .env if loaded externally)."""
    from app.config import get_settings
    return get_settings().database_url


# ── Offline mode (generate SQL without connecting) ────────────────────────────

def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.
    Emits SQL to stdout instead of connecting to the database.
    Useful for reviewing DDL before applying.

    Usage: alembic upgrade head --sql
    """
    url = _get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


# ── Online mode (connect and apply migrations) ────────────────────────────────

def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Connect using the async engine and run migrations synchronously inside it."""
    url = _get_url()
    engine = create_async_engine(url, echo=False)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode (actually connects to the database)."""
    asyncio.run(run_async_migrations())


# ── Entry point ───────────────────────────────────────────────────────────────

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
