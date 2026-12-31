"""DiscrepancyIQ Findings API routes."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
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
    DiscrepancyDashboardResponse,
    DiscrepancyFindingCreate,
    DiscrepancyFindingResponse,
    DiscrepancyFindingUpdate,
    EvidenceReferenceCreate,
    EvidenceReferenceResponse,
)
from invoicetruth.discrepancyiq.service import FindingService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["discrepancyiq-findings"])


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
    from uuid import UUID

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


@router.get("", response_model=list[DiscrepancyFindingResponse])
def list_findings(
    request: Request,
    discrepancy_type_id: UUID | None = Query(None),
    discrepancy_category_id: UUID | None = Query(None),
    severity: str | None = Query(None),
    status: str | None = Query(None),
    assigned_to_user_id: UUID | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    supplier_entity_id: UUID | None = Query(None),
    customer_entity_id: UUID | None = Query(None),
    financial_account_id: UUID | None = Query(None),
    min_impact_amount: Decimal | None = Query(None),
    max_impact_amount: Decimal | None = Query(None),
    detection_method: str | None = Query(None),
    has_ai_explanation: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> list[DiscrepancyFindingResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = FindingService(db)
    findings, _ = service.findings.list_findings(
        organization_id=context.organization_id,
        discrepancy_type_id=discrepancy_type_id,
        discrepancy_category_id=discrepancy_category_id,
        severity=severity,
        status=status,
        assigned_to_user_id=assigned_to_user_id,
        start_date=start_date,
        end_date=end_date,
        supplier_entity_id=supplier_entity_id,
        customer_entity_id=customer_entity_id,
        financial_account_id=financial_account_id,
        min_impact_amount=min_impact_amount,
        max_impact_amount=max_impact_amount,
        detection_method=detection_method,
        has_ai_explanation=has_ai_explanation,
        page=page,
        page_size=page_size,
    )
    from invoicetruth.discrepancyiq.schemas import DiscrepancyFindingResponse

    return [DiscrepancyFindingResponse.model_validate(f) for f in findings]


@router.get("/dashboard", response_model=DiscrepancyDashboardResponse)
def get_dashboard(
    request: Request,
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    db: Session = Depends(get_session),
) -> DiscrepancyDashboardResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = FindingService(db)
    stats = service.get_dashboard_stats(context.organization_id, start_date, end_date)
    from invoicetruth.discrepancyiq.schemas import DiscrepancyDashboardResponse

    return DiscrepancyDashboardResponse(
        total_open_findings=stats.get("total_open_findings", 0),
        critical_findings=stats.get("critical_findings", 0),
        high_severity_findings=stats.get("high_severity_findings", 0),
        pending_investigations=stats.get("pending_investigations", stats.get("pending_review", 0)),
        confirmed_financial_differences=stats.get(
            "confirmed_financial_differences", stats.get("total_confirmed_impact", 0)
        ),
        potential_financial_exposure=stats.get(
            "potential_financial_exposure", stats.get("total_potential_exposure", 0)
        ),
        unresolved_bank_transactions=stats.get("unresolved_bank_transactions", 0),
        procurement_discrepancies=stats.get("procurement_discrepancies", 0),
        delivery_discrepancies=stats.get("delivery_discrepancies", 0),
        payment_discrepancies=stats.get("payment_discrepancies", 0),
        false_positive_rate=stats.get("false_positive_rate"),
        average_resolution_time_hours=stats.get("average_resolution_time_hours"),
        recurring_issues_count=stats.get("recurring_issues_count", 0),
        findings_by_category={
            str(k): v for k, v in (stats.get("findings_by_category") or {}).items()
        },
        findings_by_severity={
            str(k): v for k, v in (stats.get("findings_by_severity") or {}).items()
        },
        findings_by_status={str(k): v for k, v in (stats.get("findings_by_status") or {}).items()},
        findings_by_detection_method={
            str(k): v for k, v in (stats.get("findings_by_detection_method") or {}).items()
        },
    )


@router.post("", response_model=DiscrepancyFindingResponse, status_code=status.HTTP_201_CREATED)
def create_finding(
    request: Request,
    data: DiscrepancyFindingCreate,
    db: Session = Depends(get_session),
) -> DiscrepancyFindingResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.detect")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import FindingService

    FindingService(db)
    # Note: findings are typically created via detection engine, not manually
    # This endpoint is for manual creation if needed
    raise AppError(
        status=405,
        code="method_not_allowed",
        title="Method not allowed",
        detail=(
            "Findings are created via detection engine. Use detection runs to generate findings."
        ),
    )


@router.get("/{finding_id}", response_model=DiscrepancyFindingResponse)
def get_finding(
    request: Request,
    finding_id: UUID,
    db: Session = Depends(get_session),
) -> DiscrepancyFindingResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = FindingService(db)
    finding, evidence = service.get_finding_with_evidence(context.organization_id, finding_id)
    from invoicetruth.discrepancyiq.schemas import DiscrepancyFindingResponse

    response = DiscrepancyFindingResponse.model_validate(finding)
    return response


@router.patch("/{finding_id}", response_model=DiscrepancyFindingResponse)
def update_finding(
    request: Request,
    finding_id: UUID,
    data: DiscrepancyFindingUpdate,
    db: Session = Depends(get_session),
) -> DiscrepancyFindingResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.manage")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import FindingService

    service = FindingService(db)
    finding = service.update_finding(
        organization_id=context.organization_id,
        finding_id=finding_id,
        data=data.model_dump(exclude_unset=True),
        actor_id=UUID(context.user_id),
    )
    from invoicetruth.discrepancyiq.schemas import DiscrepancyFindingResponse

    return DiscrepancyFindingResponse.model_validate(finding)


@router.post(
    "/{finding_id}/evidence",
    response_model=EvidenceReferenceResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_evidence(
    request: Request,
    finding_id: UUID,
    data: EvidenceReferenceCreate,
    db: Session = Depends(get_session),
) -> EvidenceReferenceResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.manage")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import FindingService

    service = FindingService(db)
    evidence = service.add_evidence(
        organization_id=context.organization_id,
        finding_id=finding_id,
        data=data.model_dump(exclude_unset=True),
        actor_id=UUID(context.user_id),
    )
    from invoicetruth.discrepancyiq.schemas import EvidenceReferenceResponse

    return EvidenceReferenceResponse.model_validate(evidence)


@router.get("/{finding_id}/evidence", response_model=list[EvidenceReferenceResponse])
def get_evidence(
    request: Request,
    finding_id: UUID,
    db: Session = Depends(get_session),
) -> list[EvidenceReferenceResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = FindingService(db)
    finding, evidence = service.get_finding_with_evidence(context.organization_id, finding_id)
    from invoicetruth.discrepancyiq.schemas import EvidenceReferenceResponse

    return [EvidenceReferenceResponse.model_validate(e) for e in evidence]


@router.post("/bulk-status")
def bulk_update_finding_status(
    request: Request,
    payload: dict[str, object],
    db: Session = Depends(get_session),
) -> dict[str, object]:
    """Bulk resolve or waive findings within the active tenant (max 200 per request)."""
    from pydantic import BaseModel, ConfigDict, Field
    from sqlalchemy import update

    from invoicetruth.discrepancyiq.domain.models import DiscrepancyFinding

    class _BulkFindingStatusRequest(BaseModel):
        model_config = ConfigDict(extra="forbid")
        finding_ids: list[UUID] = Field(min_length=1, max_length=200)
        status: str = Field(pattern="^(resolved|waived)$")
        resolution_notes: str | None = Field(default=None, max_length=2000)

    context, _, organization_id = _authorized_context(request, db, "discrepancy.resolve")
    settings = getattr(request.app.state, "settings", None) or get_settings()
    _verify_csrf(request, db, context, settings)

    validated = _BulkFindingStatusRequest.model_validate(payload)
    result = db.execute(
        update(DiscrepancyFinding)
        .where(
            DiscrepancyFinding.organization_id == organization_id,
            DiscrepancyFinding.id.in_(validated.finding_ids),
            DiscrepancyFinding.is_deleted.is_(False),
        )
        .values(status=validated.status)
    )
    db.commit()
    return {
        "requested": len(validated.finding_ids),
        "updated": int(result.rowcount or 0),
        "status": validated.status,
    }
