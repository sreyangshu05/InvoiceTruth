from __future__ import annotations

import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from invoicetruth.admincontrol.domain.models import (
    AdministrativeAuditEvent,
    AdministrativeSession,
    PlatformRole,
    PlatformStaffIdentity,
    PlatformUserAssignment,
)
from invoicetruth.api.app import create_app
from invoicetruth.auth.authorization import ORGANIZATION_PERMISSIONS
from invoicetruth.auth.session import csrf_cookie_name
from invoicetruth.core.config import get_settings
from invoicetruth.db.models import (
    BrowserSession,
    DashboardPreference,
    Document,
    DocumentAuditEvent,
    DocumentDuplicateReview,
    DocumentVersion,
    IdentityAuditEvent,
    Membership,
    Organization,
    OrganizationInvitation,
    Role,
    RolePermission,
    User,
)
from invoicetruth.db.session import get_session
from invoicetruth.identity.role_templates import OWNER_PERMISSIONS, ROLE_TEMPLATES
from invoicetruth.workflowflow.domain.models import WorkflowAuditEvent


@pytest.fixture()
def authenticated_tenant_client() -> Iterator[tuple[TestClient, str]]:
    from invoicetruth.truthocr.providers.registry import shutdown_provider_registry

    shutdown_provider_registry()
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(
        engine,
        "connect",
        lambda connection, _: (
            connection.create_function("gen_random_uuid", 0, lambda: uuid4().hex),
            connection.create_function("now", 0, lambda: datetime.now(UTC).isoformat(sep=" ")),
        ),
    )
    tables = [
        User.__table__,
        Organization.__table__,
        Document.__table__,
        DocumentVersion.__table__,
        DocumentDuplicateReview.__table__,
        DocumentAuditEvent.__table__,
        Membership.__table__,
        Role.__table__,
        RolePermission.__table__,
        IdentityAuditEvent.__table__,
        BrowserSession.__table__,
        DashboardPreference.__table__,
        OrganizationInvitation.__table__,
        PlatformRole.__table__,
        PlatformStaffIdentity.__table__,
        PlatformUserAssignment.__table__,
        AdministrativeSession.__table__,
        AdministrativeAuditEvent.__table__,
    ]
    # Dashboard summaries query these optional source modules. Creating their
    # tables keeps this lightweight SQLite fixture representative of an empty
    # but fully migrated workspace.
    from invoicetruth.entitylink.domain.models import Entity
    from invoicetruth.paymatch.domain.models import (
        BankTransaction,
        PaymentObligation,
        PaymentRecord,
        ReconciliationException,
    )
    from invoicetruth.purchaseverify.domain.models import PurchaseInvoice
    from invoicetruth.workflowflow.domain.models import WorkflowTask
    from invoicetruth.workflowflow.domain.models import WorkflowAuditEvent

    tables.extend(
        model.__table__
        for model in (
            PurchaseInvoice,
            Entity,
            PaymentObligation,
            PaymentRecord,
            BankTransaction,
            ReconciliationException,
            WorkflowTask,
            WorkflowAuditEvent,
        )
    )
    for table in tables:
        table.create(engine)

    user_id, org_a_id, org_b_id, role_id, member_role_id, second_user_id = (
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
    )
    raw_session = "authenticated-test-session-secret"
    csrf_secret = "authenticated-test-csrf-secret"
    now = datetime.now(UTC)
    session = Session(engine, expire_on_commit=False)
    session.add_all(
        [
            User(
                id=user_id,
                email="tenant-user@example.com",
                email_lower="tenant-user@example.com",
                account_status="active",
                verification_state="verified",
            ),
            User(
                id=second_user_id,
                email="member-user@example.com",
                email_lower="member-user@example.com",
                account_status="active",
                verification_state="verified",
            ),
            Organization(id=org_a_id, name="Tenant A", slug="tenant-a"),
            Organization(id=org_b_id, name="Tenant B", slug="tenant-b"),
            Membership(
                id=uuid4(),
                user_id=user_id,
                organization_id=org_a_id,
                role="owner",
                status="active",
            ),
            Membership(
                id=uuid4(),
                user_id=second_user_id,
                organization_id=org_a_id,
                role="member",
                status="active",
            ),
            Membership(
                id=uuid4(),
                user_id=user_id,
                organization_id=org_b_id,
                role="member",
                status="active",
            ),
            Role(id=role_id, name="owner", organization_id=org_a_id, is_system=False),
            Role(id=member_role_id, name="member", organization_id=org_a_id, is_system=False),
            RolePermission(id=uuid4(), role_id=role_id, permission="organization.read"),
            RolePermission(id=uuid4(), role_id=role_id, permission="membership.invite"),
            RolePermission(id=uuid4(), role_id=role_id, permission="membership.read"),
            RolePermission(id=uuid4(), role_id=role_id, permission="membership.manage"),
            RolePermission(id=uuid4(), role_id=role_id, permission="membership.transfer_owner"),
            RolePermission(id=uuid4(), role_id=member_role_id, permission="organization.read"),
            BrowserSession(
                id=uuid4(),
                user_id=user_id,
                organization_id=org_a_id,
                session_digest=hashlib.sha256(raw_session.encode()).hexdigest(),
                csrf_digest=hashlib.sha256(csrf_secret.encode()).hexdigest(),
                created_at=now,
                last_seen_at=now,
                idle_expires_at=now + timedelta(minutes=30),
                absolute_expires_at=now + timedelta(hours=12),
            ),
        ]
    )
    session.commit()

    app = create_app()

    def override_session() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_session] = override_session
    app.state.test_db = session
    with TestClient(app) as client:
        client.cookies.set(get_settings().session_cookie_name, raw_session)
        client.cookies.set(csrf_cookie_name(get_settings()), csrf_secret)
        yield client, str(org_b_id)
    session.close()
    engine.dispose()
    shutdown_provider_registry()


def test_authenticated_active_tenant_read_is_allowed(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    response = client.get("/api/v1/organizations/" + _active_org_id(client))
    assert response.status_code == 200
    assert response.json()["slug"] == "tenant-a"


def test_dashboard_preferences_are_persisted_per_user_and_tenant_with_csrf(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    organization_id = _active_org_id(client)
    url = f"/api/v1/organizations/{organization_id}/dashboard/preferences"
    initial = client.get(url)
    assert initial.status_code == 200
    assert "documentsReceived" in initial.json()["visible_sections"]

    body = {"visible_sections": ["documentsReceived", "actionCenter"]}
    rejected = client.put(url, json=body)
    assert rejected.status_code == 403

    saved = client.put(
        url,
        json=body,
        headers={
            "X-CSRF-Token": "authenticated-test-csrf-secret",
            "Origin": "http://127.0.0.1:5173",
        },
    )
    assert saved.status_code == 200
    assert saved.json()["visible_sections"] == body["visible_sections"]
    assert client.get(url).json()["visible_sections"] == body["visible_sections"]

    other_tenant = client.get(f"/api/v1/organizations/{other_org_id}/dashboard/preferences")
    assert other_tenant.status_code == 403


def test_authenticated_user_cannot_read_another_member_tenant(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    response = client.get(f"/api/v1/organizations/{other_org_id}")
    assert response.status_code == 403


def test_capability_feed_is_server_resolved_and_active_tenant_scoped(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    organization_id = _active_org_id(client)
    response = client.get(f"/api/v1/organizations/{organization_id}/capabilities")
    assert response.status_code == 200
    assert set(response.json()["items"]) == {
        "organization.read",
        "membership.invite",
        "membership.read",
        "membership.manage",
        "membership.transfer_owner",
    }
    denied = client.get(f"/api/v1/organizations/{other_org_id}/capabilities")
    # Tenant existence is concealed consistently with organization reads.
    assert denied.status_code == 404


def test_dashboard_api_enforces_the_server_active_tenant(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    response = client.get(f"/api/v1/organizations/{other_org_id}/dashboard/summary")
    assert response.status_code == 403


def test_member_list_requires_tenant_membership_and_returns_scoped_members(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    organization_id = _active_org_id(client)
    response = client.get(f"/api/v1/organizations/{organization_id}/members")
    assert response.status_code == 200
    assert {item["email"] for item in response.json()["items"]} == {
        "tenant-user@example.com",
        "member-user@example.com",
    }
    denied = client.get(f"/api/v1/organizations/{other_org_id}/members")
    assert denied.status_code == 403


def test_member_suspension_is_audited_and_revokes_tenant_sessions(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    database = client.app.state.test_db
    target = database.scalar(
        select(Membership).where(Membership.role == "member", Membership.status == "active")
    )
    assert target is not None
    target_session = BrowserSession(
        id=uuid4(),
        user_id=target.user_id,
        organization_id=target.organization_id,
        session_digest=hashlib.sha256(b"member-session").hexdigest(),
        csrf_digest=hashlib.sha256(b"member-csrf").hexdigest(),
        created_at=datetime.now(UTC),
        last_seen_at=datetime.now(UTC),
        idle_expires_at=datetime.now(UTC) + timedelta(minutes=30),
        absolute_expires_at=datetime.now(UTC) + timedelta(hours=12),
    )
    database.add(target_session)
    database.commit()
    organization_id = _active_org_id(client)
    response = client.patch(
        f"/api/v1/organizations/{organization_id}/members/{target.id}",
        json={"status": "suspended"},
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "suspended"
    database.refresh(target_session)
    assert target_session.revoked_at is not None
    assert (
        database.scalar(
            select(IdentityAuditEvent.id).where(
                IdentityAuditEvent.event_type == "membership.status.changed",
                IdentityAuditEvent.subject_user_id == target.user_id,
                IdentityAuditEvent.organization_id == UUID(organization_id),
            )
        )
        is not None
    )


def test_member_admin_cannot_change_owner_or_grant_permissions_the_actor_lacks(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    database = client.app.state.test_db
    organization_id = _active_org_id(client)
    owner = database.scalar(select(Membership).where(Membership.role == "owner"))
    target = database.scalar(select(Membership).where(Membership.role == "member"))
    assert owner is not None and target is not None
    headers = {
        "Origin": get_settings().web_origin,
        "X-CSRF-Token": "authenticated-test-csrf-secret",
    }
    owner_change = client.patch(
        f"/api/v1/organizations/{organization_id}/members/{owner.id}",
        json={"status": "revoked"},
        headers=headers,
    )
    assert owner_change.status_code == 403

    elevated_role = Role(
        id=uuid4(),
        name="elevated-finance",
        organization_id=UUID(organization_id),
        is_system=False,
    )
    database.add(elevated_role)
    database.flush()
    database.add(RolePermission(id=uuid4(), role_id=elevated_role.id, permission="payment.manage"))
    database.commit()
    role_change = client.patch(
        f"/api/v1/organizations/{organization_id}/members/{target.id}",
        json={"role_id": str(elevated_role.id)},
        headers=headers,
    )
    assert role_change.status_code == 403
    assert target.role == "member"


def test_member_role_change_uses_only_existing_assignable_grants(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    database = client.app.state.test_db
    organization_id = UUID(_active_org_id(client))
    target = database.scalar(
        select(Membership).where(
            Membership.organization_id == organization_id,
            Membership.role == "member",
        )
    )
    assert target is not None
    readonly_role = Role(
        id=uuid4(), name="readonly", organization_id=organization_id, is_system=False
    )
    elevated_role = Role(
        id=uuid4(), name="finance-admin", organization_id=organization_id, is_system=False
    )
    database.add_all([readonly_role, elevated_role])
    database.flush()
    database.add_all(
        [
            RolePermission(id=uuid4(), role_id=readonly_role.id, permission="organization.read"),
            RolePermission(id=uuid4(), role_id=elevated_role.id, permission="payment.manage"),
        ]
    )
    database.commit()

    role_list = client.get(f"/api/v1/organizations/{organization_id}/assignable-roles")
    assert role_list.status_code == 200
    assert {item["name"] for item in role_list.json()["items"]} == {"member", "readonly"}
    changed = client.patch(
        f"/api/v1/organizations/{organization_id}/members/{target.id}",
        json={"role_id": str(readonly_role.id)},
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )
    assert changed.status_code == 200
    assert changed.json()["role"] == "readonly"
    assert (
        database.scalar(
            select(IdentityAuditEvent.id).where(
                IdentityAuditEvent.event_type == "membership.role.changed",
                IdentityAuditEvent.subject_user_id == target.user_id,
                IdentityAuditEvent.organization_id == organization_id,
            )
        )
        is not None
    )


def test_owner_transfer_is_atomic_audited_and_revokes_both_members_sessions(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    database = client.app.state.test_db
    organization_id = UUID(_active_org_id(client))
    previous_owner = database.scalar(
        select(Membership).where(
            Membership.organization_id == organization_id, Membership.role == "owner"
        )
    )
    new_owner = database.scalar(
        select(Membership).where(
            Membership.organization_id == organization_id, Membership.role == "member"
        )
    )
    assert previous_owner is not None and new_owner is not None
    target_session = BrowserSession(
        id=uuid4(),
        user_id=new_owner.user_id,
        organization_id=organization_id,
        session_digest=hashlib.sha256(b"new-owner-session").hexdigest(),
        csrf_digest=hashlib.sha256(b"new-owner-csrf").hexdigest(),
        created_at=datetime.now(UTC),
        last_seen_at=datetime.now(UTC),
        idle_expires_at=datetime.now(UTC) + timedelta(minutes=30),
        absolute_expires_at=datetime.now(UTC) + timedelta(hours=12),
    )
    database.add(target_session)
    database.commit()

    response = client.post(
        f"/api/v1/organizations/{organization_id}/ownership-transfer",
        json={
            "target_membership_id": str(new_owner.id),
            "confirmation": "TRANSFER_OWNERSHIP",
        },
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )

    assert response.status_code == 200
    assert response.json()["previous_owner_membership_id"] == str(previous_owner.id)
    assert response.json()["new_owner_membership_id"] == str(new_owner.id)
    database.refresh(previous_owner)
    database.refresh(new_owner)
    database.refresh(target_session)
    actor_session = database.scalar(
        select(BrowserSession).where(
            BrowserSession.user_id == previous_owner.user_id,
            BrowserSession.organization_id == organization_id,
        )
    )
    assert previous_owner.role == "member"
    assert new_owner.role == "owner"
    assert target_session.revoked_at is not None
    assert actor_session is not None and actor_session.revoked_at is not None
    assert (
        database.scalar(
            select(IdentityAuditEvent.id).where(
                IdentityAuditEvent.event_type == "organization.owner.transferred",
                IdentityAuditEvent.actor_user_id == previous_owner.user_id,
                IdentityAuditEvent.subject_user_id == new_owner.user_id,
                IdentityAuditEvent.organization_id == organization_id,
            )
        )
        is not None
    )
    assert (
        database.scalar(
            select(Membership.id).where(
                Membership.organization_id == organization_id,
                Membership.role == "owner",
                Membership.status == "active",
            )
        )
        == new_owner.id
    )


def test_owner_transfer_rejects_missing_csrf_and_wrong_tenant_target(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    organization_id = _active_org_id(client)
    wrong_tenant_member = client.app.state.test_db.scalar(
        select(Membership).where(Membership.organization_id == UUID(other_org_id))
    )
    assert wrong_tenant_member is not None
    url = f"/api/v1/organizations/{organization_id}/ownership-transfer"
    body = {
        "target_membership_id": str(wrong_tenant_member.id),
        "confirmation": "TRANSFER_OWNERSHIP",
    }
    missing_csrf = client.post(url, json=body)
    assert missing_csrf.status_code == 403
    wrong_tenant = client.post(
        url,
        json=body,
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )
    assert wrong_tenant.status_code == 403


def test_role_creation_provisions_only_actor_held_permissions_and_is_audited(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    database = client.app.state.test_db
    organization_id = _active_org_id(client)
    create_response = client.post(
        f"/api/v1/organizations/{organization_id}/roles",
        json={
            "name": "support_reader",
            "description": "Read organization details",
            "permissions": ["organization.read"],
        },
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )
    assert create_response.status_code == 201
    role = database.scalar(select(Role).where(Role.name == "support_reader"))
    assert role is not None
    assert set(
        database.scalars(select(RolePermission.permission).where(RolePermission.role_id == role.id))
    ) == {"organization.read"}
    assert (
        database.scalar(
            select(IdentityAuditEvent.id).where(
                IdentityAuditEvent.event_type == "organization.role.created",
                IdentityAuditEvent.organization_id == UUID(organization_id),
            )
        )
        is not None
    )
    choices = client.get(f"/api/v1/organizations/{organization_id}/assignable-roles")
    assert {item["name"] for item in choices.json()["items"]} >= {"support_reader"}
    assert choices.json()["available_permissions"] == [
        "membership.invite",
        "membership.manage",
        "membership.read",
        "organization.read",
    ]


def test_role_creation_denies_permissions_outside_actor_ceiling_and_requires_csrf(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    url = f"/api/v1/organizations/{_active_org_id(client)}/roles"
    body = {"name": "finance_admin", "permissions": ["payment.manage"]}
    no_csrf = client.post(url, json=body)
    assert no_csrf.status_code == 403
    privilege_escalation = client.post(
        url,
        json=body,
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )
    assert privilege_escalation.status_code == 403
    assert (
        client.app.state.test_db.scalar(select(Role.id).where(Role.name == "finance_admin")) is None
    )
    owner_capability_delegation = client.post(
        url,
        json={"name": "delegated_owner", "permissions": ["membership.transfer_owner"]},
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )
    assert owner_capability_delegation.status_code == 403


def test_member_admin_mutations_require_csrf_and_active_organization(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    database = client.app.state.test_db
    target = database.scalar(select(Membership).where(Membership.role == "member"))
    assert target is not None
    no_csrf = client.patch(
        f"/api/v1/organizations/{_active_org_id(client)}/members/{target.id}",
        json={"status": "suspended"},
    )
    assert no_csrf.status_code == 403
    cross_tenant = client.patch(
        f"/api/v1/organizations/{other_org_id}/members/{target.id}",
        json={"status": "suspended"},
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )
    assert cross_tenant.status_code == 404


def test_active_tenant_dashboard_reports_live_tenant_metrics(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    organization_id = client.get("/api/v1/auth/session").json()["organization_id"]
    database = client.app.state.test_db
    owner_role = database.scalar(
        select(Role).where(Role.organization_id == UUID(organization_id), Role.name == "owner")
    )
    assert owner_role is not None
    database.add(RolePermission(role_id=owner_role.id, permission="document.read"))
    database.commit()
    response = client.get(f"/api/v1/organizations/{organization_id}/dashboard/summary")
    assert response.status_code == 200
    assert response.json()["organization_id"] == organization_id
    assert response.json()["status"] == "available"
    assert response.json()["reason_code"] is None
    metrics = response.json()["metrics"]
    assert metrics["documents_received"] == 0
    assert metrics["documents_awaiting_processing"] == 0
    assert metrics["open_obligations"] is None
    assert metrics["payment_amount_by_currency"] == {}


def test_document_versions_duplicate_review_and_trash_are_tenant_scoped(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_organization = authenticated_tenant_client
    database: Session = client.app.state.test_db
    organization_id = UUID(_active_org_id(client))
    user_id = UUID(client.get("/api/v1/auth/session").json()["user_id"])
    membership = database.scalar(
        select(Membership).where(
            Membership.organization_id == organization_id,
            Membership.user_id == user_id,
        )
    )
    assert membership is not None
    role = database.scalar(
        select(Role).where(
            Role.organization_id == organization_id,
            Role.name == membership.role,
        )
    )
    assert role is not None
    database.add_all(
        [
            RolePermission(role_id=role.id, permission="document.read"),
            RolePermission(role_id=role.id, permission="document.manage"),
        ]
    )
    document = Document(
        id=uuid4(),
        organization_id=organization_id,
        uploader_user_id=user_id,
        original_filename="versioned.pdf",
        storage_key="opaque-versioned",
        storage_bucket="private",
        content_type="application/pdf",
        file_size_bytes=16,
        checksum_sha256="a" * 64,
        lifecycle_status="uploaded",
        security_scan_status="quarantined",
        created_at=datetime.now(UTC),
    )
    candidate = Document(
        id=uuid4(),
        organization_id=organization_id,
        uploader_user_id=user_id,
        original_filename="earlier-version.pdf",
        storage_key="opaque-earlier-version",
        storage_bucket="private",
        content_type="application/pdf",
        file_size_bytes=16,
        checksum_sha256="a" * 64,
        lifecycle_status="uploaded",
        security_scan_status="quarantined",
        created_at=datetime.now(UTC) - timedelta(days=1),
    )
    version = DocumentVersion(
        id=uuid4(),
        organization_id=organization_id,
        document_id=document.id,
        version_number=1,
        uploader_user_id=user_id,
        original_filename=document.original_filename,
        storage_key=document.storage_key,
        storage_bucket=document.storage_bucket,
        content_type=document.content_type,
        file_size_bytes=document.file_size_bytes,
        checksum_sha256=document.checksum_sha256,
        security_scan_status=document.security_scan_status,
    )
    duplicate_review = DocumentDuplicateReview(
        id=uuid4(),
        organization_id=organization_id,
        document_id=document.id,
        candidate_document_id=candidate.id,
        status="pending",
    )
    database.add_all([candidate, document, version, duplicate_review])
    database.commit()

    versions = client.get(f"/api/v1/documents/{document.id}/versions")
    assert versions.status_code == 200
    assert versions.json()[0]["version_number"] == 1
    duplicates = client.get(f"/api/v1/documents/{document.id}/duplicates")
    assert duplicates.status_code == 200
    assert duplicates.json()[0]["candidate_filename"] == "earlier-version.pdf"

    settings = get_settings()
    headers = {
        "Origin": settings.web_origin,
        "X-CSRF-Token": "authenticated-test-csrf-secret",
    }
    review_response = client.post(
        f"/api/v1/documents/{document.id}/duplicates/{duplicate_review.id}",
        json={"decision": "duplicate"},
        headers=headers,
    )
    assert review_response.status_code == 200
    assert review_response.json()["decision"] == "duplicate"
    assert client.get(f"/api/v1/documents/{document.id}").json()["lifecycle_status"] == "archived"
    cross_tenant_document = Document(
        id=uuid4(),
        organization_id=UUID(other_organization),
        uploader_user_id=user_id,
        original_filename="private-other-tenant.pdf",
        storage_key="opaque-other-tenant",
        storage_bucket="private",
        content_type="application/pdf",
        file_size_bytes=1,
        checksum_sha256="b" * 64,
        lifecycle_status="uploaded",
        security_scan_status="quarantined",
        created_at=datetime.now(UTC),
    )
    database.add(cross_tenant_document)
    database.commit()
    bulk = client.post(
        "/api/v1/documents/bulk",
        json={
            "action": "archive",
            "document_ids": [str(candidate.id), str(cross_tenant_document.id)],
        },
        headers=headers,
    )
    assert bulk.status_code == 200
    assert [item["status"] for item in bulk.json()["results"]] == ["completed", "failed"]
    deleted = client.delete(f"/api/v1/documents/{document.id}", headers=headers)
    assert deleted.status_code == 200
    trash = client.get("/api/v1/documents/trash")
    assert trash.status_code == 200
    assert trash.json()["items"][0]["id"] == str(document.id)

    restored = client.post(f"/api/v1/documents/{document.id}/restore-deleted", headers=headers)
    assert restored.status_code == 200
    assert restored.json()["lifecycle_status"] == "archived"
    assert restored.json()["security_scan_status"] == "quarantined"


def test_dashboard_documents_received_uses_explicit_utc_period_and_tenant_scope(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    active_org_id = UUID(client.get("/api/v1/auth/session").json()["organization_id"])
    database = client.app.state.test_db
    owner_role = database.scalar(
        select(Role).where(Role.organization_id == active_org_id, Role.name == "owner")
    )
    assert owner_role is not None
    database.add(RolePermission(role_id=owner_role.id, permission="document.read"))
    uploader_id = database.scalar(select(User.id))
    assert uploader_id is not None
    database.add_all(
        [
            Document(
                organization_id=active_org_id,
                uploader_user_id=uploader_id,
                original_filename="received.pdf",
                storage_key="test/received",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="a" * 64,
                lifecycle_status="uploaded",
                security_scan_status="quarantined",
                is_deleted=False,
                created_at=datetime(2026, 12, 5, 10, tzinfo=UTC),
                updated_at=datetime(2026, 12, 5, 10, tzinfo=UTC),
            ),
            Document(
                organization_id=active_org_id,
                uploader_user_id=uploader_id,
                original_filename="outside-period.pdf",
                storage_key="test/outside-period",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="b" * 64,
                lifecycle_status="uploaded",
                security_scan_status="quarantined",
                is_deleted=False,
                created_at=datetime(2026, 11, 30, 23, 59, tzinfo=UTC),
                updated_at=datetime(2026, 11, 30, 23, 59, tzinfo=UTC),
            ),
            Document(
                organization_id=active_org_id,
                uploader_user_id=uploader_id,
                original_filename="incomplete-upload.pdf",
                storage_key="test/incomplete-upload",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="d" * 64,
                lifecycle_status="pending_upload",
                security_scan_status="quarantined",
                is_deleted=False,
                created_at=datetime(2026, 12, 4, 10, tzinfo=UTC),
                updated_at=datetime(2026, 12, 4, 10, tzinfo=UTC),
            ),
            Document(
                organization_id=active_org_id,
                uploader_user_id=uploader_id,
                original_filename="deleted.pdf",
                storage_key="test/deleted",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="e" * 64,
                lifecycle_status="uploaded",
                security_scan_status="quarantined",
                is_deleted=True,
                created_at=datetime(2026, 12, 3, 10, tzinfo=UTC),
                updated_at=datetime(2026, 12, 3, 10, tzinfo=UTC),
            ),
            Document(
                organization_id=UUID(other_org_id),
                uploader_user_id=uploader_id,
                original_filename="other-tenant.pdf",
                storage_key="test/other-tenant",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="c" * 64,
                lifecycle_status="uploaded",
                security_scan_status="quarantined",
                is_deleted=False,
                created_at=datetime(2026, 12, 5, 10, tzinfo=UTC),
                updated_at=datetime(2026, 12, 5, 10, tzinfo=UTC),
            ),
        ]
    )
    database.commit()

    response = client.get(
        f"/api/v1/organizations/{active_org_id}/dashboard/metrics/documents-received",
        params={"period_start": "2026-12-01", "period_end": "2026-12-05"},
    )
    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["time_zone"] == "UTC"

    invalid_period = client.get(
        f"/api/v1/organizations/{active_org_id}/dashboard/metrics/documents-received",
        params={"period_start": "2026-12-06", "period_end": "2026-12-05"},
    )
    assert invalid_period.status_code == 422

    cross_tenant = client.get(
        f"/api/v1/organizations/{other_org_id}/dashboard/metrics/documents-received",
        params={"period_start": "2026-12-01", "period_end": "2026-12-05"},
    )
    assert cross_tenant.status_code == 403


def test_dashboard_activity_combines_tenant_scoped_document_identity_and_workflow_events(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    active_org_id = UUID(client.get("/api/v1/auth/session").json()["organization_id"])
    database = client.app.state.test_db
    user_id = database.scalar(
        select(BrowserSession.user_id).where(BrowserSession.organization_id == active_org_id)
    )
    owner_role = database.scalar(
        select(Role).where(Role.organization_id == active_org_id, Role.name == "owner")
    )
    assert user_id is not None and owner_role is not None
    unauthorized = client.get(
        f"/api/v1/organizations/{active_org_id}/dashboard/activity",
        params={"period_start": "2026-12-01", "period_end": "2026-12-05"},
    )
    assert unauthorized.status_code == 404
    database.add(RolePermission(role_id=owner_role.id, permission="document.read"))
    database.add(RolePermission(role_id=owner_role.id, permission="audit.read"))

    active_document_id = uuid4()
    other_document_id = uuid4()
    database.add_all(
        [
            Document(
                id=active_document_id,
                organization_id=active_org_id,
                uploader_user_id=user_id,
                original_filename="private-name.pdf",
                storage_key="test/activity-active",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="f" * 64,
                lifecycle_status="uploaded",
                security_scan_status="quarantined",
                is_deleted=False,
            ),
            Document(
                id=other_document_id,
                organization_id=UUID(other_org_id),
                uploader_user_id=user_id,
                original_filename="other-private-name.pdf",
                storage_key="test/activity-other",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="1" * 64,
                lifecycle_status="uploaded",
                security_scan_status="quarantined",
                is_deleted=False,
            ),
        ]
    )
    database.flush()
    occurred_at = datetime(2026, 12, 5, 10, tzinfo=UTC)
    database.add_all(
        [
            DocumentAuditEvent(
                document_id=active_document_id,
                organization_id=active_org_id,
                actor_user_id=user_id,
                event_type="document.uploaded",
                outcome="success",
                correlation_id="activity-active",
                occurred_at=occurred_at,
            ),
            DocumentAuditEvent(
                document_id=other_document_id,
                organization_id=UUID(other_org_id),
                actor_user_id=user_id,
                event_type="document.uploaded",
                outcome="success",
                correlation_id="activity-other",
                occurred_at=occurred_at,
            ),
            DocumentAuditEvent(
                document_id=active_document_id,
                organization_id=active_org_id,
                actor_user_id=user_id,
                event_type="document.downloaded",
                outcome="denied",
                correlation_id="activity-denied",
                occurred_at=occurred_at,
            ),
        ]
    )
    database.add_all(
        [
            IdentityAuditEvent(
                id=uuid4(),
                event_type="membership.role.changed",
                outcome="success",
                actor_user_id=user_id,
                subject_user_id=user_id,
                organization_id=active_org_id,
                correlation_id="activity-identity",
                occurred_at=occurred_at + timedelta(minutes=1),
            ),
            WorkflowAuditEvent(
                id=uuid4(),
                organization_id=active_org_id,
                action="task_completed",
                outcome="success",
                correlation_id="activity-workflow",
                occurred_at=occurred_at + timedelta(minutes=2),
                actor_user_id=user_id,
            ),
        ]
    )
    database.commit()

    response = client.get(
        f"/api/v1/organizations/{active_org_id}/dashboard/activity",
        params={"period_start": "2026-12-01", "period_end": "2026-12-05"},
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 3
    assert {item["event_type"] for item in items} == {
        "document.uploaded",
        "membership.role.changed",
        "workflow.task_completed",
    }
    assert all(item["actor_label"] == "You" for item in items)
    assert next(item for item in items if item["event_type"] == "workflow.task_completed")[
        "target_type"
    ] == "workflow"
    assert "private-name.pdf" not in response.text

    cross_tenant = client.get(
        f"/api/v1/organizations/{other_org_id}/dashboard/activity",
        params={"period_start": "2026-12-01", "period_end": "2026-12-05"},
    )
    assert cross_tenant.status_code == 403


def test_documents_awaiting_processing_uses_real_states_and_denies_other_tenants(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    active_org_id = UUID(client.get("/api/v1/auth/session").json()["organization_id"])
    database = client.app.state.test_db
    user_id = database.scalar(
        select(BrowserSession.user_id).where(BrowserSession.organization_id == active_org_id)
    )
    owner_role = database.scalar(
        select(Role).where(Role.organization_id == active_org_id, Role.name == "owner")
    )
    assert user_id is not None and owner_role is not None

    unauthorized = client.get(
        f"/api/v1/organizations/{active_org_id}/dashboard/metrics/documents-awaiting-processing"
    )
    assert unauthorized.status_code == 404
    database.add(RolePermission(role_id=owner_role.id, permission="document.read"))
    database.add_all(
        [
            Document(
                organization_id=active_org_id,
                uploader_user_id=user_id,
                original_filename="uploaded-awaiting.pdf",
                storage_key="test/uploaded-awaiting",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="2" * 64,
                lifecycle_status="uploaded",
                security_scan_status="quarantined",
                processing_status=None,
                is_deleted=False,
            ),
            Document(
                organization_id=active_org_id,
                uploader_user_id=user_id,
                original_filename="queued.pdf",
                storage_key="test/queued",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="3" * 64,
                lifecycle_status="processing",
                security_scan_status="quarantined",
                processing_status="pending",
                is_deleted=False,
            ),
            Document(
                organization_id=active_org_id,
                uploader_user_id=user_id,
                original_filename="completed.pdf",
                storage_key="test/completed",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="4" * 64,
                lifecycle_status="ready",
                security_scan_status="clean",
                processing_status="completed",
                is_deleted=False,
            ),
            Document(
                organization_id=active_org_id,
                uploader_user_id=user_id,
                original_filename="deleted.pdf",
                storage_key="test/deleted-awaiting",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="5" * 64,
                lifecycle_status="uploaded",
                security_scan_status="quarantined",
                processing_status=None,
                is_deleted=True,
            ),
            Document(
                organization_id=UUID(other_org_id),
                uploader_user_id=user_id,
                original_filename="other-tenant.pdf",
                storage_key="test/other-awaiting",
                storage_bucket="test",
                content_type="application/pdf",
                file_size_bytes=1,
                checksum_sha256="6" * 64,
                lifecycle_status="uploaded",
                security_scan_status="quarantined",
                processing_status=None,
                is_deleted=False,
            ),
        ]
    )
    database.commit()

    response = client.get(
        f"/api/v1/organizations/{active_org_id}/dashboard/metrics/documents-awaiting-processing"
    )
    assert response.status_code == 200
    assert response.json()["count"] == 2
    assert response.json()["organization_id"] == str(active_org_id)

    cross_tenant = client.get(
        f"/api/v1/organizations/{other_org_id}/dashboard/metrics/documents-awaiting-processing"
    )
    assert cross_tenant.status_code == 403


def test_organization_switch_rotates_session_and_changes_active_tenant(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    response = client.post(
        "/api/v1/auth/organizations/switch",
        json={"organization_id": other_org_id},
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )
    assert response.status_code == 200
    assert response.json()["organization_id"] == other_org_id
    session = client.get("/api/v1/auth/session").json()
    assert session["organization_id"] == other_org_id


def test_switch_denies_suspended_membership(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    from invoicetruth.db.models import Membership

    client, other_org_id = authenticated_tenant_client
    database = client.app.state.test_db
    membership = database.scalar(
        select(Membership).where(Membership.organization_id == UUID(other_org_id))
    )
    assert membership is not None
    membership.status = "suspended"
    database.commit()
    response = client.post(
        "/api/v1/auth/organizations/switch",
        json={"organization_id": other_org_id},
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )
    assert response.status_code == 403


def test_logout_requires_csrf_and_revokes_server_session(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    denied = client.post("/api/v1/auth/logout")
    assert denied.status_code == 403
    logged_out = client.post(
        "/api/v1/auth/logout",
        headers={
            "Origin": get_settings().web_origin,
            "X-CSRF-Token": "authenticated-test-csrf-secret",
        },
    )
    assert logged_out.status_code == 204
    assert client.get("/api/v1/auth/session").json()["authenticated"] is False


def test_expired_session_is_not_authenticated(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    database = client.app.state.test_db
    browser_session = database.scalar(select(BrowserSession))
    assert browser_session is not None
    browser_session.idle_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    database.commit()
    response = client.get("/api/v1/auth/session")
    assert response.status_code == 200
    assert response.json()["authenticated"] is False


def test_invitation_api_creates_hashed_link_and_allows_scoped_revocation(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    org_id = _active_org_id(client)
    database = client.app.state.test_db
    member_role = database.scalar(
        select(Role).where(Role.name == "member", Role.organization_id == UUID(org_id))
    )
    assert member_role is not None
    headers = {
        "Origin": get_settings().web_origin,
        "X-CSRF-Token": "authenticated-test-csrf-secret",
    }
    response = client.post(
        f"/api/v1/organizations/{org_id}/invitations",
        json={"role_id": str(member_role.id), "invited_email": "invitee@example.com"},
        headers=headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["acceptance_url"].startswith(
        get_settings().web_origin + "/invitations/accept#token="
    )
    token = body["acceptance_url"].split("#token=", 1)[1]
    invitation = database.get(OrganizationInvitation, UUID(body["invitation_id"]))
    assert invitation is not None
    assert invitation.token_digest != token

    revoked = client.delete(
        f"/api/v1/organizations/{org_id}/invitations/{body['invitation_id']}",
        headers=headers,
    )
    assert revoked.status_code == 204
    assert invitation.revoked_at is not None


def test_invitation_creation_rejects_cross_tenant_and_missing_csrf(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, other_org_id = authenticated_tenant_client
    database = client.app.state.test_db
    role = database.scalar(select(Role).where(Role.name == "owner"))
    assert role is not None
    body = {"role_id": str(role.id), "invited_email": "invitee@example.com"}
    csrf_headers = {
        "Origin": get_settings().web_origin,
        "X-CSRF-Token": "authenticated-test-csrf-secret",
    }
    cross_tenant = client.post(
        f"/api/v1/organizations/{other_org_id}/invitations",
        json=body,
        headers=csrf_headers,
    )
    assert cross_tenant.status_code == 404
    no_csrf = client.post(
        f"/api/v1/organizations/{_active_org_id(client)}/invitations",
        json=body,
    )
    assert no_csrf.status_code == 403


def test_invited_verified_user_can_accept_once(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    org_id = _active_org_id(client)
    database = client.app.state.test_db
    member_role = database.scalar(
        select(Role).where(Role.name == "member", Role.organization_id == UUID(org_id))
    )
    assert member_role is not None
    csrf_headers = {
        "Origin": get_settings().web_origin,
        "X-CSRF-Token": "authenticated-test-csrf-secret",
    }
    invitation_response = client.post(
        f"/api/v1/organizations/{org_id}/invitations",
        json={"role_id": str(member_role.id), "invited_email": "invitee@example.com"},
        headers=csrf_headers,
    )
    assert invitation_response.status_code == 201
    token = invitation_response.json()["acceptance_url"].split("#token=", 1)[1]

    invitee_id = uuid4()
    invitee_session = "invitee-authenticated-session-secret"
    invitee_csrf = "invitee-authenticated-csrf-secret"
    now = datetime.now(UTC)
    database.add_all(
        [
            User(
                id=invitee_id,
                email="invitee@example.com",
                email_lower="invitee@example.com",
                account_status="active",
                verification_state="verified",
            ),
            BrowserSession(
                id=uuid4(),
                user_id=invitee_id,
                organization_id=None,
                session_digest=hashlib.sha256(invitee_session.encode()).hexdigest(),
                csrf_digest=hashlib.sha256(invitee_csrf.encode()).hexdigest(),
                created_at=now,
                last_seen_at=now,
                idle_expires_at=now + timedelta(minutes=30),
                absolute_expires_at=now + timedelta(hours=12),
            ),
        ]
    )
    database.commit()

    from invoicetruth.truthocr.providers.registry import shutdown_provider_registry

    shutdown_provider_registry()
    with TestClient(client.app) as invitee_client:
        invitee_client.cookies.set(get_settings().session_cookie_name, invitee_session)
        invitee_client.cookies.set(csrf_cookie_name(get_settings()), invitee_csrf)
        accepted = invitee_client.post(
            "/api/v1/organizations/invitations/accept",
            json={"token": token},
            headers={
                "Origin": get_settings().web_origin,
                "X-CSRF-Token": invitee_csrf,
            },
        )
        assert accepted.status_code == 201
        assert accepted.json()["user_id"] == str(invitee_id)
        assert accepted.json()["organization_id"] == org_id
        replay = invitee_client.post(
            "/api/v1/organizations/invitations/accept",
            json={"token": token},
            headers={
                "Origin": get_settings().web_origin,
                "X-CSRF-Token": invitee_csrf,
            },
        )
        assert replay.status_code == 404


def test_verified_user_can_create_organization_with_explicit_limited_owner_role(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    before = client.get("/api/v1/auth/session").json()
    headers = {
        "Origin": get_settings().web_origin,
        "X-CSRF-Token": "authenticated-test-csrf-secret",
    }
    response = client.post(
        "/api/v1/organizations",
        json={"name": "New Business", "slug": "new-business"},
        headers=headers,
    )
    assert response.status_code == 201
    result = response.json()
    assert result["membership"]["role"] == "owner"
    assert result["membership"]["organization_id"] == result["organization"]["id"]
    assert (
        client.get("/api/v1/auth/session").json()["organization_id"] == result["organization"]["id"]
    )
    assert before["organization_id"] != result["organization"]["id"]
    database = client.app.state.test_db
    owner_role = database.scalar(
        select(Role).where(
            Role.organization_id == UUID(result["organization"]["id"]),
            Role.name == "owner",
        )
    )
    assert owner_role is not None
    grants = set(
        database.scalars(
            select(RolePermission.permission).where(RolePermission.role_id == owner_role.id)
        ).all()
    )
    assert grants == set(OWNER_PERMISSIONS)
    for role_name, (_, expected_permissions) in ROLE_TEMPLATES.items():
        seeded_role = database.scalar(
            select(Role).where(
                Role.organization_id == UUID(result["organization"]["id"]),
                Role.name == role_name,
            )
        )
        assert seeded_role is not None
        seeded_permissions = set(
            database.scalars(
                select(RolePermission.permission).where(RolePermission.role_id == seeded_role.id)
            ).all()
        )
        assert seeded_permissions == set(expected_permissions)
    assert (
        database.scalar(
            select(IdentityAuditEvent.id).where(
                IdentityAuditEvent.event_type == "organization.created",
                IdentityAuditEvent.organization_id == UUID(result["organization"]["id"]),
            )
        )
        is not None
    )


def test_tenant_role_templates_have_explicit_least_privilege_boundaries() -> None:
    assert OWNER_PERMISSIONS == ORGANIZATION_PERMISSIONS - {"organization.create"}
    assert all(
        "membership.transfer_owner" not in permissions for _, permissions in ROLE_TEMPLATES.values()
    )
    assert all(
        "platform_role.assign" not in permissions for _, permissions in ROLE_TEMPLATES.values()
    )

    organization_admin = ROLE_TEMPLATES["organization_admin"][1]
    assert "membership.manage" in organization_admin
    assert "financial.read" not in organization_admin

    finance_manager = ROLE_TEMPLATES["finance_manager"][1]
    assert {"financial.read", "reconciliation.decide", "discrepancy.resolve"} <= finance_manager

    bookkeeper = ROLE_TEMPLATES["bookkeeper"][1]
    assert {"document.upload", "document.ocr", "reconciliation.run"} <= bookkeeper
    assert (
        not {
            "financial.adjust",
            "discrepancy.waive",
            "approval.decide",
            "policy.configure",
        }
        & bookkeeper
    )

    receiver = ROLE_TEMPLATES["receiver"][1]
    assert receiver == {"organization.read", "document.upload", "delivery.capture"}


def test_tenant_session_cannot_open_platform_admin_routes(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    response = client.get("/api/v1/admin/tenants")
    assert response.status_code == 401
    assert response.json()["code"] == "platform_staff_session_required"


def test_platform_staff_session_is_separate_mfa_verified_and_revocable(
    authenticated_tenant_client: tuple[TestClient, str],
) -> None:
    client, _ = authenticated_tenant_client
    user_id = UUID(client.get("/api/v1/auth/session").json()["user_id"])
    database = client.app.state.test_db
    now = datetime.now(UTC)
    role = PlatformRole(
        name="local-support",
        display_name="Local support",
        role_type="support_operator",
        permissions=["platform.support.read"],
        is_system=False,
        is_active=True,
    )
    session_secret = "opaque-platform-session-for-test"
    csrf_secret = "csrf-platform-session-for-test"
    admin_session = AdministrativeSession(
        user_id=user_id,
        session_digest=hashlib.sha256(session_secret.encode()).hexdigest(),
        csrf_digest=hashlib.sha256(csrf_secret.encode()).hexdigest(),
        elevated_role_ids=[],
        mfa_verified=True,
        mfa_verified_at=now,
        mfa_method="otp",
        status="active",
        created_at=now,
        last_seen_at=now,
        idle_expires_at=now + timedelta(minutes=15),
        absolute_expires_at=now + timedelta(hours=4),
    )
    database.add(role)
    database.flush()
    database.add_all(
        [
            PlatformStaffIdentity(
                user_id=user_id,
                issuer="https://staff.example.test/realms/platform",
                subject=f"staff-{user_id}",
                status="active",
                created_by_user_id=user_id,
            ),
            admin_session,
            PlatformUserAssignment(
                user_id=user_id,
                role_id=role.id,
                status="active",
                assigned_by_user_id=user_id,
                expires_at=now + timedelta(hours=1),
            ),
        ]
    )
    database.commit()
    settings = get_settings()
    client.cookies.set(
        settings.platform_session_cookie_name,
        session_secret,
        path="/api/v1/admin",
    )
    client.cookies.set(settings.platform_csrf_cookie_name, csrf_secret, path="/api/v1/admin")

    session_response = client.get("/api/v1/admin/auth/session")
    assert session_response.status_code == 200
    assert session_response.json() == {
        "authenticated": True,
        "user_id": str(user_id),
        "roles": ["local-support"],
    }
    staff_identity = database.scalar(
        select(PlatformStaffIdentity).where(PlatformStaffIdentity.user_id == user_id)
    )
    assert staff_identity is not None
    staff_identity.status = "revoked"
    database.commit()
    revoked_identity_response = client.get("/api/v1/admin/tenants")
    assert revoked_identity_response.status_code == 401
    staff_identity.status = "active"
    database.commit()
    rejected_logout = client.post("/api/v1/admin/auth/logout")
    assert rejected_logout.status_code == 403
    logout_response = client.post(
        "/api/v1/admin/auth/logout",
        headers={"X-CSRF-Token": csrf_secret},
    )
    assert logout_response.status_code == 204
    assert database.get(AdministrativeSession, admin_session.id).status == "revoked"


def _active_org_id(client: TestClient) -> str:
    response = client.get("/api/v1/auth/session")
    assert response.status_code == 200
    return response.json()["organization_id"]
