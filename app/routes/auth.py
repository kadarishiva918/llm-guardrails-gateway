"""
Authentication routes.

POST  /auth/login    — exchange credentials for access + refresh tokens
POST  /auth/refresh  — exchange refresh token for a new access token
GET   /auth/me       — return the current authenticated user's profile
POST  /auth/logout   — client-side token invalidation notice (stateless hint)
"""
from __future__ import annotations

import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.jwt import (
    create_access_token,
    create_refresh_token,
    decode_token,
    extract_user_id,
)
from app.auth.password import verify_password
from app.auth.schemas import (
    AccessTokenResponse,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserMeResponse,
)
from app.config import get_settings
from app.db.base import get_db
from app.db.models import APIKey, User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and obtain JWT tokens",
    description=(
        "Authenticate with username + password. Returns an access token (short-lived) "
        "and a refresh token (long-lived). Include the access token as "
        "``Authorization: Bearer <token>`` in subsequent requests."
    ),
)
async def login(
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    result = await db.execute(
        select(User).where(User.username == body.username, User.is_active == True)
    )
    user = result.scalar_one_or_none()

    if user is None or not verify_password(body.password, user.hashed_password):
        logger.warning("Failed login attempt | username=%s", body.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    s = get_settings()
    access_token = create_access_token(str(user.id), user.role)
    refresh_token = create_refresh_token(str(user.id))

    logger.info("User logged in | user=%s | role=%s", user.username, user.role)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=s.jwt_access_token_expire_minutes * 60,
        role=user.role,
    )


@router.post(
    "/refresh",
    response_model=AccessTokenResponse,
    summary="Refresh access token",
    description=(
        "Exchange a valid refresh token for a new access token. "
        "The refresh token itself is not rotated in this implementation "
        "(add Redis blocklist for production revocation support)."
    ),
)
async def refresh(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db),
) -> AccessTokenResponse:
    try:
        payload = decode_token(body.refresh_token)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Expected a refresh token.",
        )

    user_id = extract_user_id(payload)
    result = await db.execute(
        select(User).where(User.id == user_id, User.is_active == True)
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deactivated.",
        )

    s = get_settings()
    new_access = create_access_token(str(user.id), user.role)
    logger.info("Token refreshed | user=%s", user.username)
    return AccessTokenResponse(
        access_token=new_access,
        expires_in=s.jwt_access_token_expire_minutes * 60,
    )


@router.get(
    "/me",
    response_model=UserMeResponse,
    summary="Get current user profile",
    description="Returns the profile of the currently authenticated user.",
)
async def me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserMeResponse:
    result = await db.execute(
        select(APIKey).where(APIKey.user_id == current_user.id, APIKey.is_active == True)
    )
    api_keys = result.scalars().all()
    return UserMeResponse(
        **{
            col: getattr(current_user, col)
            for col in ["id", "username", "email", "role", "is_active", "created_at", "updated_at"]
        },
        api_key_count=len(api_keys),
    )


@router.post(
    "/logout",
    summary="Logout (client-side)",
    description=(
        "This endpoint is a client-side hint to discard stored tokens. "
        "For stateless JWT, tokens remain valid until expiry. "
        "Use a Redis blocklist for immediate revocation in production."
    ),
)
async def logout(current_user: User = Depends(get_current_user)) -> dict:
    logger.info("User logged out | user=%s", current_user.username)
    return {"detail": "Logged out. Please discard your tokens client-side."}
