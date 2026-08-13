"""
LLM Guardrails Gateway — FastAPI application entrypoint (v3.0 Enterprise).

Swagger UI  → http://localhost:8000/docs
ReDoc       → http://localhost:8000/redoc
Metrics     → http://localhost:8000/metrics  (Prometheus)
"""
from __future__ import annotations

import logging
import logging.config
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.policy import policy_engine as pe
from app.routes.admin import router as admin_router
from app.routes.auth import router as auth_router
from app.routes.gateway import router as gateway_router
from app.routes.users import router as users_router
from app.routes.policies import router as policies_router
from app.routes.analytics import router as analytics_router

# ── Logging setup ─────────────────────────────────────────────────────────────

LOG_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "pythonjsonlogger.json.JsonFormatter",
            "format": "%(asctime)s %(name)s %(levelname)s %(message)s",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "stream": "ext://sys.stdout",
        }
    },
    "root": {"handlers": ["console"], "level": "INFO"},
}

try:
    logging.config.dictConfig(LOG_CONFIG)
except Exception:  # noqa: BLE001
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )

logger = logging.getLogger(__name__)


# ── Seed helpers ──────────────────────────────────────────────────────────────

async def _seed_admin_user() -> None:
    """Create the default admin user on first startup if no users exist."""
    from sqlalchemy import func, select
    from app.auth.password import hash_password
    from app.db.base import get_session_factory
    from app.db.models import User

    settings = get_settings()
    session_factory = get_session_factory()
    async with session_factory() as session:
        result = await session.execute(select(func.count()).select_from(User))
        count = result.scalar_one()
        if count == 0:
            admin = User(
                username=settings.seed_admin_username,
                email=settings.seed_admin_email,
                hashed_password=hash_password(settings.seed_admin_password),
                role="admin",
                is_active=True,
            )
            session.add(admin)
            await session.commit()
            logger.info(
                "Seed admin user created | username=%s | "
                "IMPORTANT: Change the password immediately!",
                settings.seed_admin_username,
            )
        else:
            logger.info("Admin seed skipped — %d user(s) already exist.", count)


async def _seed_default_policy() -> None:
    """Import rules.yaml as the 'default' policy on first startup."""
    from pathlib import Path
    from sqlalchemy import func, select
    from app.db.base import get_session_factory
    from app.db.models import Policy

    settings = get_settings()
    session_factory = get_session_factory()
    async with session_factory() as session:
        result = await session.execute(select(func.count()).select_from(Policy))
        count = result.scalar_one()
        if count == 0:
            yaml_path = Path(settings.rules_yaml_path)
            if yaml_path.exists():
                yaml_content = yaml_path.read_text(encoding="utf-8")
                policy = Policy(
                    name="Default Policy",
                    slug="default",
                    version=1,
                    yaml_content=yaml_content,
                    description="Imported from rules.yaml on startup.",
                    is_active=True,
                    is_default=True,
                )
                session.add(policy)
                await session.commit()
                logger.info("Default policy seeded from %s.", yaml_path)
        else:
            logger.info("Policy seed skipped — %d policy(ies) already exist.", count)


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown handler."""
    settings = get_settings()

    # 1. In-memory policy fallback (YAML)
    pe.load_policy(settings.rules_yaml_path)

    # 2. Database
    try:
        from app.db.base import init_db, close_db
        await init_db(create_tables=True)
        await _seed_admin_user()
        await _seed_default_policy()
        logger.info("Database initialized successfully.")
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Database initialization failed (%s). Running in legacy mode.", exc
        )

    # 3. Redis
    try:
        from app.services.redis_client import init_redis
        await init_redis()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis initialization failed (%s). Rate limiting disabled.", exc)

    # 4. OpenTelemetry
    try:
        from app.observability.tracing import setup_tracing
        setup_tracing(app)
    except Exception as exc:  # noqa: BLE001
        logger.warning("OTel tracing init failed: %s", exc)

    logger.info(
        "LLM Guardrails Gateway v%s started | provider=%s | policy=%s",
        settings.app_version,
        settings.llm_provider,
        settings.rules_yaml_path,
    )

    yield  # ── Application runs ─────────────────────────────────────────────

    # Shutdown
    try:
        from app.db.base import close_db
        await close_db()
    except Exception:  # noqa: BLE001
        pass

    try:
        from app.services.redis_client import close_redis
        await close_redis()
    except Exception:  # noqa: BLE001
        pass

    logger.info("LLM Guardrails Gateway shutting down.")


# ── App factory ───────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_title,
        version=settings.app_version,
        lifespan=lifespan,
        description=(
            "Enterprise middleware safety layer for LLMs — enforcing org-specific "
            "governance, compliance, and output-structure policies.\n\n"
            "## Features\n"
            "- **Multi-LLM support**: Gemini, OpenAI, Anthropic, Ollama\n"
            "- **JWT authentication** with role-based access control (Admin / Policy Editor / Viewer)\n"
            "- **Multi-policy engine**: named, versioned YAML policies per department/client\n"
            "- **RAG policy search**: pgvector semantic search over policy rules\n"
            "- **Rate limiting**: Redis sliding-window per-user\n"
            "- **Cost tracking**: token usage and estimated cost per request\n"
            "- **Input guardrails**: jailbreak detection, PII redaction\n"
            "- **Output guardrails**: schema validation, toxicity detection, on-topic enforcement\n"
            "- **Observability**: OpenTelemetry tracing, Prometheus `/metrics`\n"
            "- **Audit trail**: PostgreSQL-backed violation log\n\n"
            "## Auth\n"
            "Use `POST /auth/login` to obtain a bearer token."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        contact={
            "name": "LLM Guardrails Team",
            "url": "https://github.com/your-org/llm-guardrails-gateway",
        },
        license_info={"name": "MIT"},
    )

    # ── CORS ──────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Request tracing middleware ─────────────────────────────────────────────
    from app.observability.middleware import RequestTracingMiddleware
    app.add_middleware(RequestTracingMiddleware)

    # ── Mount routers ─────────────────────────────────────────────────────────
    app.include_router(auth_router)        # /auth/*
    app.include_router(users_router)       # /admin/users/*
    app.include_router(gateway_router)     # /v1/chat, /v1/violations*
    app.include_router(admin_router)       # /admin/*
    app.include_router(policies_router)    # /v1/policies/*
    app.include_router(analytics_router)   # /v1/analytics/*

    # ── Prometheus /metrics ───────────────────────────────────────────────────
    try:
        from prometheus_client import make_asgi_app  # type: ignore
        metrics_app = make_asgi_app()
        app.mount("/metrics", metrics_app)
        logger.info("Prometheus /metrics endpoint mounted.")
    except ImportError:
        logger.warning("prometheus_client not installed — /metrics unavailable.")

    # ── Root redirect ─────────────────────────────────────────────────────────
    @app.get("/", include_in_schema=False)
    async def _root():
        return {
            "service": settings.app_title,
            "version": settings.app_version,
            "docs": "/docs",
            "redoc": "/redoc",
            "metrics": "/metrics",
            "auth": "/auth/login",
        }

    @app.get("/health", include_in_schema=False, tags=["health"])
    async def _health():
        return {"status": "ok", "version": settings.app_version}

    return app


app = create_app()
