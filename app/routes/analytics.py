"""
Analytics routes — KPI overview, time-series, and per-provider breakdown.

All endpoints require viewer+ authentication.

GET /v1/analytics/overview          — KPI cards for dashboard
GET /v1/analytics/violations        — violation time-series
GET /v1/analytics/cost              — cost + token usage time-series
GET /v1/analytics/providers         — per-provider breakdown
GET /v1/analytics/rate-limits       — rate limit hit summary (Redis)
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_role
from app.db.base import get_db
from app.db.models import TokenUsage, User, ViolationLog
from app.services.cost_tracker import get_cost_summary

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/analytics", tags=["analytics"])

_viewer_plus = require_role("admin", "policy_editor", "viewer")


@router.get(
    "/overview",
    summary="Dashboard KPI overview",
    description=(
        "Returns high-level metrics: requests today, blocked today, "
        "total cost today, active policies, and comparison vs. yesterday."
    ),
)
async def overview(
    _: User = Depends(_viewer_plus),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday_start = today_start - timedelta(days=1)

    # ── Today's stats ─────────────────────────────────────────────────────────
    today_requests_q = select(func.count()).select_from(TokenUsage).where(
        TokenUsage.created_at >= today_start
    )
    today_blocked_q = select(func.count()).select_from(ViolationLog).where(
        ViolationLog.created_at >= today_start,
        ViolationLog.status.in_(["blocked", "fallback"]),
    )
    today_cost_q = select(func.sum(TokenUsage.cost_usd)).where(
        TokenUsage.created_at >= today_start
    )
    today_tokens_q = select(func.sum(TokenUsage.total_tokens)).where(
        TokenUsage.created_at >= today_start
    )

    # ── Yesterday's stats (for delta comparison) ──────────────────────────────
    yesterday_requests_q = select(func.count()).select_from(TokenUsage).where(
        TokenUsage.created_at >= yesterday_start,
        TokenUsage.created_at < today_start,
    )
    yesterday_cost_q = select(func.sum(TokenUsage.cost_usd)).where(
        TokenUsage.created_at >= yesterday_start,
        TokenUsage.created_at < today_start,
    )

    # ── Active policies count ─────────────────────────────────────────────────
    from app.db.models import Policy
    active_policies_q = select(func.count()).select_from(Policy).where(Policy.is_active == True)

    # Execute all queries
    today_requests = (await db.execute(today_requests_q)).scalar_one() or 0
    today_blocked = (await db.execute(today_blocked_q)).scalar_one() or 0
    today_cost = float((await db.execute(today_cost_q)).scalar_one() or 0.0)
    today_tokens = int((await db.execute(today_tokens_q)).scalar_one() or 0)
    yesterday_requests = (await db.execute(yesterday_requests_q)).scalar_one() or 0
    yesterday_cost = float((await db.execute(yesterday_cost_q)).scalar_one() or 0.0)
    active_policies = (await db.execute(active_policies_q)).scalar_one() or 0

    block_rate = round(today_blocked / today_requests * 100, 1) if today_requests > 0 else 0.0
    request_delta = today_requests - yesterday_requests
    cost_delta = round(today_cost - yesterday_cost, 6)

    return {
        "requests_today": today_requests,
        "requests_yesterday": yesterday_requests,
        "request_delta": request_delta,
        "blocked_today": today_blocked,
        "block_rate_pct": block_rate,
        "cost_today_usd": round(today_cost, 6),
        "cost_delta_usd": cost_delta,
        "tokens_today": today_tokens,
        "active_policies": active_policies,
        "as_of": now.isoformat(),
    }


@router.get(
    "/violations",
    summary="Violation time-series",
    description="Hourly/daily violation counts grouped by status and stage.",
)
async def violations_timeseries(
    days: int = Query(7, ge=1, le=90, description="Number of days to include"),
    group_by: str = Query("day", regex="^(hour|day)$"),
    _: User = Depends(_viewer_plus),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    trunc_fn = "hour" if group_by == "hour" else "day"
    sql = text(f"""
        SELECT
            DATE_TRUNC('{trunc_fn}', created_at) AS bucket,
            status,
            stage,
            COUNT(*) AS count
        FROM violation_logs
        WHERE created_at >= NOW() - INTERVAL '{days} days'
        GROUP BY bucket, status, stage
        ORDER BY bucket ASC
    """)
    try:
        result = await db.execute(sql)
        rows = result.fetchall()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Violations timeseries query failed: %s", exc)
        return {"error": str(exc), "data": []}

    return {
        "period_days": days,
        "group_by": group_by,
        "data": [
            {
                "bucket": str(r.bucket),
                "status": r.status,
                "stage": r.stage,
                "count": r.count,
            }
            for r in rows
        ],
    }


@router.get(
    "/cost",
    summary="Cost and token usage time-series",
    description="Daily cost and token breakdown from the cost_tracker service.",
)
async def cost_timeseries(
    days: int = Query(7, ge=1, le=90),
    _: User = Depends(_viewer_plus),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await get_cost_summary(db, days=days)


@router.get(
    "/providers",
    summary="Per-provider usage breakdown",
    description="Request counts, token usage, average latency, and cost split by provider.",
)
async def provider_breakdown(
    days: int = Query(7, ge=1, le=90),
    _: User = Depends(_viewer_plus),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    sql = text(f"""
        SELECT
            provider,
            model,
            COUNT(*) AS requests,
            SUM(total_tokens) AS total_tokens,
            SUM(cost_usd) AS total_cost_usd,
            AVG(latency_ms) AS avg_latency_ms,
            SUM(CASE WHEN status = 'allowed' THEN 1 ELSE 0 END) AS allowed,
            SUM(CASE WHEN status IN ('blocked', 'fallback') THEN 1 ELSE 0 END) AS blocked
        FROM token_usage
        WHERE created_at >= NOW() - INTERVAL '{days} days'
        GROUP BY provider, model
        ORDER BY total_cost_usd DESC
    """)
    try:
        result = await db.execute(sql)
        rows = result.fetchall()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Provider breakdown query failed: %s", exc)
        return {"error": str(exc), "data": []}

    return {
        "period_days": days,
        "data": [
            {
                "provider": r.provider,
                "model": r.model,
                "requests": r.requests,
                "total_tokens": r.total_tokens or 0,
                "total_cost_usd": round(float(r.total_cost_usd or 0), 6),
                "avg_latency_ms": round(float(r.avg_latency_ms or 0), 1),
                "allowed": r.allowed or 0,
                "blocked": r.blocked or 0,
            }
            for r in rows
        ],
    }


@router.get(
    "/rate-limits",
    summary="Rate limit hit summary",
    description="Current rate limit stats from Redis (top users/keys near their limit).",
)
async def rate_limit_stats(
    _: User = Depends(_viewer_plus),
) -> Dict[str, Any]:
    from app.services.redis_client import get_redis
    redis = get_redis()
    if redis is None:
        return {"available": False, "message": "Redis not connected."}

    try:
        # Get all rate limit keys
        keys = await redis.keys("rl:*:min")  # type: ignore
        stats = []
        for key in keys[:50]:  # cap at 50
            count = await redis.zcard(key)  # type: ignore
            identifier = key.split(":")[1] if len(key.split(":")) > 1 else "unknown"
            stats.append({"identifier": identifier, "requests_last_minute": count})
        stats.sort(key=lambda x: x["requests_last_minute"], reverse=True)
        return {"available": True, "rate_limit_stats": stats}
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "error": str(exc)}
