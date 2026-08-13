"""
app.llm_client — Backward-compatibility shim.

All logic has moved to the ``app.llm`` package.
This module re-exports everything so existing imports keep working:

    from app.llm_client import call_llm, LLMError   # still works

Do NOT add new code here — use ``app.llm`` directly.
"""
# Re-export the public API from the new package
from app.llm.errors import (  # noqa: F401
    LLMError,
    LLMRateLimitError,
    LLMRequestError,
    LLMServerError,
)
from app.llm.router import call_llm  # noqa: F401

__all__ = [
    "call_llm",
    "LLMError",
    "LLMRateLimitError",
    "LLMServerError",
    "LLMRequestError",
]
