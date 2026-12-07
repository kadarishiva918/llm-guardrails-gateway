"""
FastAPI authentication dependencies.

Usage in route handlers::

    from app.auth.dependencies import get_current_user, require_role

    # Requires any authenticated user:
    @router.get("/me")
    async def me(user: User = Depends(get_current_user)):
        ...

    # Requires a specific role:
    @router.post("/policies")
    async def create_policy(
        user: User = Depends(require_role("admin", "policy_editor")),
        db:   AsyncSession = Depends(get_db),
    ):
        ...

    # Optional authentication (None if no token):
    @router.get("/public")
    async def public(user: Optional[User] = Depends(optional_user)):
        ...
"""
from __future__ import annotations

import hashlib
import logging
from typing import Optional

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import decode_token, extract_user_id
from app.db.base import get_db
from app.db.models import APIKey, User

logger = logging.getLogger(__name__)

# HTTPBearer extracts "Authorization: Bearer <token>" header.
# auto_error=False means it returns None instead of raising 401 on missing header.
_bearer = HTTPBearer(auto_error=False)


async def _resolve_user_from_token(
    credentials: HTTPAuthorizationCredentials | None,
    db: AsyncSession,
) -> User | None:
    """
    Internal helper: resolve a User from a Bearer JWT token.
    Returns None if no credentials are provided.
    Raises HTTPException 401 on invalid/expired token or missing user.
    """
    if credentials is None:
        return None

    token = credentials.credentials

    # ── Try JWT first ──────────────────────────────────────────────────────────
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Expected an access token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        user_id = extract_user_id(payload)
    except ValueError:
        # ── Try API key (gw_<hex>) ─────────────────────────────────────────────
        if token.startswith("gw_"):
            key_hash = hashlib.sha256(token.encode()).hexdigest()
            result = await db.execute(
                select(APIKey)
                .where(APIKey.key_hash == key_hash, APIKey.is_active == True)
            )
            api_key = result.scalar_one_or_none()
            if api_key is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or revoked API key.",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            result = await db.execute(
                select(User).where(User.id == api_key.user_id, User.is_active == True)
            )
            return result.scalar_one_or_none()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    import uuid
    result = await db.execute(
        select(User).where(User.id == uuid.UUID(user_id), User.is_active == True)
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deactivated.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


# ── Public dependencies ───────────────────────────────────────────────────────

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    FastAPI dependency: require an authenticated user.

    Accepts both JWT access tokens and API keys (``gw_<hex>``).
    Raises 401 if no valid credentials are provided.
    """
    user = await _resolve_user_from_token(credentials, db)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def optional_user(
    credentials: HTTPAuthorizationCredentials | None = Security(_bearer),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    """
    FastAPI dependency: return the current user if authenticated, else None.

    Use this for endpoints that work both anonymously and authenticated,
    applying rate limits or permissions based on user presence.
    """
    return await _resolve_user_from_token(credentials, db)


def require_role(*roles: str):
    """
    Factory that returns a FastAPI dependency enforcing one of the given roles.

    Example::

        @router.post("/policies")
        async def create(user: User = Depends(require_role("admin", "policy_editor"))):
            ...
    """
    async def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role: {list(roles)}. Your role: {user.role}",
            )
        return user
    return _dependency
