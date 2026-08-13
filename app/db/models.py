"""
SQLAlchemy ORM models for the LLM Guardrails Gateway enterprise data layer.

Tables:
  users           — gateway users with roles (admin / policy_editor / viewer)
  api_keys        — hashed API keys per user with rate-limit config
  policies        — versioned YAML policy documents (multi-tenant)
  policy_embeddings — pgvector embeddings for RAG policy search
  violation_logs  — persistent audit trail (replaces in-memory audit_store)
  token_usage     — per-request token counts and cost estimates
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Index,
    Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


# ── Helpers ───────────────────────────────────────────────────────────────────

def _now() -> datetime:
    return datetime.now(timezone.utc)

def _uuid() -> uuid.UUID:
    return uuid.uuid4()


# ── Users & Roles ─────────────────────────────────────────────────────────────

class User(Base):
    """
    Gateway user.  Roles:
      admin         — full access: user mgmt, all policies, analytics, admin panel
      policy_editor — create/edit policies; cannot manage users or API keys
      viewer        — read-only access to dashboard, violations, analytics
    """
    __tablename__ = "users"

    id:               Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    username:         Mapped[str]       = mapped_column(String(64),  unique=True, nullable=False, index=True)
    email:            Mapped[str]       = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password:  Mapped[str]       = mapped_column(String(255), nullable=False)
    role:             Mapped[str]       = mapped_column(String(20),  nullable=False, default="viewer")
    """Role is one of: admin | policy_editor | viewer"""
    is_active:        Mapped[bool]      = mapped_column(Boolean, nullable=False, default=True)
    created_at:       Mapped[datetime]  = mapped_column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at:       Mapped[datetime]  = mapped_column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)

    # Relationships
    api_keys:      Mapped[list["APIKey"]]      = relationship(back_populates="user", cascade="all, delete-orphan")
    violations:    Mapped[list["ViolationLog"]] = relationship(back_populates="user")
    token_usages:  Mapped[list["TokenUsage"]]  = relationship(back_populates="user")

    def __repr__(self) -> str:
        return f"<User {self.username!r} role={self.role!r}>"


class APIKey(Base):
    """
    Hashed API key for programmatic access.

    The raw key (``gw_<random_hex>``) is shown ONCE on creation.
    Only a SHA-256 hash is stored here.  The first 8 chars (``key_prefix``)
    allow users to identify which key they revoke.
    """
    __tablename__ = "api_keys"

    id:                  Mapped[uuid.UUID]       = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id:             Mapped[uuid.UUID]        = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    key_prefix:          Mapped[str]             = mapped_column(String(12),  nullable=False)
    key_hash:            Mapped[str]             = mapped_column(String(64),  nullable=False, unique=True)
    name:                Mapped[str]             = mapped_column(String(128), nullable=False)
    is_active:           Mapped[bool]            = mapped_column(Boolean, nullable=False, default=True)
    created_at:          Mapped[datetime]         = mapped_column(DateTime(timezone=True), nullable=False, default=_now)
    last_used_at:        Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    requests_per_minute: Mapped[int]             = mapped_column(Integer, nullable=False, default=60)
    requests_per_day:    Mapped[int]             = mapped_column(Integer, nullable=False, default=5000)

    user: Mapped["User"] = relationship(back_populates="api_keys")

    def __repr__(self) -> str:
        return f"<APIKey {self.key_prefix!r}... name={self.name!r}>"


# ── Policy Engine ─────────────────────────────────────────────────────────────

class Policy(Base):
    """
    Named, versioned YAML policy document.

    Each policy has a ``slug`` (URL-safe identifier) and an integer ``version``.
    The combination (slug, version) is unique.  Exactly one policy per slug can be
    ``is_active=True`` — the policy engine loads this as the active ruleset for
    requests that specify that slug.

    The ``is_default`` flag marks the fallback policy used when no policy_id is
    given in a request (replaces the single rules.yaml from v1).
    """
    __tablename__ = "policies"
    __table_args__ = (
        UniqueConstraint("slug", "version", name="uq_policy_slug_version"),
        Index("ix_policy_slug_active", "slug", "is_active"),
    )

    id:            Mapped[uuid.UUID]       = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    name:          Mapped[str]            = mapped_column(String(128), nullable=False)
    slug:          Mapped[str]            = mapped_column(String(64),  nullable=False, index=True)
    version:       Mapped[int]            = mapped_column(Integer, nullable=False, default=1)
    yaml_content:  Mapped[str]            = mapped_column(Text, nullable=False)
    description:   Mapped[Optional[str]]  = mapped_column(Text, nullable=True)
    department:    Mapped[Optional[str]]  = mapped_column(String(64), nullable=True, index=True)
    is_active:     Mapped[bool]           = mapped_column(Boolean, nullable=False, default=False)
    is_default:    Mapped[bool]           = mapped_column(Boolean, nullable=False, default=False)
    provider_override: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    """If set, requests using this policy always route to this LLM provider."""
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at:    Mapped[datetime]        = mapped_column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at:    Mapped[datetime]        = mapped_column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)

    embeddings: Mapped[list["PolicyEmbedding"]] = relationship(back_populates="policy", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Policy {self.slug!r} v{self.version} active={self.is_active}>"


class PolicyEmbedding(Base):
    """
    Vector embedding for a single policy rule chunk (for RAG search).
    Uses pgvector to store 384-dimensional sentence-transformer vectors.

    One Policy may have many embeddings — one per rule/section chunk.
    """
    __tablename__ = "policy_embeddings"

    id:         Mapped[uuid.UUID]      = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    policy_id:  Mapped[uuid.UUID]      = mapped_column(UUID(as_uuid=True), ForeignKey("policies.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_text: Mapped[str]           = mapped_column(Text, nullable=False)
    chunk_type: Mapped[str]           = mapped_column(String(32), nullable=False, default="rule")
    """Type of chunk: 'rule' | 'violation_example' | 'metadata'"""
    # The embedding column is added via Alembic using pgvector's vector type.
    # We store as JSONB here for portability; the migration adds the proper vector column.
    embedding_json: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    created_at:     Mapped[datetime]       = mapped_column(DateTime(timezone=True), nullable=False, default=_now)

    policy: Mapped["Policy"] = relationship(back_populates="embeddings")


# ── Audit / Violation Log ─────────────────────────────────────────────────────

class ViolationLog(Base):
    """
    Persistent audit trail of guardrail violations.

    Replaces the in-memory ``audit_store.py`` deque.  Survives restarts and
    supports filtering by user, policy, time range, severity, and stage.
    """
    __tablename__ = "violation_logs"
    __table_args__ = (
        Index("ix_violation_log_created_at", "created_at"),
        Index("ix_violation_log_policy_id", "policy_id"),
        Index("ix_violation_log_user_id", "user_id"),
    )

    id:              Mapped[uuid.UUID]       = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    request_id:      Mapped[str]            = mapped_column(String(64),  nullable=False, index=True)
    user_id:         Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_identifier: Mapped[Optional[str]]  = mapped_column(String(128), nullable=True)
    """The raw user_id string from the request (may not match a User row)."""
    policy_id:       Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("policies.id", ondelete="SET NULL"), nullable=True)
    policy_slug:     Mapped[Optional[str]]  = mapped_column(String(64), nullable=True)
    stage:           Mapped[str]            = mapped_column(String(16), nullable=False)
    """'input' or 'output'"""
    status:          Mapped[str]            = mapped_column(String(16), nullable=False, default="blocked")
    """'allowed' | 'blocked' | 'fallback'"""
    violations_json: Mapped[list]           = mapped_column(JSONB, nullable=False, default=list)
    """Serialized list of Violation dicts: [{rule, detail, severity}, ...]"""
    prompt_snippet:  Mapped[str]            = mapped_column(String(200), nullable=False)
    provider:        Mapped[Optional[str]]  = mapped_column(String(32), nullable=True)
    model:           Mapped[Optional[str]]  = mapped_column(String(64), nullable=True)
    latency_ms:      Mapped[Optional[int]]  = mapped_column(Integer, nullable=True)
    created_at:      Mapped[datetime]       = mapped_column(DateTime(timezone=True), nullable=False, default=_now)

    user: Mapped[Optional["User"]] = relationship(back_populates="violations")

    def __repr__(self) -> str:
        return f"<ViolationLog stage={self.stage!r} status={self.status!r} user={self.user_identifier!r}>"


# ── Token Usage & Cost Tracking ───────────────────────────────────────────────

class TokenUsage(Base):
    """
    Per-request token usage and estimated cost.

    Populated by the gateway route after each LLM call.  Used for:
      - Cost dashboards (daily/weekly spend per user, provider, policy)
      - Rate limit budget tracking
      - Capacity planning
    """
    __tablename__ = "token_usage"
    __table_args__ = (
        Index("ix_token_usage_created_at", "created_at"),
        Index("ix_token_usage_user_id", "user_id"),
        Index("ix_token_usage_provider_model", "provider", "model"),
    )

    id:                Mapped[uuid.UUID]       = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    request_id:        Mapped[str]            = mapped_column(String(64),  nullable=False, index=True)
    user_id:           Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_identifier:   Mapped[Optional[str]]  = mapped_column(String(128), nullable=True)
    policy_id:         Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("policies.id", ondelete="SET NULL"), nullable=True)
    policy_slug:       Mapped[Optional[str]]  = mapped_column(String(64), nullable=True)
    provider:          Mapped[str]            = mapped_column(String(32),  nullable=False)
    model:             Mapped[str]            = mapped_column(String(64),  nullable=False)
    prompt_tokens:     Mapped[int]            = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int]            = mapped_column(Integer, nullable=False, default=0)
    total_tokens:      Mapped[int]            = mapped_column(Integer, nullable=False, default=0)
    cost_usd:          Mapped[float]          = mapped_column(Float,   nullable=False, default=0.0)
    status:            Mapped[str]            = mapped_column(String(16), nullable=False, default="allowed")
    latency_ms:        Mapped[Optional[int]]  = mapped_column(Integer, nullable=True)
    created_at:        Mapped[datetime]       = mapped_column(DateTime(timezone=True), nullable=False, default=_now)

    user: Mapped[Optional["User"]] = relationship(back_populates="token_usages")

    def __repr__(self) -> str:
        return f"<TokenUsage provider={self.provider!r} tokens={self.total_tokens} cost=${self.cost_usd:.6f}>"
