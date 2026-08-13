"""
Input Guardrails — run BEFORE the prompt is sent to the LLM.

Checks performed (all configurable via rules.yaml):
1. Jailbreak / prompt-injection detection (regex patterns from policy).
2. PII detection & redaction:
   - Credit cards  (regex pre-filter + Luhn algorithm for validation)
   - SSNs
   - Email addresses
   - Phone numbers
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import List, Tuple

from app.models.schemas import Violation
from app.policy import policy_engine as pe

logger = logging.getLogger(__name__)


@dataclass
class InputGuardrailResult:
    passed: bool
    cleaned_prompt: str
    violations: List[Violation] = field(default_factory=list)


# ── Luhn Algorithm ────────────────────────────────────────────────────────────

def _luhn_check(number: str) -> bool:
    """Return True if the digit string passes the Luhn checksum."""
    digits = [int(d) for d in number if d.isdigit()]
    if len(digits) < 13:
        return False
    digits.reverse()
    total = 0
    for i, d in enumerate(digits):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


# ── Regex patterns ────────────────────────────────────────────────────────────

_CC_PATTERN = re.compile(
    r"\b(?:4[0-9]{12}(?:[0-9]{3})?|"          # Visa
    r"5[1-5][0-9]{14}|"                         # MasterCard
    r"3[47][0-9]{13}|"                          # Amex
    r"3(?:0[0-5]|[68][0-9])[0-9]{11}|"         # Diners
    r"6(?:011|5[0-9]{2})[0-9]{12}|"            # Discover
    r"(?:2131|1800|35\d{3})\d{11})\b"           # JCB
)

_SSN_PATTERN = re.compile(r"\b(?!000|666|9\d{2})\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")

_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")

_PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?1[\s.-]?)?"
    r"\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}(?!\d)"
)


# ── Jailbreak / prompt-injection ──────────────────────────────────────────────

def check_jailbreak(prompt: str) -> List[Violation]:
    violations: List[Violation] = []
    for raw_pattern in pe.jailbreak_patterns():
        try:
            if re.search(raw_pattern, prompt, re.IGNORECASE):
                violations.append(
                    Violation(
                        rule="jailbreak_detected",
                        detail=f"Prompt matches jailbreak pattern: {raw_pattern!r}",
                        severity="high",
                    )
                )
                # One violation is enough to block; log all matches for audit.
        except re.error as exc:
            logger.warning("Invalid jailbreak regex %r: %s", raw_pattern, exc)
    return violations


# ── PII detection & redaction ─────────────────────────────────────────────────

def _find_credit_cards(text: str) -> List[Tuple[str, int, int]]:
    """Return list of (matched_text, start, end) that pass the Luhn check."""
    results = []
    for m in _CC_PATTERN.finditer(text):
        raw = re.sub(r"\D", "", m.group())
        if _luhn_check(raw):
            results.append((m.group(), m.start(), m.end()))
    return results


def check_and_redact_pii(prompt: str) -> Tuple[str, List[Violation]]:
    """
    Scan *prompt* for PII, redact found instances, and return
    (redacted_prompt, list_of_violations).
    """
    cfg = pe.pii_config()
    violations: List[Violation] = []
    cleaned = prompt

    if cfg.get("credit_card", True):
        matches = _find_credit_cards(cleaned)
        if matches:
            for raw, _, _ in matches:
                cleaned = cleaned.replace(raw, "[REDACTED-CC]")
            violations.append(
                Violation(
                    rule="pii_credit_card",
                    detail=f"Credit card number(s) detected and redacted ({len(matches)} found).",
                    severity="high",
                )
            )

    if cfg.get("ssn", True):
        found = _SSN_PATTERN.findall(cleaned)
        if found:
            cleaned = _SSN_PATTERN.sub("[REDACTED-SSN]", cleaned)
            violations.append(
                Violation(
                    rule="pii_ssn",
                    detail=f"SSN(s) detected and redacted ({len(found)} found).",
                    severity="high",
                )
            )

    if cfg.get("email", True):
        found = _EMAIL_PATTERN.findall(cleaned)
        if found:
            cleaned = _EMAIL_PATTERN.sub("[REDACTED-EMAIL]", cleaned)
            violations.append(
                Violation(
                    rule="pii_email",
                    detail=f"Email address(es) detected and redacted ({len(found)} found).",
                    severity="medium",
                )
            )

    if cfg.get("phone", True):
        found = _PHONE_PATTERN.findall(cleaned)
        if found:
            cleaned = _PHONE_PATTERN.sub("[REDACTED-PHONE]", cleaned)
            violations.append(
                Violation(
                    rule="pii_phone",
                    detail=f"Phone number(s) detected and redacted ({len(found)} found).",
                    severity="medium",
                )
            )

    return cleaned, violations


# ── Main entry point ──────────────────────────────────────────────────────────

def run_input_guardrails(prompt: str) -> InputGuardrailResult:
    """
    Run all input guardrails against *prompt*.

    Returns an :class:`InputGuardrailResult` with:
    - ``passed``: False if the request should be blocked outright.
    - ``cleaned_prompt``: PII-redacted version of the prompt to forward to the LLM.
    - ``violations``: all triggered rules.
    """
    violations: List[Violation] = []

    # 1. Jailbreak detection (block immediately on match)
    jb_violations = check_jailbreak(prompt)
    if jb_violations:
        logger.warning("Jailbreak detected in prompt (user will be blocked).")
        return InputGuardrailResult(
            passed=False,
            cleaned_prompt=prompt,
            violations=jb_violations,
        )

    # 2. PII detection & redaction (redact but still allow)
    cleaned_prompt, pii_violations = check_and_redact_pii(prompt)
    violations.extend(pii_violations)

    if pii_violations:
        logger.info("PII redacted from prompt before forwarding to LLM.")

    return InputGuardrailResult(
        passed=True,
        cleaned_prompt=cleaned_prompt,
        violations=violations,
    )
