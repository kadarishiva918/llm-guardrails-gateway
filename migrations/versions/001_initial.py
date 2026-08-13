"""Revision: 001_initial
Description: Initial schema — users, api_keys, policies, policy_embeddings,
             violation_logs, token_usage. Enables pgvector extension.

Revision ID: 001
Revises:
Create Date: 2026-08-07
"""
from __future__ import annotations

import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Enable pgvector extension ─────────────────────────────────────────────
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # ── users ──────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id",              postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("username",        sa.String(64),  nullable=False),
        sa.Column("email",           sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role",            sa.String(20),  nullable=False, server_default="viewer"),
        sa.Column("is_active",       sa.Boolean(),   nullable=False, server_default="true"),
        sa.Column("created_at",      sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at",      sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_index("ix_users_email",    "users", ["email"],    unique=True)

    # ── api_keys ───────────────────────────────────────────────────────────────
    op.create_table(
        "api_keys",
        sa.Column("id",                  postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id",             postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("key_prefix",          sa.String(12),  nullable=False),
        sa.Column("key_hash",            sa.String(64),  nullable=False),
        sa.Column("name",                sa.String(128), nullable=False),
        sa.Column("is_active",           sa.Boolean(),   nullable=False, server_default="true"),
        sa.Column("created_at",          sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("last_used_at",        sa.DateTime(timezone=True), nullable=True),
        sa.Column("requests_per_minute", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("requests_per_day",    sa.Integer(), nullable=False, server_default="5000"),
    )
    op.create_index("ix_api_keys_user_id",  "api_keys", ["user_id"])
    op.create_index("ix_api_keys_key_hash", "api_keys", ["key_hash"], unique=True)

    # ── policies ───────────────────────────────────────────────────────────────
    op.create_table(
        "policies",
        sa.Column("id",                postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name",              sa.String(128), nullable=False),
        sa.Column("slug",              sa.String(64),  nullable=False),
        sa.Column("version",           sa.Integer(),   nullable=False, server_default="1"),
        sa.Column("yaml_content",      sa.Text(),      nullable=False),
        sa.Column("description",       sa.Text(),      nullable=True),
        sa.Column("department",        sa.String(64),  nullable=True),
        sa.Column("is_active",         sa.Boolean(),   nullable=False, server_default="false"),
        sa.Column("is_default",        sa.Boolean(),   nullable=False, server_default="false"),
        sa.Column("provider_override", sa.String(32),  nullable=True),
        sa.Column("created_by_id",     postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at",        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at",        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("slug", "version", name="uq_policy_slug_version"),
    )
    op.create_index("ix_policies_slug",        "policies", ["slug"])
    op.create_index("ix_policies_department",  "policies", ["department"])
    op.create_index("ix_policy_slug_active",   "policies", ["slug", "is_active"])

    # ── policy_embeddings ──────────────────────────────────────────────────────
    op.create_table(
        "policy_embeddings",
        sa.Column("id",             postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("policy_id",      postgresql.UUID(as_uuid=True), sa.ForeignKey("policies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_text",     sa.Text(),     nullable=False),
        sa.Column("chunk_type",     sa.String(32), nullable=False, server_default="rule"),
        sa.Column("embedding_json", postgresql.JSONB(), nullable=True),
        sa.Column("created_at",     sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )
    op.create_index("ix_policy_embeddings_policy_id", "policy_embeddings", ["policy_id"])

    # Add pgvector column (384-dim for all-MiniLM-L6-v2)
    # Using raw SQL as alembic doesn't know the 'vector' type natively yet
    op.execute("ALTER TABLE policy_embeddings ADD COLUMN embedding vector(384)")
    op.execute(
        "CREATE INDEX ix_policy_embeddings_vector "
        "ON policy_embeddings USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)"
    )

    # ── violation_logs ─────────────────────────────────────────────────────────
    op.create_table(
        "violation_logs",
        sa.Column("id",              postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("request_id",      sa.String(64),  nullable=False),
        sa.Column("user_id",         postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("user_identifier", sa.String(128), nullable=True),
        sa.Column("policy_id",       postgresql.UUID(as_uuid=True), sa.ForeignKey("policies.id", ondelete="SET NULL"), nullable=True),
        sa.Column("policy_slug",     sa.String(64),  nullable=True),
        sa.Column("stage",           sa.String(16),  nullable=False),
        sa.Column("status",          sa.String(16),  nullable=False, server_default="blocked"),
        sa.Column("violations_json", postgresql.JSONB(), nullable=False, server_default="'[]'"),
        sa.Column("prompt_snippet",  sa.String(200), nullable=False),
        sa.Column("provider",        sa.String(32),  nullable=True),
        sa.Column("model",           sa.String(64),  nullable=True),
        sa.Column("latency_ms",      sa.Integer(),   nullable=True),
        sa.Column("created_at",      sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )
    op.create_index("ix_violation_log_request_id",  "violation_logs", ["request_id"])
    op.create_index("ix_violation_log_created_at",  "violation_logs", ["created_at"])
    op.create_index("ix_violation_log_policy_id",   "violation_logs", ["policy_id"])
    op.create_index("ix_violation_log_user_id",     "violation_logs", ["user_id"])

    # ── token_usage ────────────────────────────────────────────────────────────
    op.create_table(
        "token_usage",
        sa.Column("id",                postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("request_id",        sa.String(64),  nullable=False),
        sa.Column("user_id",           postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("user_identifier",   sa.String(128), nullable=True),
        sa.Column("policy_id",         postgresql.UUID(as_uuid=True), sa.ForeignKey("policies.id", ondelete="SET NULL"), nullable=True),
        sa.Column("policy_slug",       sa.String(64),  nullable=True),
        sa.Column("provider",          sa.String(32),  nullable=False),
        sa.Column("model",             sa.String(64),  nullable=False),
        sa.Column("prompt_tokens",     sa.Integer(),   nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(),   nullable=False, server_default="0"),
        sa.Column("total_tokens",      sa.Integer(),   nullable=False, server_default="0"),
        sa.Column("cost_usd",          sa.Float(),     nullable=False, server_default="0"),
        sa.Column("status",            sa.String(16),  nullable=False, server_default="allowed"),
        sa.Column("latency_ms",        sa.Integer(),   nullable=True),
        sa.Column("created_at",        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )
    op.create_index("ix_token_usage_request_id",     "token_usage", ["request_id"])
    op.create_index("ix_token_usage_created_at",     "token_usage", ["created_at"])
    op.create_index("ix_token_usage_user_id",        "token_usage", ["user_id"])
    op.create_index("ix_token_usage_provider_model", "token_usage", ["provider", "model"])


def downgrade() -> None:
    op.drop_table("token_usage")
    op.drop_table("violation_logs")
    op.drop_table("policy_embeddings")
    op.drop_table("policies")
    op.drop_table("api_keys")
    op.drop_table("users")
    op.execute("DROP EXTENSION IF EXISTS vector")
