"""DiscrepancyIQ Detection Rules API routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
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
from invoicetruth.discrepancyiq.schemas import (
    DetectionRuleCreate,
    DetectionRuleResponse,
    DetectionRuleUpdate,
)
from invoicetruth.discrepancyiq.service import DetectionRuleService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["discrepancyiq-detection-rules"])


def _authorized_context(request, db, capability: str):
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
            status=404,
            code="resource_unavailable",
            title="Resource unavailable",
            detail="The requested resource is unavailable.",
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


def _verify_csrf(request, db, context, settings):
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


@router.post("", response_model=DetectionRuleResponse, status_code=status.HTTP_201_CREATED)
def create_rule(
    request: Request,
    data: DetectionRuleCreate,
    db: Session = Depends(get_session),
) -> DetectionRuleResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DetectionRuleService(db)
    rule = service.create_rule(data.model_dump(), UUID(context.user_id))
    return DetectionRuleResponse.model_validate(rule)


@router.get("", response_model=list[DetectionRuleResponse])
def list_rules(
    request: Request,
    discrepancy_type_id: UUID | None = Query(None),
    is_active: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> list[DetectionRuleResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    from invoicetruth.discrepancyiq.repository import DetectionRuleRepository

    rules_repo = DetectionRuleRepository(db)
    rules, _ = rules_repo.list_rules(
        organization_id=context.organization_id,
        discrepancy_type_id=discrepancy_type_id,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return [DetectionRuleResponse.model_validate(r) for r in rules]


@router.get("/{rule_id}", response_model=DetectionRuleResponse)
def get_rule(
    request: Request,
    rule_id: UUID,
    db: Session = Depends(get_session),
) -> DetectionRuleResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    from invoicetruth.discrepancyiq.repository import DetectionRuleRepository

    rules_repo = DetectionRuleRepository(db)
    rule = rules_repo.get_by_id(context.organization_id, rule_id)
    if not rule:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=404,
            code="rule_not_found",
            title="Rule not found",
            detail=f"Rule {rule_id} not found",
        )
    return DetectionRuleResponse.model_validate(rule)


@router.patch("/{rule_id}", response_model=DetectionRuleResponse)
def update_rule(
    request: Request,
    rule_id: UUID,
    data: DetectionRuleUpdate,
    db: Session = Depends(get_session),
) -> DetectionRuleResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.configure")
    from invoicetruth.core.config import get_settings

    settings = getattr(request.app.state, "settings", None) or get_settings()
    _verify_csrf(request, db, context, settings)

    from invoicetruth.discrepancyiq.service import DetectionRuleService

    service = DetectionRuleService(db)
    rule = service.update_rule(rule_id, data.model_dump(exclude_unset=True), UUID(context.user_id))
    return DetectionRuleResponse.model_validate(rule)


@router.get("/{rule_id}/history")
def get_rule_history(
    request: Request,
    rule_id: UUID,
    db: Session = Depends(get_session),
) -> list[dict]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    from sqlalchemy import desc, select

    from invoicetruth.discrepancyiq.domain.models import DetectionRuleVersionHistory

    history = (
        db.execute(
            select(
                DetectionRuleVersionHistory.id,
                DetectionRuleVersionHistory.version,
                DetectionRuleVersionHistory.action,
                DetectionRuleVersionHistory.changed_by_user_id,
                DetectionRuleVersionHistory.changed_at,
                DetectionRuleVersionHistory.change_reason,
            )
            .where(DetectionRuleVersionHistory.detection_rule_id == rule_id)
            .order_by(desc(DetectionRuleVersionHistory.changed_at))
        )
        .mappings()
        .all()
    )

    return [dict(h) for h in history]
