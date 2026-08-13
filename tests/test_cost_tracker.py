"""
Tests for token estimation and cost tracking.

All DB writes are replaced with an async mock session.
No live PostgreSQL required.
"""
from __future__ import annotations

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.cost_tracker import (
    estimate_tokens,
    estimate_cost,
    record_usage,
)


# ── Token estimation ──────────────────────────────────────────────────────────

class TestEstimateTokens:
    """Unit tests for the token counter."""

    def test_empty_string_returns_at_least_one(self):
        result = estimate_tokens("")
        # Empty string → max(1, 0//4) = 1
        assert result >= 1

    def test_short_string(self):
        result = estimate_tokens("Hello, world!")
        # Should be a reasonable positive integer
        assert result >= 1
        assert isinstance(result, int)

    def test_longer_text_produces_more_tokens(self):
        short = estimate_tokens("Hello")
        long_ = estimate_tokens("Hello " * 100)
        assert long_ > short

    def test_returns_integer(self):
        result = estimate_tokens("The quick brown fox jumps over the lazy dog.")
        assert isinstance(result, int)
        assert result > 0

    def test_known_text_approximate_count(self):
        # "Hello, world!" is roughly 4 tokens with tiktoken cl100k_base
        result = estimate_tokens("Hello, world!")
        # Accept a wide range — exact count depends on tiktoken availability
        assert 1 <= result <= 20

    def test_whitespace_only(self):
        result = estimate_tokens("   ")
        assert isinstance(result, int)
        assert result >= 1

    def test_unicode_text(self):
        result = estimate_tokens("こんにちは世界")
        assert result >= 1

    def test_large_text_scales_linearly(self):
        base = estimate_tokens("word ")
        ten_x = estimate_tokens("word " * 10)
        # Should be roughly 10x the base, within 50% tolerance
        assert ten_x >= base * 5


# ── Cost estimation ───────────────────────────────────────────────────────────

class TestEstimateCost:
    """Unit tests for the cost calculator."""

    def setup_method(self):
        """Patch app.config.get_settings to return known rates."""
        self.settings_patcher = patch("app.config.get_settings")
        self.mock_settings = self.settings_patcher.start()
        self.mock_settings.return_value.get_cost_per_1k_tokens.return_value = (0.001, 0.002)

    def teardown_method(self):
        self.settings_patcher.stop()

    def test_zero_tokens_zero_cost(self):
        cost = estimate_cost("gemini", "gemini-1.5-flash", 0, 0)
        assert cost == 0.0

    def test_cost_calculation_correct(self):
        # 1000 prompt tokens @ $0.001/1k + 1000 completion tokens @ $0.002/1k
        cost = estimate_cost("gemini", "gemini-1.5-flash", 1000, 1000)
        assert cost == pytest.approx(0.003, abs=1e-7)

    def test_cost_is_float(self):
        cost = estimate_cost("openai", "gpt-4o", 500, 250)
        assert isinstance(cost, float)

    def test_cost_non_negative(self):
        cost = estimate_cost("anthropic", "claude-3-haiku", 100, 50)
        assert cost >= 0.0

    def test_completion_tokens_more_expensive(self):
        """Output tokens should cost more than input tokens (rates: 0.001/0.002)."""
        input_only = estimate_cost("gemini", "g", 1000, 0)
        output_only = estimate_cost("gemini", "g", 0, 1000)
        assert output_only > input_only


class TestEstimateCostUnknownProvider:
    """Unknown providers should gracefully return 0 cost."""

    def test_unknown_provider_returns_zero(self):
        mock_settings = MagicMock()
        mock_settings.get_cost_per_1k_tokens.return_value = (0.0, 0.0)

        with patch("app.config.get_settings", return_value=mock_settings):
            cost = estimate_cost("nonexistent_provider", "model-x", 1000, 1000)
        assert cost == 0.0


# ── Record usage ──────────────────────────────────────────────────────────────

class TestRecordUsage:
    """Tests for the DB writer — uses a mock async session."""

    def _make_db_session(self) -> MagicMock:
        session = MagicMock()
        session.add = MagicMock()
        session.flush = AsyncMock()
        return session

    @pytest.mark.asyncio
    async def test_record_usage_adds_row_to_session(self):
        db = self._make_db_session()

        mock_settings = MagicMock()
        mock_settings.get_cost_per_1k_tokens.return_value = (0.001, 0.002)

        with patch("app.config.get_settings", return_value=mock_settings):
            usage = await record_usage(
                request_id="req-abc-123",
                user_id=None,
                user_identifier="test_user",
                policy_id=None,
                policy_slug="default",
                provider="mock",
                model="mock",
                prompt_text="Hello test",
                completion_text="Hello back",
                status="success",
                latency_ms=150,
                db=db,
            )

        db.add.assert_called_once()
        db.flush.assert_awaited_once()
        assert usage is not None

    @pytest.mark.asyncio
    async def test_record_usage_populates_token_counts(self):
        db = self._make_db_session()

        mock_settings = MagicMock()
        mock_settings.get_cost_per_1k_tokens.return_value = (0.001, 0.002)

        prompt = "Tell me about AI safety"
        completion = "AI safety is a field of research"

        with patch("app.config.get_settings", return_value=mock_settings):
            usage = await record_usage(
                request_id="req-xyz",
                user_id=None,
                user_identifier=None,
                policy_id=None,
                policy_slug=None,
                provider="openai",
                model="gpt-4o",
                prompt_text=prompt,
                completion_text=completion,
                status="success",
                latency_ms=300,
                db=db,
            )

        assert usage.prompt_tokens >= 1
        assert usage.completion_tokens >= 1
        assert usage.total_tokens == usage.prompt_tokens + usage.completion_tokens

    @pytest.mark.asyncio
    async def test_record_usage_with_user_uuid(self):
        db = self._make_db_session()

        mock_settings = MagicMock()
        mock_settings.get_cost_per_1k_tokens.return_value = (0.0, 0.0)

        import uuid
        user_id = str(uuid.uuid4())

        with patch("app.config.get_settings", return_value=mock_settings):
            usage = await record_usage(
                request_id="req-001",
                user_id=user_id,
                user_identifier="testuser",
                policy_id=None,
                policy_slug="default",
                provider="gemini",
                model="gemini-1.5-flash",
                prompt_text="Hello",
                completion_text="World",
                status="success",
                latency_ms=100,
                db=db,
            )

        import uuid as _uuid
        assert str(usage.user_id) == user_id

    @pytest.mark.asyncio
    async def test_record_usage_status_field(self):
        db = self._make_db_session()

        mock_settings = MagicMock()
        mock_settings.get_cost_per_1k_tokens.return_value = (0.0, 0.0)

        with patch("app.config.get_settings", return_value=mock_settings):
            usage = await record_usage(
                request_id="req-blocked",
                user_id=None,
                user_identifier=None,
                policy_id=None,
                policy_slug=None,
                provider="gemini",
                model="gemini-1.5-flash",
                prompt_text="jailbreak attempt",
                completion_text="",
                status="blocked",
                latency_ms=5,
                db=db,
            )

        assert usage.status == "blocked"

    @pytest.mark.asyncio
    async def test_record_usage_cost_is_computed(self):
        db = self._make_db_session()

        mock_settings = MagicMock()
        mock_settings.get_cost_per_1k_tokens.return_value = (1.0, 2.0)  # High rates for easy assertion

        with patch("app.config.get_settings", return_value=mock_settings):
            usage = await record_usage(
                request_id="req-cost",
                user_id=None,
                user_identifier=None,
                policy_id=None,
                policy_slug=None,
                provider="openai",
                model="gpt-4o",
                prompt_text="test " * 100,   # ~100 tokens
                completion_text="response " * 50,  # ~50 tokens
                status="success",
                latency_ms=200,
                db=db,
            )

        assert usage.cost_usd > 0.0


# ── Token estimation without tiktoken ─────────────────────────────────────────

class TestEstimateTokensFallback:
    """Verify the fallback estimator (no tiktoken) still produces reasonable results."""

    def test_fallback_uses_char_divided_by_four(self):
        text = "a" * 400  # 400 chars → 100 tokens (fallback)
        with patch("app.services.cost_tracker._get_encoder", return_value=None):
            result = estimate_tokens(text)
        assert result == 100

    def test_fallback_minimum_one_token(self):
        with patch("app.services.cost_tracker._get_encoder", return_value=None):
            result = estimate_tokens("")
        assert result == 1
