"""
Tests for the Redis sliding-window rate limiter.

Uses fakeredis (async) for an in-process Redis substitute — no live Redis required.
"""
from __future__ import annotations

import time
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.rate_limiter import RateLimitResult, check_rate_limit


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _make_fake_redis(responses: list):
    """Build a minimal fake Redis pipeline that returns `responses` from execute()."""
    pipe = MagicMock()
    pipe.zremrangebyscore = MagicMock(return_value=pipe)
    pipe.zcard = MagicMock(return_value=pipe)
    pipe.zadd = MagicMock(return_value=pipe)
    pipe.expire = MagicMock(return_value=pipe)
    pipe.execute = AsyncMock(return_value=responses)

    redis = MagicMock()
    redis.pipeline = MagicMock(return_value=pipe)
    redis.zrem = AsyncMock(return_value=1)
    return redis, pipe


def _allow_responses(min_count: int, day_count: int) -> list:
    """
    Simulate pipeline results:
    [zremrangebyscore=None, zcard=min_count, zadd=None, expire=None,
     zremrangebyscore=None, zcard=day_count, zadd=None, expire=None]
    """
    return [None, min_count, None, None, None, day_count, None, None]


# ── Unit tests ────────────────────────────────────────────────────────────────

class TestRateLimitResult:
    """Dataclass sanity checks."""

    def test_default_retry_after(self):
        r = RateLimitResult(
            allowed=True, remaining_minute=10, remaining_day=100,
            limit_minute=60, limit_day=1000,
        )
        assert r.retry_after_seconds == 0.0

    def test_blocked_has_retry_after(self):
        r = RateLimitResult(
            allowed=False, remaining_minute=0, remaining_day=500,
            limit_minute=60, limit_day=1000, retry_after_seconds=60.0,
        )
        assert not r.allowed
        assert r.retry_after_seconds == 60.0


class TestRateLimitDisabled:
    """When rate limiting is disabled, all requests pass through."""

    @pytest.mark.asyncio
    async def test_disabled_always_allows(self):
        mock_settings = MagicMock()
        mock_settings.rate_limit_enabled = False

        with patch("app.config.get_settings", return_value=mock_settings):
            result = await check_rate_limit(
                "user123",
                requests_per_minute=1,  # very tight limit — should be irrelevant
                requests_per_day=1,
            )
        assert result.allowed is True
        assert result.remaining_minute == 1
        assert result.remaining_day == 1


class TestRateLimitNoRedis:
    """When Redis is unavailable, rate limiter fails open."""

    @pytest.mark.asyncio
    async def test_fail_open_when_redis_none(self):
        mock_settings = MagicMock()
        mock_settings.rate_limit_enabled = True

        with (
            patch("app.services.rate_limiter.get_settings", return_value=mock_settings),
            patch("app.services.rate_limiter.get_redis", return_value=None),
        ):
            result = await check_rate_limit(
                "user123",
                requests_per_minute=60,
                requests_per_day=1000,
            )
        assert result.allowed is True

    @pytest.mark.asyncio
    async def test_fail_open_when_redis_raises(self):
        """Even if Redis throws an unexpected exception, we fail open."""
        mock_settings = MagicMock()
        mock_settings.rate_limit_enabled = True

        broken_redis = MagicMock()
        broken_redis.pipeline.side_effect = RuntimeError("Connection refused")

        with (
            patch("app.services.rate_limiter.get_settings", return_value=mock_settings),
            patch("app.services.rate_limiter.get_redis", return_value=broken_redis),
        ):
            result = await check_rate_limit(
                "user456",
                requests_per_minute=60,
                requests_per_day=1000,
            )
        assert result.allowed is True


class TestRateLimitAllowed:
    """Requests within both windows should be allowed."""

    @pytest.mark.asyncio
    async def test_allows_when_within_minute_and_day_limits(self):
        mock_settings = MagicMock()
        mock_settings.rate_limit_enabled = True

        redis, _ = _make_fake_redis(_allow_responses(min_count=5, day_count=50))

        with (
            patch("app.services.rate_limiter.get_settings", return_value=mock_settings),
            patch("app.services.rate_limiter.get_redis", return_value=redis),
        ):
            result = await check_rate_limit(
                "user1", requests_per_minute=60, requests_per_day=1000
            )

        assert result.allowed is True
        assert result.remaining_minute == 54  # 60 - 5 - 1
        assert result.remaining_day == 949   # 1000 - 50 - 1
        assert result.limit_minute == 60
        assert result.limit_day == 1000

    @pytest.mark.asyncio
    async def test_remaining_counts_decremented_correctly(self):
        mock_settings = MagicMock()
        mock_settings.rate_limit_enabled = True

        redis, _ = _make_fake_redis(_allow_responses(min_count=0, day_count=0))

        with (
            patch("app.services.rate_limiter.get_settings", return_value=mock_settings),
            patch("app.services.rate_limiter.get_redis", return_value=redis),
        ):
            result = await check_rate_limit(
                "fresh_user", requests_per_minute=10, requests_per_day=100
            )

        assert result.allowed is True
        assert result.remaining_minute == 9   # 10 - 0 - 1
        assert result.remaining_day == 99     # 100 - 0 - 1


class TestRateLimitBlocked:
    """Requests exceeding limits should be denied."""

    @pytest.mark.asyncio
    async def test_blocks_when_minute_limit_exceeded(self):
        mock_settings = MagicMock()
        mock_settings.rate_limit_enabled = True

        # min_count == requests_per_minute → exceeded
        redis, _ = _make_fake_redis(_allow_responses(min_count=60, day_count=100))

        with (
            patch("app.services.rate_limiter.get_settings", return_value=mock_settings),
            patch("app.services.rate_limiter.get_redis", return_value=redis),
        ):
            result = await check_rate_limit(
                "heavy_user", requests_per_minute=60, requests_per_day=1000
            )

        assert result.allowed is False
        assert result.remaining_minute == 0
        assert result.retry_after_seconds == 60.0  # minute limit → 60s retry

    @pytest.mark.asyncio
    async def test_blocks_when_day_limit_exceeded(self):
        mock_settings = MagicMock()
        mock_settings.rate_limit_enabled = True

        # day_count == requests_per_day → exceeded
        redis, _ = _make_fake_redis(_allow_responses(min_count=5, day_count=1000))

        with (
            patch("app.services.rate_limiter.get_settings", return_value=mock_settings),
            patch("app.services.rate_limiter.get_redis", return_value=redis),
        ):
            result = await check_rate_limit(
                "daily_user", requests_per_minute=60, requests_per_day=1000
            )

        assert result.allowed is False
        assert result.remaining_day == 0
        assert result.retry_after_seconds == 3600.0  # day limit → 3600s retry

    @pytest.mark.asyncio
    async def test_minute_block_takes_priority_over_day_block(self):
        mock_settings = MagicMock()
        mock_settings.rate_limit_enabled = True

        # Both exceeded — minute should take priority (shorter retry_after)
        redis, _ = _make_fake_redis(_allow_responses(min_count=60, day_count=1000))

        with (
            patch("app.services.rate_limiter.get_settings", return_value=mock_settings),
            patch("app.services.rate_limiter.get_redis", return_value=redis),
        ):
            result = await check_rate_limit(
                "both_exceeded", requests_per_minute=60, requests_per_day=1000
            )

        assert result.allowed is False
        assert result.retry_after_seconds == 60.0  # minute takes priority

    @pytest.mark.asyncio
    async def test_blocked_request_is_removed_from_sorted_sets(self):
        """Denied requests must be removed so they don't inflate the count."""
        mock_settings = MagicMock()
        mock_settings.rate_limit_enabled = True

        redis, _ = _make_fake_redis(_allow_responses(min_count=60, day_count=50))

        with (
            patch("app.services.rate_limiter.get_settings", return_value=mock_settings),
            patch("app.services.rate_limiter.get_redis", return_value=redis),
        ):
            await check_rate_limit(
                "blocked_user", requests_per_minute=60, requests_per_day=1000
            )

        # zrem should have been called for both keys
        assert redis.zrem.call_count == 2


class TestRateLimitIdentifiers:
    """Different identifiers should use separate Redis keys."""

    @pytest.mark.asyncio
    async def test_different_identifiers_independent(self):
        mock_settings = MagicMock()
        mock_settings.rate_limit_enabled = True

        call_args_list = []

        async def mock_execute(*args, **kwargs):
            return _allow_responses(0, 0)

        redis = MagicMock()
        pipe = MagicMock()
        pipe.execute = AsyncMock(side_effect=lambda: _allow_responses(0, 0))
        pipe.zremrangebyscore = MagicMock(return_value=pipe)
        pipe.zcard = MagicMock(return_value=pipe)
        pipe.zadd = MagicMock(return_value=pipe)
        pipe.expire = MagicMock(return_value=pipe)

        # Track which keys zremrangebyscore was called with
        keys_seen = []
        original = pipe.zremrangebyscore
        def capture_key(key, *a, **kw):
            keys_seen.append(key)
            return pipe
        pipe.zremrangebyscore.side_effect = capture_key

        redis.pipeline = MagicMock(return_value=pipe)
        redis.zrem = AsyncMock()

        with (
            patch("app.services.rate_limiter.get_settings", return_value=mock_settings),
            patch("app.services.rate_limiter.get_redis", return_value=redis),
        ):
            await check_rate_limit("user_A", requests_per_minute=60, requests_per_day=1000)
            await check_rate_limit("user_B", requests_per_minute=60, requests_per_day=1000)

        user_a_keys = [k for k in keys_seen if "user_A" in k]
        user_b_keys = [k for k in keys_seen if "user_B" in k]
        assert user_a_keys, "user_A keys not found"
        assert user_b_keys, "user_B keys not found"
        assert not any("user_A" in k for k in user_b_keys), "Keys should not overlap"
