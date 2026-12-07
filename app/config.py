"""
Application configuration — loaded from environment variables via pydantic-settings.
All settings can be overridden by a .env file in the project root.

Stage 2 additions: DATABASE_URL, REDIS_URL, JWT settings, multi-provider LLM keys,
rate limiting, cost tracking, observability.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App Meta ──────────────────────────────────────────────────────────────
    app_title: str = "LLM Guardrails Gateway"
    app_version: str = "2.0.0"
    debug: bool = False

    # ── Database ────────────────────────────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://guardrails:guardrails@localhost:5432/guardrails"
    """Async SQLAlchemy URL. Use sqlite+aiosqlite:///./guardrails.db for local dev."""

    @property
    def sync_database_url(self) -> str:
        """Synchronous URL for Alembic."""
        if self.database_url.startswith("sqlite"):
            return self.database_url.replace("sqlite+aiosqlite://", "sqlite://")
        return self.database_url.replace("postgresql+asyncpg://", "postgresql+psycopg2://")

    # ── Redis ─────────────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379"

    # ── JWT Authentication ────────────────────────────────────────────────────
    jwt_secret_key: str = "CHANGE_ME_IN_PRODUCTION"
    """CRITICAL: Set a strong random value in production. Use: secrets.token_hex(32)"""
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7

    # ── Seed Admin User ───────────────────────────────────────────────────────
    seed_admin_username: str = "admin"
    seed_admin_email: str = "admin@example.com"
    seed_admin_password: str = "ChangeMe123!"

    # ── LLM Provider — Primary ────────────────────────────────────────────────
    llm_provider: str = "gemini"
    """Which LLM backend to use: 'gemini' | 'openai' | 'anthropic' | 'ollama' | 'mock'"""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-sonnet-20241022"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"

    # ── Provider-level retry & fallback ───────────────────────────────────────
    llm_max_provider_retries: int = 2
    llm_backoff_base_seconds: float = 2.0
    llm_fallback_provider: str = "mock"
    llm_fallback_model: str = ""

    # ── Policy ────────────────────────────────────────────────────────────────
    rules_yaml_path: str = "policies/rules.yaml"

    # ── Rate Limiting ─────────────────────────────────────────────────────────
    rate_limit_enabled: bool = True
    """Set to false to disable rate limiting entirely (useful for local dev)."""
    rate_limit_default_rpm: int = 60   # requests per minute
    rate_limit_default_rpd: int = 5000  # requests per day


    # ── Cost Tracking (USD per 1000 tokens) ───────────────────────────────────
    cost_gemini_flash_input: float = 0.000075
    cost_gemini_flash_output: float = 0.0003
    cost_gpt4o_mini_input: float = 0.00015
    cost_gpt4o_mini_output: float = 0.0006
    cost_claude_sonnet_input: float = 0.003
    cost_claude_sonnet_output: float = 0.015

    # ── Audit / Violations ────────────────────────────────────────────────────
    max_recent_violations: int = 1000

    # ── Observability ─────────────────────────────────────────────────────────
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    otel_service_name: str = "llm-guardrails-gateway"
    otel_enabled: bool = False

    # ── CORS ──────────────────────────────────────────────────────────────────
    cors_origins: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "https://kadarishiva918.github.io",
    ]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    # ── Cost lookup helper ────────────────────────────────────────────────────
    def get_cost_per_1k_tokens(self, provider: str, model: str) -> tuple[float, float]:
        """Return (input_cost_per_1k, output_cost_per_1k) for provider/model."""
        p = provider.lower()
        m = model.lower()
        if p == "gemini":
            return (self.cost_gemini_flash_input, self.cost_gemini_flash_output)
        if p == "openai":
            return (self.cost_gpt4o_mini_input, self.cost_gpt4o_mini_output)
        if p == "anthropic":
            return (self.cost_claude_sonnet_input, self.cost_claude_sonnet_output)
        return (0.0, 0.0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
