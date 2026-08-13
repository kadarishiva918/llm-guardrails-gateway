"""
Ollama provider adapter — local / self-hosted open-source models.

Calls the Ollama REST API (default: http://localhost:11434).
Supported models depend on what's pulled into the local Ollama instance.

Popular models:
  llama3.2:3b   — fast, small
  llama3.1:8b   — balanced
  mistral:7b    — good instruction following
  codellama:7b  — code-focused
  phi3:mini     — Microsoft Phi-3 Mini

Ollama must be running: https://ollama.ai

Raises typed :class:`~app.llm.errors.LLMError` subclasses on failure.
"""
from __future__ import annotations

import logging
from typing import Any

from app.llm.errors import LLMRequestError, LLMServerError
from app.llm.utils import classify_error

logger = logging.getLogger(__name__)


async def call_ollama(
    prompt: str,
    *,
    base_url: str,
    model: str,
    timeout: float = 120.0,
    **_: Any,
) -> str:
    """
    Call a local Ollama model via its REST API.

    Args:
        prompt:   The user prompt (already PII-redacted).
        base_url: Ollama server base URL (e.g. "http://localhost:11434").
        model:    Model name as known to Ollama (e.g. "llama3.2:3b").
        timeout:  HTTP timeout in seconds (longer for large models).

    Returns:
        The model's text response.

    Raises:
        LLMRequestError: If Ollama is unreachable or model is not pulled.
        LLMServerError:  On internal Ollama errors.
    """
    try:
        import httpx  # type: ignore
    except ImportError as exc:
        raise LLMRequestError(
            "httpx package not installed. Run: pip install httpx",
            provider="ollama",
            model=model,
        ) from exc

    url = f"{base_url.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
    }

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            # Ollama chat response shape: {"message": {"content": "..."}, ...}
            return data.get("message", {}).get("content", "")

    except httpx.ConnectError as exc:
        raise LLMRequestError(
            f"Cannot connect to Ollama at {base_url}. "
            "Ensure Ollama is running: ollama serve",
            provider="ollama",
            model=model,
            raw=str(exc),
        ) from exc
    except httpx.HTTPStatusError as exc:
        raw = exc.response.text[:500]
        if exc.response.status_code == 404:
            raise LLMRequestError(
                f"Ollama model '{model}' not found. Pull it first: ollama pull {model}",
                status_code=404,
                provider="ollama",
                model=model,
                raw=raw,
            ) from exc
        raise classify_error(exc, "ollama", model) from exc
    except Exception as exc:
        raise classify_error(exc, "ollama", model) from exc
