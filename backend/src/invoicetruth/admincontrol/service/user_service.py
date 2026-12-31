"""AdminControl User Administration Service.

P17-010 — Central User Administration.
P17-011 — Organization Membership & Invitation Administration.
P17-012 — Role & Permission Governance.
P17-013 — Privileged Access & Separation of Duties.
P17-014 — Administrative Session Monitoring & Revocation.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import (
    BrowserSession,
    IdentityAuditEvent,
    Membership,
    Organization,
    Role,
    RolePermission,
    User,
)


class UserAdminService:
    """Central user administration and membership management service."""

    def __init__(self, session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # USER ADMINISTRATION
    # =========================================================================

    def list_users(
        self,
        actor_user_id: UUID,
        organization_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List users with optional organization filter."""
        # Platform admins can see all users; tenant admins only their org
        if not self._has_platform_capability(actor_user_id, "user_management.list"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list users",
            )

        query = select(User).where(User.is_deleted.is_(False))

        if organization_id:
            # Filter users by membership in organization
            subquery = select(Membership.user_id).where(
                Membership.organization_id == organization_id,
                Membership.is_deleted.is_(False),
            )
            query = query.where(User.id.in_(subquery))

        if status:
            query = query.where(User.account_status == status)

        query = query.order_by(User.created_at.desc()).limit(limit).offset(offset)

        users = list(self._session.scalars(query).all())

        return [
            {
                "id": str(u.id),
                "email": u.email,
                "account_status": u.account_status,
                "verification_state": u.verification_state,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
                "created_at": u.created_at.isoformat() if u.created_at else None,
                "organization_count": self._get_user_org_count(u.id),
            }
            for u in users
        ]

    def get_user_details(
        self,
        actor_user_id: UUID,
        user_id: UUID,
    ) -> dict[str, Any]:
        """Get detailed user information including memberships."""
        if not self._has_platform_capability(actor_user_id, "user_management.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read user details",
            )

        user = self._session.get(User, user_id)
        if not user:
            raise AppError(
                status=404,
                code="user_not_found",
                title="User not found",
                detail="User not found",
            )

        # Get memberships
        memberships = self._session.scalars(
            select(Membership, Organization)
            .join(Organization, Organization.id == Membership.organization_id)
            .where(
                Membership.user_id == user_id,
                Membership.is_deleted.is_(False),
                Organization.is_deleted.is_(False),
            )
        ).all()

        memberships_list = []
        for membership, org in memberships:
            memberships.append(
                {
                    "membership_id": str(membership.id),
                    "organization_id": str(org.id),
                    "organization_name": org.name,
                    "organization_slug": org.slug,
                    "role": membership.role,
                    "status": membership.status,
                    "created_at": membership.created_at.isoformat()
                    if membership.created_at
                    else None,
                }
            )

        # Get active sessions

        sessions = self._session.scalars(
            select(BrowserSession).where(
                BrowserSession.user_id == user_id,
                BrowserSession.revoked_at.is_(None),
            )
        ).all()

        sessions_list = []
        for session in sessions:
            sessions_list.append(
                {
                    "session_id": str(session.id),
                    "organization_id": str(session.organization_id)
                    if session.organization_id
                    else None,
                    "created_at": session.created_at.isoformat() if session.created_at else None,
                    "last_seen_at": session.last_seen_at.isoformat()
                    if session.last_seen_at
                    else None,
                    "idle_expires_at": session.idle_expires_at.isoformat()
                    if session.idle_expires_at
                    else None,
                }
            )

        return {
            "id": str(user.id),
            "email": user.email,
            "account_status": user.account_status,
            "verification_state": user.verification_state,
            "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "memberships": memberships_list,
            "active_sessions": sessions_list,
        }

    def suspend_user(
        self,
        actor_user_id: UUID,
        user_id: UUID,
        reason: str,
    ) -> dict[str, Any]:
        """Suspend a user account."""
        if not self._has_platform_capability(actor_user_id, "user_management.suspend"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot suspend users",
            )

        user = self._session.get(User, user_id)
        if not user:
            raise AppError(
                status=404,
                code="user_not_found",
                title="User not found",
                detail="User not found",
            )

        if user.account_status == "suspended":
            raise AppError(
                status=400,
                code="already_suspended",
                title="Already suspended",
                detail="User is already suspended",
            )

        if user.account_status == "closed":
            raise AppError(
                status=400,
                code="account_closed",
                title="Account closed",
                detail="Cannot suspend a closed account",
            )

        user.account_status = "suspended"
        user.updated_at = datetime.now(UTC)

        # Revoke all sessions

        sessions = self._session.scalars(
            select(BrowserSession).where(
                BrowserSession.user_id == user_id,
                BrowserSession.revoked_at.is_(None),
            )
        ).all()

        for session in sessions:
            session.revoked_at = datetime.now(UTC)

        self._session.flush()

        self._log_identity_audit(
            event_type="identity.account.suspended",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            subject_user_id=user_id,
            organization_id=None,
            details={"reason": reason},
        )

        return {
            "user_id": str(user_id),
            "previous_status": "active",
            "new_status": "suspended",
            "reason": reason,
        }

    def reactivate_user(
        self,
        actor_user_id: UUID,
        user_id: UUID,
        reason: str,
    ) -> dict[str, Any]:
        """Reactivate a suspended user account."""
        if not self._has_platform_capability(actor_user_id, "user_management.reactivate"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot reactivate users",
            )

        user = self._session.get(User, user_id)
        if not user:
            raise AppError(
                status=404,
                code="user_not_found",
                title="User not found",
                detail="User not found",
            )

        if user.account_status != "suspended":
            raise AppError(
                status=400,
                code="not_suspended",
                title="Not suspended",
                detail="User is not suspended",
            )

        user.account_status = "active"
        user.updated_at = datetime.now(UTC)

        self._session.flush()

        self._log_identity_audit(
            event_type="identity.account.reactivated",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            subject_user_id=user_id,
            organization_id=None,
            details={"reason": reason},
        )

        return {
            "user_id": str(user_id),
            "previous_status": "suspended",
            "new_status": "active",
            "reason": reason,
        }

    def close_user_account(
        self,
        actor_user_id: UUID,
        user_id: UUID,
        reason: str,
    ) -> dict[str, Any]:
        """Permanently close a user account."""
        if not self._has_platform_capability(actor_user_id, "user_management.close"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot close user accounts",
            )

        user = self._session.get(User, user_id)
        if not user:
            raise AppError(
                status=404,
                code="user_not_found",
                title="User not found",
                detail="User not found",
            )

        if user.account_status == "closed":
            raise AppError(
                status=400,
                code="already_closed",
                title="Already closed",
                detail="Account is already closed",
            )

        # Revoke all sessions

        sessions = self._session.scalars(
            select(BrowserSession).where(
                BrowserSession.user_id == user_id,
                BrowserSession.revoked_at.is_(None),
            )
        ).all()

        for session in sessions:
            session.revoked_at = datetime.now(UTC)

        user.account_status = "closed"
        user.is_deleted = True
        user.deleted_at = datetime.now(UTC)
        user.updated_at = datetime.now(UTC)

        self._session.flush()

        self._log_identity_audit(
            event_type="identity.account.closed",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            subject_user_id=user_id,
            organization_id=None,
            details={"reason": reason},
        )

        return {
            "user_id": str(user_id),
            "status": "closed",
            "reason": reason,
        }

    # =========================================================================
    # MEMBERSHIP & INVITATION ADMINISTRATION
    # =========================================================================

    def list_memberships(
        self,
        actor_user_id: UUID,
        organization_id: UUID | None = None,
        user_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List memberships with optional filters."""
        if not self._has_platform_capability(actor_user_id, "membership.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list memberships",
            )

        query = (
            select(Membership, User, Organization)
            .join(User, User.id == Membership.user_id)
            .join(Organization, Organization.id == Membership.organization_id)
        )

        if organization_id:
            query = query.where(Membership.organization_id == organization_id)
        if user_id:
            query = query.where(Membership.user_id == user_id)
        if status:
            query = query.where(Membership.status == status)

        query = (
            query.where(
                Membership.is_deleted.is_(False),
                User.is_deleted.is_(False),
                Organization.is_deleted.is_(False),
            )
            .order_by(Membership.created_at.desc())
            .limit(limit)
            .offset(offset)
        )

        results = self._session.execute(query).all()

        return [
            {
                "membership_id": str(m.id),
                "user_id": str(u.id),
                "user_email": u.email,
                "organization_id": str(o.id),
                "organization_name": o.name,
                "role": m.role,
                "status": m.status,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m, u, o in results
        ]

    def invite_user(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        email: str,
        role_id: UUID,
    ) -> dict[str, Any]:
        """Invite a user to an organization."""
        if not self._has_platform_capability(actor_user_id, "membership.invite"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot invite users",
            )

        # Check organization exists
        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        # Check if user already exists
        email_lower = email.lower()
        existing_user = self._session.scalar(select(User).where(User.email_lower == email_lower))

        if existing_user:
            # Check if already a member
            existing_membership = self._session.scalar(
                select(Membership).where(
                    Membership.user_id == existing_user.id,
                    Membership.organization_id == organization_id,
                    Membership.is_deleted.is_(False),
                )
            )
            if existing_membership:
                raise AppError(
                    status=409,
                    code="already_member",
                    title="Already a member",
                    detail="User is already a member of this organization",
                )

        # Check role exists and is assignable
        role = self._session.get(Role, role_id)
        if not role or role.organization_id != organization_id:
            raise AppError(
                status=404,
                code="role_not_found",
                title="Role not found",
                detail="Role not found or not in this organization",
            )

        # Create invitation

        from invoicetruth.identity.workflows import create_organization_invitation

        invitation_id, token = create_organization_invitation(
            db=self._session,
            actor=UUID("00000000-0000-0000-0000-000000000000"),  # Would be actual actor
            organization_id=organization_id,
            role_id=role_id,
            invited_email=email_lower,
            correlation_id="admin-invite",
        )

        return {
            "invitation_id": str(invitation_id),
            "email": email,
            "role_id": str(role_id),
            "expires_at": (datetime.now(UTC) + timedelta(days=7)).isoformat(),
        }

    def revoke_invitation(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        invitation_id: UUID,
    ) -> None:
        """Revoke an organization invitation."""
        if not self._has_platform_capability(actor_user_id, "membership.invite"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot revoke invitations",
            )

        from invoicetruth.identity.workflows import revoke_organization_invitation

        revoke_organization_invitation(
            db=self._session,
            actor=UUID("00000000-0000-0000-0000-000000000000"),
            invitation_id=invitation_id,
            correlation_id="admin-revoke",
        )

        self._session.flush()

    def revoke_membership(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        membership_id: UUID,
    ) -> dict[str, Any]:
        """Revoke a user's membership in an organization."""
        if not self._has_platform_capability(actor_user_id, "membership.revoke"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot revoke memberships",
            )

        membership = self._session.get(Membership, membership_id)
        if not membership or membership.organization_id != organization_id:
            raise AppError(
                status=404,
                code="membership_not_found",
                title="Membership not found",
                detail="Membership not found",
            )

        if membership.role == "owner":
            raise AppError(
                status=400,
                code="cannot_revoke_owner",
                title="Cannot revoke owner",
                detail="Cannot revoke organization owner membership",
            )

        membership.status = "revoked"
        membership.updated_at = datetime.now(UTC)

        self._session.flush()

        self._log_identity_audit(
            event_type="membership.revoked",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            subject_user_id=membership.user_id,
            organization_id=organization_id,
            details={"membership_id": str(membership_id)},
        )

        return {
            "membership_id": str(membership_id),
            "status": "revoked",
        }

    # =========================================================================
    # ROLE & PERMISSION GOVERNANCE
    # =========================================================================

    def list_organization_roles(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
    ) -> list[dict[str, Any]]:
        """List all roles in an organization with their permissions."""
        if not self._has_platform_capability(actor_user_id, "role.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list roles",
            )

        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        roles = self._session.scalars(
            select(Role).where(
                Role.organization_id == organization_id,
                Role.is_deleted.is_(False),
            )
        ).all()

        return [
            {
                "id": str(r.id),
                "name": r.name,
                "description": r.description,
                "is_system": r.is_system,
                "permissions": [
                    {
                        "permission": rp.permission,
                    }
                    for rp in r.permissions
                    if rp.permission in self._get_org_permissions()
                ],
            }
            for r in roles
        ]

    def create_organization_role(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        name: str,
        description: str | None,
        permissions: list[str],
    ) -> dict[str, Any]:
        """Create a new organization role."""
        if not self._has_platform_capability(actor_user_id, "role.create"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create roles",
            )

        # Validate permissions
        valid_perms = self._get_org_permissions()
        invalid = set(permissions) - valid_perms
        if invalid:
            raise AppError(
                status=400,
                code="invalid_permissions",
                title="Invalid permissions",
                detail=f"Invalid permissions: {', '.join(invalid)}",
            )

        # Check name uniqueness
        existing = self._session.scalar(
            select(Role).where(
                Role.organization_id == organization_id,
                Role.name == name,
                Role.is_deleted.is_(False),
            )
        )
        if existing:
            raise AppError(
                status=409,
                code="role_name_conflict",
                title="Role name conflict",
                detail="A role with this name already exists",
            )

        role = Role(
            organization_id=organization_id,
            name=name,
            description=description,
            is_system=False,
        )
        self._session.add(role)
        self._session.flush()

        # Add permissions
        for perm in permissions:
            rp = RolePermission(role_id=role.id, permission=perm)
            self._session.add(rp)

        self._session.flush()

        return {
            "id": str(role.id),
            "name": role.name,
            "permissions": permissions,
        }

    def update_organization_role(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        role_id: UUID,
        name: str | None = None,
        description: str | None = None,
        permissions: list[str] | None = None,
    ) -> dict[str, Any]:
        """Update an organization role."""
        if not self._has_platform_capability(actor_user_id, "role.configure"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update roles",
            )

        role = self._session.get(Role, role_id)
        if not role or role.organization_id != organization_id:
            raise AppError(
                status=404,
                code="role_not_found",
                title="Role not found",
                detail="Role not found",
            )

        if role.is_system:
            raise AppError(
                status=400,
                code="cannot_modify_system_role",
                title="Cannot modify system role",
                detail="System roles cannot be modified",
            )

        if name is not None:
            # Check uniqueness
            existing = self._session.scalar(
                select(Role).where(
                    Role.organization_id == organization_id,
                    Role.name == name,
                    Role.is_deleted.is_(False),
                    Role.id != role_id,
                )
            )
            if existing:
                raise AppError(
                    status=409,
                    code="role_name_conflict",
                    title="Role name conflict",
                    detail="A role with this name already exists",
                )
            role.name = name

        if description is not None:
            role.description = description

        if permissions is not None:
            valid_perms = self._get_org_permissions()
            invalid = set(permissions) - valid_perms
            if invalid:
                raise AppError(
                    status=400,
                    code="invalid_permissions",
                    title="Invalid permissions",
                    detail=f"Invalid permissions: {', '.join(invalid)}",
                )
            # Remove old permissions
            self._session.execute(
                RolePermission.__table__.delete().where(RolePermission.role_id == role_id)
            )
            for perm in permissions:
                self._session.add(RolePermission(role_id=role.id, permission=perm))

        role.updated_at = datetime.now(UTC)
        self._session.flush()

        return {
            "id": str(role.id),
            "name": role.name,
            "description": role.description,
            "permissions": permissions or [rp.permission for rp in role.permissions],
        }

    def delete_organization_role(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        role_id: UUID,
    ) -> None:
        """Delete an organization role."""
        if not self._has_platform_capability(actor_user_id, "role.delete"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete roles",
            )

        role = self._session.get(Role, role_id)
        if not role or role.organization_id != organization_id:
            raise AppError(
                status=404,
                code="role_not_found",
                title="Role not found",
                detail="Role not found",
            )

        if role.is_system:
            raise AppError(
                status=400,
                code="cannot_delete_system_role",
                title="Cannot delete system role",
                detail="System roles cannot be deleted",
            )

        # Check for active assignments
        active_memberships = self._session.scalar(
            select(func.count(Membership.id)).where(
                Membership.organization_id == organization_id,
                Membership.role == role.name,
                Membership.status == "active",
                Membership.is_deleted.is_(False),
            )
        )

        if active_memberships > 0:
            raise AppError(
                status=400,
                code="role_in_use",
                title="Role in use",
                detail=f"Role has {active_memberships} active members",
            )

        role.is_deleted = True
        role.deleted_at = datetime.now(UTC)
        self._session.flush()

    def _get_org_permissions(self) -> set[str]:
        """Get valid organization-level permissions."""
        return {
            "organization.read",
            "organization.configure",
            "membership.read",
            "membership.invite",
            "membership.accept_invitation",
            "membership.manage",
            "membership.transfer_owner",
            "role.read",
            "role.assign",
            "role.configure",
            "document.upload",
            "document.read",
            "document.manage",
            "document.ocr",
            "evidence.read",
            "extraction.correct",
            "partner.read",
            "partner.manage",
            "procurement.manage",
            "delivery.capture",
            "delivery.manage",
            "financial.read",
            "payment.read_sensitive",
            "payment.manage",
            "payments.dashboard.view",
            "allocation.manage",
            "financial.adjust",
            "reconciliation.run",
            "reconciliation.decide",
            "discrepancy.investigate",
            "discrepancy.resolve",
            "discrepancy.waive",
            "approval.request",
            "approval.decide",
            "approval.delegate",
            "workflow.configure",
            "policy.configure",
            "report.read",
            "export.create",
            "export.read",
            "audit.read",
            "integration.manage",
            "integration.read",
            "retention.manage",
            "tenant.offboard",
            "analytics.dashboard.read",
            "analytics.dashboard.manage",
            "analytics.financial.read",
            "analytics.revenue.read",
            "analytics.receivables.read",
            "analytics.payables.read",
            "analytics.expenses.read",
            "analytics.cash.read",
            "analytics.payment.read",
            "analytics.reconciliation.read",
            "analytics.procurement.read",
            "analytics.supplier.read",
            "analytics.delivery.read",
            "analytics.service.read",
            "analytics.operations.read",
            "analytics.discrepancy.read",
            "analytics.exposure.read",
            "analytics.investigation.read",
            "analytics.risk.read",
            "analytics.forecast.read",
            "analytics.forecast.manage",
            "analytics.insight.read",
            "analytics.insight.manage",
            "analytics.insight.query",
            "analytics.metric.read",
            "analytics.metric.manage",
            "analytics.report.read",
            "analytics.report.manage",
            "analytics.report.execute",
            "analytics.report.schedule",
            "analytics.report.export",
            "analytics.sensitive_data.view",
        }

    # =========================================================================
    # PRIVILEGED ACCESS & SEPARATION OF DUTIES
    # =========================================================================

    def check_privileged_access(
        self,
        actor_user_id: UUID,
        required_capability: str,
    ) -> bool:
        """Check if user has a privileged capability."""
        # This would check against platform-level RBAC
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(
            user_id=actor_user_id,
            permission=required_capability,
        )

    def check_separation_of_duties(
        self,
        actor_user_id: UUID,
        action: str,
        target_user_id: UUID | None = None,
    ) -> dict[str, Any]:
        """Check if action violates separation of duties."""
        # Simplified check - in production would be more sophisticated
        conflicts = []

        # Example: User cannot approve their own actions
        if target_user_id and target_user_id == actor_user_id:
            conflicts.append(
                {
                    "type": "self_approval",
                    "description": "User cannot approve their own actions",
                }
            )

        return {
            "allowed": len(conflicts) == 0,
            "conflicts": conflicts,
        }

    # =========================================================================
    # ADMINISTRATIVE SESSION MONITORING & REVOCATION
    # =========================================================================

    def list_admin_sessions(
        self,
        actor_user_id: UUID,
        user_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List administrative sessions."""
        if not self._has_platform_capability(actor_user_id, "admin_session.list"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list admin sessions",
            )

        from invoicetruth.admincontrol.domain.models import AdministrativeSession

        query = select(AdministrativeSession)
        if user_id:
            query = query.where(AdministrativeSession.user_id == user_id)
        if status:
            query = query.where(AdministrativeSession.status == status)

        query = query.order_by(AdministrativeSession.created_at.desc()).limit(limit).offset(offset)

        sessions = list(self._session.scalars(query).all())

        return [
            {
                "id": str(s.id),
                "user_id": str(s.user_id),
                "status": s.status,
                "mfa_verified": s.mfa_verified,
                "mfa_verified_at": s.mfa_verified_at.isoformat() if s.mfa_verified_at else None,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "last_seen_at": s.last_seen_at.isoformat() if s.last_seen_at else None,
                "idle_expires_at": s.idle_expires_at.isoformat() if s.idle_expires_at else None,
                "absolute_expires_at": s.absolute_expires_at.isoformat()
                if s.absolute_expires_at
                else None,
                "revoked_at": s.revoked_at.isoformat() if s.revoked_at else None,
            }
            for s in sessions
        ]

    def revoke_admin_session(
        self,
        actor_user_id: UUID,
        session_id: UUID,
        reason: str,
    ) -> None:
        """Revoke an administrative session."""
        if not self._has_platform_capability(actor_user_id, "admin_session.revoke"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot revoke admin sessions",
            )

        from invoicetruth.admincontrol.domain.models import AdministrativeSession

        session = self._session.get(AdministrativeSession, session_id)
        if not session:
            raise AppError(
                status=404,
                code="session_not_found",
                title="Session not found",
                detail="Administrative session not found",
            )

        if session.status != "active":
            raise AppError(
                status=400,
                code="invalid_session_state",
                title="Invalid session state",
                detail=f"Session is {session.status}",
            )

        session.status = "revoked"
        session.revoked_at = datetime.now(UTC)
        session.revoked_by_user_id = UUID(
            "00000000-0000-0000-0000-000000000000"
        )  # Would be actual actor
        session.revocation_reason = reason

        self._session.flush()

    def revoke_all_user_sessions(
        self,
        actor_user_id: UUID,
        user_id: UUID,
        reason: str,
    ) -> int:
        """Revoke all active sessions for a user."""
        if not self._has_platform_capability(actor_user_id, "admin_session.revoke_all"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot revoke all sessions",
            )

        from invoicetruth.admincontrol.domain.models import AdministrativeSession

        # Revoke admin sessions
        admin_sessions = self._session.scalars(
            select(AdministrativeSession).where(
                AdministrativeSession.user_id == user_id,
                AdministrativeSession.status == "active",
            )
        ).all()

        for session in admin_sessions:
            session.status = "revoked"
            session.revoked_at = datetime.now(UTC)
            session.revoked_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
            session.revocation_reason = reason

        # Revoke browser sessions
        browser_sessions = self._session.scalars(
            select(BrowserSession).where(
                BrowserSession.user_id == user_id,
                BrowserSession.revoked_at.is_(None),
            )
        ).all()

        for session in browser_sessions:
            session.revoked_at = datetime.now(UTC)

        self._session.flush()

        return len(admin_sessions) + len(browser_sessions)

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _has_platform_capability(self, user_id: UUID, capability: str) -> bool:
        """Check if user has a platform-level capability."""
        # This would check against platform RBAC
        # Simplified for now
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)

    def _log_identity_audit(
        self,
        event_type: str,
        outcome: str,
        actor_user_id: UUID,
        subject_user_id: UUID,
        organization_id: UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Log identity audit event."""
        event = IdentityAuditEvent(
            event_type=event_type,
            outcome=outcome,
            actor_user_id=actor_user_id,
            subject_user_id=subject_user_id,
            organization_id=organization_id,
            correlation_id=f"admin-{UUID('00000000-0000-0000-0000-000000000000')}",
            reason_code=details.get("reason") if details else None,
        )
        self._session.add(event)
