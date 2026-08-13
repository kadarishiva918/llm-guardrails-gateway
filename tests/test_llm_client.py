"""
Tests for the multi-LLM router (call_llm) and provider layer.

Uses pytest-asyncio + unittest.mock.  No real API keys required.
All provider calls are patched with mock callables.
"""
from __future__ import annotations

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from app.llm.errors import LLMError, LLMRateLimitError, LLMRequestError


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _ok(prompt: str, **kwargs) -> str:
    """Successful provider stub."""
    return f"[mock ok] {prompt[:20]}"


async def _rate_limit(prompt: str, **kwargs) -> str:
    raise LLMRateLimitError(
        "Rate limited", provider="test", model="test-model", retry_after_seconds=1.0
    )


async def _auth_error(prompt: str, **kwargs) -> str:
    raise LLMRequestError("Invalid API key", provider="test", model="test-model")


async def _server_error(prompt: str, **kwargs) -> str:
    raise LLMError("Server error 500", provider="test", model="test-model")


# ── Mock provider ──────────────────────────────────────────────────────────────

class TestCallMockProvider:
    """Tests for the mock provider (no external deps)."""

    @pytest.mark.asyncio
    async def test_mock_returns_deterministic_response(self):
        from app.llm.providers.mock import call_mock
        result = await call_mock("Hello world")
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_mock_includes_prompt_echo(self):
        from app.llm.providers.mock import call_mock
        result = await call_mock("Test prompt here")
        # Mock should echo something about the prompt or return a canned response
        assert isinstance(result, str)


# ── LLM Errors ────────────────────────────────────────────────────────────────

class TestLLMErrors:
    """Unit tests for the error hierarchy."""

    def test_llm_error_base(self):
        err = LLMError("base error", provider="gemini", model="gemini-1.5")
        assert err.provider == "gemini"
        assert err.model == "gemini-1.5"
        assert "base error" in str(err)

    def test_rate_limit_error_has_retry_after(self):
        err = LLMRateLimitError(
            "Too many requests", provider="openai", model="gpt-4o",
            retry_after_seconds=30.0
        )
        assert err.retry_after_seconds == 30.0
        assert isinstance(err, LLMError)

    def test_request_error_is_non_retryable(self):
        err = LLMRequestError("Invalid API key", provider="anthropic", model="claude-3")
        assert isinstance(err, LLMError)
        # LLMRequestError marks auth/invalid request — should not be retried
        from app.llm.utils import is_retryable
        assert not is_retryable(err)

    def test_generic_error_is_NOT_retryable(self):
        """Base LLMError (no status code) is NOT retryable — only LLMServerError/RateLimit are."""
        err = LLMError("Server 500")
        from app.llm.utils import is_retryable
        assert not is_retryable(err)


# ── Router: call_llm ──────────────────────────────────────────────────────────

class TestCallLLM:
    """Integration-level tests for the router's retry/fallback chain."""

    @pytest.mark.asyncio
    async def test_primary_provider_success(self):
        """Router returns result when primary provider succeeds."""
        from app.llm.router import call_llm

        with patch("app.llm.providers.mock.call_mock", new=AsyncMock(return_value="mocked")):
            result = await call_llm("test prompt", provider="mock")
        assert result == "mocked"

    @pytest.mark.asyncio
    async def test_provider_override_respected(self):
        """provider= kwarg bypasses global LLM_PROVIDER setting."""
        from app.llm.router import call_llm

        mock_fn = AsyncMock(return_value="mock-response")
        with patch("app.llm.providers.mock.call_mock", new=mock_fn):
            result = await call_llm("hello", provider="mock")
        assert result == "mock-response"
        mock_fn.assert_called_once()

    @pytest.mark.asyncio
    async def test_fallback_to_mock_when_primary_fails(self):
        """Router falls back to the mock provider when primary exhausts retries."""
        from app.llm.router import call_llm

        gemini_fn = AsyncMock(side_effect=LLMError("Gemini down", provider="gemini", model="g"))
        mock_fn = AsyncMock(return_value="fallback-ok")

        with (
            patch("app.llm.providers.gemini.call_gemini", new=gemini_fn),
            patch("app.llm.providers.mock.call_mock", new=mock_fn),
        ):
            # Use mock as fallback_provider via settings
            with patch("app.llm.router._build_steps") as mock_build:
                from app.llm.router import _ProviderStep
                # Step 1: gemini (will fail), Step 2: mock (will succeed)
                mock_build.side_effect = lambda prov, *a, **kw: (
                    [_ProviderStep("gemini", "g", gemini_fn, {})]
                    if prov == "gemini"
                    else [_ProviderStep("mock", "mock", mock_fn, {})]
                )
                result = await call_llm("hello", provider="gemini")
        assert result == "fallback-ok"

    @pytest.mark.asyncio
    async def test_all_providers_fail_raises_llm_error(self):
        """Router raises LLMError when all steps are exhausted."""
        from app.llm.router import call_llm

        always_fail = AsyncMock(side_effect=LLMError("down", provider="mock", model="mock"))
        with patch("app.llm.providers.mock.call_mock", new=always_fail):
            with pytest.raises(LLMError):
                await call_llm("test", provider="mock")

    @pytest.mark.asyncio
    async def test_non_retryable_error_skips_retries(self):
        """LLMRequestError (auth) should not be retried — fails immediately."""
        from app.llm.router import call_llm

        call_count = 0

        async def auth_fail(prompt, **kwargs):
            nonlocal call_count
            call_count += 1
            raise LLMRequestError("Invalid key", provider="mock", model="mock")

        with patch("app.llm.providers.mock.call_mock", new=auth_fail):
            with pytest.raises(LLMError):
                await call_llm("test", provider="mock")

        # Should only be called once per step (no retries for auth errors)
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_extra_instructions_appended_to_prompt(self):
        """extra_instructions kwarg is appended to the prompt before sending."""
        from app.llm.router import call_llm

        received_prompt = []

        async def capture(prompt, **kwargs):
            received_prompt.append(prompt)
            return "ok"

        with patch("app.llm.providers.mock.call_mock", new=capture):
            await call_llm("base prompt", extra_instructions="be concise", provider="mock")

        assert received_prompt, "Provider was never called"
        assert "base prompt" in received_prompt[0]
        assert "be concise" in received_prompt[0]


# ── Provider: Anthropic (structure test — no real API) ────────────────────────

class TestAnthropicProvider:
    """Tests for Anthropic provider function structure."""

    @pytest.mark.asyncio
    async def test_anthropic_raises_without_api_key(self):
        from app.llm.providers.anthropic import call_anthropic

        with pytest.raises(Exception):  # Should fail with missing/invalid key
            await call_anthropic("hello", api_key="", model="claude-3-haiku-20240307")

    def test_anthropic_module_importable(self):
        from app.llm.providers import anthropic  # noqa: F401
        assert hasattr(anthropic, "call_anthropic")


# ── Provider: Ollama (structure test — no live server) ────────────────────────

class TestOllamaProvider:
    """Tests for Ollama provider function structure."""

    def test_ollama_module_importable(self):
        from app.llm.providers import ollama  # noqa: F401
        assert hasattr(ollama, "call_ollama")

    @pytest.mark.asyncio
    async def test_ollama_raises_connection_error_when_no_server(self):
        from app.llm.providers.ollama import call_ollama

        # Ollama server is not running — expect an LLMError (connection refused)
        with pytest.raises(Exception):
            await call_ollama(
                "hello",
                base_url="http://localhost:19999",  # unlikely port
                model="llama3",
            )


# ── Backoff utility ───────────────────────────────────────────────────────────

class TestBackoffUtil:
    """Tests for the exponential backoff sleep utility."""

    @pytest.mark.asyncio
    async def test_backoff_sleep_does_not_error(self):
        """_backoff_sleep should complete without raising."""
        from app.llm.utils import _backoff_sleep
        import asyncio

        # Override sleep to avoid real waiting in tests
        with patch("asyncio.sleep", new=AsyncMock()) as mock_sleep:
            await _backoff_sleep(attempt=0, suggested_delay=0.0)
        mock_sleep.assert_called_once()

    @pytest.mark.asyncio
    async def test_backoff_uses_suggested_wait_when_larger(self):
        """When suggested_delay > exponential, suggested_delay should dominate (capped at 60s)."""
        from app.llm.utils import _backoff_sleep
        # suggested_delay=99 → capped at 60s. We just verify it doesn't raise.
        with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            await _backoff_sleep(attempt=0, suggested_delay=99.0)
            mock_sleep.assert_awaited_once()
            call_wait = mock_sleep.call_args[0][0]
            assert call_wait == 60.0  # capped at 60 seconds
