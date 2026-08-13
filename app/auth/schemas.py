"""
Pydantic schemas for authentication and user management endpoints.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


# ── Auth ──────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    """Credentials for POST /auth/login."""
    username: str = Field(..., min_length=1, max_length=64, examples=["admin"])
    password: str = Field(..., min_length=1, examples=["ChangeMe123!"])


class TokenResponse(BaseModel):
    """Returned on successful login or token refresh."""
    access_token:  str
    refresh_token: str
    token_type:    str = "bearer"
    expires_in:    int
    """Access token lifetime in seconds."""
    role:          str


class RefreshRequest(BaseModel):
    """Body for POST /auth/refresh."""
    refresh_token: str


class AccessTokenResponse(BaseModel):
    """Returned on token refresh (access token only)."""
    access_token: str
    token_type:   str = "bearer"
    expires_in:   int


# ── Users ─────────────────────────────────────────────────────────────────────

VALID_ROLES = {"admin", "policy_editor", "viewer"}

class UserCreate(BaseModel):
    """Body for POST /admin/users."""
    username: str        = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_\-\.]+$")
    email:    str        = Field(..., max_length=255)
    password: str        = Field(..., min_length=8, max_length=128)
    role:     str        = Field(default="viewer")

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        if v not in VALID_ROLES:
            raise ValueError(f"Role must be one of: {VALID_ROLES}")
        return v


class UserUpdate(BaseModel):
    """Body for PATCH /admin/users/{id}."""
    role:      Optional[str]  = None
    is_active: Optional[bool] = None
    email:     Optional[str]  = None

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in VALID_ROLES:
            raise ValueError(f"Role must be one of: {VALID_ROLES}")
        return v


class UserResponse(BaseModel):
    """User returned in API responses (no password)."""
    id:         uuid.UUID
    username:   str
    email:      str
    role:       str
    is_active:  bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserMeResponse(UserResponse):
    """Extended current-user response."""
    api_key_count: int = 0


# ── API Keys ──────────────────────────────────────────────────────────────────

class APIKeyCreate(BaseModel):
    """Body for POST /admin/users/{id}/api-keys."""
    name:                str = Field(..., min_length=1, max_length=128)
    requests_per_minute: int = Field(default=60, ge=1, le=10000)
    requests_per_day:    int = Field(default=5000, ge=1, le=1_000_000)


class APIKeyCreatedResponse(BaseModel):
    """
    Returned immediately after key creation.
    The ``key`` field is shown ONCE and cannot be retrieved again.
    """
    id:                  uuid.UUID
    name:                str
    key:                 str
    """Full raw API key — shown only once. Store it securely."""
    key_prefix:          str
    requests_per_minute: int
    requests_per_day:    int
    created_at:          datetime

    model_config = {"from_attributes": True}


class APIKeyResponse(BaseModel):
    """API key summary (without the full key value)."""
    id:                  uuid.UUID
    name:                str
    key_prefix:          str
    is_active:           bool
    requests_per_minute: int
    requests_per_day:    int
    created_at:          datetime
    last_used_at:        Optional[datetime]

    model_config = {"from_attributes": True}
