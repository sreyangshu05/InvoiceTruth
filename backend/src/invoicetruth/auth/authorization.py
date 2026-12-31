from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.session import SessionContext
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import Membership, Organization, Role, RolePermission, User
from invoicetruth.identity.tenant_context import set_database_tenant_context

ORGANIZATION_PERMISSIONS = frozenset(
    {
        "identity.manage_own",
        "organization.create",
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
        "evidence.register",
        "evidence.manage",
        "evidence.verify",
        "evidence.export",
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
        "discrepancy.read",
        "discrepancy.manage",
        "discrepancy.detect",
        "discrepancy.configure",
        "discrepancy.assess",
        "discrepancy.calibrate",
        "discrepancy.investigate",
        "discrepancy.resolve",
        "discrepancy.waive",
        "approval.read",
        "approval.request",
        "approval.decide",
        "approval.delegate",
        "workflow.read",
        "workflow.manage",
        "workflow.execute",
        "workflow.configure",
        "policy.configure",
        "report.read",
        "export.create",
        "export.read",
        "audit.read",
        "audit.manage",
        "integration.manage",
        "integration.read",
        "retention.manage",
        "retention.read",
        "legal_hold.manage",
        "legal_hold.read",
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
)


class AuthorizationService:
    """Evaluate a capability against current database membership and grants."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def has_capability(
        self,
        *,
        user_id: UUID,
        organization_id: UUID,
        capability: str,
    ) -> bool:
        if capability not in ORGANIZATION_PERMISSIONS:
            return False
        statement = (
            select(RolePermission.id)
            .join(Role, Role.id == RolePermission.role_id)
            .join(Membership, Membership.role == Role.name)
            .join(User, User.id == Membership.user_id)
            .join(Organization, Organization.id == Membership.organization_id)
            .where(
                Membership.user_id == user_id,
                Membership.organization_id == organization_id,
                Membership.status == "active",
                Membership.is_deleted.is_(False),
                User.account_status == "active",
                User.is_deleted.is_(False),
                Organization.status == "active",
                Organization.is_deleted.is_(False),
                Role.organization_id == organization_id,
                Role.is_deleted.is_(False),
                RolePermission.permission == capability,
            )
            .limit(1)
        )
        allowed = self._session.scalar(statement) is not None
        if allowed:
            # A successful capability check has already verified the active
            # membership and tenant. Bind that trusted tenant to RLS for all
            # following queries in this transaction.
            set_database_tenant_context(self._session, organization_id)
        return allowed


def require_capability(
    session: SessionContext,
    capability: str,
    *,
    db: Session,
    organization_id: UUID | None = None,
) -> None:
    try:
        user_id = UUID(session.user_id) if session.user_id else None
        active_organization_id = organization_id or (
            UUID(session.organization_id) if session.organization_id else None
        )
        selected_organization_id = (
            UUID(session.organization_id) if session.organization_id else None
        )
    except ValueError:
        user_id = None
        active_organization_id = None
        selected_organization_id = None
    if (
        user_id is not None
        and active_organization_id is not None
        and selected_organization_id == active_organization_id
        and AuthorizationService(db).has_capability(
            user_id=user_id,
            organization_id=active_organization_id,
            capability=capability,
        )
    ):
        return
    raise AppError(
        status=403,
        code="permission_denied",
        title="Permission denied",
        detail="The current principal cannot perform this action.",
    )
