"""Multi-tenant identity tests.

P04-009 / P04-010 / P04-011 / P04-012 / P04-013 / P04-014 / P04-015

Covers:
- Organization / Membership / Role schema validation
- Repository protected-field enforcement
- Tenant context resolution
- Organization API routes (integration; skipped without PostgreSQL)
- Negative cross-tenant authorization scenarios
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from invoicetruth.auth.authorization import AuthorizationService, require_capability
from invoicetruth.auth.session import SessionContext
from invoicetruth.db.organization_repository import (
    MembershipRepository,
    OrganizationRepository,
)
from invoicetruth.identity.schemas import (
    MembershipCreate,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    RoleAssignment,
)
from invoicetruth.identity.tenant_context import (
    TenantContext,
    TenantContextError,
    TenantContextResolver,
    resolve_tenant_context,
)

# ------------------------------------------------------------------
# Organization schema validation tests
# ------------------------------------------------------------------


def test_organization_create_valid() -> None:
    org = OrganizationCreate(
        name="  Acme Contracting Ltd  ",
        slug="  ACME-Contracting  ",
        country="us",
        default_currency="usd",
    )
    assert org.name == "Acme Contracting Ltd"
    assert org.slug == "acme-contracting"
    assert org.country == "US"
    assert org.default_currency == "USD"


def test_organization_create_rejects_empty_name() -> None:
    with pytest.raises(ValidationError):
        OrganizationCreate(name="", slug="acme")


def test_organization_create_rejects_slug_too_short() -> None:
    with pytest.raises(ValidationError):
        OrganizationCreate(name="Acme", slug="a")


def test_organization_create_rejects_invalid_country() -> None:
    with pytest.raises(ValidationError):
        OrganizationCreate(name="Acme", slug="acme", country="USA")


def test_organization_create_rejects_invalid_currency() -> None:
    with pytest.raises(ValidationError):
        OrganizationCreate(name="Acme", slug="acme", default_currency="dollars")


def test_organization_update_partial() -> None:
    update = OrganizationUpdate(name="New Name")
    assert org_update_name(update) == "New Name"


def org_update_name(update: OrganizationUpdate) -> str:
    return update.name


def test_organization_response_valid() -> None:
    response = OrganizationResponse(
        id=uuid4(),
        name="Acme Contracting Ltd",
        slug="acme-contracting",
        status="active",
        country="US",
        timezone="America/New_York",
        default_currency="USD",
        created_at="2026-12-02T00:00:00+00:00",
        updated_at="2026-12-02T00:00:00+00:00",
    )
    assert response.status == "active"
    assert response.slug == "acme-contracting"


# ------------------------------------------------------------------
# Membership schema validation tests
# ------------------------------------------------------------------


def test_membership_create_valid() -> None:
    m = MembershipCreate(
        user_id=uuid4(),
        organization_id=uuid4(),
        role="member",
    )
    assert m.role == "member"


def test_membership_create_default_role() -> None:
    m = MembershipCreate(user_id=uuid4(), organization_id=uuid4())
    assert m.role == "member"


def test_role_assignment_valid() -> None:
    r = RoleAssignment(role="owner")
    assert r.role == "owner"


def test_role_assignment_rejects_empty() -> None:
    with pytest.raises(ValidationError):
        RoleAssignment(role="")


# ------------------------------------------------------------------
# Repository protected-field enforcement tests
# ------------------------------------------------------------------


def test_organization_reject_protected_fields_allows_public() -> None:
    OrganizationRepository.reject_protected_fields({"name": "New Name"})


def test_organization_reject_protected_fields_rejects_id() -> None:
    with pytest.raises(ValueError, match="id"):
        OrganizationRepository.reject_protected_fields({"id": str(uuid4())})


def test_organization_reject_protected_fields_rejects_slug() -> None:
    with pytest.raises(ValueError, match="slug"):
        OrganizationRepository.reject_protected_fields({"slug": "new-slug"})


def test_organization_reject_protected_fields_rejects_timestamps() -> None:
    with pytest.raises(ValueError, match="created_at"):
        OrganizationRepository.reject_protected_fields({"created_at": "2026-01-01"})
    with pytest.raises(ValueError, match="updated_at"):
        OrganizationRepository.reject_protected_fields({"updated_at": "2026-01-01"})


def test_organization_reject_protected_fields_rejects_soft_delete() -> None:
    with pytest.raises(ValueError, match="is_deleted"):
        OrganizationRepository.reject_protected_fields({"is_deleted": True})
    with pytest.raises(ValueError, match="deleted_at"):
        OrganizationRepository.reject_protected_fields({"deleted_at": "2026-01-01"})


def test_membership_reject_protected_fields_allows_role() -> None:
    MembershipRepository.reject_protected_fields({"role": "admin"})


def test_membership_reject_protected_fields_rejects_ids() -> None:
    with pytest.raises(ValueError, match="user_id"):
        MembershipRepository.reject_protected_fields({"user_id": str(uuid4())})
    with pytest.raises(ValueError, match="organization_id"):
        MembershipRepository.reject_protected_fields({"organization_id": str(uuid4())})


def test_membership_reject_protected_fields_rejects_timestamps_and_delete() -> None:
    with pytest.raises(ValueError, match="created_at"):
        MembershipRepository.reject_protected_fields({"created_at": "2026-01-01"})
    with pytest.raises(ValueError, match="updated_at"):
        MembershipRepository.reject_protected_fields({"updated_at": "2026-01-01"})
    with pytest.raises(ValueError, match="is_deleted"):
        MembershipRepository.reject_protected_fields({"is_deleted": True})
    with pytest.raises(ValueError, match="deleted_at"):
        MembershipRepository.reject_protected_fields({"deleted_at": "2026-01-01"})


# ------------------------------------------------------------------
# Tenant context resolver tests
# ------------------------------------------------------------------


def test_tenant_context_resolver_valid() -> None:
    resolver = TenantContextResolver(
        user_id=uuid4(),
        organization_id=uuid4(),
        organization_slug="acme",
        role="owner",
        membership_id=uuid4(),
    )
    ctx = resolver.resolve()
    assert ctx.role == "owner"
    assert ctx.organization_slug == "acme"
    assert ctx.tenant_id == ctx.organization_id


def test_tenant_context_resolver_rejects_missing_user() -> None:
    resolver = TenantContextResolver(
        user_id=None,
        organization_id=uuid4(),
        organization_slug="acme",
        role="owner",
        membership_id=uuid4(),
    )
    with pytest.raises(TenantContextError, match="User identity is required"):
        resolver.resolve()


def test_tenant_context_resolver_rejects_missing_membership() -> None:
    resolver = TenantContextResolver(
        user_id=uuid4(),
        organization_id=uuid4(),
        organization_slug="acme",
        role="owner",
        membership_id=None,
    )
    with pytest.raises(TenantContextError, match="membership identity is required"):
        resolver.resolve()


def test_tenant_context_tenant_id_alias() -> None:
    org_id = uuid4()
    ctx = TenantContext(
        user_id=uuid4(),
        organization_id=org_id,
        organization_slug="acme",
        role="member",
        membership_id=uuid4(),
    )
    assert ctx.tenant_id == org_id


def test_authorization_service_requires_a_current_database_grant() -> None:
    database = Mock()
    database.scalar.return_value = uuid4()
    service = AuthorizationService(database)
    user_id = uuid4()
    organization_id = uuid4()

    assert service.has_capability(
        user_id=user_id,
        organization_id=organization_id,
        capability="organization.read",
    )
    statement = database.scalar.call_args.args[0]
    sql = str(statement.compile(compile_kwargs={"literal_binds": True}))
    assert "memberships.status = 'active'" in sql
    assert "memberships.organization_id" in sql
    assert "roles.organization_id" in sql


def test_authorization_service_denies_missing_grant_and_wildcards() -> None:
    database = Mock()
    database.scalar.return_value = None
    service = AuthorizationService(database)

    assert not service.has_capability(
        user_id=uuid4(),
        organization_id=uuid4(),
        capability="organization.read",
    )
    assert not service.has_capability(
        user_id=uuid4(),
        organization_id=uuid4(),
        capability="organization.*",
    )
    assert not service.has_capability(
        user_id=uuid4(),
        organization_id=uuid4(),
        capability="unregistered.permission",
    )
    assert database.scalar.call_count == 1


def test_authorization_rejects_tenant_different_from_active_session() -> None:
    from invoicetruth.core.errors import AppError

    with pytest.raises(AppError) as error:
        require_capability(
            SessionContext(
                session_id="opaque",
                user_id=str(uuid4()),
                organization_id=str(uuid4()),
            ),
            "organization.read",
            organization_id=uuid4(),
            db=Mock(),
        )
    assert error.value.status == 403


def test_require_capability_denies_missing_session_identity() -> None:
    database = Mock()

    from invoicetruth.core.errors import AppError

    with pytest.raises(AppError) as error:
        require_capability(
            SessionContext(session_id="opaque", user_id=None, organization_id=None),
            "organization.read",
            db=database,
        )
    assert error.value.status == 403
    database.scalar.assert_not_called()


def test_database_tenant_resolution_checks_membership_for_requested_org(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id, organization_id, membership_id = uuid4(), uuid4(), uuid4()
    user = SimpleNamespace(id=user_id)
    organization = SimpleNamespace(id=organization_id, slug="acme")
    membership = SimpleNamespace(id=membership_id, role="member")
    resolved: list[tuple[object, ...]] = []

    def resolve(self: MembershipRepository, *, user_id: object, organization_id: object):
        resolved.append((user_id, organization_id))
        return user, organization, membership

    monkeypatch.setattr(MembershipRepository, "get_verified_tenant_context_values", resolve)
    context = resolve_tenant_context(
        session_context=SessionContext(
            session_id="opaque",
            user_id=str(user_id),
            organization_id=str(organization_id),
        ),
        requested_organization_id=organization_id,
        db=Mock(),
    )

    assert resolved == [(user_id, organization_id)]
    assert context.user_id == user_id
    assert context.organization_id == organization_id
    assert context.membership_id == membership_id


def test_database_tenant_resolution_rejects_unselected_tenant_before_lookup() -> None:
    database = Mock()
    with pytest.raises(TenantContextError, match="not the active session organization"):
        resolve_tenant_context(
            session_context=SessionContext(
                session_id="opaque",
                user_id=str(uuid4()),
                organization_id=str(uuid4()),
            ),
            requested_organization_id=uuid4(),
            db=database,
        )
    database.execute.assert_not_called()


def test_database_tenant_resolution_denies_missing_membership(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requested_organization_id = uuid4()
    monkeypatch.setattr(
        MembershipRepository,
        "get_verified_tenant_context_values",
        lambda self, **kwargs: None,
    )
    with pytest.raises(TenantContextError, match="active organization membership"):
        resolve_tenant_context(
            session_context=SessionContext(
                session_id="opaque",
                user_id=str(uuid4()),
                organization_id=str(requested_organization_id),
            ),
            requested_organization_id=requested_organization_id,
            db=Mock(),
        )


# ------------------------------------------------------------------
# Integration tests (require PostgreSQL)
# ------------------------------------------------------------------


@pytest.mark.integration
def test_organization_router_is_registered() -> None:
    """Verify the organizations router is importable and configured."""
    from invoicetruth.api.routes.organizations import router

    assert router is not None
    assert router.prefix == "/api/v1/organizations"


def test_protected_tenant_and_admin_routes_fail_closed_without_session(
    client: TestClient,
) -> None:
    membership_id = uuid4()
    user_id = uuid4()

    responses = [
        client.get(f"/api/v1/organizations/{uuid4()}"),
        client.patch(f"/api/v1/organizations/{uuid4()}", json={"name": "Changed"}),
        client.get(f"/api/v1/organizations/{uuid4()}/memberships"),
        client.patch(
            f"/api/v1/organizations/memberships/{membership_id}/role",
            json={"role": "owner"},
        ),
        client.get(f"/api/v1/users/{user_id}"),
    ]

    assert all(response.status_code >= 400 for response in responses)
