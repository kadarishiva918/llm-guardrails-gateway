"""
LLM Router — provider-agnostic call orchestration with retry + fallback chain.

Retry / fallback chain (all configured in app/config.py / .env):
  1. Primary provider + primary model           (LLM_PROVIDER, *_MODEL)
  2. Primary provider + fallback model          (LLM_FALLBACK_MODEL, same provider)
  3. Fallback provider (full switch)            (LLM_FALLBACK_PROVIDER)

Within each step, transient errors (429, 5xx) are retried up to
LLM_MAX_PROVIDER_RETRIES times with exponential backoff.

Per-Request Provider Override
------------------------------
``call_llm(prompt, provider="anthropic")`` bypasses the global LLM_PROVIDER
setting for that single call. Used by the gateway when a Policy has a
``provider_override`` field set.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from app.llm.errors import LLMError, LLMRateLimitError, LLMRequestError
from app.llm.utils import _backoff_sleep, is_retryable

logger = logging.getLogger(__name__)


# ── Step descriptor ───────────────────────────────────────────────────────────

@dataclass
class _ProviderStep:
    provider: str
    model: str
    call_fn: Callable  # async (prompt: str, **kwargs) -> str
    kwargs: Dict[str, Any]


# ── Step builders ─────────────────────────────────────────────────────────────

def _gemini_steps(settings, primary_model: str, fallback_model: str) -> List[_ProviderStep]:
    from app.llm.providers.gemini import call_gemini
    steps = [_ProviderStep("gemini", primary_model, call_gemini,
                           {"api_key": settings.gemini_api_key, "model": primary_model})]
    if fallback_model and fallback_model != primary_model:
        steps.append(_ProviderStep("gemini", fallback_model, call_gemini,
                                   {"api_key": settings.gemini_api_key, "model": fallback_model}))
    return steps


def _openai_steps(settings, primary_model: str, fallback_model: str) -> List[_ProviderStep]:
    from app.llm.providers.openai import call_openai
    steps = [_ProviderStep("openai", primary_model, call_openai,
                           {"api_key": settings.openai_api_key, "model": primary_model})]
    if fallback_model and fallback_model != primary_model:
        steps.append(_ProviderStep("openai", fallback_model, call_openai,
                                   {"api_key": settings.openai_api_key, "model": fallback_model}))
    return steps


def _anthropic_steps(settings, primary_model: str, fallback_model: str) -> List[_ProviderStep]:
    from app.llm.providers.anthropic import call_anthropic
    steps = [_ProviderStep("anthropic", primary_model, call_anthropic,
                           {"api_key": settings.anthropic_api_key, "model": primary_model})]
    if fallback_model and fallback_model != primary_model:
        steps.append(_ProviderStep("anthropic", fallback_model, call_anthropic,
                                   {"api_key": settings.anthropic_api_key, "model": fallback_model}))
    return steps


def _ollama_steps(settings, primary_model: str, fallback_model: str) -> List[_ProviderStep]:
    from app.llm.providers.ollama import call_ollama
    steps = [_ProviderStep("ollama", primary_model, call_ollama,
                           {"base_url": settings.ollama_base_url, "model": primary_model})]
    if fallback_model and fallback_model != primary_model:
        steps.append(_ProviderStep("ollama", fallback_model, call_ollama,
                                   {"base_url": settings.ollama_base_url, "model": fallback_model}))
    return steps


def _mock_steps() -> List[_ProviderStep]:
    from app.llm.providers.mock import call_mock
    return [_ProviderStep("mock", "mock", call_mock, {})]


def _build_steps(
    provider: str,
    settings,
    *,
    model_override: Optional[str] = None,
) -> List[_ProviderStep]:
    """
    Build the ordered attempt list for a given provider.

    Args:
        provider:       Provider name (gemini/openai/anthropic/ollama/mock).
        settings:       App settings (get_settings()).
        model_override: If set, uses this as the primary model instead of the
                        configured default.
    """
    p = provider.lower()
    fallback_model = settings.llm_fallback_model or ""

    if p == "gemini":
        primary = model_override or settings.gemini_model
        return _gemini_steps(settings, primary, fallback_model)
    if p == "openai":
        primary = model_override or settings.openai_model
        return _openai_steps(settings, primary, fallback_model)
    if p == "anthropic":
        primary = model_override or settings.anthropic_model
        return _anthropic_steps(settings, primary, fallback_model)
    if p == "ollama":
        primary = model_override or settings.ollama_model
        return _ollama_steps(settings, primary, fallback_model)
    if p == "mock":
        return _mock_steps()

    logger.warning("Unknown provider %r — falling back to mock.", provider)
    return _mock_steps()


# ── Retry wrapper ─────────────────────────────────────────────────────────────

async def _call_with_retries(
    step: _ProviderStep,
    prompt: str,
    max_retries: int,
) -> str:
    """
    Call a single provider step with up to *max_retries* retries on transient errors.
    Raises the last :class:`LLMError` if all attempts fail.
    """
    last_err: Optional[LLMError] = None
    for attempt in range(max_retries + 1):
        try:
            return await step.call_fn(prompt, **step.kwargs)
        except LLMError as err:
            last_err = err
            if not is_retryable(err) or attempt >= max_retries:
                raise
            suggested = err.retry_after_seconds if isinstance(err, LLMRateLimitError) else 0.0
            logger.warning(
                "Retrying provider call (attempt %d/%d) after error: %s",
                attempt + 1, max_retries, err,
            )
            await _backoff_sleep(attempt, suggested)

    raise last_err  # type: ignore[misc]


# ── Public API ────────────────────────────────────────────────────────────────

async def call_llm(
    prompt: str,
    extra_instructions: Optional[str] = None,
    *,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> str:
    """
    Call the configured LLM with *prompt*, applying the full retry + fallback chain.

    Applies the full attempt sequence:
      1. Primary provider + primary model  (retried up to llm_max_provider_retries)
      2. Primary provider + fallback model (retried up to llm_max_provider_retries)
      3. Fallback provider                 (retried up to llm_max_provider_retries)

    Args:
        prompt:             The (already PII-redacted) prompt to forward.
        extra_instructions: Optional suffix appended to prompt (used on
                            guardrail-driven retries).
        provider:           Per-request provider override. If None, uses
                            LLM_PROVIDER from settings.
        model:              Per-request model override for the primary step.
                            If None, uses the provider's default model.

    Returns:
        Raw string response from the LLM.

    Raises:
        :class:`LLMError` (or subclass) if all steps fail.
    """
    from app.config import get_settings
    settings = get_settings()

    full_prompt = f"{prompt}\n\n{extra_instructions}" if extra_instructions else prompt
    max_ret = settings.llm_max_provider_retries

    # ── Build attempt list ────────────────────────────────────────────────────
    primary_provider = (provider or settings.llm_provider).lower()
    steps: List[_ProviderStep] = _build_steps(primary_provider, settings, model_override=model)

    # Append cross-provider fallback (different from primary)
    fallback_provider = settings.llm_fallback_provider.lower()
    if fallback_provider and fallback_provider != primary_provider:
        steps.extend(_build_steps(fallback_provider, settings))

    # ── Execute attempt chain ─────────────────────────────────────────────────
    last_err: Optional[LLMError] = None
    for step_idx, step in enumerate(steps):
        step_label = "primary" if step_idx == 0 else f"fallback-{step_idx}"
        logger.info(
            "LLM call | step=%s | provider=%s | model=%s",
            step_label, step.provider, step.model,
        )
        try:
            result = await _call_with_retries(step, full_prompt, max_ret)
            if step_idx > 0:
                logger.info(
                    "LLM fallback succeeded | step=%s | provider=%s | model=%s",
                    step_label, step.provider, step.model,
                )
            return result
        except LLMRequestError as err:
            # Non-retryable — no point retrying same step, try next fallback
            logger.error("LLM non-retryable error at step=%s | %s", step_label, err)
            last_err = err
        except LLMError as err:
            logger.error(
                "LLM step exhausted | step=%s | provider=%s | model=%s | %s",
                step_label, step.provider, step.model, err,
            )
            last_err = err

    raise last_err or LLMError("All LLM providers failed.", provider="all", model="all")
