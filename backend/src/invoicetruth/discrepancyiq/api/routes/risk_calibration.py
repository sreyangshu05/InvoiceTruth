"""DiscrepancyIQ Risk Assessment & Calibration API routes."""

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
from invoicetruth.db.session import get_session
from invoicetruth.discrepancyiq.schemas import (
    AnomalyScoreResponse,
    FalsePositiveRecordCreate,
    FalsePositiveRecordResponse,
    RiskAssessmentCreate,
    RiskAssessmentResponse,
)
from invoicetruth.discrepancyiq.service import (
    CalibrationService,
    RiskAssessmentService,
)
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["discrepancyiq-risk-calibration"])


def _authorized_context(request, db, capability: str):
    settings = getattr(request.app.state, "settings", None) or get_settings()

    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    if not context.user_id or not context.organization_id:
        from invoicetruth.core.errors import AppError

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
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )

    verify_csrf_request(request, session=record, settings=settings)


@router.post(
    "/risk-assessments", response_model=RiskAssessmentResponse, status_code=status.HTTP_201_CREATED
)
def create_risk_assessment(
    request: Request,
    data: RiskAssessmentCreate,
    db: Session = Depends(get_session),
) -> RiskAssessmentResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.assess")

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

    service = RiskAssessmentService(db)
    assessment = service.assess_finding(
        context.organization_id,
        data.finding_id,
        UUID(context.user_id),
    )
    from invoicetruth.discrepancyiq.schemas import RiskAssessmentResponse

    return RiskAssessmentResponse.model_validate(assessment)


@router.get("/risk-assessments/{finding_id}", response_model=RiskAssessmentResponse)
def get_risk_assessment(
    request: Request,
    finding_id: UUID,
    db: Session = Depends(get_session),
) -> RiskAssessmentResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    from invoicetruth.discrepancyiq.repository import RiskAssessmentRepository

    repo = RiskAssessmentRepository(db)
    assessment = repo.get_by_finding(context.organization_id, finding_id)
    if not assessment:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=404,
            code="assessment_not_found",
            title="Risk assessment not found",
            detail=f"Assessment for finding {finding_id} not found",
        )
    from invoicetruth.discrepancyiq.schemas import RiskAssessmentResponse

    return RiskAssessmentResponse.model_validate(assessment)


@router.get("/anomaly-scores", response_model=list[AnomalyScoreResponse])
def list_anomaly_scores(
    request: Request,
    entity_type: str | None = Query(None),
    entity_id: UUID | None = Query(None),
    detection_run_id: UUID | None = Query(None),
    finding_id: UUID | None = Query(None),
    min_score: Decimal | None = Query(None, ge=0, le=1),
    method: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> list[AnomalyScoreResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    from invoicetruth.discrepancyiq.repository import AnomalyScoreRepository

    repo = AnomalyScoreRepository(db)
    scores = []

    if entity_type and entity_id:
        scores = repo.get_by_entity(context.organization_id, entity_type, entity_id)
    elif detection_run_id:
        scores = repo.get_by_run(context.organization_id, detection_run_id)
    elif finding_id:
        scores = repo.get_by_entity(context.organization_id, "finding", finding_id)
    else:
        # Return empty list if no filter
        scores = []

    # Apply filters
    if min_score is not None:
        scores = [s for s in scores if s.score >= min_score]
    if method:
        scores = [s for s in scores if s.method == method]

    # Paginate
    start = (page - 1) * page_size
    end = start + page_size
    scores = scores[start:end]

    from invoicetruth.discrepancyiq.schemas import AnomalyScoreResponse

    return [AnomalyScoreResponse.model_validate(s) for s in scores]


@router.post(
    "/false-positives",
    response_model=FalsePositiveRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def mark_false_positive(
    request: Request,
    data: FalsePositiveRecordCreate,
    db: Session = Depends(get_session),
) -> FalsePositiveRecordResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.calibrate")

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

    from invoicetruth.discrepancyiq.service import CalibrationService

    service = CalibrationService(db)
    fp = service.mark_false_positive(
        context.organization_id,
        data.detection_result_id,
        data.model_dump(exclude_unset=True),
        UUID(context.user_id),
    )
    from invoicetruth.discrepancyiq.schemas import FalsePositiveRecordResponse

    return FalsePositiveRecordResponse.model_validate(fp)


@router.get("/false-positive-rate")
def get_false_positive_rate(
    request: Request,
    rule_id: UUID = Query(...),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    db: Session = Depends(get_session),
) -> dict:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.calibrate")

    service = CalibrationService(db)
    rate = service.get_false_positive_rate(
        context.organization_id,
        rule_id,
        start_date,
        end_date,
    )
    return {"rule_id": str(rule_id), "false_positive_rate": float(rate)}


@router.post("/calibrate-rule/{rule_id}", response_model=dict)
def calibrate_rule(
    request: Request,
    rule_id: UUID,
    data: dict,
    db: Session = Depends(get_session),
) -> dict:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.calibrate")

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

    from invoicetruth.discrepancyiq.service import CalibrationService

    service = CalibrationService(db)
    rule = service.calibrate_rule(
        context.organization_id,
        rule_id,
        data,
        UUID(context.user_id),
    )
    return {"rule_id": str(rule.id), "status": "calibrated", "updated_fields": list(data.keys())}
