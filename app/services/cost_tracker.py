"""
Token usage estimation and cost tracking.

Responsibilities:
  1. estimate_tokens()  — count tokens in text (tiktoken or fallback).
  2. estimate_cost()    — compute USD cost from token counts.
  3. record_usage()     — write a TokenUsage row to PostgreSQL.
  4. get_cost_summary() — aggregated stats for analytics endpoints.
"""
from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import TokenUsage

logger = logging.getLogger(__name__)

# ── Tiktoken lazy loader ──────────────────────────────────────────────────────

_tiktoken_enc = None


def _get_encoder():
    global _tiktoken_enc
    if _tiktoken_enc is None:
        try:
            import tiktoken  # type: ignore
            _tiktoken_enc = tiktoken.get_encoding("cl100k_base")
        except ImportError:
            pass  # use char-based fallback
    return _tiktoken_enc


def estimate_tokens(text_input: str) -> int:
    """
    Estimate token count for a string.

    Uses tiktoken (cl100k_base, works for GPT-4 and Claude) if available,
    otherwise falls back to len(text) // 4 (rough approximation).
    """
    enc = _get_encoder()
    if enc is not None:
        return len(enc.encode(text_input))
    return max(1, len(text_input) // 4)


def estimate_cost(
    provider: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> float:
    """
    Estimate USD cost from token counts.

    Rates are loaded from Settings (configurable via .env).
    Returns 0.0 for unknown providers/models.
    """
    from app.config import get_settings
    settings = get_settings()
    input_rate, output_rate = settings.get_cost_per_1k_tokens(provider, model)
    cost = (prompt_tokens / 1000 * input_rate) + (completion_tokens / 1000 * output_rate)
    return round(cost, 8)


async def record_usage(
    *,
    request_id: str,
    user_id: Optional[str],
    user_identifier: Optional[str],
    policy_id: Optional[str],
    policy_slug: Optional[str],
    provider: str,
    model: str,
    prompt_text: str,
    completion_text: str,
    status: str,
    latency_ms: Optional[int],
    db: AsyncSession,
) -> TokenUsage:
    """
    Estimate tokens, compute cost, and write a TokenUsage row.

    This should be called as a fire-and-forget background task after
    each LLM call to avoid adding latency to the response.
    """
    import uuid as _uuid

    prompt_tokens = estimate_tokens(prompt_text)
    completion_tokens = estimate_tokens(completion_text)
    total_tokens = prompt_tokens + completion_tokens
    cost_usd = estimate_cost(provider, model, prompt_tokens, completion_tokens)

    usage = TokenUsage(
        request_id=request_id,
        user_id=_uuid.UUID(user_id) if user_id else None,
        user_identifier=user_identifier,
        policy_id=_uuid.UUID(policy_id) if policy_id else None,
        policy_slug=policy_slug,
        provider=provider,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        cost_usd=cost_usd,
        status=status,
        latency_ms=latency_ms,
    )
    db.add(usage)
    await db.flush()

    logger.debug(
        "TokenUsage recorded | provider=%s | model=%s | tokens=%d | cost=$%.6f",
        provider, model, total_tokens, cost_usd,
    )
    return usage


async def get_cost_summary(db: AsyncSession, days: int = 7) -> Dict[str, Any]:
    """
    Aggregated cost and usage data for the analytics dashboard.

    Returns a dict with:
      - total_requests, total_tokens, total_cost_usd (last N days)
      - per_provider breakdown
      - daily timeseries
    """
    sql = text("""
        SELECT
            provider,
            model,
            DATE(created_at) AS day,
            COUNT(*) AS requests,
            SUM(total_tokens) AS total_tokens,
            SUM(cost_usd) AS total_cost
        FROM token_usage
        WHERE created_at >= NOW() - INTERVAL ':days days'
        GROUP BY provider, model, DATE(created_at)
        ORDER BY day DESC, total_cost DESC
    """)

    try:
        result = await db.execute(sql, {"days": days})
        rows = result.fetchall()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Cost summary query failed: %s", exc)
        return {"error": str(exc)}

    per_provider: Dict[str, Dict[str, Any]] = {}
    daily: Dict[str, Dict[str, float]] = {}
    grand_requests = 0
    grand_tokens = 0
    grand_cost = 0.0

    for row in rows:
        prov = row.provider
        day_str = str(row.day)

        # Per-provider rollup
        if prov not in per_provider:
            per_provider[prov] = {"requests": 0, "total_tokens": 0, "cost_usd": 0.0, "models": {}}
        per_provider[prov]["requests"] += row.requests
        per_provider[prov]["total_tokens"] += row.total_tokens or 0
        per_provider[prov]["cost_usd"] += float(row.total_cost or 0)
        per_provider[prov]["models"][row.model] = per_provider[prov]["models"].get(row.model, 0) + (row.requests or 0)

        # Daily rollup
        if day_str not in daily:
            daily[day_str] = {"requests": 0, "cost_usd": 0.0, "total_tokens": 0}
        daily[day_str]["requests"] += row.requests
        daily[day_str]["cost_usd"] += float(row.total_cost or 0)
        daily[day_str]["total_tokens"] += row.total_tokens or 0

        grand_requests += row.requests
        grand_tokens += row.total_tokens or 0
        grand_cost += float(row.total_cost or 0)

    return {
        "period_days": days,
        "total_requests": grand_requests,
        "total_tokens": grand_tokens,
        "total_cost_usd": round(grand_cost, 6),
        "per_provider": per_provider,
        "daily_timeseries": [
            {"date": d, **v} for d, v in sorted(daily.items())
        ],
    }
