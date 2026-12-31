"""EvidenceVault Dashboard API routes."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.evidencevault.domain.models import (
    AuditEvent,
    EvidenceAccessEvent,
    EvidenceExport,
    EvidenceRecord,
    EvidenceVerification,
    LegalHold,
    RetentionPolicy,
)
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["evidencevault-dashboard"])


def _authorized_context(request: Request, db: Session, capability: str):
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    if not context.user_id or not context.organization_id:
        raise AppError(
            status=403,
            code="organization_context_required",
            title="Organization context required",
            detail="An active organization membership is required.",
        )
    organization_id = UUID(context.organization_id)
    try:
        tenant = _tenant_context(request, db, organization_id)
    except TenantContextError as exc:
        raise AppError(
            status=exc.status,
            code=exc.code,
            title=exc.title,
            detail=exc.detail,
        ) from exc
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability=capability,
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="The current principal cannot perform this action.",
        )
    return context, tenant, organization_id


@router.get("/overview", response_model=dict[str, Any])
def get_dashboard_overview(
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    # Total evidence records
    total_evidence = (
        db.execute(
            select(func.count(EvidenceRecord.id)).where(
                EvidenceRecord.organization_id == organization_id,
                EvidenceRecord.is_deleted.is_(False),
            )
        ).scalar()
        or 0
    )

    # By status
    status_counts = db.execute(
        select(EvidenceRecord.status, func.count(EvidenceRecord.id))
        .where(
            EvidenceRecord.organization_id == organization_id,
            EvidenceRecord.is_deleted.is_(False),
        )
        .group_by(EvidenceRecord.status)
    ).all()

    # By category
    category_counts = db.execute(
        select(EvidenceRecord.category, func.count(EvidenceRecord.id))
        .where(
            EvidenceRecord.organization_id == organization_id,
            EvidenceRecord.is_deleted.is_(False),
        )
        .group_by(EvidenceRecord.category)
    ).all()

    # By source module
    source_counts = db.execute(
        select(EvidenceRecord.source_module, func.count(EvidenceRecord.id))
        .where(
            EvidenceRecord.organization_id == organization_id,
            EvidenceRecord.is_deleted.is_(False),
        )
        .group_by(EvidenceRecord.source_module)
    ).all()

    # Verification stats
    verification_stats = db.execute(
        select(EvidenceVerification.status, func.count(EvidenceVerification.id))
        .where(
            EvidenceVerification.organization_id == organization_id,
        )
        .group_by(EvidenceVerification.status)
    ).all()

    # Access events (last 24 hours)
    from datetime import datetime, timedelta

    day_ago = datetime.utcnow() - timedelta(days=1)
    recent_access = db.execute(
        select(EvidenceAccessEvent.access_type, func.count(EvidenceAccessEvent.id))
        .where(
            EvidenceAccessEvent.organization_id == organization_id,
            EvidenceAccessEvent.occurred_at >= day_ago,
        )
        .group_by(EvidenceAccessEvent.access_type)
    ).all()

    # Legal holds
    active_holds = (
        db.execute(
            select(func.count(LegalHold.id)).where(
                LegalHold.organization_id == organization_id,
                LegalHold.status == "active",
            )
        ).scalar()
        or 0
    )

    # Retention policies
    active_policies = (
        db.execute(
            select(func.count(RetentionPolicy.id)).where(
                RetentionPolicy.organization_id == organization_id,
                RetentionPolicy.is_active.is_(True),
            )
        ).scalar()
        or 0
    )

    # Exports
    export_stats = db.execute(
        select(EvidenceExport.status, func.count(EvidenceExport.id))
        .where(
            EvidenceExport.organization_id == organization_id,
        )
        .group_by(EvidenceExport.status)
    ).all()

    # Audit events (last 24 hours)
    day_ago = datetime.utcnow() - timedelta(days=1)
    recent_audit = db.execute(
        select(AuditEvent.action, func.count(AuditEvent.id))
        .where(
            AuditEvent.organization_id == organization_id,
            AuditEvent.occurred_at >= day_ago,
        )
        .group_by(AuditEvent.action)
    ).all()

    return {
        "total_evidence": total_evidence,
        "by_status": dict(status_counts),
        "by_category": dict(category_counts),
        "by_source_module": dict(source_counts),
        "verification": dict(verification_stats),
        "recent_access": dict(recent_access),
        "active_legal_holds": active_holds,
        "active_retention_policies": active_policies,
        "exports": dict(export_stats),
        "recent_audit_events": dict(recent_audit),
    }


@router.get("/evidence-by-category", response_model=list[dict])
def get_evidence_by_category(
    request: Request,
    db: Session = Depends(get_session),
) -> list[dict]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    rows = db.execute(
        select(
            EvidenceRecord.category,
            EvidenceRecord.status,
            func.count(EvidenceRecord.id),
        )
        .where(
            EvidenceRecord.organization_id == organization_id,
            EvidenceRecord.is_deleted.is_(False),
        )
        .group_by(EvidenceRecord.category, EvidenceRecord.status)
    ).all()

    result = {}
    for category, status, count in rows:
        if category not in result:
            result[category] = {}
        result[category][status] = count

    return [{"category": cat, "statuses": statuses} for cat, statuses in result.items()]


@router.get("/verification-status", response_model=dict)
def get_verification_status(
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    rows = db.execute(
        select(
            EvidenceVerification.verification_type,
            EvidenceVerification.status,
            func.count(EvidenceVerification.id),
        )
        .where(
            EvidenceVerification.organization_id == organization_id,
        )
        .group_by(
            EvidenceVerification.verification_type,
            EvidenceVerification.status,
        )
    ).all()

    result = {}
    for vtype, status, count in rows:
        if vtype not in result:
            result[vtype] = {}
        result[vtype][status] = count

    return {
        "by_type_and_status": result,
        "summary": {
            "total_verifications": sum(count for _, _, count in rows),
            "passed": sum(count for _, status, count in rows if status == "passed"),
            "failed": sum(count for _, status, count in rows if status == "failed"),
            "pending": sum(count for _, status, count in rows if status == "pending"),
        },
    }


@router.get("/access-logs", response_model=list[dict])
def get_recent_access_logs(
    request: Request,
    hours: int = 24,
    limit: int = 100,
    db: Session = Depends(get_session),
) -> list[dict]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    from datetime import timedelta

    cutoff = datetime.utcnow() - timedelta(hours=hours)

    rows = db.execute(
        select(
            EvidenceAccessEvent.access_type,
            EvidenceAccessEvent.outcome,
            func.count(EvidenceAccessEvent.id),
        )
        .where(
            EvidenceAccessEvent.organization_id == organization_id,
            EvidenceAccessEvent.occurred_at >= cutoff,
        )
        .group_by(
            EvidenceAccessEvent.access_type,
            EvidenceAccessEvent.outcome,
        )
        .limit(limit)
    ).all()

    return [
        {"access_type": atype, "outcome": outcome, "count": count} for atype, outcome, count in rows
    ]


@router.get("/audit-summary", response_model=dict)
def get_audit_summary(
    request: Request,
    hours: int = 24,
    db: Session = Depends(get_session),
) -> dict:
    context, tenant, organization_id = _authorized_context(request, db, "audit.read")

    from datetime import timedelta

    cutoff = datetime.utcnow() - timedelta(hours=hours)

    rows = db.execute(
        select(
            AuditEvent.action,
            AuditEvent.outcome,
            func.count(AuditEvent.id),
        )
        .where(
            AuditEvent.organization_id == organization_id,
            AuditEvent.occurred_at >= cutoff,
        )
        .group_by(
            AuditEvent.action,
            AuditEvent.outcome,
        )
    ).all()

    return {
        "period_hours": hours,
        "total_events": sum(count for _, _, count in rows),
        "by_action_and_outcome": [
            {"action": action, "outcome": outcome, "count": count}
            for action, outcome, count in rows
        ],
    }


@router.get("/legal-holds", response_model=dict)
def get_legal_holds_summary(
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    context, tenant, organization_id = _authorized_context(request, db, "legal_hold.read")

    active = (
        db.execute(
            select(func.count(LegalHold.id)).where(
                LegalHold.organization_id == organization_id,
                LegalHold.status == "active",
            )
        ).scalar()
        or 0
    )

    pending = (
        db.execute(
            select(func.count(LegalHold.id)).where(
                LegalHold.organization_id == organization_id,
                LegalHold.status == "pending_approval",
            )
        ).scalar()
        or 0
    )

    expired = (
        db.execute(
            select(func.count(LegalHold.id)).where(
                LegalHold.organization_id == organization_id,
                LegalHold.status == "expired",
            )
        ).scalar()
        or 0
    )

    return {
        "active": active,
        "pending_approval": pending,
        "expired": expired,
        "total": active + pending + expired,
    }


@router.get("/retention-policies", response_model=dict)
def get_retention_policies_summary(
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    context, tenant, organization_id = _authorized_context(request, db, "retention.read")

    active = (
        db.execute(
            select(func.count(RetentionPolicy.id)).where(
                RetentionPolicy.organization_id == organization_id,
                RetentionPolicy.is_active.is_(True),
            )
        ).scalar()
        or 0
    )

    inactive = (
        db.execute(
            select(func.count(RetentionPolicy.id)).where(
                RetentionPolicy.organization_id == organization_id,
                RetentionPolicy.is_active.is_(False),
            )
        ).scalar()
        or 0
    )

    by_category = db.execute(
        select(RetentionPolicy.evidence_category, func.count(RetentionPolicy.id))
        .where(
            RetentionPolicy.organization_id == organization_id,
            RetentionPolicy.is_active.is_(True),
        )
        .group_by(RetentionPolicy.evidence_category)
    ).all()

    return {
        "active_policies": active,
        "inactive_policies": inactive,
        "by_category": dict(by_category),
    }
