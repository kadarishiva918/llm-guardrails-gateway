"""
Pydantic schemas for every request and response in the gateway.
Field descriptions and json_schema_extra power the Swagger UI examples.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ── Inbound ───────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    """Request body sent by the client to POST /v1/chat."""

    prompt: str = Field(
        ...,
        min_length=1,
        description="The user's natural-language prompt sent to the LLM.",
        examples=["What is the capital of France?"],
    )
    user_id: Optional[str] = Field(
        None,
        description="Opaque caller identifier used for audit logging.",
        examples=["user-42"],
    )
    response_schema: Optional[Dict[str, Any]] = Field(
        None,
        description=(
            "Optional JSON Schema the LLM output must conform to. "
            "If provided, output guardrails will validate against it."
        ),
        examples=[{"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}],
    )
    policy_slug: Optional[str] = Field(
        None,
        description=(
            "Named policy slug to apply for this request (e.g. 'finance', 'hr'). "
            "If omitted, the default policy is used."
        ),
        examples=["finance-dept"],
    )
    provider: Optional[str] = Field(
        None,
        description=(
            "Override the LLM provider for this request: "
            "'gemini' | 'openai' | 'anthropic' | 'ollama' | 'mock'. "
            "If omitted, uses LLM_PROVIDER from config."
        ),
        examples=["anthropic"],
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "prompt": "Summarise the French Revolution in two sentences.",
                    "user_id": "user-42",
                    "policy_slug": None,
                    "provider": None,
                    "response_schema": None,
                }
            ]
        }
    }


# ── Outbound ──────────────────────────────────────────────────────────────────

class Violation(BaseModel):
    """A single rule violation discovered by the guardrails."""

    rule: str = Field(..., description="Machine-readable rule identifier.")
    detail: str = Field(..., description="Human-readable explanation of the violation.")
    severity: str = Field("high", description="Severity level: 'low' | 'medium' | 'high'.")


class ChatResponse(BaseModel):
    """Response returned by POST /v1/chat."""

    status: str = Field(
        ...,
        description="Overall decision: 'allowed' | 'blocked' | 'fallback'.",
        examples=["allowed"],
    )
    output: Optional[Any] = Field(
        None,
        description="The (possibly redacted or fallback) response from the LLM.",
    )
    violations: List[Violation] = Field(
        default_factory=list,
        description="List of guardrail rules that were triggered during this request.",
    )
    retry_count: int = Field(
        0,
        description="Number of times the LLM was retried due to output validation failures.",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "status": "allowed",
                    "output": "The capital of France is Paris.",
                    "violations": [],
                    "retry_count": 0,
                }
            ]
        }
    }


# ── Violations Audit ──────────────────────────────────────────────────────────

class ViolationRecord(BaseModel):
    """A timestamped violation record stored in the audit log."""

    timestamp: str
    user_id: Optional[str]
    prompt_snippet: str = Field(description="First 80 characters of the offending prompt.")
    violations: List[Violation]
    stage: str = Field(description="'input' | 'output'")


class RecentViolationsResponse(BaseModel):
    total: int
    records: List[ViolationRecord]


# ── Admin ─────────────────────────────────────────────────────────────────────

class PolicyReloadResponse(BaseModel):
    success: bool
    message: str
