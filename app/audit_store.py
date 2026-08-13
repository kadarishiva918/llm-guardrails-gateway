"""
In-memory violation audit store.

Stores up to ``max_recent_violations`` records (FIFO, thread-safe).
Populated by the gateway route; queried by GET /v1/violations/recent.
"""
from __future__ import annotations

import threading
from collections import deque
from datetime import datetime, timezone
from typing import List, Optional

from app.config import get_settings
from app.models.schemas import Violation, ViolationRecord


_lock = threading.Lock()
_store: deque[ViolationRecord] = deque()


def record_violation(
    *,
    user_id: Optional[str],
    prompt: str,
    violations: List[Violation],
    stage: str,
) -> None:
    """Append a violation record (thread-safe, capped at max_recent_violations)."""
    settings = get_settings()
    record = ViolationRecord(
        timestamp=datetime.now(tz=timezone.utc).isoformat(),
        user_id=user_id,
        prompt_snippet=prompt[:80],
        violations=violations,
        stage=stage,
    )
    with _lock:
        _store.append(record)
        while len(_store) > settings.max_recent_violations:
            _store.popleft()


def get_recent(n: int = 20) -> List[ViolationRecord]:
    """Return up to *n* most recent violation records (newest last)."""
    with _lock:
        items = list(_store)
    return items[-n:]


def clear() -> None:
    """Clear all stored records (useful in tests)."""
    with _lock:
        _store.clear()
