"""
Password hashing and verification using bcrypt via passlib.

All passwords are hashed with bcrypt (work factor ~12) before storage.
The plain-text password is NEVER stored or logged.
"""
from __future__ import annotations

from passlib.context import CryptContext

_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain: str) -> str:
    """Return the bcrypt hash of *plain*."""
    return _ctx.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Return True if *plain* matches the stored *hashed* password."""
    return _ctx.verify(plain, hashed)
