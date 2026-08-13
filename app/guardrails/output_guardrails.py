"""
Output Guardrails — run AFTER the LLM responds, BEFORE returning to the client.

Checks performed (all configurable via rules.yaml):
1. Schema validation  — validates LLM JSON output against caller-supplied JSON Schema.
2. Toxicity check     — heuristic keyword/regex scan; swappable for a real classifier.
3. On-topic check     — ensures output doesn't discuss blocked_topics from policy.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import jsonschema

from app.models.schemas import Violation
from app.policy import policy_engine as pe

logger = logging.getLogger(__name__)


@dataclass
class OutputGuardrailResult:
    passed: bool
    violations: List[Violation] = field(default_factory=list)


# ── 1. Schema validation ──────────────────────────────────────────────────────

def check_schema(output: str, schema: Dict[str, Any]) -> List[Violation]:
    """
    Validate *output* (raw LLM string) as JSON conforming to *schema*.

    Returns a list of Violation objects (empty → passed).
    """
    violations: List[Violation] = []

    # Try to parse as JSON first
    try:
        parsed = json.loads(output)
    except json.JSONDecodeError as exc:
        violations.append(
            Violation(
                rule="schema_invalid_json",
                detail=f"LLM output is not valid JSON: {exc}",
                severity="high",
            )
        )
        return violations  # Cannot validate schema if not JSON

    # Validate against caller-supplied JSON Schema
    try:
        jsonschema.validate(instance=parsed, schema=schema)
    except jsonschema.ValidationError as exc:
        violations.append(
            Violation(
                rule="schema_validation_failed",
                detail=f"Output does not match required schema: {exc.message}",
                severity="high",
            )
        )
    return violations


# ── 2. Toxicity / content check ───────────────────────────────────────────────

def check_toxicity(output: str) -> List[Violation]:
    """
    Heuristic toxicity check using keyword/regex patterns from policy.

    Designed to be dropped-in replaced with a real moderation API later;
    just swap this function's implementation without touching callers.
    """
    violations: List[Violation] = []
    for pattern in pe.toxicity_keywords():
        try:
            if re.search(pattern, output, re.IGNORECASE):
                violations.append(
                    Violation(
                        rule="toxicity_detected",
                        detail=f"Output matched toxic pattern: {pattern!r}",
                        severity="high",
                    )
                )
        except re.error as exc:
            logger.warning("Invalid toxicity regex %r: %s", pattern, exc)
    return violations


# ── 3. On-topic / blocked-topic check ────────────────────────────────────────

def check_on_topic(output: str) -> List[Violation]:
    """
    Check whether the output discusses any blocked topics from policy.

    Pattern-matches each blocked topic as a word-boundary regex
    against the lowercased output text.
    """
    violations: List[Violation] = []
    output_lower = output.lower()
    for topic in pe.blocked_topics():
        # Build a flexible pattern: "medical advice" → "medical.?advice"
        topic_pattern = r"\b" + re.escape(topic).replace(r"\_", r"[\s_]").replace(r"\-", r"[\s\-]") + r"\b"
        topic_pattern = topic.replace("_", r"[\s_]")  # simpler human-readable form
        if re.search(topic_pattern, output_lower, re.IGNORECASE):
            violations.append(
                Violation(
                    rule="blocked_topic",
                    detail=f"Output discusses blocked topic: '{topic}'",
                    severity="medium",
                )
            )
    return violations


# ── Main entry point ──────────────────────────────────────────────────────────

def run_output_guardrails(
    output: str,
    response_schema: Optional[Dict[str, Any]] = None,
) -> OutputGuardrailResult:
    """
    Run all output guardrails against the LLM *output*.

    Args:
        output: Raw string returned by the LLM.
        response_schema: Optional JSON Schema provided by the caller.

    Returns:
        :class:`OutputGuardrailResult` with ``passed`` and accumulated violations.
    """
    violations: List[Violation] = []

    # 1. Schema validation
    if response_schema:
        schema_viols = check_schema(output, response_schema)
        violations.extend(schema_viols)

    # 2. Toxicity check
    tox_viols = check_toxicity(output)
    violations.extend(tox_viols)

    # 3. On-topic check
    topic_viols = check_on_topic(output)
    violations.extend(topic_viols)

    if violations:
        logger.warning(
            "Output guardrails failed (%d violation(s)): %s",
            len(violations),
            [v.rule for v in violations],
        )

    return OutputGuardrailResult(passed=len(violations) == 0, violations=violations)
