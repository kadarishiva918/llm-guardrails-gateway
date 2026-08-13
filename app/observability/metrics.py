"""
Prometheus metrics for the LLM Guardrails Gateway.

Metrics exposed at GET /metrics (Prometheus text format):

  llm_gateway_requests_total{status, provider, policy_slug}
    — Counter: total requests processed, labelled by outcome.

  llm_gateway_requests_blocked_total{stage, rule}
    — Counter: total requests blocked by guardrails.

  llm_gateway_llm_latency_seconds{provider, model}
    — Histogram: LLM call latency (excludes guardrail overhead).

  llm_gateway_request_latency_seconds{status}
    — Histogram: end-to-end gateway request latency.

  llm_gateway_tokens_total{provider, model, type}
    — Counter: tokens used (type = "prompt" | "completion").

  llm_gateway_cost_usd_total{provider, model}
    — Counter: estimated cost in USD.

  llm_gateway_rate_limit_hits_total{identifier_type}
    — Counter: rate limit rejections.

Usage in code:
    from app.observability.metrics import (
        record_request, record_block, record_llm_call,
        record_tokens, record_rate_limit_hit,
    )
"""
from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ── Metric definitions ────────────────────────────────────────────────────────

try:
    from prometheus_client import Counter, Histogram, Gauge, REGISTRY  # type: ignore

    REQUESTS_TOTAL = Counter(
        "llm_gateway_requests_total",
        "Total requests processed by the gateway",
        ["status", "provider", "policy_slug"],
    )

    REQUESTS_BLOCKED = Counter(
        "llm_gateway_requests_blocked_total",
        "Requests blocked by guardrails",
        ["stage", "rule"],
    )

    LLM_LATENCY = Histogram(
        "llm_gateway_llm_latency_seconds",
        "LLM provider call latency in seconds",
        ["provider", "model"],
        buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0],
    )

    REQUEST_LATENCY = Histogram(
        "llm_gateway_request_latency_seconds",
        "End-to-end gateway request latency in seconds",
        ["status"],
        buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 15.0, 30.0],
    )

    TOKENS_TOTAL = Counter(
        "llm_gateway_tokens_total",
        "Total LLM tokens used",
        ["provider", "model", "type"],
    )

    COST_USD_TOTAL = Counter(
        "llm_gateway_cost_usd_total",
        "Estimated LLM cost in USD",
        ["provider", "model"],
    )

    RATE_LIMIT_HITS = Counter(
        "llm_gateway_rate_limit_hits_total",
        "Rate limit rejections",
        ["identifier_type"],
    )

    _PROMETHEUS_AVAILABLE = True
    logger.info("Prometheus metrics initialized.")

except ImportError:
    _PROMETHEUS_AVAILABLE = False
    logger.warning("prometheus_client not installed — /metrics endpoint unavailable.")


# ── Helper functions ──────────────────────────────────────────────────────────

def record_request(
    status: str,
    provider: str = "unknown",
    policy_slug: str = "default",
) -> None:
    if _PROMETHEUS_AVAILABLE:
        REQUESTS_TOTAL.labels(
            status=status,
            provider=provider,
            policy_slug=policy_slug,
        ).inc()


def record_block(stage: str, rule: str) -> None:
    if _PROMETHEUS_AVAILABLE:
        REQUESTS_BLOCKED.labels(stage=stage, rule=rule).inc()


def observe_llm_latency(provider: str, model: str, latency_seconds: float) -> None:
    if _PROMETHEUS_AVAILABLE:
        LLM_LATENCY.labels(provider=provider, model=model).observe(latency_seconds)


def observe_request_latency(status: str, latency_seconds: float) -> None:
    if _PROMETHEUS_AVAILABLE:
        REQUEST_LATENCY.labels(status=status).observe(latency_seconds)


def record_tokens(
    provider: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> None:
    if _PROMETHEUS_AVAILABLE:
        TOKENS_TOTAL.labels(provider=provider, model=model, type="prompt").inc(prompt_tokens)
        TOKENS_TOTAL.labels(provider=provider, model=model, type="completion").inc(completion_tokens)


def record_cost(provider: str, model: str, cost_usd: float) -> None:
    if _PROMETHEUS_AVAILABLE:
        COST_USD_TOTAL.labels(provider=provider, model=model).inc(cost_usd)


def record_rate_limit_hit(identifier_type: str = "user") -> None:
    if _PROMETHEUS_AVAILABLE:
        RATE_LIMIT_HITS.labels(identifier_type=identifier_type).inc()


def is_available() -> bool:
    return _PROMETHEUS_AVAILABLE
