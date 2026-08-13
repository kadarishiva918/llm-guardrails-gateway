"""
Redis-backed sliding-window rate limiter.

Algorithm: Sliding Window Log using Redis sorted sets.
  - Key: rl:{identifier}:{window}:{bucket}
  - Sorted set members are request timestamps (score = epoch_ms).
  - On each request:
      1. Remove members older than the window.
      2. Count remaining members.
      3. If count < limit → ZADD current timestamp → allow.
      4. Else → deny.

Two windows enforced simultaneously:
  - Per-minute (RPM): 60-second sliding window.
  - Per-day (RPD): 86400-second sliding window.

Graceful degradation:
  If Redis is unavailable, all requests are allowed (fail open).
  Set RATE_LIMIT_ENABLED=false in .env to disable entirely.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class RateLimitResult:
    allowed: bool
    remaining_minute: int
    remaining_day: int
    limit_minute: int
    limit_day: int
    retry_after_seconds: float = 0.0


async def check_rate_limit(
    identifier: str,
    *,
    requests_per_minute: int,
    requests_per_day: int,
) -> RateLimitResult:
    """
    Check and record a request against the sliding-window rate limits.

    Args:
        identifier:          Unique key (user_id, api_key_id, or "anon:{ip}").
        requests_per_minute: RPM limit for this identifier.
        requests_per_day:    RPD limit for this identifier.

    Returns:
        RateLimitResult with allowed=True if within limits.
    """
    from app.config import get_settings
    settings = get_settings()

    if not getattr(settings, "rate_limit_enabled", True):
        return RateLimitResult(
            allowed=True,
            remaining_minute=requests_per_minute,
            remaining_day=requests_per_day,
            limit_minute=requests_per_minute,
            limit_day=requests_per_day,
        )

    from app.services.redis_client import get_redis
    redis = get_redis()

    if redis is None:
        # Fail open — Redis unavailable
        return RateLimitResult(
            allowed=True,
            remaining_minute=requests_per_minute,
            remaining_day=requests_per_day,
            limit_minute=requests_per_minute,
            limit_day=requests_per_day,
        )

    now_ms = int(time.time() * 1000)
    minute_key = f"rl:{identifier}:min"
    day_key = f"rl:{identifier}:day"
    minute_window_ms = 60 * 1000
    day_window_ms = 86400 * 1000
    member = str(now_ms)  # unique member = timestamp string

    try:
        pipe = redis.pipeline()  # type: ignore

        # ── Per-minute window ─────────────────────────────────────────────────
        pipe.zremrangebyscore(minute_key, 0, now_ms - minute_window_ms)
        pipe.zcard(minute_key)
        pipe.zadd(minute_key, {member: now_ms})
        pipe.expire(minute_key, 65)  # TTL slightly longer than window

        # ── Per-day window ────────────────────────────────────────────────────
        pipe.zremrangebyscore(day_key, 0, now_ms - day_window_ms)
        pipe.zcard(day_key)
        pipe.zadd(day_key, {member: now_ms})
        pipe.expire(day_key, 86405)

        results = await pipe.execute()

        # results: [None, min_count, None, None, None, day_count, None, None]
        min_count = int(results[1])  # count BEFORE adding current request
        day_count = int(results[5])

        # Check limits (count already includes previous requests)
        minute_exceeded = min_count >= requests_per_minute
        day_exceeded = day_count >= requests_per_day

        if minute_exceeded or day_exceeded:
            # Remove the request we just added (since we're denying it)
            await redis.zrem(minute_key, member)  # type: ignore
            await redis.zrem(day_key, member)  # type: ignore
            retry_after = 60.0 if minute_exceeded else 3600.0
            return RateLimitResult(
                allowed=False,
                remaining_minute=max(0, requests_per_minute - min_count),
                remaining_day=max(0, requests_per_day - day_count),
                limit_minute=requests_per_minute,
                limit_day=requests_per_day,
                retry_after_seconds=retry_after,
            )

        return RateLimitResult(
            allowed=True,
            remaining_minute=max(0, requests_per_minute - min_count - 1),
            remaining_day=max(0, requests_per_day - day_count - 1),
            limit_minute=requests_per_minute,
            limit_day=requests_per_day,
        )

    except Exception as exc:  # noqa: BLE001
        logger.warning("Rate limiter error (fail open): %s", exc)
        return RateLimitResult(
            allowed=True,
            remaining_minute=requests_per_minute,
            remaining_day=requests_per_day,
            limit_minute=requests_per_minute,
            limit_day=requests_per_day,
        )
