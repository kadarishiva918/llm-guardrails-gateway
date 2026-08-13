"""
Request Tracing Middleware.

For every HTTP request:
  1. Generates or propagates a Request-ID (UUID).
  2. Adds X-Request-ID response header.
  3. Emits a structured JSON log line after the response with:
       - request_id, method, path, status_code, latency_ms, user_agent.
  4. Records Prometheus request_latency_seconds histogram.

This middleware runs at the ASGI level so it covers all routes including
the health check, metrics, and auth endpoints.
"""
from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)


class RequestTracingMiddleware(BaseHTTPMiddleware):
    """
    Adds request tracing, structured logging, and latency metrics
    to every HTTP request.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # ── 1. Assign request ID ──────────────────────────────────────────────
        request_id = (
            request.headers.get("X-Request-ID")
            or str(uuid.uuid4())
        )
        request.state.request_id = request_id

        # ── 2. Time the request ───────────────────────────────────────────────
        start = time.monotonic()
        response: Response = await call_next(request)
        latency_ms = int((time.monotonic() - start) * 1000)
        latency_sec = latency_ms / 1000.0

        # ── 3. Add response header ────────────────────────────────────────────
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Latency-Ms"] = str(latency_ms)

        # ── 4. Structured log ─────────────────────────────────────────────────
        logger.info(
            "HTTP request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
                "user_agent": request.headers.get("user-agent", ""),
                "client_ip": _get_client_ip(request),
            },
        )

        # ── 5. Prometheus latency histogram ───────────────────────────────────
        try:
            from app.observability.metrics import observe_request_latency, is_available
            if is_available():
                status_bucket = (
                    "2xx" if response.status_code < 300
                    else "4xx" if response.status_code < 500
                    else "5xx"
                )
                observe_request_latency(status_bucket, latency_sec)
        except Exception:  # noqa: BLE001
            pass

        return response


def _get_client_ip(request: Request) -> str:
    """Extract real client IP, respecting X-Forwarded-For (behind proxy)."""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"
