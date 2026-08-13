"""
Typed error hierarchy for LLM provider failures.

All provider adapters raise only these typed errors — raw SDK exceptions
are never propagated upward. This keeps the gateway route clean and prevents
leaking internal error details to API clients.

Hierarchy:
    LLMError                 — base; always has .status_code, .provider, .model
      ├─ LLMRateLimitError   — 429 / quota; carries .retry_after_seconds
      ├─ LLMServerError      — 5xx transient; eligible for retry
      └─ LLMRequestError     — 4xx non-retryable (bad key, bad model, etc.)
"""
from __future__ import annotations


class LLMError(Exception):
    """Base class for all LLM provider errors."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 0,
        provider: str = "",
        model: str = "",
        raw: str = "",
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.provider = provider
        self.model = model
        self.raw = raw  # full provider error — NEVER sent to client

    def __str__(self) -> str:  # client-safe summary only
        return f"[{self.provider}/{self.model}] HTTP {self.status_code}: {self.args[0]}"


class LLMRateLimitError(LLMError):
    """429 RESOURCE_EXHAUSTED or quota errors."""

    def __init__(self, *args, retry_after_seconds: float = 0.0, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.retry_after_seconds = retry_after_seconds


class LLMServerError(LLMError):
    """5xx errors from the provider (transient — eligible for retry)."""


class LLMRequestError(LLMError):
    """4xx errors other than 429 (bad key, bad model — not retryable)."""
