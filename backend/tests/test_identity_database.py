from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import SessionContext
from invoicetruth.db.models import (
    EmailVerificationChallenge,
    IdentityAuditEvent,
    Membership,
    Organization,
    OrganizationInvitation,
    Role,
    RolePermission,
    User,
)
from invoicetruth.identity.tenant_context import TenantContextError, resolve_tenant_context
from invoicetruth.identity.workflows import (
    accept_organization_invitation,
    consume_email_verification,
    create_organization_invitation,
    issue_email_verification,
)


@pytest.fixture()
def identity_session() -> Iterator[Session]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    event.listen(
        engine,
        "connect",
        lambda connection, _: (
            connection.create_function("now", 0, lambda: datetime.now(UTC).isoformat(sep=" ")),
            connection.create_function("gen_random_uuid", 0, lambda: uuid4().hex),
        ),
    )
    tables = [
        User.__table__,
        Organization.__table__,
        Membership.__table__,
        Role.__table__,
        RolePermission.__table__,
        EmailVerificationChallenge.__table__,
        OrganizationInvitation.__table__,
        IdentityAuditEvent.__table__,
    ]
    for table in tables:
        table.create(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def test_current_grants_and_tenant_resolution_are_organization_scoped(
    identity_session: Session,
) -> None:
    user_id, org_a_id, org_b_id = uuid4(), uuid4(), uuid4()
    owner_role_id, member_role_id = uuid4(), uuid4()
    identity_session.add_all(
        [
            User(id=user_id, email="shared@example.com", email_lower="shared@example.com"),
            Organization(id=org_a_id, name="A", slug="tenant-a"),
            Organization(id=org_b_id, name="B", slug="tenant-b"),
            Membership(
                id=uuid4(),
                user_id=user_id,
                organization_id=org_a_id,
                role="owner",
                status="active",
            ),
            Membership(
                id=uuid4(),
                user_id=user_id,
                organization_id=org_b_id,
                role="member",
                status="active",
            ),
            Role(id=owner_role_id, name="owner", organization_id=org_a_id, is_system=False),
            Role(id=member_role_id, name="member", organization_id=org_b_id, is_system=False),
            RolePermission(id=uuid4(), role_id=owner_role_id, permission="organization.read"),
        ]
    )
    identity_session.commit()

    authorization = AuthorizationService(identity_session)
    assert authorization.has_capability(
        user_id=user_id,
        organization_id=org_a_id,
        capability="organization.read",
    )
    assert not authorization.has_capability(
        user_id=user_id,
        organization_id=org_b_id,
        capability="organization.read",
    )

    tenant_a = resolve_tenant_context(
        session_context=SessionContext(
            session_id="opaque-session-reference",
            user_id=str(user_id),
            organization_id=str(org_a_id),
        ),
        requested_organization_id=org_a_id,
        db=identity_session,
    )
    assert tenant_a.organization_id == org_a_id
    assert tenant_a.organization_slug == "tenant-a"


def test_tenant_resolution_denies_user_without_membership(
    identity_session: Session,
) -> None:
    user_id, organization_id = uuid4(), uuid4()
    identity_session.add_all(
        [
            User(id=user_id, email="contact@example.com", email_lower="contact@example.com"),
            Organization(id=organization_id, name="Tenant", slug="tenant"),
        ]
    )
    identity_session.commit()

    with pytest.raises(TenantContextError, match="active organization membership"):
        resolve_tenant_context(
            session_context=SessionContext(
                session_id="opaque-session-reference",
                user_id=str(user_id),
                organization_id=str(organization_id),
            ),
            requested_organization_id=organization_id,
            db=identity_session,
        )


def test_email_verification_is_hashed_expiring_and_single_use(identity_session: Session) -> None:
    user_id = uuid4()
    user = User(
        id=user_id,
        email="verify@example.com",
        email_lower="verify@example.com",
        verification_state="unverified",
    )
    identity_session.add(user)
    identity_session.commit()

    challenge_id, raw_token = issue_email_verification(
        identity_session,
        user_id=user_id,
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
        correlation_id="test-verification-1",
    )
    challenge = identity_session.get(EmailVerificationChallenge, challenge_id)
    assert challenge is not None
    assert challenge.token_digest != raw_token
    assert raw_token not in challenge.token_digest
    identity_session.commit()

    assert consume_email_verification(
        identity_session,
        token=raw_token,
        correlation_id="test-verification-2",
    )
    identity_session.commit()
    assert identity_session.get(User, user_id).verification_state == "verified"
    assert not consume_email_verification(
        identity_session,
        token=raw_token,
        correlation_id="test-verification-replay",
    )
    assert identity_session.query(IdentityAuditEvent).count() == 2


def test_invitation_is_tenant_scoped_single_use_and_grant_bounded(
    identity_session: Session,
) -> None:
    actor_id, invitee_id, organization_id = uuid4(), uuid4(), uuid4()
    owner_role_id, member_role_id, elevated_role_id = uuid4(), uuid4(), uuid4()
    identity_session.add_all(
        [
            User(
                id=actor_id,
                email="owner@example.com",
                email_lower="owner@example.com",
                verification_state="verified",
            ),
            User(
                id=invitee_id,
                email="join@example.com",
                email_lower="join@example.com",
                verification_state="verified",
            ),
            Organization(id=organization_id, name="Tenant", slug="tenant-invite"),
            Membership(
                id=uuid4(),
                user_id=actor_id,
                organization_id=organization_id,
                role="owner",
                status="active",
            ),
            Role(
                id=owner_role_id,
                name="owner",
                organization_id=organization_id,
                is_system=False,
            ),
            Role(
                id=member_role_id,
                name="member",
                organization_id=organization_id,
                is_system=False,
            ),
            Role(
                id=elevated_role_id,
                name="finance-manager",
                organization_id=organization_id,
                is_system=False,
            ),
            RolePermission(id=uuid4(), role_id=owner_role_id, permission="membership.invite"),
            RolePermission(id=uuid4(), role_id=owner_role_id, permission="organization.read"),
            RolePermission(id=uuid4(), role_id=member_role_id, permission="organization.read"),
            RolePermission(id=uuid4(), role_id=elevated_role_id, permission="payment.manage"),
        ]
    )
    identity_session.commit()
    actor = SessionContext(
        session_id="opaque",
        user_id=str(actor_id),
        organization_id=str(organization_id),
    )

    from invoicetruth.core.errors import AppError

    with pytest.raises(AppError) as denied:
        create_organization_invitation(
            identity_session,
            actor=actor,
            organization_id=organization_id,
            role_id=elevated_role_id,
            invited_email="finance@example.com",
            correlation_id="test-invite-ceiling",
        )
    assert denied.value.status == 403

    invitation_id, raw_token = create_organization_invitation(
        identity_session,
        actor=actor,
        organization_id=organization_id,
        role_id=member_role_id,
        invited_email="JOIN@example.com",
        correlation_id="test-invite-create",
    )
    invitation = identity_session.get(OrganizationInvitation, invitation_id)
    assert invitation is not None
    assert invitation.token_digest != raw_token
    assert invitation.invited_email_lower == "join@example.com"
    expires_at = invitation.expires_at.replace(tzinfo=UTC)
    created_at = invitation.created_at.replace(tzinfo=UTC)
    assert expires_at - created_at == timedelta(hours=72)
    identity_session.commit()

    elevated_grant = RolePermission(id=uuid4(), role_id=member_role_id, permission="payment.manage")
    identity_session.add(elevated_grant)
    identity_session.flush()
    with pytest.raises(AppError) as stale_grant:
        accept_organization_invitation(
            identity_session,
            token=raw_token,
            authenticated_user_id=invitee_id,
            correlation_id="test-invite-stale-grant",
        )
    assert stale_grant.value.status == 404
    identity_session.delete(elevated_grant)
    identity_session.flush()

    membership = accept_organization_invitation(
        identity_session,
        token=raw_token,
        authenticated_user_id=invitee_id,
        correlation_id="test-invite-accept",
    )
    assert membership.user_id == invitee_id
    assert membership.organization_id == organization_id
    assert membership.role == "member"
    identity_session.commit()

    with pytest.raises(AppError) as error:
        accept_organization_invitation(
            identity_session,
            token=raw_token,
            authenticated_user_id=invitee_id,
            correlation_id="test-invite-replay",
        )
    assert error.value.status == 404
