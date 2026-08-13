"""
Admin Routes — policy management and health-check endpoints.

Tags: "admin"
"""
from __future__ import annotations

from fastapi import APIRouter

from app.config import get_settings
from app.models.schemas import PolicyReloadResponse
from app.policy import policy_engine as pe

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post(
    "/reload-policy",
    response_model=PolicyReloadResponse,
    summary="Hot-reload policy rules from disk",
    description=(
        "Re-reads ``rules.yaml`` from disk without restarting the server. "
        "Use this after editing the policy file to apply changes immediately."
    ),
)
async def reload_policy() -> PolicyReloadResponse:
    try:
        settings = get_settings()
        pe.load_policy(settings.rules_yaml_path)
        return PolicyReloadResponse(success=True, message="Policy reloaded successfully.")
    except Exception as exc:  # noqa: BLE001
        return PolicyReloadResponse(success=False, message=str(exc))


@router.get(
    "/policy",
    summary="View current active policy",
    description="Returns the currently loaded policy rules as JSON.",
    tags=["admin"],
)
async def get_policy() -> dict:
    return pe.get_policy()


@router.get(
    "/health",
    summary="Health check",
    description="Returns 200 OK when the service is running.",
    tags=["admin"],
)
async def health() -> dict:
    return {"status": "ok", "version": get_settings().app_version}
