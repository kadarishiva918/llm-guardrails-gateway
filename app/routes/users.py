"""
User management routes — admin only.

GET    /admin/users              — list all users (paginated)
POST   /admin/users              — create a new user
GET    /admin/users/{user_id}    — get user detail
PATCH  /admin/users/{user_id}    — update role / active status
DELETE /admin/users/{user_id}    — deactivate user (soft delete)

GET    /admin/users/{user_id}/api-keys         — list API keys (no raw key)
POST   /admin/users/{user_id}/api-keys         — create API key (raw key shown once)
DELETE /admin/users/{user_id}/api-keys/{key_id} — revoke API key
"""
from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.auth.password import hash_password
from app.auth.schemas import (
    APIKeyCreate,
    APIKeyCreatedResponse,
    APIKeyResponse,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from app.db.base import get_db
from app.db.models import APIKey, User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin/users", tags=["users"])

_admin_only = require_role("admin")


# ── User CRUD ─────────────────────────────────────────────────────────────────

@router.get(
    "",
    response_model=List[UserResponse],
    summary="List all users",
    description="Returns a paginated list of all users. Admin only.",
)
async def list_users(
    skip:      int = Query(default=0, ge=0),
    limit:     int = Query(default=50, ge=1, le=200),
    role:      Optional[str] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    _: User = Depends(_admin_only),
    db: AsyncSession = Depends(get_db),
) -> List[UserResponse]:
    q = select(User)
    if role:
        q = q.where(User.role == role)
    if is_active is not None:
        q = q.where(User.is_active == is_active)
    q = q.order_by(User.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(q)
    users = result.scalars().all()
    return [UserResponse.model_validate(u) for u in users]


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user",
    description="Create a new gateway user with a role. Admin only.",
)
async def create_user(
    body: UserCreate,
    _: User = Depends(_admin_only),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    # Check uniqueness
    exists = await db.execute(
        select(User).where(
            (User.username == body.username) | (User.email == body.email)
        )
    )
    if exists.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email already exists.",
        )

    user = User(
        username=body.username,
        email=body.email,
        hashed_password=hash_password(body.password),
        role=body.role,
    )
    db.add(user)
    await db.flush()  # get the auto-generated id
    logger.info("User created | id=%s | username=%s | role=%s", user.id, user.username, user.role)
    return UserResponse.model_validate(user)


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get user by ID",
)
async def get_user(
    user_id: uuid.UUID,
    _: User = Depends(_admin_only),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return UserResponse.model_validate(user)


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="Update user role or status",
    description="Update a user's role, active status, or email. Admin only.",
)
async def update_user(
    user_id: uuid.UUID,
    body: UserUpdate,
    current_admin: User = Depends(_admin_only),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if body.role is not None:
        user.role = body.role
    if body.is_active is not None:
        if user.id == current_admin.id and not body.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot deactivate your own account.",
            )
        user.is_active = body.is_active
    if body.email is not None:
        user.email = body.email

    await db.flush()
    logger.info("User updated | id=%s | changes=%s", user_id, body.model_dump(exclude_none=True))
    return UserResponse.model_validate(user)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate user",
    description="Soft-deletes a user by setting is_active=False. Admin only.",
)
async def deactivate_user(
    user_id: uuid.UUID,
    current_admin: User = Depends(_admin_only),
    db: AsyncSession = Depends(get_db),
) -> None:
    if user_id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate your own account.",
        )
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    user.is_active = False
    logger.info("User deactivated | id=%s | username=%s", user_id, user.username)


# ── API Key Management ────────────────────────────────────────────────────────

@router.get(
    "/{user_id}/api-keys",
    response_model=List[APIKeyResponse],
    summary="List API keys for a user",
)
async def list_api_keys(
    user_id: uuid.UUID,
    _: User = Depends(_admin_only),
    db: AsyncSession = Depends(get_db),
) -> List[APIKeyResponse]:
    result = await db.execute(
        select(APIKey).where(APIKey.user_id == user_id).order_by(APIKey.created_at.desc())
    )
    keys = result.scalars().all()
    return [APIKeyResponse.model_validate(k) for k in keys]


@router.post(
    "/{user_id}/api-keys",
    response_model=APIKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create API key for a user",
    description=(
        "Creates an API key for the specified user. "
        "The full key is returned **only once** — store it securely. "
        "Keys authenticate via ``Authorization: Bearer gw_<key>``."
    ),
)
async def create_api_key(
    user_id: uuid.UUID,
    body: APIKeyCreate,
    _: User = Depends(_admin_only),
    db: AsyncSession = Depends(get_db),
) -> APIKeyCreatedResponse:
    # Verify user exists
    result = await db.execute(select(User).where(User.id == user_id, User.is_active == True))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    # Generate key: gw_ prefix + 32 random hex bytes
    raw_key = f"gw_{secrets.token_hex(32)}"
    key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
    key_prefix = raw_key[:12]

    api_key = APIKey(
        user_id=user_id,
        key_prefix=key_prefix,
        key_hash=key_hash,
        name=body.name,
        requests_per_minute=body.requests_per_minute,
        requests_per_day=body.requests_per_day,
    )
    db.add(api_key)
    await db.flush()

    logger.info(
        "API key created | user_id=%s | key_prefix=%s | name=%s",
        user_id, key_prefix, body.name,
    )
    return APIKeyCreatedResponse(
        id=api_key.id,
        name=api_key.name,
        key=raw_key,
        key_prefix=key_prefix,
        requests_per_minute=api_key.requests_per_minute,
        requests_per_day=api_key.requests_per_day,
        created_at=api_key.created_at,
    )


@router.delete(
    "/{user_id}/api-keys/{key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke an API key",
)
async def revoke_api_key(
    user_id: uuid.UUID,
    key_id: uuid.UUID,
    _: User = Depends(_admin_only),
    db: AsyncSession = Depends(get_db),
) -> None:
    result = await db.execute(
        select(APIKey).where(APIKey.id == key_id, APIKey.user_id == user_id)
    )
    key = result.scalar_one_or_none()
    if key is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found.")
    key.is_active = False
    logger.info("API key revoked | key_id=%s | user_id=%s", key_id, user_id)
