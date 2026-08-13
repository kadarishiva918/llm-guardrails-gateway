"""
OpenTelemetry tracing setup.

Instruments FastAPI automatically via FastAPIInstrumentor.
Exports traces via OTLP gRPC to OTEL_EXPORTER_OTLP_ENDPOINT (default: localhost:4317).

Set OTEL_ENABLED=true in .env to activate.
When disabled (default), this is a no-op so no imports fail.

Usage:
    from app.observability.tracing import setup_tracing, get_tracer
    setup_tracing(app)   # called in lifespan
    tracer = get_tracer()
"""
from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)

_tracer = None


def setup_tracing(app: Any) -> None:
    """
    Initialize OpenTelemetry tracing and instrument FastAPI.
    Called once during application startup.
    """
    global _tracer
    from app.config import get_settings
    settings = get_settings()

    if not settings.otel_enabled:
        logger.info("OpenTelemetry tracing disabled (OTEL_ENABLED=false).")
        return

    try:
        from opentelemetry import trace  # type: ignore
        from opentelemetry.sdk.trace import TracerProvider  # type: ignore
        from opentelemetry.sdk.trace.export import BatchSpanProcessor  # type: ignore
        from opentelemetry.sdk.resources import Resource, SERVICE_NAME  # type: ignore
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (  # type: ignore
            OTLPSpanExporter,
        )
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor  # type: ignore

        resource = Resource.create({SERVICE_NAME: settings.otel_service_name})
        provider = TracerProvider(resource=resource)

        exporter = OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint)
        processor = BatchSpanProcessor(exporter)
        provider.add_span_processor(processor)

        trace.set_tracer_provider(provider)
        _tracer = trace.get_tracer(settings.otel_service_name)

        FastAPIInstrumentor.instrument_app(app)

        logger.info(
            "OpenTelemetry tracing enabled | service=%s | endpoint=%s",
            settings.otel_service_name,
            settings.otel_exporter_otlp_endpoint,
        )

    except ImportError as exc:
        logger.warning(
            "OpenTelemetry packages not installed (%s). Tracing disabled.", exc
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to initialize OpenTelemetry tracing: %s", exc)


def get_tracer():
    """Return the global tracer, or None if tracing is not configured."""
    return _tracer


def create_span(name: str, attributes: Optional[dict] = None):
    """
    Context manager that creates a child span if tracing is active,
    otherwise is a no-op.

    Usage::
        with create_span("guardrail.input", {"rule_count": 5}) as span:
            ...
    """
    if _tracer is None:
        from contextlib import nullcontext
        return nullcontext()

    span = _tracer.start_as_current_span(name)
    if attributes:
        # attributes must be set after entering the context
        return _SpanWithAttributes(span, attributes)
    return span


class _SpanWithAttributes:
    """Thin wrapper to set attributes on span entry."""
    def __init__(self, span_cm, attributes: dict):
        self._span_cm = span_cm
        self._attrs = attributes
        self._span = None

    def __enter__(self):
        self._span = self._span_cm.__enter__()
        if self._span and self._attrs:
            for k, v in self._attrs.items():
                self._span.set_attribute(k, v)
        return self._span

    def __exit__(self, *args):
        return self._span_cm.__exit__(*args)
