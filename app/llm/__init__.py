"""
app.llm — Provider-agnostic LLM abstraction layer.

Public API:
    call_llm(prompt, extra_instructions, provider, model) -> str
    LLMError, LLMRateLimitError, LLMServerError, LLMRequestError

Backward-compatible with the old ``app.llm_client`` module:
    from app.llm_client import call_llm, LLMError   # still works
"""
from app.llm.errors import LLMError, LLMRateLimitError, LLMRequestError, LLMServerError
from app.llm.router import call_llm

__all__ = [
    "call_llm",
    "LLMError",
    "LLMRateLimitError",
    "LLMServerError",
    "LLMRequestError",
]
