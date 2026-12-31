"""Provider-neutral identity, membership, invitation and audit workflows."""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import ORGANIZATION_PERMISSIONS, AuthorizationService
from invoicetruth.auth.session import SessionContext
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import (
    BrowserSession,
    EmailVerificationChallenge,
    IdentityAuditEvent,
    Membership,
    Organization,
    OrganizationInvitation,
    Role,
    RolePermission,
    User,
)
from invoicetruth.identity.role_templates import OWNER_PERMISSIONS, ROLE_TEMPLATES

INVITATION_LIFETIME = timedelta(hours=72)
OWNER_ONLY_PERMISSIONS = frozenset({"membership.transfer_owner"})


class IdentityEventType(StrEnum):
    ORGANIZATION_CREATED = "organization.created"
    EMAIL_VERIFICATION_REQUESTED = "identity.email_verification.requested"
    EMAIL_VERIFICATION_COMPLETED = "identity.email_verification.completed"
    ORGANIZATION_INVITATION_CREATED = "organization.invitation.created"
    ORGANIZATION_INVITATION_ACCEPTED = "organization.invitation.accepted"
    ORGANIZATION_INVITATION_REVOKED = "organization.invitation.revoked"
    MEMBERSHIP_STATUS_CHANGED = "membership.status.changed"
    MEMBERSHIP_ROLE_CHANGED = "membership.role.changed"
    ORGANIZATION_OWNER_TRANSFERRED = "organization.owner.transferred"
    ORGANIZATION_ROLE_CREATED = "organization.role.created"


class IdentityWorkflowError(Exception):
    """Safe domain failure without credentials or contact details."""


def _effective_permissions(session: Session, *, user_id: UUID, organization_id: UUID) -> set[str]:
    return set(
        session.scalars(
            select(RolePermission.permission)
            .join(Role, Role.id == RolePermission.role_id)
            .join(Membership, Membership.role == Role.name)
            .where(
                Membership.user_id == user_id,
                Membership.organization_id == organization_id,
                Membership.status == "active",
                Membership.is_deleted.is_(False),
                Role.organization_id == organization_id,
                Role.is_deleted.is_(False),
            )
        ).all()
    )


def _digest(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def _record_event(
    session: Session,
    *,
    event_type: IdentityEventType,
    outcome: str,
    correlation_id: str,
    actor_user_id: UUID | None = None,
    subject_user_id: UUID | None = None,
    organization_id: UUID | None = None,
    reason_code: str | None = None,
) -> None:
    if not correlation_id or len(correlation_id) > 64:
        raise ValueError("A safe correlation identifier is required.")
    if reason_code is not None and (
        len(reason_code) > 64
        or not reason_code
        or not all(character.isalnum() or character in "._-" for character in reason_code)
    ):
        raise ValueError("Audit reason must be a safe code, not free text.")
    session.add(
        IdentityAuditEvent(
            event_type=event_type.value,
            outcome=outcome,
            correlation_id=correlation_id,
            actor_user_id=actor_user_id,
            subject_user_id=subject_user_id,
            organization_id=organization_id,
            reason_code=reason_code,
        )
    )


def issue_email_verification(
    session: Session,
    *,
    user_id: UUID,
    expires_at: datetime,
    correlation_id: str,
    email: str | None = None,
) -> tuple[UUID, str]:
    """Create a high-entropy challenge; only its digest is persisted.

    The caller must deliver the raw token through an approved private channel
    and supply the expiry from an approved contact-verification policy.
    """
    now = datetime.now(UTC)
    if expires_at.tzinfo is None or expires_at <= now:
        raise ValueError("Challenge expiry must be a future timezone-aware timestamp.")
    user = session.scalar(
        select(User).where(
            User.id == user_id,
            User.account_status == "active",
            User.is_deleted.is_(False),
        )
    )
    if user is None:
        raise IdentityWorkflowError("Verification is unavailable.")

    session.execute(
        update(EmailVerificationChallenge)
        .where(
            EmailVerificationChallenge.user_id == user.id,
            EmailVerificationChallenge.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    raw_token = secrets.token_urlsafe(32)
    target_email = (email or user.email_lower).strip().lower()
    if not target_email or len(target_email) > 254:
        raise ValueError("A valid verification email is required.")
    challenge = EmailVerificationChallenge(
        user_id=user.id,
        email_lower=target_email,
        token_digest=_digest(raw_token),
        expires_at=expires_at,
    )
    session.add(challenge)
    session.flush()
    _record_event(
        session,
        event_type=IdentityEventType.EMAIL_VERIFICATION_REQUESTED,
        outcome="success",
        correlation_id=correlation_id,
        subject_user_id=user.id,
    )
    return challenge.id, raw_token


def create_organization_for_verified_user(
    session: Session,
    *,
    user_id: UUID,
    name: str,
    slug: str,
    country: str | None,
    timezone: str | None,
    default_currency: str | None,
    correlation_id: str,
) -> tuple[Organization, Membership]:
    """Atomically provision a tenant and an explicitly disclosed first Owner.

    The initial Owner receives only the foundation permissions currently
    implemented. Business and financial permissions are never provisioned by
    this workflow.
    """
    user = session.scalar(
        select(User).where(
            User.id == user_id,
            User.account_status == "active",
            User.verification_state == "verified",
            User.is_deleted.is_(False),
        )
    )
    if user is None:
        raise IdentityWorkflowError("Organization creation is unavailable.")

    organization = Organization(
        name=name.strip(),
        slug=slug.strip().lower(),
        country=country,
        timezone=timezone,
        default_currency=default_currency,
    )
    session.add(organization)
    session.flush()

    owner_role = Role(
        name="owner",
        organization_id=organization.id,
        description="Tenant owner with tenant-scoped administration and business access.",
        is_system=False,
    )
    member_role = Role(
        name="member",
        organization_id=organization.id,
        description="Organization member with organization read access.",
        is_system=False,
    )
    session.add_all([owner_role, member_role])
    session.flush()
    session.add_all(
        [
            RolePermission(role_id=owner_role.id, permission=permission)
            for permission in sorted(OWNER_PERMISSIONS)
        ]
        + [RolePermission(role_id=member_role.id, permission="organization.read")]
    )
    for role_name, (description, permissions) in ROLE_TEMPLATES.items():
        role = Role(name=role_name, organization_id=organization.id, description=description)
        session.add(role)
        session.flush()
        session.add_all(
            RolePermission(role_id=role.id, permission=permission)
            for permission in sorted(permissions)
        )
    membership = Membership(
        user_id=user.id,
        organization_id=organization.id,
        role="owner",
        status="active",
        invitation_source="organization_creator",
    )
    session.add(membership)
    _record_event(
        session,
        event_type=IdentityEventType.ORGANIZATION_CREATED,
        outcome="success",
        correlation_id=correlation_id,
        actor_user_id=user.id,
        subject_user_id=user.id,
        organization_id=organization.id,
        reason_code="verified_creator_initial_owner",
    )
    session.flush()
    return organization, membership


def consume_email_verification(
    session: Session,
    *,
    token: str,
    correlation_id: str,
) -> bool:
    """Atomically consume an unexpired challenge and verify its requested email."""
    if not token or len(token) > 256:
        return False
    now = datetime.now(UTC)
    consumed = session.execute(
        update(EmailVerificationChallenge)
        .where(
            EmailVerificationChallenge.token_digest == _digest(token),
            EmailVerificationChallenge.consumed_at.is_(None),
            EmailVerificationChallenge.expires_at > now,
        )
        .values(consumed_at=now)
        .returning(
            EmailVerificationChallenge.user_id,
            EmailVerificationChallenge.email_lower,
        )
        .execution_options(synchronize_session=False)
    ).one_or_none()
    if consumed is None:
        return False

    user_id, challenged_email = consumed
    user = session.scalar(
        select(User).where(
            User.id == user_id,
            User.account_status == "active",
            User.is_deleted.is_(False),
        )
    )
    if user is None:
        return False
    user.email = challenged_email
    user.email_lower = challenged_email
    user.verification_state = "verified"
    _record_event(
        session,
        event_type=IdentityEventType.EMAIL_VERIFICATION_COMPLETED,
        outcome="success",
        correlation_id=correlation_id,
        subject_user_id=user.id,
    )
    session.flush()
    return True


def create_organization_invitation(
    session: Session,
    *,
    actor: SessionContext,
    organization_id: UUID,
    role_id: UUID,
    invited_email: str,
    correlation_id: str,
) -> tuple[UUID, str]:
    """Create a tenant-scoped invitation under the actor's grant ceiling."""
    try:
        actor_id = UUID(actor.user_id) if actor.user_id else None
        active_org_id = UUID(actor.organization_id) if actor.organization_id else None
    except ValueError:
        actor_id = None
        active_org_id = None
    if actor_id is None or active_org_id != organization_id:
        raise _permission_denied()

    normalized_email = invited_email.strip().lower()
    if not normalized_email or len(normalized_email) > 254:
        raise ValueError("A valid invitation contact is required.")
    if not AuthorizationService(session).has_capability(
        user_id=actor_id,
        organization_id=organization_id,
        capability="membership.invite",
    ):
        raise _permission_denied()

    target_role = session.scalar(
        select(Role).where(
            Role.id == role_id,
            Role.organization_id == organization_id,
            Role.is_deleted.is_(False),
        )
    )
    if target_role is None or target_role.name == "owner":
        raise _permission_denied()

    actor_permissions = _effective_permissions(
        session, user_id=actor_id, organization_id=organization_id
    )
    target_permissions = set(
        session.scalars(
            select(RolePermission.permission).where(RolePermission.role_id == target_role.id)
        ).all()
    )
    if (
        "membership.invite" not in actor_permissions
        or not target_permissions.issubset(actor_permissions)
        or not target_permissions.issubset(ORGANIZATION_PERMISSIONS)
        or target_permissions & OWNER_ONLY_PERMISSIONS
    ):
        raise _permission_denied()

    now = datetime.now(UTC)
    raw_token = secrets.token_urlsafe(32)
    invitation = OrganizationInvitation(
        organization_id=organization_id,
        role_id=target_role.id,
        inviter_user_id=actor_id,
        invited_email_lower=normalized_email,
        token_digest=_digest(raw_token),
        created_at=now,
        expires_at=now + INVITATION_LIFETIME,
    )
    session.add(invitation)
    session.flush()
    _record_event(
        session,
        event_type=IdentityEventType.ORGANIZATION_INVITATION_CREATED,
        outcome="success",
        correlation_id=correlation_id,
        actor_user_id=actor_id,
        organization_id=organization_id,
    )
    return invitation.id, raw_token


def revoke_organization_invitation(
    session: Session,
    *,
    actor: SessionContext,
    invitation_id: UUID,
    correlation_id: str,
) -> None:
    """Revoke an open invitation only within the actor's active tenant."""
    try:
        actor_id = UUID(actor.user_id) if actor.user_id else None
        organization_id = UUID(actor.organization_id) if actor.organization_id else None
    except ValueError:
        actor_id = None
        organization_id = None
    if (
        actor_id is None
        or organization_id is None
        or not AuthorizationService(session).has_capability(
            user_id=actor_id,
            organization_id=organization_id,
            capability="membership.manage",
        )
    ):
        raise _permission_denied()

    invitation = session.scalar(
        select(OrganizationInvitation).where(
            OrganizationInvitation.id == invitation_id,
            OrganizationInvitation.organization_id == organization_id,
            OrganizationInvitation.consumed_at.is_(None),
            OrganizationInvitation.revoked_at.is_(None),
        )
    )
    if invitation is None:
        raise _invalid_invitation()
    invitation.revoked_at = datetime.now(UTC)
    _record_event(
        session,
        event_type=IdentityEventType.ORGANIZATION_INVITATION_REVOKED,
        outcome="success",
        correlation_id=correlation_id,
        actor_user_id=actor_id,
        organization_id=organization_id,
    )
    session.flush()


def manage_organization_member(
    session: Session,
    *,
    actor: SessionContext,
    organization_id: UUID,
    membership_id: UUID,
    correlation_id: str,
    new_status: str | None = None,
    new_role_id: UUID | None = None,
) -> Membership:
    """Change a same-tenant member under the actor's existing grant ceiling.

    Owners can only be changed through a dedicated ownership-transfer workflow.
    Revoked memberships are terminal. Role changes can only assign an existing
    non-owner role whose grants are already held by the actor.
    """
    try:
        actor_id = UUID(actor.user_id) if actor.user_id else None
        actor_org_id = UUID(actor.organization_id) if actor.organization_id else None
    except ValueError:
        actor_id = None
        actor_org_id = None
    if (
        actor_id is None
        or actor_org_id != organization_id
        or not AuthorizationService(session).has_capability(
            user_id=actor_id,
            organization_id=organization_id,
            capability="membership.manage",
        )
    ):
        raise _permission_denied()

    if (new_status is None) == (new_role_id is None):
        raise ValueError("Specify exactly one membership change.")
    if new_status is not None and new_status not in {"active", "suspended", "revoked"}:
        raise ValueError("Membership status is invalid.")

    # Serialize membership changes with owner transfers for the same tenant.
    organization = session.scalar(
        select(Organization)
        .where(Organization.id == organization_id, Organization.is_deleted.is_(False))
        .with_for_update()
    )
    if organization is None:
        raise _permission_denied()

    membership = session.scalar(
        select(Membership)
        .where(
            Membership.id == membership_id,
            Membership.organization_id == organization_id,
            Membership.is_deleted.is_(False),
        )
        .with_for_update()
    )
    if (
        membership is None
        or membership.role == "owner"
        or membership.user_id == actor_id
        or membership.status == "revoked"
    ):
        raise _permission_denied()

    if new_role_id is not None:
        target_role = session.scalar(
            select(Role).where(
                Role.id == new_role_id,
                Role.organization_id == organization_id,
                Role.is_system.is_(False),
                Role.is_deleted.is_(False),
                Role.name != "owner",
            )
        )
        if target_role is None:
            raise _permission_denied()
        actor_permissions = _effective_permissions(
            session, user_id=actor_id, organization_id=organization_id
        )
        target_permissions = set(
            session.scalars(
                select(RolePermission.permission).where(RolePermission.role_id == target_role.id)
            ).all()
        )
        if (
            not target_permissions.issubset(actor_permissions)
            or not target_permissions.issubset(ORGANIZATION_PERMISSIONS)
            or target_permissions & OWNER_ONLY_PERMISSIONS
        ):
            raise _permission_denied()
        if membership.role == target_role.name:
            return membership
        membership.role = target_role.name
        session.execute(
            update(BrowserSession)
            .where(
                BrowserSession.user_id == membership.user_id,
                BrowserSession.organization_id == organization_id,
                BrowserSession.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC))
        )
        _record_event(
            session,
            event_type=IdentityEventType.MEMBERSHIP_ROLE_CHANGED,
            outcome="success",
            correlation_id=correlation_id,
            actor_user_id=actor_id,
            subject_user_id=membership.user_id,
            organization_id=organization_id,
            reason_code="authorized_existing_role",
        )
        session.flush()
        return membership

    if membership.status == new_status:
        return membership
    if membership.status == "revoked":
        raise _permission_denied()
    membership.status = new_status
    if new_status in {"suspended", "revoked"}:
        session.execute(
            update(BrowserSession)
            .where(
                BrowserSession.user_id == membership.user_id,
                BrowserSession.organization_id == organization_id,
                BrowserSession.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC))
        )
    session.add(
        IdentityAuditEvent(
            event_type=IdentityEventType.MEMBERSHIP_STATUS_CHANGED.value,
            outcome="success",
            correlation_id=correlation_id,
            actor_user_id=actor_id,
            subject_user_id=membership.user_id,
            organization_id=organization_id,
            reason_code=f"membership_{new_status}",
        )
    )
    session.flush()
    return membership


def transfer_organization_ownership(
    session: Session,
    *,
    actor: SessionContext,
    organization_id: UUID,
    target_membership_id: UUID,
    correlation_id: str,
) -> tuple[Membership, Membership]:
    """Atomically hand off the limited Owner role to an active tenant member.

    This transfers only the foundation Owner grant bundle provisioned by
    organization creation. The former Owner becomes the existing basic Member
    role. It does not grant financial or business permissions.
    """
    try:
        actor_id = UUID(actor.user_id) if actor.user_id else None
        actor_org_id = UUID(actor.organization_id) if actor.organization_id else None
    except ValueError:
        actor_id = None
        actor_org_id = None
    if actor_id is None or actor_org_id != organization_id:
        raise _permission_denied()

    # Lock the tenant row first. All membership administration uses the same
    # lock order so concurrent transfers/demotions cannot leave zero owners.
    organization = session.scalar(
        select(Organization)
        .where(Organization.id == organization_id, Organization.is_deleted.is_(False))
        .with_for_update()
    )
    if (
        organization is None
        or not AuthorizationService(session).has_capability(
            user_id=actor_id,
            organization_id=organization_id,
            capability="membership.manage",
        )
        or not AuthorizationService(session).has_capability(
            user_id=actor_id,
            organization_id=organization_id,
            capability="membership.transfer_owner",
        )
    ):
        raise _permission_denied()

    owners = session.scalars(
        select(Membership)
        .where(
            Membership.organization_id == organization_id,
            Membership.role == "owner",
            Membership.is_deleted.is_(False),
        )
        .with_for_update()
    ).all()
    if len(owners) != 1 or owners[0].user_id != actor_id or owners[0].status != "active":
        raise _permission_denied()

    target = session.scalar(
        select(Membership)
        .where(
            Membership.id == target_membership_id,
            Membership.organization_id == organization_id,
            Membership.status == "active",
            Membership.is_deleted.is_(False),
            Membership.role != "owner",
        )
        .with_for_update()
    )
    member_role = session.scalar(
        select(Role).where(
            Role.organization_id == organization_id,
            Role.name == "member",
            Role.is_system.is_(False),
            Role.is_deleted.is_(False),
        )
    )
    if target is None or target.user_id == actor_id or member_role is None:
        raise _permission_denied()
    target_user = session.scalar(
        select(User).where(
            User.id == target.user_id,
            User.account_status == "active",
            User.is_deleted.is_(False),
        )
    )
    if target_user is None:
        raise _permission_denied()

    previous_owner = owners[0]
    previous_owner.role = "member"
    target.role = "owner"
    revoked_at = datetime.now(UTC)
    session.execute(
        update(BrowserSession)
        .where(
            BrowserSession.user_id.in_([previous_owner.user_id, target.user_id]),
            BrowserSession.organization_id == organization_id,
            BrowserSession.revoked_at.is_(None),
        )
        .values(revoked_at=revoked_at)
    )
    session.add(
        IdentityAuditEvent(
            event_type=IdentityEventType.ORGANIZATION_OWNER_TRANSFERRED.value,
            outcome="success",
            correlation_id=correlation_id,
            actor_user_id=actor_id,
            subject_user_id=target.user_id,
            organization_id=organization_id,
            reason_code="explicit_owner_handoff",
        )
    )
    session.flush()
    return previous_owner, target


def list_assignable_organization_roles(
    session: Session,
    *,
    actor: SessionContext,
    organization_id: UUID,
) -> list[Role]:
    """Return existing same-tenant roles whose grants the actor already holds."""
    try:
        actor_id = UUID(actor.user_id) if actor.user_id else None
        actor_org_id = UUID(actor.organization_id) if actor.organization_id else None
    except ValueError:
        actor_id = None
        actor_org_id = None
    if (
        actor_id is None
        or actor_org_id != organization_id
        or not AuthorizationService(session).has_capability(
            user_id=actor_id,
            organization_id=organization_id,
            capability="membership.manage",
        )
    ):
        raise _permission_denied()

    actor_permissions = _effective_permissions(
        session, user_id=actor_id, organization_id=organization_id
    )
    roles = session.scalars(
        select(Role)
        .where(
            Role.organization_id == organization_id,
            Role.is_system.is_(False),
            Role.is_deleted.is_(False),
            Role.name != "owner",
        )
        .order_by(Role.name, Role.id)
    ).all()
    assignable = []
    for role in roles:
        permissions = set(
            session.scalars(
                select(RolePermission.permission).where(RolePermission.role_id == role.id)
            ).all()
        )
        if (
            permissions.issubset(actor_permissions)
            and permissions.issubset(ORGANIZATION_PERMISSIONS)
            and not permissions & OWNER_ONLY_PERMISSIONS
        ):
            assignable.append(role)
    return assignable


def list_manageable_organization_permissions(
    session: Session,
    *,
    actor: SessionContext,
    organization_id: UUID,
) -> list[str]:
    """Return only permissions the actor may safely delegate in this tenant."""
    try:
        actor_id = UUID(actor.user_id) if actor.user_id else None
        actor_org_id = UUID(actor.organization_id) if actor.organization_id else None
    except ValueError:
        actor_id = None
        actor_org_id = None
    if (
        actor_id is None
        or actor_org_id != organization_id
        or not AuthorizationService(session).has_capability(
            user_id=actor_id,
            organization_id=organization_id,
            capability="membership.manage",
        )
    ):
        raise _permission_denied()
    return sorted(
        _effective_permissions(session, user_id=actor_id, organization_id=organization_id)
        & ORGANIZATION_PERMISSIONS - OWNER_ONLY_PERMISSIONS
    )


def list_current_organization_permissions(
    session: Session,
    *,
    actor: SessionContext,
    organization_id: UUID,
) -> list[str]:
    """Return the authenticated actor's effective, server-resolved grants."""
    try:
        actor_id = UUID(actor.user_id) if actor.user_id else None
        actor_org_id = UUID(actor.organization_id) if actor.organization_id else None
    except ValueError:
        actor_id = None
        actor_org_id = None
    if (
        actor_id is None
        or actor_org_id != organization_id
        or not AuthorizationService(session).has_capability(
            user_id=actor_id,
            organization_id=organization_id,
            capability="organization.read",
        )
    ):
        raise _permission_denied()
    return sorted(
        _effective_permissions(session, user_id=actor_id, organization_id=organization_id)
        & ORGANIZATION_PERMISSIONS
    )


def create_organization_role(
    session: Session,
    *,
    actor: SessionContext,
    organization_id: UUID,
    name: str,
    description: str | None,
    permissions: set[str],
    correlation_id: str,
) -> Role:
    """Create a tenant role whose grants cannot exceed the caller's grants."""
    try:
        actor_id = UUID(actor.user_id) if actor.user_id else None
        actor_org_id = UUID(actor.organization_id) if actor.organization_id else None
    except ValueError:
        actor_id = None
        actor_org_id = None
    if actor_id is None or actor_org_id != organization_id:
        raise _permission_denied()

    organization = session.scalar(
        select(Organization)
        .where(Organization.id == organization_id, Organization.is_deleted.is_(False))
        .with_for_update()
    )
    if organization is None or not AuthorizationService(session).has_capability(
        user_id=actor_id,
        organization_id=organization_id,
        capability="membership.manage",
    ):
        raise _permission_denied()

    normalized_name = name.strip().lower()
    if normalized_name in {"owner", "member"}:
        raise ValueError("The built-in owner and member role names are reserved.")
    actor_permissions = _effective_permissions(
        session, user_id=actor_id, organization_id=organization_id
    )
    if (
        not permissions
        or not permissions.issubset(actor_permissions)
        or not permissions.issubset(ORGANIZATION_PERMISSIONS)
        or permissions & OWNER_ONLY_PERMISSIONS
    ):
        raise _permission_denied()
    existing = session.scalar(
        select(Role.id).where(
            Role.organization_id == organization_id,
            Role.name == normalized_name,
            Role.is_deleted.is_(False),
        )
    )
    if existing is not None:
        raise ValueError("A role with this name already exists.")

    role = Role(
        name=normalized_name,
        organization_id=organization_id,
        description=description.strip() if description else None,
        is_system=False,
    )
    session.add(role)
    session.flush()
    session.add_all(
        [
            RolePermission(role_id=role.id, permission=permission)
            for permission in sorted(permissions)
        ]
    )
    _record_event(
        session,
        event_type=IdentityEventType.ORGANIZATION_ROLE_CREATED,
        outcome="success",
        correlation_id=correlation_id,
        actor_user_id=actor_id,
        organization_id=organization_id,
        reason_code="actor_grant_ceiling",
    )
    session.flush()
    return role


def accept_organization_invitation(
    session: Session,
    *,
    token: str,
    authenticated_user_id: UUID,
    correlation_id: str,
) -> Membership:
    """Consume a matching invitation and create membership in one transaction."""
    if not token or len(token) > 256:
        raise _invalid_invitation()
    now = datetime.now(UTC)
    invitation = session.scalar(
        select(OrganizationInvitation).where(
            OrganizationInvitation.token_digest == _digest(token),
            OrganizationInvitation.consumed_at.is_(None),
            OrganizationInvitation.revoked_at.is_(None),
            OrganizationInvitation.expires_at > now,
        )
    )
    user = session.scalar(
        select(User).where(
            User.id == authenticated_user_id,
            User.account_status == "active",
            User.verification_state == "verified",
            User.is_deleted.is_(False),
        )
    )
    if invitation is None or user is None or user.email_lower != invitation.invited_email_lower:
        raise _invalid_invitation()

    organization = session.scalar(
        select(Organization).where(
            Organization.id == invitation.organization_id,
            Organization.status == "active",
            Organization.is_deleted.is_(False),
        )
    )
    role = session.scalar(
        select(Role).where(
            Role.id == invitation.role_id,
            Role.organization_id == invitation.organization_id,
            Role.is_deleted.is_(False),
            Role.name != "owner",
        )
    )
    if organization is None or role is None:
        raise _invalid_invitation()

    inviter_permissions = _effective_permissions(
        session,
        user_id=invitation.inviter_user_id,
        organization_id=invitation.organization_id,
    )
    target_permissions = set(
        session.scalars(
            select(RolePermission.permission).where(RolePermission.role_id == role.id)
        ).all()
    )
    if (
        not AuthorizationService(session).has_capability(
            user_id=invitation.inviter_user_id,
            organization_id=invitation.organization_id,
            capability="membership.invite",
        )
        or "membership.invite" not in inviter_permissions
        or not target_permissions.issubset(inviter_permissions)
        or not target_permissions.issubset(ORGANIZATION_PERMISSIONS)
        or target_permissions & OWNER_ONLY_PERMISSIONS
    ):
        raise _invalid_invitation()

    consumed = session.execute(
        update(OrganizationInvitation)
        .where(
            OrganizationInvitation.id == invitation.id,
            OrganizationInvitation.consumed_at.is_(None),
            OrganizationInvitation.revoked_at.is_(None),
            OrganizationInvitation.expires_at > now,
        )
        .values(consumed_at=now)
        .returning(OrganizationInvitation.id)
        .execution_options(synchronize_session=False)
    ).scalar_one_or_none()
    if consumed is None:
        raise _invalid_invitation()

    membership = Membership(
        user_id=user.id,
        organization_id=organization.id,
        role=role.name,
        status="active",
        invitation_source=str(invitation.id),
    )
    session.add(membership)
    session.flush()
    _record_event(
        session,
        event_type=IdentityEventType.ORGANIZATION_INVITATION_ACCEPTED,
        outcome="success",
        correlation_id=correlation_id,
        actor_user_id=user.id,
        subject_user_id=user.id,
        organization_id=organization.id,
    )
    return membership


def _permission_denied() -> AppError:
    return AppError(
        status=403,
        code="permission_denied",
        title="Permission denied",
        detail="The current principal cannot perform this action.",
    )


def _invalid_invitation() -> AppError:
    return AppError(
        status=404,
        code="invitation_unavailable",
        title="Invitation unavailable",
        detail="The invitation is invalid, expired, or unavailable.",
    )
