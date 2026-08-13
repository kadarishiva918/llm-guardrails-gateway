"""
OpenAI provider adapter.

Uses the ``openai`` async SDK (``AsyncOpenAI``).
Also supports Azure OpenAI by setting OPENAI_BASE_URL and OPENAI_API_TYPE in env.

Raises typed :class:`~app.llm.errors.LLMError` subclasses on failure.
"""
from __future__ import annotations

import logging
from typing import Any

from app.llm.errors import LLMRequestError
from app.llm.utils import classify_error

logger = logging.getLogger(__name__)


async def call_openai(
    prompt: str,
    *,
    api_key: str,
    model: str,
    base_url: str = "",
    **_: Any,
) -> str:
    """
    Call OpenAI chat completions for a specific model.
    Raises a typed LLMError on failure.
    """
    if not api_key:
        raise LLMRequestError(
            "OPENAI_API_KEY is not set.",
            provider="openai",
            model=model,
        )

    try:
        from openai import AsyncOpenAI  # type: ignore

        kwargs: dict[str, Any] = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url

        client = AsyncOpenAI(**kwargs)
        resp = await client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
        )
        return resp.choices[0].message.content or ""
    except ImportError as exc:
        raise LLMRequestError(
            "openai package not installed. Run: pip install openai",
            provider="openai",
            model=model,
        ) from exc
    except Exception as exc:
        raise classify_error(exc, "openai", model) from exc
