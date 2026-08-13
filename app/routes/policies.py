"""
Policy management routes — CRUD, versioning, and RAG search.

Endpoints:
  GET    /v1/policies                        — list all policies (viewer+)
  POST   /v1/policies                        — create new policy (policy_editor+)
  GET    /v1/policies/search                 — RAG semantic search (viewer+)
  GET    /v1/policies/{slug}                 — get active version (viewer+)
  GET    /v1/policies/{slug}/history         — version history (viewer+)
  PUT    /v1/policies/{slug}                 — new version of existing policy (policy_editor+)
  DELETE /v1/policies/{slug}                 — deactivate all versions (admin)
  POST   /v1/policies/{slug}/activate/{ver}  — activate a specific version (admin)

Policy versioning model:
  - Each policy has a slug (URL-safe ID) and an integer version.
  - (slug, version) is unique. Creating a new version bumps the integer.
  - Exactly one version per slug can be is_active=True.
  - Embeddings are generated asynchronously after save (background task).
"""
from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional

import yaml
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.db.base import get_db
from app.db.models import Policy, User
from app.services.rag import embed_policy, search_policies

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/policies", tags=["policies"])

# ── Role guards ───────────────────────────────────────────────────────────────

_viewer_plus = require_role("admin", "policy_editor", "viewer")
_editor_plus  = require_role("admin", "policy_editor")
_admin_only   = require_role("admin")


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class PolicyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    slug: str = Field(..., min_length=1, max_length=64, pattern=r"^[a-z0-9_-]+$")
    yaml_content: str = Field(..., min_length=10)
    description: Optional[str] = None
    department: Optional[str] = None
    provider_override: Optional[str] = None
    is_default: bool = False

    @field_validator("yaml_content")
    @classmethod
    def validate_yaml(cls, v: str) -> str:
        try:
            parsed = yaml.safe_load(v)
            if not isinstance(parsed, dict):
                raise ValueError("Policy YAML must be a mapping at the top level.")
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid YAML: {exc}") from exc
        return v


class PolicyUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=128)
    yaml_content: Optional[str] = None
    description: Optional[str] = None
    department: Optional[str] = None
    provider_override: Optional[str] = None

    @field_validator("yaml_content")
    @classmethod
    def validate_yaml(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        try:
            parsed = yaml.safe_load(v)
            if not isinstance(parsed, dict):
                raise ValueError("Policy YAML must be a mapping.")
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid YAML: {exc}") from exc
        return v


class PolicyResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    version: int
    description: Optional[str]
    department: Optional[str]
    is_active: bool
    is_default: bool
    provider_override: Optional[str]
    created_at: Any
    updated_at: Any
    yaml_content: str

    model_config = {"from_attributes": True}


class PolicySummary(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    version: int
    description: Optional[str]
    department: Optional[str]
    is_active: bool
    is_default: bool
    provider_override: Optional[str]
    created_at: Any
    updated_at: Any

    model_config = {"from_attributes": True}


class PolicySearchResult(BaseModel):
    chunk_text: str
    chunk_type: str
    policy_id: str
    policy_slug: str
    policy_name: str
    similarity: float


# ── Helper ────────────────────────────────────────────────────────────────────

async def _get_active_policy(slug: str, db: AsyncSession) -> Policy:
    result = await db.execute(
        select(Policy).where(Policy.slug == slug, Policy.is_active == True)
    )
    policy = result.scalar_one_or_none()
    if policy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active policy with slug '{slug}'.",
        )
    return policy


async def _deactivate_all_versions(slug: str, db: AsyncSession) -> None:
    """Set is_active=False on every version of a slug."""
    result = await db.execute(select(Policy).where(Policy.slug == slug))
    for p in result.scalars().all():
        p.is_active = False


# ── Background embed helper ────────────────────────────────────────────────────

async def _embed_policy_bg(policy_id: uuid.UUID) -> None:
    """Background task: embed policy after save (separate session)."""
    from app.db.base import get_session_factory
    session_factory = get_session_factory()
    async with session_factory() as session:
        result = await session.execute(select(Policy).where(Policy.id == policy_id))
        policy = result.scalar_one_or_none()
        if policy:
            try:
                count = await embed_policy(policy, session)
                await session.commit()
                logger.info("Background embed: %d chunks for policy %s", count, policy.slug)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Background embed failed for policy %s: %s", policy.slug, exc)


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get(
    "",
    response_model=List[PolicySummary],
    summary="List all policies",
    description=(
        "Returns all policy documents. Use ?department=<dept> or "
        "?is_active=true to filter. Includes all versions."
    ),
)
async def list_policies(
    department: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(None),
    is_default: Optional[bool] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _: User = Depends(_viewer_plus),
    db: AsyncSession = Depends(get_db),
) -> List[PolicySummary]:
    q = select(Policy)
    if department:
        q = q.where(Policy.department == department)
    if is_active is not None:
        q = q.where(Policy.is_active == is_active)
    if is_default is not None:
        q = q.where(Policy.is_default == is_default)
    q = q.order_by(Policy.slug, Policy.version.desc()).offset(skip).limit(limit)
    result = await db.execute(q)
    return [PolicySummary.model_validate(p) for p in result.scalars().all()]


@router.get(
    "/search",
    response_model=List[PolicySearchResult],
    summary="Semantic policy search (RAG)",
    description=(
        "Embed the query and find the most semantically similar policy rules. "
        "Useful for discovering which policy applies before sending a request. "
        "Requires sentence-transformers to be installed."
    ),
)
async def search_policy_rules(
    q: str = Query(..., min_length=3, description="Search query or prompt text"),
    top_k: int = Query(5, ge=1, le=20),
    policy_slug: Optional[str] = Query(None, description="Restrict search to this policy slug"),
    _: User = Depends(_viewer_plus),
    db: AsyncSession = Depends(get_db),
) -> List[PolicySearchResult]:
    try:
        results = await search_policies(q, db, top_k=top_k, policy_slug=policy_slug)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"RAG search unavailable: {exc}",
        ) from exc
    return [PolicySearchResult(**r) for r in results]


@router.post(
    "",
    response_model=PolicyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new policy",
    description=(
        "Create a named policy set (version 1). The slug must be unique. "
        "Set is_default=true to make this the fallback policy. "
        "Embeddings are generated asynchronously."
    ),
)
async def create_policy(
    body: PolicyCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(_editor_plus),
    db: AsyncSession = Depends(get_db),
) -> PolicyResponse:
    # Check slug uniqueness
    existing = await db.execute(select(Policy).where(Policy.slug == body.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Policy slug '{body.slug}' already exists. Use PUT to create a new version.",
        )

    # If this is the new default, unset others
    if body.is_default:
        result = await db.execute(select(Policy).where(Policy.is_default == True))
        for p in result.scalars().all():
            p.is_default = False

    policy = Policy(
        name=body.name,
        slug=body.slug,
        version=1,
        yaml_content=body.yaml_content,
        description=body.description,
        department=body.department,
        provider_override=body.provider_override,
        is_active=True,  # first version is active by default
        is_default=body.is_default,
        created_by_id=current_user.id,
    )
    db.add(policy)
    await db.flush()

    logger.info(
        "Policy created | slug=%s | v=%d | user=%s",
        policy.slug, policy.version, current_user.username,
    )

    # Queue background embedding
    background_tasks.add_task(_embed_policy_bg, policy.id)

    return PolicyResponse.model_validate(policy)


@router.get(
    "/{slug}",
    response_model=PolicyResponse,
    summary="Get active policy by slug",
)
async def get_policy(
    slug: str,
    _: User = Depends(_viewer_plus),
    db: AsyncSession = Depends(get_db),
) -> PolicyResponse:
    policy = await _get_active_policy(slug, db)
    return PolicyResponse.model_validate(policy)


@router.get(
    "/{slug}/history",
    response_model=List[PolicySummary],
    summary="Get version history for a policy slug",
)
async def get_policy_history(
    slug: str,
    _: User = Depends(_viewer_plus),
    db: AsyncSession = Depends(get_db),
) -> List[PolicySummary]:
    result = await db.execute(
        select(Policy).where(Policy.slug == slug).order_by(Policy.version.desc())
    )
    policies = result.scalars().all()
    if not policies:
        raise HTTPException(status_code=404, detail=f"No policy with slug '{slug}'.")
    return [PolicySummary.model_validate(p) for p in policies]


@router.put(
    "/{slug}",
    response_model=PolicyResponse,
    summary="Create a new version of an existing policy",
    description=(
        "Bumps the version number, marks the new version active, "
        "and marks the previous version inactive. "
        "Old versions remain in history."
    ),
)
async def update_policy(
    slug: str,
    body: PolicyUpdate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(_editor_plus),
    db: AsyncSession = Depends(get_db),
) -> PolicyResponse:
    # Get current active version
    current = await _get_active_policy(slug, db)

    # Find max version for this slug
    result = await db.execute(
        select(func.max(Policy.version)).where(Policy.slug == slug)
    )
    max_version = result.scalar_one() or current.version

    # Deactivate all existing versions
    await _deactivate_all_versions(slug, db)

    # Create new version
    new_policy = Policy(
        name=body.name or current.name,
        slug=slug,
        version=max_version + 1,
        yaml_content=body.yaml_content or current.yaml_content,
        description=body.description if body.description is not None else current.description,
        department=body.department if body.department is not None else current.department,
        provider_override=body.provider_override if body.provider_override is not None else current.provider_override,
        is_active=True,
        is_default=current.is_default,
        created_by_id=current_user.id,
    )
    db.add(new_policy)
    await db.flush()

    logger.info(
        "Policy updated | slug=%s | v=%d → v=%d | user=%s",
        slug, current.version, new_policy.version, current_user.username,
    )

    background_tasks.add_task(_embed_policy_bg, new_policy.id)

    return PolicyResponse.model_validate(new_policy)


@router.post(
    "/{slug}/activate/{version}",
    response_model=PolicyResponse,
    summary="Activate a specific policy version",
    description="Deactivates the current version and activates the specified one. Admin only.",
)
async def activate_policy_version(
    slug: str,
    version: int,
    _: User = Depends(_admin_only),
    db: AsyncSession = Depends(get_db),
) -> PolicyResponse:
    result = await db.execute(
        select(Policy).where(Policy.slug == slug, Policy.version == version)
    )
    target = result.scalar_one_or_none()
    if target is None:
        raise HTTPException(
            status_code=404,
            detail=f"Policy '{slug}' version {version} not found.",
        )

    await _deactivate_all_versions(slug, db)
    target.is_active = True

    logger.info("Policy activated | slug=%s | version=%d", slug, version)
    return PolicyResponse.model_validate(target)


@router.delete(
    "/{slug}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate all versions of a policy",
    description="Soft-delete: sets is_active=False on all versions. Admin only.",
)
async def deactivate_policy(
    slug: str,
    current_user: User = Depends(_admin_only),
    db: AsyncSession = Depends(get_db),
) -> None:
    result = await db.execute(select(Policy).where(Policy.slug == slug))
    policies = result.scalars().all()
    if not policies:
        raise HTTPException(status_code=404, detail=f"No policy with slug '{slug}'.")
    for p in policies:
        p.is_active = False
    logger.info("Policy deactivated | slug=%s | user=%s", slug, current_user.username)
