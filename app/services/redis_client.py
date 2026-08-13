"""
Async Redis client — lazy singleton with graceful degradation.

Usage:
    from app.services.redis_client import get_redis, close_redis

The client returns None if Redis is unavailable, allowing features
that depend on Redis (rate limiting, caching) to degrade gracefully
rather than crashing the entire gateway.
"""
from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)

_redis: Optional[object] = None


async def init_redis() -> None:
    """Initialize the Redis connection pool. Called at app startup."""
    global _redis
    try:
        from redis.asyncio import Redis, ConnectionPool  # type: ignore
        from app.config import get_settings
        settings = get_settings()

        pool = ConnectionPool.from_url(
            settings.redis_url,
            max_connections=20,
            decode_responses=True,
        )
        _redis = Redis(connection_pool=pool)
        # Test connectivity
        await _redis.ping()
        logger.info("Redis connected | url=%s", settings.redis_url.split("@")[-1])
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Redis unavailable (%s). Rate limiting and caching disabled.", exc
        )
        _redis = None


async def close_redis() -> None:
    """Close the Redis connection pool. Called at app shutdown."""
    global _redis
    if _redis is not None:
        try:
            await _redis.aclose()  # type: ignore
        except Exception:  # noqa: BLE001
            pass
        _redis = None
        logger.info("Redis connection closed.")


def get_redis() -> Optional[object]:
    """
    Return the Redis client, or None if Redis is unavailable.

    Callers should check for None and skip Redis-dependent logic gracefully.
    """
    return _redis
