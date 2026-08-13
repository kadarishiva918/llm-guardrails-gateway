"""
Google Gemini provider adapter.

Tries the new ``google-genai`` SDK first; falls back to the legacy
``google-generativeai`` SDK if the new one is not installed.

Raises typed :class:`~app.llm.errors.LLMError` subclasses on failure.
"""
from __future__ import annotations

import logging
from typing import Any

from app.llm.errors import LLMRequestError
from app.llm.utils import classify_error

logger = logging.getLogger(__name__)


async def call_gemini(
    prompt: str,
    *,
    api_key: str,
    model: str,
    **_: Any,
) -> str:
    """
    Call Gemini for a specific model.
    Raises a typed LLMError on failure.
    """
    if not api_key:
        raise LLMRequestError(
            "GEMINI_API_KEY is not set.",
            provider="gemini",
            model=model,
        )

    # ── New google-genai SDK ───────────────────────────────────────────────────
    try:
        from google import genai  # type: ignore
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(model=model, contents=prompt)
        return response.text or ""
    except ImportError:
        pass  # fall through to legacy SDK
    except Exception as exc:
        raise classify_error(exc, "gemini", model) from exc

    # ── Legacy google-generativeai SDK ─────────────────────────────────────────
    try:
        import google.generativeai as genai_old  # type: ignore
        genai_old.configure(api_key=api_key)
        response = genai_old.GenerativeModel(model).generate_content(prompt)
        return response.text or ""
    except ImportError as exc:
        raise LLMRequestError(
            "No Gemini SDK installed. Run: pip install google-genai",
            provider="gemini",
            model=model,
        ) from exc
    except Exception as exc:
        raise classify_error(exc, "gemini", model) from exc
