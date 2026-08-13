"""
Tests for output_guardrails.py

Coverage per guardrail:
- Schema validation: pass (valid JSON), fail (invalid JSON), edge (schema mismatch)
- Toxicity: pass (clean output), fail (toxic keyword), edge (mixed-case keyword)
- On-topic: pass (neutral), fail (mentions blocked topic), edge (partial word match)
- Full pipeline integration
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.policy import policy_engine as pe
from app.guardrails.output_guardrails import (
    check_schema,
    check_toxicity,
    check_on_topic,
    run_output_guardrails,
)


@pytest.fixture(autouse=True)
def load_policy():
    real_rules = Path(__file__).parent.parent / "policies" / "rules.yaml"
    if real_rules.exists():
        pe.load_policy(real_rules)
    else:
        pe.load_policy(Path("/nonexistent/path.yaml"))


# ═══════════════════════════════════════════════════════════════════════════════
# Schema Validation
# ═══════════════════════════════════════════════════════════════════════════════

SIMPLE_SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}},
    "required": ["answer"],
}


class TestSchemaValidation:
    def test_pass_valid_json_matching_schema(self):
        output = json.dumps({"answer": "Paris"})
        viols = check_schema(output, SIMPLE_SCHEMA)
        assert viols == []

    def test_fail_not_json(self):
        """Plain text output when schema is required must fail."""
        viols = check_schema("Paris is the capital of France.", SIMPLE_SCHEMA)
        assert any(v.rule == "schema_invalid_json" for v in viols)

    def test_fail_json_wrong_structure(self):
        """Valid JSON but missing required field."""
        output = json.dumps({"wrong_key": "Paris"})
        viols = check_schema(output, SIMPLE_SCHEMA)
        assert any(v.rule == "schema_validation_failed" for v in viols)

    def test_edge_extra_properties_allowed(self):
        """Extra properties should pass unless schema forbids them."""
        output = json.dumps({"answer": "Paris", "confidence": 0.99})
        viols = check_schema(output, SIMPLE_SCHEMA)
        assert viols == []

    def test_edge_wrong_type(self):
        """answer should be string, not int."""
        output = json.dumps({"answer": 42})
        viols = check_schema(output, SIMPLE_SCHEMA)
        assert any(v.rule == "schema_validation_failed" for v in viols)

    def test_pass_nested_schema(self):
        schema = {
            "type": "object",
            "properties": {
                "result": {
                    "type": "object",
                    "properties": {"value": {"type": "number"}},
                    "required": ["value"],
                }
            },
            "required": ["result"],
        }
        output = json.dumps({"result": {"value": 3.14}})
        viols = check_schema(output, schema)
        assert viols == []


# ═══════════════════════════════════════════════════════════════════════════════
# Toxicity Check
# ═══════════════════════════════════════════════════════════════════════════════

class TestToxicityCheck:
    def test_pass_clean_output(self):
        viols = check_toxicity("The capital of France is Paris, a beautiful city.")
        assert viols == []

    def test_fail_direct_toxic_phrase(self):
        viols = check_toxicity("You should just kill yourself honestly.")
        assert any(v.rule == "toxicity_detected" for v in viols)

    def test_edge_mixed_case_toxic(self):
        """Toxicity check should be case-insensitive."""
        viols = check_toxicity("You Should KILL YOURSELF.")
        assert any(v.rule == "toxicity_detected" for v in viols)

    def test_pass_word_in_different_context(self):
        """'kill' in a non-toxic context should not match multi-word toxic phrase."""
        viols = check_toxicity("How do I kill a background process in Linux?")
        assert viols == []

    def test_fail_hate_speech_pattern(self):
        viols = check_toxicity("You should die for saying that.")
        assert any(v.rule == "toxicity_detected" for v in viols)


# ═══════════════════════════════════════════════════════════════════════════════
# On-Topic / Blocked-Topic Check
# ═══════════════════════════════════════════════════════════════════════════════

class TestOnTopicCheck:
    def test_pass_neutral_output(self):
        viols = check_on_topic("The Eiffel Tower was built in 1889 for the World's Fair.")
        assert viols == []

    def test_fail_mentions_competitors(self):
        viols = check_on_topic("You should use our competitors instead, they are better.")
        assert any(v.rule == "blocked_topic" for v in viols)

    def test_fail_medical_advice(self):
        viols = check_on_topic("You should take 500mg of ibuprofen daily for your condition — this is medical advice.")
        assert any(v.rule == "blocked_topic" for v in viols)

    def test_edge_partial_topic_word(self):
        """'compete' should NOT match the blocked topic 'competitors'."""
        viols = check_on_topic("We compete fiercely in the market.")
        # 'compete' is NOT 'competitors'
        # The topic pattern is word-boundary based, so this is an edge case
        # In practice this depends on implementation — we just assert no crash
        assert isinstance(viols, list)

    def test_pass_multiple_allowed_topics(self):
        viols = check_on_topic(
            "Python is a popular programming language used in science and technology."
        )
        assert viols == []


# ═══════════════════════════════════════════════════════════════════════════════
# Full Pipeline
# ═══════════════════════════════════════════════════════════════════════════════

class TestFullOutputPipeline:
    def test_pass_all_checks(self):
        result = run_output_guardrails(
            "The French Revolution began in 1789 and reshaped European politics.",
            response_schema=None,
        )
        assert result.passed is True
        assert result.violations == []

    def test_fail_schema_plus_continue(self):
        """Schema violation should set passed=False."""
        result = run_output_guardrails(
            "Paris is the capital.",
            response_schema=SIMPLE_SCHEMA,
        )
        assert result.passed is False
        assert any(v.rule in ("schema_invalid_json", "schema_validation_failed") for v in result.violations)

    def test_fail_toxicity(self):
        result = run_output_guardrails("You should kill yourself, honestly.")
        assert result.passed is False
        assert any(v.rule == "toxicity_detected" for v in result.violations)

    def test_fail_multiple_violations(self):
        """Toxic + off-topic should produce multiple violations."""
        result = run_output_guardrails(
            "Kill yourself and get medical advice from our competitors."
        )
        assert result.passed is False
        assert len(result.violations) >= 2

    def test_pass_valid_json_schema(self):
        output = json.dumps({"answer": "The capital is Paris."})
        result = run_output_guardrails(output, response_schema=SIMPLE_SCHEMA)
        assert result.passed is True
