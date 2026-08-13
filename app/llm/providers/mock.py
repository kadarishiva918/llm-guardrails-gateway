"""
Mock provider — echo-based deterministic responses for testing.

No API key required. Returns a predictable response that still exercises
all guardrail and pipeline logic.
"""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


async def call_mock(prompt: str, *, model: str = "mock", **_: Any) -> str:
    """Return a deterministic echo useful for local testing."""
    logger.debug("Mock provider called | model=%s", model)
    return f"[MOCK RESPONSE] You asked: {prompt}"
