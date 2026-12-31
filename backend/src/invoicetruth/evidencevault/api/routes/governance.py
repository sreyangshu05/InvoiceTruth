"""EvidenceVault Governance API routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.evidencevault.schemas.governance import (
    LegalHoldCreate,
    LegalHoldResponse,
    LegalHoldUpdate,
    RetentionComplianceResponse,
    RetentionPolicyCreate,
    RetentionPolicyResponse,
    RetentionPolicyUpdate,
)
from invoicetruth.evidencevault.service.governance import GovernanceService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["evidencevault-governance"])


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


def _verify_csrf(request: Request, db: Session, context, settings):
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)


# --- Retention Policies ---


@router.post("/retention-policies", response_model=RetentionPolicyResponse, status_code=201)
def create_retention_policy(
    request: Request,
    data: RetentionPolicyCreate,
    db: Session = Depends(get_session),
) -> RetentionPolicyResponse:
    context, tenant, organization_id = _authorized_context(request, db, "retention.manage")
    _verify_csrf(request, db, context, get_settings())

    service = GovernanceService(db)
    policy = service.create_retention_policy(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        evidence_category=data.evidence_category,
        retention_days=data.retention_days,
        description=data.description,
        legal_hold_exempt=data.legal_hold_exempt,
        applies_to_all_sources=data.applies_to_all_sources,
        source_modules=data.source_modules,
    )
    db.commit()
    return RetentionPolicyResponse.model_validate(policy)


@router.get("/retention-policies", response_model=list[RetentionPolicyResponse])
def list_retention_policies(
    request: Request,
    evidence_category: str | None = None,
    is_active: bool | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[RetentionPolicyResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "retention.read")

    service = GovernanceService(db)
    policies = service.list_policies(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        evidence_category=evidence_category,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )
    return [RetentionPolicyResponse.model_validate(p) for p in policies]


@router.get("/retention-policies/{policy_id}", response_model=RetentionPolicyResponse)
def get_retention_policy(
    request: Request,
    policy_id: UUID,
    db: Session = Depends(get_session),
) -> RetentionPolicyResponse:
    context, tenant, organization_id = _authorized_context(request, db, "retention.read")

    service = GovernanceService(db)
    policy = service.get_policy(organization_id, policy_id, UUID(context.user_id))
    return RetentionPolicyResponse.model_validate(policy)


@router.get(
    "/retention-policies/active/{evidence_category}", response_model=RetentionPolicyResponse
)
def get_active_retention_policy(
    request: Request,
    evidence_category: str,
    db: Session = Depends(get_session),
) -> RetentionPolicyResponse:
    context, tenant, organization_id = _authorized_context(request, db, "retention.read")

    service = GovernanceService(db)
    policy = service.get_active_policy(organization_id, evidence_category, UUID(context.user_id))
    if not policy:
        raise AppError(
            status=404,
            code="policy_not_found",
            title="Policy not found",
            detail="No active retention policy for this category",
        )
    return RetentionPolicyResponse.model_validate(policy)


@router.patch("/retention-policies/{policy_id}", response_model=RetentionPolicyResponse)
def update_retention_policy(
    request: Request,
    policy_id: UUID,
    data: RetentionPolicyUpdate,
    db: Session = Depends(get_session),
) -> RetentionPolicyResponse:
    context, tenant, organization_id = _authorized_context(request, db, "retention.manage")
    _verify_csrf(request, db, context, get_settings())

    service = GovernanceService(db)
    policy = service.update_policy(
        organization_id=organization_id,
        policy_id=policy_id,
        user_id=UUID(context.user_id),
        retention_days=data.retention_days,
        legal_hold_exempt=data.legal_hold_exempt,
        description=data.description,
    )
    db.commit()
    return RetentionPolicyResponse.model_validate(policy)


@router.post("/retention-policies/{policy_id}/new-version", response_model=RetentionPolicyResponse)
def create_policy_version(
    request: Request,
    policy_id: UUID,
    retention_days: int | None = None,
    legal_hold_exempt: bool | None = None,
    description: str | None = None,
    db: Session = Depends(get_session),
) -> RetentionPolicyResponse:
    context, tenant, organization_id = _authorized_context(request, db, "retention.manage")
    _verify_csrf(request, db, context, get_settings())

    service = GovernanceService(db)
    policy = service.create_new_version(
        organization_id=organization_id,
        policy_id=policy_id,
        user_id=UUID(context.user_id),
        retention_days=retention_days,
        legal_hold_exempt=legal_hold_exempt,
        description=description,
    )
    db.commit()
    return RetentionPolicyResponse.model_validate(policy)


@router.post("/retention-policies/{policy_id}/deactivate", response_model=RetentionPolicyResponse)
def deactivate_policy(
    request: Request,
    policy_id: UUID,
    db: Session = Depends(get_session),
) -> RetentionPolicyResponse:
    context, tenant, organization_id = _authorized_context(request, db, "retention.manage")
    _verify_csrf(request, db, context, get_settings())

    service = GovernanceService(db)
    policy = service.deactivate_policy(organization_id, policy_id, UUID(context.user_id))
    db.commit()
    return RetentionPolicyResponse.model_validate(policy)


@router.get("/retention/compliance", response_model=RetentionComplianceResponse)
def check_retention_compliance(
    request: Request,
    db: Session = Depends(get_session),
) -> RetentionComplianceResponse:
    context, tenant, organization_id = _authorized_context(request, db, "retention.read")

    service = GovernanceService(db)
    return service.check_retention_compliance(organization_id, UUID(context.user_id))


@router.get("/retention/expired", response_model=list[dict])
def get_expired_evidence(
    request: Request,
    limit: int = 100,
    db: Session = Depends(get_session),
) -> list[dict]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = GovernanceService(db)
    expired = service.get_expired_evidence(organization_id, UUID(context.user_id), limit)
    return [
        {
            "id": str(r.id),
            "title": r.title,
            "category": r.category,
            "registered_at": r.registered_at.isoformat(),
        }
        for r in expired
    ]


# --- Legal Holds ---


@router.post("/legal-holds", response_model=LegalHoldResponse, status_code=201)
def create_legal_hold(
    request: Request,
    data: LegalHoldCreate,
    db: Session = Depends(get_session),
) -> LegalHoldResponse:
    context, tenant, organization_id = _authorized_context(request, db, "legal_hold.manage")
    _verify_csrf(request, db, context, get_settings())

    service = GovernanceService(db)
    hold = service.create_legal_hold(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        name=data.name,
        reason=data.reason,
        scope_definition=data.scope_definition,
        starts_at=data.starts_at,
        ends_at=data.ends_at,
    )
    db.commit()
    return LegalHoldResponse.model_validate(hold)


@router.get("/legal-holds", response_model=list[LegalHoldResponse])
def list_legal_holds(
    request: Request,
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[LegalHoldResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "legal_hold.read")

    service = GovernanceService(db)
    holds = service.list_legal_holds(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return [LegalHoldResponse.model_validate(h) for h in holds]


@router.get("/legal-holds/{hold_id}", response_model=LegalHoldResponse)
def get_legal_hold(
    request: Request,
    hold_id: UUID,
    db: Session = Depends(get_session),
) -> LegalHoldResponse:
    context, tenant, organization_id = _authorized_context(request, db, "legal_hold.read")

    service = GovernanceService(db)
    hold = service.get_legal_hold(organization_id, hold_id, UUID(context.user_id))
    return LegalHoldResponse.model_validate(hold)


@router.post("/legal-holds/{hold_id}/activate", response_model=LegalHoldResponse)
def activate_legal_hold(
    request: Request,
    hold_id: UUID,
    db: Session = Depends(get_session),
) -> LegalHoldResponse:
    context, tenant, organization_id = _authorized_context(request, db, "legal_hold.manage")
    _verify_csrf(request, db, context, get_settings())

    service = GovernanceService(db)
    hold = service.activate_legal_hold(organization_id, hold_id, UUID(context.user_id))
    db.commit()
    return LegalHoldResponse.model_validate(hold)


@router.post("/legal-holds/{hold_id}/reject", response_model=LegalHoldResponse)
def reject_legal_hold(
    request: Request,
    hold_id: UUID,
    reason: str | None = None,
    db: Session = Depends(get_session),
) -> LegalHoldResponse:
    context, tenant, organization_id = _authorized_context(request, db, "legal_hold.manage")
    _verify_csrf(request, db, context, get_settings())

    service = GovernanceService(db)
    hold = service.reject_legal_hold(organization_id, hold_id, UUID(context.user_id), reason)
    db.commit()
    return LegalHoldResponse.model_validate(hold)


@router.post("/legal-holds/{hold_id}/release", response_model=LegalHoldResponse)
def release_legal_hold(
    request: Request,
    hold_id: UUID,
    reason: str | None = None,
    db: Session = Depends(get_session),
) -> LegalHoldResponse:
    context, tenant, organization_id = _authorized_context(request, db, "legal_hold.manage")
    _verify_csrf(request, db, context, get_settings())

    service = GovernanceService(db)
    hold = service.release_legal_hold(
        organization_id=organization_id,
        hold_id=hold_id,
        user_id=UUID(context.user_id),
        reason=reason,
    )
    db.commit()
    return LegalHoldResponse.model_validate(hold)


@router.patch("/legal-holds/{hold_id}", response_model=LegalHoldResponse)
def update_legal_hold(
    request: Request,
    hold_id: UUID,
    data: LegalHoldUpdate,
    db: Session = Depends(get_session),
) -> LegalHoldResponse:
    context, tenant, organization_id = _authorized_context(request, db, "legal_hold.manage")
    _verify_csrf(request, db, context, get_settings())

    service = GovernanceService(db)
    hold = service.update_legal_hold_scope(
        organization_id, hold_id, UUID(context.user_id), data.scope_definition
    )
    db.commit()
    return LegalHoldResponse.model_validate(hold)


@router.get("/legal-holds/active", response_model=list[LegalHoldResponse])
def get_active_legal_holds(
    request: Request,
    evidence_record_id: UUID | None = None,
    db: Session = Depends(get_session),
) -> list[LegalHoldResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "legal_hold.read")

    service = GovernanceService(db)
    holds = service.get_active_holds(organization_id, UUID(context.user_id), evidence_record_id)
    return [LegalHoldResponse.model_validate(h) for h in holds]


@router.get("/legal-holds/expiring", response_model=list[LegalHoldResponse])
def get_expiring_legal_holds(
    request: Request,
    within_days: int = 30,
    db: Session = Depends(get_session),
) -> list[LegalHoldResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "legal_hold.read")

    service = GovernanceService(db)
    holds = service.get_expiring_holds(organization_id, UUID(context.user_id), within_days)
    return [LegalHoldResponse.model_validate(h) for h in holds]


@router.get("/legal-holds/check/{evidence_record_id}", response_model=dict)
def check_legal_hold(
    request: Request,
    evidence_record_id: UUID,
    db: Session = Depends(get_session),
) -> dict[str, bool]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = GovernanceService(db)
    under_hold = service.is_under_legal_hold(
        organization_id, UUID(context.user_id), evidence_record_id
    )
    return {"under_legal_hold": under_hold}
