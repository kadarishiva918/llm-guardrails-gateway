"""
Shared utilities for LLM provider adapters.

Provides:
- _parse_retry_after()  — extract retry delay from provider error body
- _backoff_sleep()      — exponential backoff with cap
- _classify_error()     — inspect raw exception → typed LLMError
- _extract_quota_metric() — Google quota metric name from error JSON
- _is_retryable()       — True for 429 and 5xx errors
"""
from __future__ import annotations

import asyncio
import logging
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.llm.errors import LLMError

logger = logging.getLogger(__name__)


def _parse_retry_after(raw_error: str) -> float:
    """
    Extract suggested retry delay in seconds from a provider error body.

    Handles:
      • JSON: "retryDelay": "34s"       (Google Gemini)
      • JSON: "retry_after": 30         (generic)
    Returns 0.0 if no hint found.
    """
    m = re.search(r'"retryDelay"\s*:\s*"([0-9.]+)s"', raw_error)
    if m:
        return float(m.group(1))
    m = re.search(r'"retry_after"\s*:\s*([0-9.]+)', raw_error)
    if m:
        return float(m.group(1))
    return 0.0


async def _backoff_sleep(attempt: int, suggested_delay: float) -> None:
    """Sleep for max(suggested_delay, base * 2^attempt), capped at 60 s."""
    from app.config import get_settings
    settings = get_settings()
    exponential = settings.llm_backoff_base_seconds * (2 ** attempt)
    wait = min(max(suggested_delay, exponential), 60.0)
    logger.info(
        "Provider retry backoff: %.1fs (attempt=%d, suggested=%.1fs, exp=%.1fs)",
        wait, attempt, suggested_delay, exponential,
    )
    await asyncio.sleep(wait)


def _extract_quota_metric(raw: str) -> str:
    """Pull the quota metric name from a Google error body."""
    m = re.search(r'"quotaMetric"\s*:\s*"([^"]+)"', raw)
    return m.group(1) if m else "unknown"


def classify_error(exc: Exception, provider: str, model: str) -> "LLMError":
    """
    Inspect a raw SDK exception and return the appropriate typed LLMError.
    Works across google-genai, openai, anthropic, and httpx exception shapes.
    """
    from app.llm.errors import LLMError, LLMRateLimitError, LLMRequestError, LLMServerError

    raw = str(exc)
    raw_lower = raw.lower()

    # Extract HTTP status code
    status_code = 0
    m = re.search(r"\b(4\d\d|5\d\d)\b", raw)
    if m:
        status_code = int(m.group(1))

    # 429 / quota / rate-limit
    is_rate_limit = (
        status_code == 429
        or "resource_exhausted" in raw_lower
        or "rate limit" in raw_lower
        or "rate_limit" in raw_lower
        or "quota" in raw_lower
        or "429" in raw
        or "too many requests" in raw_lower
    )
    if is_rate_limit:
        retry_after = _parse_retry_after(raw)
        logger.error(
            "LLM rate-limit | provider=%s | model=%s | status=%d | "
            "retry_after=%.1fs | metric=%s",
            provider, model, status_code, retry_after,
            _extract_quota_metric(raw),
        )
        return LLMRateLimitError(
            "Rate limit or quota exceeded — please retry later.",
            status_code=status_code,
            provider=provider,
            model=model,
            raw=raw,
            retry_after_seconds=retry_after,
        )

    # 5xx server errors (transient)
    if status_code >= 500 or "server error" in raw_lower or "unavailable" in raw_lower or "overloaded" in raw_lower:
        logger.error(
            "LLM server error | provider=%s | model=%s | status=%d | detail=%s",
            provider, model, status_code, raw[:300],
        )
        return LLMServerError(
            "Provider service error — please try again.",
            status_code=status_code,
            provider=provider,
            model=model,
            raw=raw,
        )

    # Other 4xx — not retryable
    logger.error(
        "LLM request error | provider=%s | model=%s | status=%d | detail=%s",
        provider, model, status_code, raw[:300],
    )
    return LLMRequestError(
        "Invalid LLM request (check model name or API key).",
        status_code=status_code,
        provider=provider,
        model=model,
        raw=raw,
    )


def is_retryable(err: "LLMError") -> bool:
    """429 and 5xx are worth retrying; 4xx request errors are not."""
    from app.llm.errors import LLMRateLimitError, LLMServerError
    return isinstance(err, (LLMRateLimitError, LLMServerError))
