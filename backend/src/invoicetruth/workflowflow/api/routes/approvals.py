"""WorkflowFlow Approval API routes."""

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
from invoicetruth.identity.tenant_context import TenantContextError
from invoicetruth.workflowflow.schemas.approvals import (
    ApprovalDecisionCreate,
    ApprovalDecisionResponse,
    ApprovalHistoryResponse,
    ApprovalRequestResponse,
)
from invoicetruth.workflowflow.service.approvals import ApprovalService

router = APIRouter(tags=["workflowflow-approvals"])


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


@router.get("", response_model=list[ApprovalRequestResponse])
def list_pending_approvals(
    request: Request,
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[ApprovalRequestResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "approval.read")

    service = ApprovalService(db)
    approvals = service.list_all_pending(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return [ApprovalRequestResponse.model_validate(a) for a in approvals]


@router.get("/my-approvals", response_model=list[ApprovalRequestResponse])
def get_my_approvals(
    request: Request,
    limit: int = 50,
    db: Session = Depends(get_session),
) -> list[ApprovalRequestResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "approval.read")

    service = ApprovalService(db)
    approvals = service.list_pending_approvals(organization_id, UUID(context.user_id), limit)
    return [ApprovalRequestResponse.model_validate(a) for a in approvals]


@router.get("/{request_id}", response_model=ApprovalRequestResponse)
def get_approval_request(
    request: Request,
    request_id: UUID,
    db: Session = Depends(get_session),
) -> ApprovalRequestResponse:
    context, tenant, organization_id = _authorized_context(request, db, "approval.read")

    service = ApprovalService(db)
    approval = service.get_request(request_id, UUID(context.user_id))
    return ApprovalRequestResponse.model_validate(approval)


@router.post("/{request_id}/approve", response_model=ApprovalDecisionResponse)
def approve_request(
    request: Request,
    request_id: UUID,
    data: ApprovalDecisionCreate,
    db: Session = Depends(get_session),
) -> ApprovalDecisionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "approval.decide")
    _verify_csrf(request, db, context, get_settings())

    # Force decision to approve
    data.decision = "approve"

    service = ApprovalService(db)
    decision = service.submit_decision(
        request_id=request_id,
        user_id=UUID(context.user_id),
        decision=data.decision,
        reason=data.reason,
        decision_data=data.decision_data,
    )
    return ApprovalDecisionResponse.model_validate(decision)


@router.post("/{request_id}/reject", response_model=ApprovalDecisionResponse)
def reject_request(
    request: Request,
    request_id: UUID,
    data: ApprovalDecisionCreate,
    db: Session = Depends(get_session),
) -> ApprovalDecisionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "approval.decide")
    _verify_csrf(request, db, context, get_settings())

    # Force decision to reject
    data.decision = "reject"

    service = ApprovalService(db)
    decision = service.submit_decision(
        request_id=request_id,
        user_id=UUID(context.user_id),
        decision=data.decision,
        reason=data.reason,
        decision_data=data.decision_data,
    )
    return ApprovalDecisionResponse.model_validate(decision)


@router.post("/{request_id}/request-changes", response_model=ApprovalDecisionResponse)
def request_changes(
    request: Request,
    request_id: UUID,
    data: ApprovalDecisionCreate,
    db: Session = Depends(get_session),
) -> ApprovalDecisionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "approval.decide")
    _verify_csrf(request, db, context, get_settings())

    # Force decision to request_changes
    data.decision = "request_changes"

    service = ApprovalService(db)
    decision = service.submit_decision(
        request_id=request_id,
        user_id=UUID(context.user_id),
        decision=data.decision,
        reason=data.reason,
        decision_data=data.decision_data,
    )
    return ApprovalDecisionResponse.model_validate(decision)


@router.get("/{request_id}/history", response_model=ApprovalHistoryResponse)
def get_approval_history(
    request: Request,
    request_id: UUID,
    db: Session = Depends(get_session),
) -> ApprovalHistoryResponse:
    context, tenant, organization_id = _authorized_context(request, db, "approval.read")

    service = ApprovalService(db)
    history = service.get_approval_history(request_id, UUID(context.user_id))
    return ApprovalHistoryResponse(**history)
