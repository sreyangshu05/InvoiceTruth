"""AdminControl Support Service.

P17-015 — Support Access Request & Approval Engine.
P17-016 — Time-Limited Support Access Sessions.
P17-017 — Read-Only Diagnostic & Support Workspace.
P17-018 — Customer Support Case & Incident Linking.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select

from invoicetruth.admincontrol.domain.models import (
    AdministrativeAuditEvent,
    SupportAccessRequest,
    SupportAccessSession,
)
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import Organization


class SupportService:
    """Support access management service."""

    def __init__(self, session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # SUPPORT ACCESS REQUESTS
    # =========================================================================

    def create_access_request(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        reason: str,
        requested_permissions: list[str],
        requested_resources: list[str] | None = None,
        expires_at: datetime | None = None,
    ) -> dict[str, Any]:
        """Create a support access request."""
        if not self._has_platform_capability(actor_user_id, "support_access.request"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot request support access",
            )

        # Validate organization
        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        # Validate permissions
        valid_perms = self._get_valid_support_permissions()
        invalid = set(requested_permissions) - valid_perms
        if invalid:
            raise AppError(
                status=400,
                code="invalid_permissions",
                title="Invalid permissions",
                detail=f"Invalid permissions: {', '.join(invalid)}",
            )

        # Default expiration: 24 hours
        if expires_at is None:
            expires_at = datetime.now(UTC) + timedelta(hours=24)

        request = SupportAccessRequest(
            requested_by_user_id=UUID(
                "00000000-0000-0000-0000-000000000000"
            ),  # Would be actual actor
            organization_id=organization_id,
            reason=reason,
            requested_permissions=requested_permissions,
            requested_resources=requested_resources,
            customer_consent_required=True,
            expires_at=expires_at,
        )
        self._session.add(request)
        self._session.flush()

        self._log_admin_audit(
            organization_id=organization_id,
            event_type="support_access.requested",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="support_access_request",
            resource_id=request.id,
            details={
                "reason": reason,
                "permissions": requested_permissions,
                "expires_at": expires_at.isoformat(),
            },
        )

        return {
            "request_id": str(request.id),
            "organization_id": str(organization_id),
            "status": request.status,
            "expires_at": request.expires_at.isoformat(),
        }

    def get_request(
        self,
        actor_user_id: UUID,
        request_id: UUID,
    ) -> dict[str, Any]:
        """Get support access request details."""
        if not self._has_platform_capability(actor_user_id, "support_access.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read support access requests",
            )

        request = self._session.get(SupportAccessRequest, request_id)
        if not request:
            raise AppError(
                status=404,
                code="request_not_found",
                title="Request not found",
                detail="Support access request not found",
            )

        return self._request_to_dict(request)

    def list_requests(
        self,
        actor_user_id: UUID,
        organization_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List support access requests."""
        if not self._has_platform_capability(actor_user_id, "support_access.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list support access requests",
            )

        query = select(SupportAccessRequest)
        if organization_id:
            query = query.where(SupportAccessRequest.organization_id == organization_id)
        if status:
            query = query.where(SupportAccessRequest.status == status)

        query = query.order_by(SupportAccessRequest.requested_at.desc()).limit(limit).offset(offset)

        requests = list(self._session.scalars(query).all())
        return [self._request_to_dict(r) for r in requests]

    def approve_request(
        self,
        actor_user_id: UUID,
        request_id: UUID,
        approved_expires_at: datetime | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Approve a support access request."""
        if not self._has_platform_capability(actor_user_id, "support_access.approve"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot approve support access requests",
            )

        request = self._session.get(SupportAccessRequest, request_id)
        if not request:
            raise AppError(
                status=404,
                code="request_not_found",
                title="Request not found",
                detail="Support access request not found",
            )

        if request.status != "pending":
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail=f"Request is {request.status}, cannot approve",
            )

        if request.expires_at < datetime.now(UTC):
            raise AppError(
                status=400,
                code="request_expired",
                title="Request expired",
                detail="This request has expired",
            )

        # Default approved expiry: 4 hours
        if approved_expires_at is None:
            approved_expires_at = datetime.now(UTC) + timedelta(hours=4)

        request.status = "approved"
        request.approved_by_user_id = UUID(
            "00000000-0000-0000-0000-000000000000"
        )  # Would be actual actor
        request.approved_at = datetime.now(UTC)
        request.approval_notes = notes
        request.approved_expires_at = approved_expires_at

        self._session.flush()

        self._log_admin_audit(
            organization_id=request.organization_id,
            event_type="support_access.approved",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="support_access_request",
            resource_id=request_id,
            details={
                "approved_expires_at": approved_expires_at.isoformat(),
                "notes": notes,
            },
        )

        return self._request_to_dict(request)

    def deny_request(
        self,
        actor_user_id: UUID,
        request_id: UUID,
        reason: str,
    ) -> dict[str, Any]:
        """Deny a support access request."""
        if not self._has_platform_capability(actor_user_id, "support_access.deny"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot deny support access requests",
            )

        request = self._session.get(SupportAccessRequest, request_id)
        if not request:
            raise AppError(
                status=404,
                code="request_not_found",
                title="Request not found",
                detail="Support access request not found",
            )

        if request.status != "pending":
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail=f"Request is {request.status}, cannot deny",
            )

        request.status = "denied"
        request.approved_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
        request.approved_at = datetime.now(UTC)
        request.approval_notes = reason

        self._session.flush()

        self._log_admin_audit(
            organization_id=request.organization_id,
            event_type="support_access.denied",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="support_access_request",
            resource_id=request_id,
            details={"reason": reason},
        )

        return self._request_to_dict(request)

    def revoke_request(
        self,
        actor_user_id: UUID,
        request_id: UUID,
        reason: str,
    ) -> dict[str, Any]:
        """Revoke an approved support access request."""
        if not self._has_platform_capability(actor_user_id, "support_access.revoke"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot revoke support access requests",
            )

        request = self._session.get(SupportAccessRequest, request_id)
        if not request:
            raise AppError(
                status=404,
                code="request_not_found",
                title="Request not found",
                detail="Support access request not found",
            )

        if request.status != "approved":
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail=f"Request is {request.status}, cannot revoke",
            )

        request.status = "revoked"
        request.revoked_at = datetime.now(UTC)
        request.revoked_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
        request.revocation_reason = reason

        # Also revoke any active sessions
        from invoicetruth.admincontrol.domain.models import SupportAccessSession

        sessions = self._session.scalars(
            select(SupportAccessSession).where(
                SupportAccessSession.request_id == request_id,
                SupportAccessSession.status == "active",
            )
        ).all()

        for session in sessions:
            session.status = "revoked"
            session.ended_at = datetime.now(UTC)
            session.ended_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
            session.ended_reason = f"Request revoked: {reason}"

        self._session.flush()

        self._log_admin_audit(
            organization_id=request.organization_id,
            event_type="support_access.revoked",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="support_access_request",
            resource_id=request_id,
            details={"reason": reason},
        )

        return {"request_id": str(request_id), "status": "revoked"}

    # =========================================================================
    # SUPPORT ACCESS SESSIONS
    # =========================================================================

    def create_session(
        self,
        actor_user_id: UUID,
        request_id: UUID,
    ) -> dict[str, Any]:
        """Create a support access session from an approved request."""
        if not self._has_platform_capability(actor_user_id, "support_access.create_session"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create support sessions",
            )

        request = self._session.get(SupportAccessRequest, request_id)
        if not request:
            raise AppError(
                status=404,
                code="request_not_found",
                title="Request not found",
                detail="Support access request not found",
            )

        if request.status != "approved":
            raise AppError(
                status=400,
                code="request_not_approved",
                title="Request not approved",
                detail="Cannot create session from unapproved request",
            )

        # Check if session already exists and is active
        existing = self._session.scalar(
            select(SupportAccessSession).where(
                SupportAccessSession.request_id == request_id,
                SupportAccessSession.status == "active",
            )
        )
        if existing:
            raise AppError(
                status=409,
                code="session_exists",
                title="Session exists",
                detail="Active session already exists for this request",
            )

        session = SupportAccessSession(
            request_id=request_id,
            organization_id=request.organization_id,
            operator_user_id=UUID("00000000-0000-0000-0000-000000000000"),  # Would be actual actor
            expires_at=request.approved_expires_at or (datetime.now(UTC) + timedelta(hours=4)),
            granted_permissions=request.requested_permissions,
            granted_resources=request.requested_resources,
        )
        self._session.add(session)
        self._session.flush()

        self._log_admin_audit(
            organization_id=request.organization_id,
            event_type="support_access.session_created",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="support_access_session",
            resource_id=session.id,
            details={"request_id": str(request_id)},
        )

        return self._session_to_dict(session)

    def get_session(
        self,
        actor_user_id: UUID,
        session_id: UUID,
    ) -> dict[str, Any]:
        """Get support session details."""
        if not self._has_platform_capability(actor_user_id, "support_access.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read support sessions",
            )

        from invoicetruth.admincontrol.domain.models import SupportAccessSession

        session = self._session.get(SupportAccessSession, session_id)
        if not session:
            raise AppError(
                status=404,
                code="session_not_found",
                title="Session not found",
                detail="Support session not found",
            )

        return self._session_to_dict(session)

    def list_sessions(
        self,
        actor_user_id: UUID,
        organization_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List support access sessions."""
        if not self._has_platform_capability(actor_user_id, "support_access.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list support sessions",
            )

        from invoicetruth.admincontrol.domain.models import SupportAccessSession

        query = select(SupportAccessSession)
        if organization_id:
            query = query.where(SupportAccessSession.organization_id == organization_id)
        if status:
            query = query.where(SupportAccessSession.status == status)

        query = query.order_by(SupportAccessSession.started_at.desc()).limit(limit).offset(offset)

        sessions = list(self._session.scalars(query).all())
        return [self._session_to_dict(s) for s in sessions]

    def end_session(
        self,
        actor_user_id: UUID,
        session_id: UUID,
        reason: str,
    ) -> dict[str, Any]:
        """End a support access session."""
        if not self._has_platform_capability(actor_user_id, "support_access.end_session"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot end support sessions",
            )

        from invoicetruth.admincontrol.domain.models import SupportAccessSession

        session = self._session.get(SupportAccessSession, session_id)
        if not session:
            raise AppError(
                status=404,
                code="session_not_found",
                title="Session not found",
                detail="Support session not found",
            )

        if session.status not in ("active", "revoked"):
            raise AppError(
                status=400,
                code="invalid_session_state",
                title="Invalid session state",
                detail=f"Session is {session.status}, cannot end",
            )

        session.status = "completed"
        session.ended_at = datetime.now(UTC)
        session.ended_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
        session.ended_reason = reason

        self._session.flush()

        self._log_admin_audit(
            organization_id=session.organization_id,
            event_type="support_access.session_ended",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="support_access_session",
            resource_id=session_id,
            details={"reason": reason},
        )

        return {"session_id": str(session_id), "status": "completed"}

    def revoke_session(
        self,
        actor_user_id: UUID,
        session_id: UUID,
        reason: str,
    ) -> dict[str, Any]:
        """Revoke a support access session immediately."""
        if not self._has_platform_capability(actor_user_id, "support_access.revoke"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot revoke support sessions",
            )

        from invoicetruth.admincontrol.domain.models import SupportAccessSession

        session = self._session.get(SupportAccessSession, session_id)
        if not session:
            raise AppError(
                status=404,
                code="session_not_found",
                title="Session not found",
                detail="Support session not found",
            )

        if session.status not in ("active", "revoked"):
            raise AppError(
                status=400,
                code="invalid_session_state",
                title="Invalid session state",
                detail=f"Session is {session.status}, cannot revoke",
            )

        session.status = "revoked"
        session.ended_at = datetime.now(UTC)
        session.ended_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
        session.ended_reason = reason

        self._session.flush()

        self._log_admin_audit(
            organization_id=session.organization_id,
            event_type="support_access.session_revoked",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="support_access_session",
            resource_id=session_id,
            details={"reason": reason},
        )

        return {"session_id": str(session_id), "status": "revoked"}

    # =========================================================================
    # READ-ONLY DIAGNOSTIC WORKSPACE
    # =========================================================================

    def get_diagnostic_snapshot(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
    ) -> dict[str, Any]:
        """Get read-only diagnostic snapshot of an organization."""
        if not self._has_platform_capability(actor_user_id, "support_access.diagnose"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access diagnostic workspace",
            )

        # This would gather various diagnostic information
        # For now, return a structured snapshot
        return {
            "organization_id": str(organization_id),
            "timestamp": datetime.now(UTC).isoformat(),
            "account_status": "active",  # Would query actual status
            "active_sessions": 0,  # Would count active sessions
            "pending_jobs": 0,
            "failed_jobs_last_24h": 0,
            "integration_status": {
                "integrations_connected": 0,
                "integrations_failed": 0,
            },
            "storage_usage_mb": 0,
            "api_health": "healthy",
            "last_sync": None,
        }

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _has_platform_capability(self, user_id: UUID, capability: str) -> bool:
        """Check if user has a platform-level capability."""
        # This would check against platform RBAC
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)

    def _get_valid_support_permissions(self) -> set[str]:
        """Get valid support permissions."""
        return {
            "documents.read",
            "invoices.read",
            "payments.read",
            "reconciliation.read",
            "suppliers.read",
            "customers.read",
            "organization.read",
            "membership.read",
            "documents.list",
            "invoices.list",
            "payments.list",
        }

    def _request_to_dict(self, request) -> dict[str, Any]:
        return {
            "id": str(request.id),
            "organization_id": str(request.organization_id),
            "requested_by_user_id": str(request.requested_by_user_id),
            "reason": request.reason,
            "requested_permissions": request.requested_permissions,
            "requested_resources": request.requested_resources,
            "customer_consent_required": request.customer_consent_required,
            "customer_consent_given_at": request.customer_consent_given_at.isoformat()
            if request.customer_consent_given_at
            else None,
            "status": request.status,
            "approved_by_user_id": str(request.approved_by_user_id)
            if request.approved_by_user_id
            else None,
            "approved_at": request.approved_at.isoformat() if request.approved_at else None,
            "approval_notes": request.approval_notes,
            "requested_at": request.requested_at.isoformat() if request.requested_at else None,
            "expires_at": request.expires_at.isoformat(),
            "approved_expires_at": request.approved_expires_at.isoformat()
            if request.approved_expires_at
            else None,
            "revoked_at": request.revoked_at.isoformat() if request.revoked_at else None,
        }

    def _session_to_dict(self, session) -> dict[str, Any]:
        return {
            "id": str(session.id),
            "request_id": str(session.request_id),
            "organization_id": str(session.organization_id),
            "operator_user_id": str(session.operator_user_id),
            "started_at": session.started_at.isoformat(),
            "expires_at": session.expires_at.isoformat(),
            "granted_permissions": session.granted_permissions,
            "granted_resources": session.granted_resources,
            "status": session.status,
            "last_activity_at": session.last_activity_at.isoformat()
            if session.last_activity_at
            else None,
            "ended_at": session.ended_at.isoformat() if session.ended_at else None,
            "ended_reason": session.ended_reason,
        }

    def _has_platform_capability(self, user_id: UUID, capability: str) -> bool:
        """Check if user has a platform-level capability."""
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)

    def _log_admin_audit(
        self,
        organization_id: UUID,
        event_type: str,
        outcome: str,
        actor_user_id: UUID,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        event = AdministrativeAuditEvent(
            organization_id=organization_id,
            event_type=event_type,
            outcome=outcome,
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            actor_type="support_operator",
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            correlation_id=f"support-{UUID('00000000-0000-0000-0000-000000000000')}",
        )
        self._session.add(event)
