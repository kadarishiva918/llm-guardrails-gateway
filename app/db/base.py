"""
Database session management.

Provides:
- ``Base``        — SQLAlchemy DeclarativeBase for all ORM models
- ``get_engine``  — lazy singleton async engine
- ``get_db``      — FastAPI dependency yielding AsyncSession with auto-commit/rollback
- ``init_db``     — called at startup to create tables (dev) or verify connectivity (prod)
"""
from __future__ import annotations

import logging
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

logger = logging.getLogger(__name__)

# ── Declarative base ──────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


# ── Engine & session factory (lazy singletons) ────────────────────────────────

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        from app.config import get_settings
        s = get_settings()
        # SQLite needs different connection args
        if s.database_url.startswith("sqlite"):
            _engine = create_async_engine(
                s.database_url,
                echo=s.debug,
                connect_args={"check_same_thread": False},
            )
        else:
            _engine = create_async_engine(
                s.database_url,
                echo=s.debug,
                pool_size=10,
                max_overflow=20,
                pool_pre_ping=True,          # detect stale connections
                pool_recycle=3600,           # recycle connections every hour
            )
        logger.info("Async database engine created | url=%s", s.database_url.split("@")[-1] if "@" in s.database_url else s.database_url)
    return _engine


def _get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


# Public alias for external callers (e.g. seed functions in main.py)
get_session_factory = _get_session_factory


# ── FastAPI dependency ────────────────────────────────────────────────────────

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that provides a database session with automatic
    commit on success and rollback on exception.

    Usage::

        @router.get("/items")
        async def list_items(db: AsyncSession = Depends(get_db)):
            ...
    """
    factory = _get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ── Startup initializer ───────────────────────────────────────────────────────

async def init_db(create_tables: bool = False) -> None:
    """
    Initialize the database connection pool and optionally create tables.

    Args:
        create_tables: If True, runs ``CREATE TABLE IF NOT EXISTS`` for all models.
                       Set to True in development; use Alembic migrations in production.
    """
    engine = get_engine()
    if create_tables:
        # Import models to register them on Base.metadata
        from app.db import models as _  # noqa: F401
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables created / verified.")
    else:
        # Just ping the database to verify connectivity
        async with engine.connect() as conn:
            from sqlalchemy import text
            await conn.execute(text("SELECT 1"))
        logger.info("Database connectivity verified.")


async def close_db() -> None:
    """Dispose of the engine connection pool on shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
        logger.info("Database connection pool closed.")
