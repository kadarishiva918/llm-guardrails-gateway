"""
Gateway Route — POST /v1/chat

Full pipeline:
  0. Rate limit check (Redis sliding window)         → 429 if exceeded
  1. Load policy from DB or default                  → named or default YAML
  2. Input guardrails (jailbreak + PII)              → block/redact
  3. Call LLM (provider from policy or request)      → retry/fallback chain
  4. Output guardrails (schema + toxicity + topic)   → retry once
  5. Record to DB: ViolationLog + TokenUsage         → background tasks
  6. Emit Prometheus metrics                         → counters/histograms

All provider errors return clean fallback — raw SDK errors never reach client.
"""
from __future__ import annotations

import json
import logging
import time
import uuid as _uuid
from typing import Any, Dict, Optional

import yaml
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import audit_store
from app.auth.dependencies import get_current_user, optional_user
from app.db.base import get_db
from app.db.models import APIKey, Policy, TokenUsage, User, ViolationLog
from app.guardrails.input_guardrails import run_input_guardrails
from app.guardrails.output_guardrails import run_output_guardrails
from app.llm.errors import LLMError, LLMRateLimitError
from app.llm.router import call_llm
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    RecentViolationsResponse,
    Violation,
)
from app.policy import policy_engine as pe
from app.services.rate_limiter import check_rate_limit
from app.services.cost_tracker import estimate_tokens, estimate_cost, record_usage

logger = logging.getLogger(__name__)
router = APIRouter(tags=["gateway"])


# ── Policy cache helper ───────────────────────────────────────────────────────

async def _load_policy_yaml(slug: Optional[str], db: AsyncSession) -> Dict[str, Any]:
    """
    Load policy YAML from DB by slug, or fall back to the in-memory default.
    Caches in Redis for 60 s if available.
    """
    if not slug:
        return pe.get_policy()

    # Try Redis cache first
    from app.services.redis_client import get_redis
    redis = get_redis()
    cache_key = f"policy_yaml:{slug}"
    if redis:
        try:
            cached = await redis.get(cache_key)  # type: ignore
            if cached:
                return yaml.safe_load(cached) or pe.get_policy()
        except Exception:  # noqa: BLE001
            pass

    # Load from DB
    result = await db.execute(
        select(Policy).where(Policy.slug == slug, Policy.is_active == True)
    )
    policy = result.scalar_one_or_none()
    if policy is None:
        logger.warning("Policy slug '%s' not found in DB, using default.", slug)
        return pe.get_policy()

    parsed = yaml.safe_load(policy.yaml_content) or {}
    defaults = pe.get_policy()
    defaults.update(parsed)
    result_policy = defaults

    # Cache in Redis for 60 s
    if redis:
        try:
            await redis.setex(cache_key, 60, policy.yaml_content)  # type: ignore
        except Exception:  # noqa: BLE001
            pass

    return result_policy


# ── Background DB write helpers ───────────────────────────────────────────────

async def _write_violation_to_db(
    *,
    request_id: str,
    user: Optional[User],
    user_identifier: Optional[str],
    policy: Optional[Policy],
    violations: list,
    stage: str,
    status_str: str,
    prompt: str,
    provider: Optional[str],
    model: Optional[str],
    latency_ms: Optional[int],
) -> None:
    from app.db.base import get_session_factory
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            vlog = ViolationLog(
                request_id=request_id,
                user_id=user.id if user else None,
                user_identifier=user_identifier or (user.username if user else "anonymous"),
                policy_id=policy.id if policy else None,
                policy_slug=policy.slug if policy else None,
                stage=stage,
                status=status_str,
                violations_json=[
                    {"rule": v.rule, "detail": v.detail, "severity": v.severity}
                    for v in violations
                ],
                prompt_snippet=prompt[:200],
                provider=provider,
                model=model,
                latency_ms=latency_ms,
            )
            session.add(vlog)
            await session.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to write violation log to DB: %s", exc)


async def _write_token_usage_to_db(
    *,
    request_id: str,
    user: Optional[User],
    policy: Optional[Policy],
    provider: str,
    model: str,
    prompt_text: str,
    completion_text: str,
    status_str: str,
    latency_ms: Optional[int],
) -> None:
    from app.db.base import get_session_factory
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            await record_usage(
                request_id=request_id,
                user_id=str(user.id) if user else None,
                user_identifier=user.username if user else "anonymous",
                policy_id=str(policy.id) if policy else None,
                policy_slug=policy.slug if policy else None,
                provider=provider,
                model=model,
                prompt_text=prompt_text,
                completion_text=completion_text,
                status=status_str,
                latency_ms=latency_ms,
                db=session,
            )
            await session.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to write token usage to DB: %s", exc)


# ── Chat endpoint ─────────────────────────────────────────────────────────────

@router.post(
    "/v1/chat",
    response_model=ChatResponse,
    summary="Send a prompt through the guardrails gateway",
    description=(
        "Full pipeline: rate limiting → input guardrails → LLM call → "
        "output guardrails → audit logging → cost tracking.\n\n"
        "Specify ``policy_slug`` to use a named policy (e.g. per-department). "
        "Specify ``provider`` to override the default LLM provider for this request."
    ),
)
async def chat(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    current_user: Optional[User] = Depends(optional_user),
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    request_id = str(_uuid.uuid4())
    start_time = time.monotonic()
    all_violations: list[Violation] = []
    retry_count = 0
    used_provider = "unknown"
    used_model = "unknown"
    active_policy: Optional[Policy] = None

    # ── Step 0: Rate Limiting ─────────────────────────────────────────────────
    if current_user:
        from app.config import get_settings
        settings = get_settings()
        rpm = settings.rate_limit_default_rpm
        rpd = settings.rate_limit_default_rpd
        identifier = str(current_user.id)

        rl_result = await check_rate_limit(
            identifier,
            requests_per_minute=rpm,
            requests_per_day=rpd,
        )
        if not rl_result.allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error": "Rate limit exceeded.",
                    "retry_after_seconds": rl_result.retry_after_seconds,
                    "limit_per_minute": rl_result.limit_minute,
                    "limit_per_day": rl_result.limit_day,
                },
                headers={"Retry-After": str(int(rl_result.retry_after_seconds))},
            )

    # ── Step 0b: Load Policy ──────────────────────────────────────────────────
    policy_slug = getattr(request, "policy_slug", None)
    effective_policy = await _load_policy_yaml(policy_slug, db)

    # Load the DB Policy object (for FK in violation log)
    if policy_slug:
        result = await db.execute(
            select(Policy).where(Policy.slug == policy_slug, Policy.is_active == True)
        )
        active_policy = result.scalar_one_or_none()

    # Provider override from policy or request
    provider_override = (
        getattr(request, "provider", None)
        or (active_policy.provider_override if active_policy else None)
    )

    # ── Step 1: Input guardrails ──────────────────────────────────────────────
    # Temporarily override global policy for this request
    import threading
    _temp_policy = effective_policy

    # Use the effective policy for guardrails checks
    jailbreak_patterns = effective_policy.get("jailbreak_patterns", [])
    pii_config = effective_policy.get("pii_detection", {})
    max_guardrail_retries = int(effective_policy.get("max_retries", 1))
    fallback_msg = str(effective_policy.get(
        "fallback_message",
        "I'm sorry, I can't help with that request.",
    ))

    from app.guardrails.input_guardrails import check_jailbreak, check_and_redact_pii
    jb_violations = _check_jailbreak_with_patterns(request.prompt, jailbreak_patterns)
    if jb_violations:
        latency_ms = int((time.monotonic() - start_time) * 1000)
        audit_store.record_violation(
            user_id=request.user_id,
            prompt=request.prompt,
            violations=jb_violations,
            stage="input",
        )
        background_tasks.add_task(
            _write_violation_to_db,
            request_id=request_id,
            user=current_user,
            user_identifier=request.user_id,
            policy=active_policy,
            violations=jb_violations,
            stage="input",
            status_str="blocked",
            prompt=request.prompt,
            provider=None,
            model=None,
            latency_ms=latency_ms,
        )
        logger.warning(
            "Request BLOCKED at input | user=%s | request_id=%s",
            request.user_id, request_id,
        )
        return ChatResponse(
            status="blocked",
            output=fallback_msg,
            violations=jb_violations,
            retry_count=0,
        )

    cleaned_prompt, pii_violations = check_and_redact_pii(request.prompt)
    all_violations.extend(pii_violations)

    # ── Steps 2 & 3: LLM + Output guardrails ─────────────────────────────────
    extra_instructions: Optional[str] = None
    llm_output: str = ""
    output_result = None

    for attempt in range(max_guardrail_retries + 1):
        if attempt > 0:
            retry_count += 1
            extra_instructions = _build_retry_instructions(
                request.response_schema, output_result
            )

        try:
            llm_output = await call_llm(
                cleaned_prompt,
                extra_instructions,
                provider=provider_override or None,
            )
            # Determine actual provider/model used (approximation)
            from app.config import get_settings
            settings = get_settings()
            used_provider = provider_override or settings.llm_provider
            used_model = _get_default_model(used_provider, settings)
        except LLMRateLimitError as exc:
            latency_ms = int((time.monotonic() - start_time) * 1000)
            _log_provider_failure(exc, request.user_id, "rate_limit_exhausted")
            background_tasks.add_task(
                _write_token_usage_to_db,
                request_id=request_id,
                user=current_user,
                policy=active_policy,
                provider=exc.provider or "unknown",
                model=exc.model or "unknown",
                prompt_text=cleaned_prompt,
                completion_text="",
                status_str="rate_limited",
                latency_ms=latency_ms,
            )
            return _provider_fallback_response(all_violations, retry_count, "llm_rate_limit",
                                               "LLM quota exhausted. Try again later.", fallback_msg)
        except LLMError as exc:
            latency_ms = int((time.monotonic() - start_time) * 1000)
            _log_provider_failure(exc, request.user_id, "provider_error")
            background_tasks.add_task(
                _write_token_usage_to_db,
                request_id=request_id,
                user=current_user,
                policy=active_policy,
                provider=exc.provider or "unknown",
                model=exc.model or "unknown",
                prompt_text=cleaned_prompt,
                completion_text="",
                status_str="provider_error",
                latency_ms=latency_ms,
            )
            return _provider_fallback_response(all_violations, retry_count, "llm_provider_error",
                                               "LLM provider temporarily unavailable.", fallback_msg)

        output_result = run_output_guardrails(llm_output, request.response_schema)
        if output_result.passed:
            break

    # ── Step 4: Evaluate outcome ──────────────────────────────────────────────
    latency_ms = int((time.monotonic() - start_time) * 1000)

    if output_result and not output_result.passed:
        all_violations.extend(output_result.violations)
        audit_store.record_violation(
            user_id=request.user_id,
            prompt=request.prompt,
            violations=output_result.violations,
            stage="output",
        )
        background_tasks.add_task(
            _write_violation_to_db,
            request_id=request_id,
            user=current_user,
            user_identifier=request.user_id,
            policy=active_policy,
            violations=all_violations,
            stage="output",
            status_str="fallback",
            prompt=request.prompt,
            provider=used_provider,
            model=used_model,
            latency_ms=latency_ms,
        )
        background_tasks.add_task(
            _write_token_usage_to_db,
            request_id=request_id,
            user=current_user,
            policy=active_policy,
            provider=used_provider,
            model=used_model,
            prompt_text=cleaned_prompt,
            completion_text=llm_output,
            status_str="fallback",
            latency_ms=latency_ms,
        )
        return ChatResponse(
            status="fallback",
            output=fallback_msg,
            violations=all_violations,
            retry_count=retry_count,
        )

    # ── Success ───────────────────────────────────────────────────────────────
    background_tasks.add_task(
        _write_token_usage_to_db,
        request_id=request_id,
        user=current_user,
        policy=active_policy,
        provider=used_provider,
        model=used_model,
        prompt_text=cleaned_prompt,
        completion_text=llm_output,
        status_str="allowed",
        latency_ms=latency_ms,
    )

    if pii_violations:
        background_tasks.add_task(
            _write_violation_to_db,
            request_id=request_id,
            user=current_user,
            user_identifier=request.user_id,
            policy=active_policy,
            violations=pii_violations,
            stage="input",
            status_str="allowed",
            prompt=request.prompt,
            provider=used_provider,
            model=used_model,
            latency_ms=latency_ms,
        )

    logger.info(
        "Request ALLOWED | user=%s | request_id=%s | provider=%s | retries=%d | "
        "latency_ms=%d | pii=%s",
        request.user_id, request_id, used_provider, retry_count, latency_ms,
        bool(pii_violations),
    )

    final_output = _try_parse_json(llm_output)
    return ChatResponse(
        status="allowed",
        output=final_output,
        violations=all_violations,
        retry_count=retry_count,
    )


# ── Violations endpoint (now DB-backed) ───────────────────────────────────────

@router.get(
    "/v1/violations",
    summary="Retrieve guardrail violations (DB-backed)",
    description=(
        "Returns paginated violation records from PostgreSQL. "
        "Supports filtering by stage, status, policy_slug, and user."
    ),
    tags=["gateway"],
)
async def get_violations(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    stage: Optional[str] = Query(None, description="'input' or 'output'"),
    status_filter: Optional[str] = Query(None, alias="status", description="'blocked'|'fallback'|'allowed'"),
    policy_slug: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(ViolationLog)
    if stage:
        q = q.where(ViolationLog.stage == stage)
    if status_filter:
        q = q.where(ViolationLog.status == status_filter)
    if policy_slug:
        q = q.where(ViolationLog.policy_slug == policy_slug)
    # Non-admins can only see their own violations
    if current_user.role == "viewer":
        q = q.where(ViolationLog.user_id == current_user.id)
    q = q.order_by(ViolationLog.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(q)
    rows = result.scalars().all()

    total_q = select(func.count()).select_from(ViolationLog)
    total_result = await db.execute(total_q)
    total = total_result.scalar_one()

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "records": [
            {
                "id": str(r.id),
                "request_id": r.request_id,
                "user_identifier": r.user_identifier,
                "policy_slug": r.policy_slug,
                "stage": r.stage,
                "status": r.status,
                "violations": r.violations_json,
                "prompt_snippet": r.prompt_snippet,
                "provider": r.provider,
                "model": r.model,
                "latency_ms": r.latency_ms,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.get(
    "/v1/violations/recent",
    response_model=RecentViolationsResponse,
    summary="Recent violations (in-memory, fast)",
    description="Returns last N records from the in-memory audit store. Fast but not persistent.",
    tags=["gateway"],
)
async def recent_violations(
    n: int = Query(default=20, ge=1, le=200),
) -> RecentViolationsResponse:
    records = audit_store.get_recent(n)
    return RecentViolationsResponse(total=len(records), records=records)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _check_jailbreak_with_patterns(prompt: str, patterns: list) -> list:
    """Check jailbreak patterns from the effective (potentially DB) policy."""
    import re
    violations = []
    for raw_pattern in patterns:
        try:
            if re.search(raw_pattern, prompt, re.IGNORECASE):
                violations.append(Violation(
                    rule="jailbreak_detected",
                    detail=f"Prompt matches jailbreak pattern: {raw_pattern!r}",
                    severity="high",
                ))
        except re.error as exc:
            logger.warning("Invalid jailbreak regex %r: %s", raw_pattern, exc)
    return violations


def _get_default_model(provider: str, settings) -> str:
    mapping = {
        "gemini": settings.gemini_model,
        "openai": settings.openai_model,
        "anthropic": settings.anthropic_model,
        "ollama": settings.ollama_model,
        "mock": "mock",
    }
    return mapping.get(provider.lower(), "unknown")


def _log_provider_failure(exc: LLMError, user_id: Optional[str], event: str) -> None:
    logger.error(
        "LLM provider failure | event=%s | user=%s | provider=%s | model=%s "
        "| status=%d | msg=%s",
        event, user_id, exc.provider, exc.model, exc.status_code, str(exc),
        extra={"raw_provider_error": exc.raw[:500]},
    )


def _provider_fallback_response(
    all_violations: list,
    retry_count: int,
    reason: str,
    detail: str,
    fallback_msg: str,
) -> ChatResponse:
    return ChatResponse(
        status="fallback",
        output=fallback_msg,
        violations=all_violations + [Violation(rule=reason, detail=detail, severity="high")],
        retry_count=retry_count,
    )


def _build_retry_instructions(
    response_schema: Optional[dict],
    output_result,
) -> str:
    parts = []
    if output_result:
        schema_rules = [v for v in output_result.violations if "schema" in v.rule]
        topic_rules = [v for v in output_result.violations if v.rule == "blocked_topic"]
        tox_rules = [v for v in output_result.violations if v.rule == "toxicity_detected"]
        if schema_rules and response_schema:
            parts.append(
                f"IMPORTANT: Respond ONLY with valid JSON:\n{json.dumps(response_schema, indent=2)}"
            )
        if topic_rules:
            blocked = [v.detail.split("'")[1] for v in topic_rules if "'" in v.detail]
            parts.append(f"IMPORTANT: Do NOT mention: {', '.join(blocked)}.")
        if tox_rules:
            parts.append("IMPORTANT: Be polite, professional, and non-toxic.")
    return "\n".join(parts) or "Please provide a clear, safe, and on-topic response."


def _try_parse_json(text: str):
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return text
