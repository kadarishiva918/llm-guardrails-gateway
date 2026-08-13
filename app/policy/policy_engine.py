"""
Policy Engine — loads rules from rules.yaml and exposes them to guardrail modules.

Supports hot-reload: call ``reload()`` to re-read the file from disk.
Every guardrail reads its configuration exclusively through this engine, so
changing rules.yaml (and optionally hitting /admin/reload-policy) is sufficient
to update behaviour without any code changes.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

logger = logging.getLogger(__name__)

# Module-level singleton + lock for thread-safe hot-reload
_policy: Dict[str, Any] = {}
_lock = threading.RLock()


def _default_policy() -> Dict[str, Any]:
    return {
        "blocked_topics": [],
        "required_behaviors": [],
        "pii_detection": {
            "credit_card": True,
            "ssn": True,
            "email": True,
            "phone": True,
        },
        "jailbreak_patterns": [],
        "toxicity_keywords": [],
        "allowed_topics": [],
        "max_retries": 1,
        "fallback_message": "I'm sorry, I can't help with that request.",
    }


def load_policy(path: str | Path) -> None:
    """Load (or reload) the YAML policy file into the in-memory policy dict."""
    path = Path(path)
    if not path.exists():
        logger.warning("Policy file not found at %s — using defaults.", path)
        with _lock:
            _policy.update(_default_policy())
        return

    with _lock:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        defaults = _default_policy()
        defaults.update(raw)
        _policy.clear()
        _policy.update(defaults)
    logger.info("Policy loaded from %s", path)


def get_policy() -> Dict[str, Any]:
    """Return a shallow copy of the current policy (thread-safe)."""
    with _lock:
        return dict(_policy)


# ── Typed accessors used by guardrail modules ─────────────────────────────────

def jailbreak_patterns() -> List[str]:
    return get_policy().get("jailbreak_patterns", [])


def pii_config() -> Dict[str, bool]:
    return get_policy().get("pii_detection", {})


def blocked_topics() -> List[str]:
    return get_policy().get("blocked_topics", [])


def toxicity_keywords() -> List[str]:
    return get_policy().get("toxicity_keywords", [])


def max_retries() -> int:
    return int(get_policy().get("max_retries", 1))


def fallback_message() -> str:
    return str(get_policy().get("fallback_message", "I can't help with that request."))
