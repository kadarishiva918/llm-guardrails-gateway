"""
Anthropic (Claude) provider adapter.

Uses the official ``anthropic`` async SDK.

Supported models (as of 2026):
  claude-opus-4-5           — most capable
  claude-sonnet-4-5         — balanced speed/quality
  claude-3-5-sonnet-20241022 — previous gen, stable
  claude-3-5-haiku-20241022  — fastest / cheapest

Raises typed :class:`~app.llm.errors.LLMError` subclasses on failure.
"""
from __future__ import annotations

import logging
from typing import Any

from app.llm.errors import LLMRequestError
from app.llm.utils import classify_error

logger = logging.getLogger(__name__)

_MAX_TOKENS = 4096  # default max output tokens for Anthropic messages API


async def call_anthropic(
    prompt: str,
    *,
    api_key: str,
    model: str,
    max_tokens: int = _MAX_TOKENS,
    **_: Any,
) -> str:
    """
    Call Anthropic Claude messages API for a specific model.

    Args:
        prompt:     The user prompt (already PII-redacted).
        api_key:    Anthropic API key (from ANTHROPIC_API_KEY env var).
        model:      Claude model identifier string.
        max_tokens: Maximum completion tokens (default 4096).

    Returns:
        The model's text response.

    Raises:
        LLMRequestError: If the API key is missing or the model is invalid.
        LLMRateLimitError: On 429 rate-limit responses.
        LLMServerError: On transient 5xx errors.
    """
    if not api_key:
        raise LLMRequestError(
            "ANTHROPIC_API_KEY is not set.",
            provider="anthropic",
            model=model,
        )

    try:
        import anthropic as anthropic_sdk  # type: ignore

        client = anthropic_sdk.AsyncAnthropic(api_key=api_key)
        message = await client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )

        # Extract text from the content blocks list
        text_parts = [
            block.text
            for block in message.content
            if hasattr(block, "text")
        ]
        return "\n".join(text_parts)

    except ImportError as exc:
        raise LLMRequestError(
            "anthropic package not installed. Run: pip install anthropic",
            provider="anthropic",
            model=model,
        ) from exc
    except Exception as exc:
        raise classify_error(exc, "anthropic", model) from exc
