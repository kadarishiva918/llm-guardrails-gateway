"""
Tests for Policy CRUD routes (POST, GET, PUT, DELETE, activate, search).

Uses FastAPI's TestClient with a mocked DB session and auth dependencies.
No live PostgreSQL required.
"""
from __future__ import annotations

import uuid
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest_asyncio
from httpx import AsyncClient, ASGITransport


# ── Helpers ───────────────────────────────────────────────────────────────────

VALID_YAML = """
policy:
  name: Test Policy
  version: 1
input_guardrails:
  jailbreak_detection:
    enabled: true
output_guardrails:
  toxicity:
    enabled: true
    threshold: 0.8
""".strip()

INVALID_YAML = "{ bad: yaml: content: ["


def _make_policy(
    slug: str = "test-policy",
    version: int = 1,
    is_active: bool = True,
    is_default: bool = False,
) -> MagicMock:
    """Build a mock Policy ORM object."""
    p = MagicMock()
    p.id = uuid.uuid4()
    p.name = "Test Policy"
    p.slug = slug
    p.version = version
    p.yaml_content = VALID_YAML
    p.description = "A test policy"
    p.department = None
    p.provider_override = None
    p.is_active = is_active
    p.is_default = is_default
    p.created_by_id = None
    p.created_at = datetime.now(timezone.utc)
    p.updated_at = datetime.now(timezone.utc)
    return p


def _make_app_with_mocked_deps():
    """Create a test FastAPI app with mocked DB + auth."""
    from fastapi import FastAPI
    from app.routes.policies import router as policies_router

    app = FastAPI()
    app.include_router(policies_router)
    return app


# ── Validation tests ──────────────────────────────────────────────────────────

class TestPolicyCreate:
    """Pydantic model validation for PolicyCreate."""

    def test_valid_yaml_accepted(self):
        from app.routes.policies import PolicyCreate
        pc = PolicyCreate(name="My Policy", slug="my-policy", yaml_content=VALID_YAML)
        assert pc.slug == "my-policy"

    def test_invalid_yaml_rejected(self):
        from app.routes.policies import PolicyCreate
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            PolicyCreate(name="Bad Policy", slug="bad-policy", yaml_content=INVALID_YAML)

    def test_slug_must_be_lowercase_alphanumeric(self):
        from app.routes.policies import PolicyCreate
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            PolicyCreate(name="X", slug="INVALID SLUG!", yaml_content=VALID_YAML)

    def test_slug_allows_hyphens_and_underscores(self):
        from app.routes.policies import PolicyCreate
        pc = PolicyCreate(name="X", slug="my-policy_v2", yaml_content=VALID_YAML)
        assert pc.slug == "my-policy_v2"

    def test_name_required(self):
        from app.routes.policies import PolicyCreate
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            PolicyCreate(slug="my-policy", yaml_content=VALID_YAML)

    def test_yaml_content_must_be_non_empty(self):
        from app.routes.policies import PolicyCreate
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            PolicyCreate(name="X", slug="my-policy", yaml_content="")


class TestPolicyUpdate:
    """Pydantic model validation for PolicyUpdate."""

    def test_partial_update_valid(self):
        from app.routes.policies import PolicyUpdate
        pu = PolicyUpdate(yaml_content=VALID_YAML, description="New description")
        assert pu.yaml_content == VALID_YAML

    def test_all_fields_optional(self):
        from app.routes.policies import PolicyUpdate
        pu = PolicyUpdate()
        assert pu.yaml_content is None
        assert pu.description is None

    def test_invalid_yaml_rejected_in_update(self):
        from app.routes.policies import PolicyUpdate
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            PolicyUpdate(yaml_content=INVALID_YAML)


# ── Route handler tests (mocked DB + auth) ────────────────────────────────────

@pytest.fixture
def mock_admin_user():
    """Return a mock admin User for dependency injection."""
    user = MagicMock()
    user.id = uuid.uuid4()
    user.username = "testadmin"
    user.role = "admin"
    user.is_active = True
    return user


@pytest.fixture
def mock_db_session():
    """Return a mock AsyncSession."""
    session = AsyncMock()
    session.execute = AsyncMock()
    session.add = MagicMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    session.flush = AsyncMock()
    return session


class TestListPoliciesEndpoint:
    """GET /v1/policies"""

    @pytest.mark.asyncio
    async def test_list_returns_policies(self, mock_admin_user, mock_db_session):
        from app.routes.policies import list_policies

        policies = [_make_policy("default"), _make_policy("customer-a")]

        # Mock the DB query result
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = policies
        mock_db_session.execute.return_value = mock_result

        result = await list_policies(
            department=None,
            is_active=True,
            is_default=None,
            skip=0,
            limit=50,
            _=mock_admin_user,
            db=mock_db_session,
        )
        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_list_empty_returns_empty_list(self, mock_admin_user, mock_db_session):
        from app.routes.policies import list_policies

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db_session.execute.return_value = mock_result

        result = await list_policies(
            department=None,
            is_active=True,
            is_default=None,
            skip=0,
            limit=50,
            _=mock_admin_user,
            db=mock_db_session,
        )
        assert result == []


class TestGetPolicyEndpoint:
    """GET /v1/policies/{slug}"""

    @pytest.mark.asyncio
    async def test_get_existing_policy(self, mock_admin_user, mock_db_session):
        from app.routes.policies import get_policy

        policy = _make_policy("default")
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = policy
        mock_db_session.execute.return_value = mock_result

        result = await get_policy(
            slug="default",
            _=mock_admin_user,
            db=mock_db_session,
        )
        # result is a PolicyResponse Pydantic model
        assert result.slug == "default"

    @pytest.mark.asyncio
    async def test_get_nonexistent_policy_raises_404(self, mock_admin_user, mock_db_session):
        from app.routes.policies import get_policy
        from fastapi import HTTPException

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result

        with pytest.raises(HTTPException) as exc_info:
            await get_policy(
                slug="nonexistent",
                _=mock_admin_user,
                db=mock_db_session,
            )
        assert exc_info.value.status_code == 404


class TestCreatePolicyEndpoint:
    """POST /v1/policies"""

    @pytest.mark.asyncio
    async def test_create_policy_success(self, mock_admin_user, mock_db_session):
        from app.routes.policies import PolicyCreate, create_policy
        from fastapi import BackgroundTasks

        # Simulate: slug not taken
        slug_check = MagicMock()
        slug_check.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = slug_check

        payload = PolicyCreate(
            name="New Policy",
            slug="new-policy",
            yaml_content=VALID_YAML,
            description="Test",
        )
        bg = BackgroundTasks()

        with patch("app.routes.policies.embed_policy"):
            result = await create_policy(
                body=payload,
                background_tasks=bg,
                current_user=mock_admin_user,
                db=mock_db_session,
            )

        mock_db_session.add.assert_called_once()
        mock_db_session.flush.assert_awaited_once()
        assert result.slug == "new-policy"

    @pytest.mark.asyncio
    async def test_create_policy_duplicate_slug_raises_409(self, mock_admin_user, mock_db_session):
        from app.routes.policies import PolicyCreate, create_policy
        from fastapi import BackgroundTasks, HTTPException

        existing = _make_policy("existing")
        slug_check = MagicMock()
        slug_check.scalar_one_or_none.return_value = existing
        mock_db_session.execute.return_value = slug_check

        payload = PolicyCreate(
            name="Duplicate", slug="existing", yaml_content=VALID_YAML
        )
        bg = BackgroundTasks()

        with pytest.raises(HTTPException) as exc_info:
            await create_policy(
                body=payload,
                background_tasks=bg,
                current_user=mock_admin_user,
                db=mock_db_session,
            )
        assert exc_info.value.status_code == 409


class TestDeletePolicyEndpoint:
    """DELETE /v1/policies/{slug} — actual function: deactivate_policy (204 No Content)"""

    @pytest.mark.asyncio
    async def test_delete_nonexistent_policy_raises_404(self, mock_admin_user, mock_db_session):
        from app.routes.policies import deactivate_policy
        from fastapi import HTTPException

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db_session.execute.return_value = mock_result

        with pytest.raises(HTTPException) as exc_info:
            await deactivate_policy(
                slug="ghost",
                current_user=mock_admin_user,
                db=mock_db_session,
            )
        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_existing_policy_deactivates(self, mock_admin_user, mock_db_session):
        from app.routes.policies import deactivate_policy

        p1 = _make_policy("target", version=1)
        p2 = _make_policy("target", version=2)

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [p1, p2]
        mock_db_session.execute.return_value = mock_result

        # deactivate_policy returns None (HTTP 204 No Content)
        result = await deactivate_policy(
            slug="target",
            current_user=mock_admin_user,
            db=mock_db_session,
        )

        # All versions deactivated, commit called
        assert not p1.is_active
        assert not p2.is_active
        mock_db_session.commit.assert_awaited_once()
        assert result is None


# ── YAML validator ────────────────────────────────────────────────────────────

class TestYAMLValidator:
    """Standalone tests for the YAML validation logic in PolicyCreate."""

    def test_accepts_multiline_yaml(self):
        from app.routes.policies import PolicyCreate
        yaml_str = "key: value\nother: thing"
        pc = PolicyCreate(name="X", slug="slug-x", yaml_content=yaml_str)
        assert pc.yaml_content == yaml_str

    def test_accepts_nested_yaml(self):
        from app.routes.policies import PolicyCreate
        nested = "outer:\n  inner:\n    deep: value"
        pc = PolicyCreate(name="X", slug="slug-x", yaml_content=nested)
        assert "outer" in pc.yaml_content

    def test_rejects_yaml_with_unclosed_bracket(self):
        from app.routes.policies import PolicyCreate
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            PolicyCreate(name="X", slug="slug-x", yaml_content="[unclosed")
