"""
JWT token creation and verification.

Tokens:
  access  — short-lived (30 min), used for API calls
  refresh — long-lived (7 days), used to obtain new access tokens

Token payload:
  sub   — str(user.id)
  role  — user.role
  type  — 'access' | 'refresh'
  exp   — expiry timestamp
  iat   — issued-at timestamp
  jti   — unique token ID (refresh tokens only, for revocation)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt

from app.config import get_settings


def _s():
    return get_settings()


def create_access_token(
    user_id: str,
    role: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token."""
    s = _s()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=s.jwt_access_token_expire_minutes)
    )
    payload: dict[str, Any] = {
        "sub":  user_id,
        "role": role,
        "type": "access",
        "exp":  expire,
        "iat":  datetime.now(timezone.utc),
    }
    return jwt.encode(payload, s.jwt_secret_key, algorithm=s.jwt_algorithm)


def create_refresh_token(user_id: str) -> str:
    """Create a signed JWT refresh token with a unique jti for revocation support."""
    s = _s()
    expire = datetime.now(timezone.utc) + timedelta(days=s.jwt_refresh_token_expire_days)
    payload: dict[str, Any] = {
        "sub":  user_id,
        "type": "refresh",
        "exp":  expire,
        "iat":  datetime.now(timezone.utc),
        "jti":  str(uuid.uuid4()),
    }
    return jwt.encode(payload, s.jwt_secret_key, algorithm=s.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    """
    Decode and verify a JWT token.

    Raises:
        ValueError: If the token is invalid, expired, or tampered.
    """
    s = _s()
    try:
        payload = jwt.decode(token, s.jwt_secret_key, algorithms=[s.jwt_algorithm])
        return payload
    except JWTError as exc:
        raise ValueError(f"Invalid token: {exc}") from exc


def extract_user_id(payload: dict[str, Any]) -> str:
    """Extract and validate the 'sub' (user_id) field from a decoded payload."""
    user_id = payload.get("sub")
    if not user_id or not isinstance(user_id, str):
        raise ValueError("Token payload missing 'sub' field.")
    return user_id
