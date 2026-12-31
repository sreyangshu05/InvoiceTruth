"""DiscrepancyIQ Detection Runs API routes."""

from __future__ import annotations

from datetime import datetime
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
    DetectionResultResponse,
    DetectionRunCreate,
    DetectionRunResponse,
)
from invoicetruth.discrepancyiq.service import DetectionEngine
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["discrepancyiq-detection-runs"])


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


@router.post("", response_model=DetectionRunResponse, status_code=status.HTTP_201_CREATED)
def create_detection_run(
    request: Request,
    data: DetectionRunCreate,
    db: Session = Depends(get_session),
) -> DetectionRunResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.detect")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    _verify_csrf(request, db, context, settings)

    engine = DetectionEngine(db)
    run = engine.run_detection(
        organization_id=context.organization_id,
        triggered_by=data.triggered_by,
        actor_id=UUID(context.user_id) if context.user_id else None,
        rule_ids=data.rule_ids,
        scope_start_date=data.scope_start_date,
        scope_end_date=data.scope_end_date,
        scope_entity_types=data.scope_entity_types,
        scope_counterparty_entity_ids=data.scope_counterparty_entity_ids,
    )
    return DetectionRunResponse.model_validate(run)


@router.get("", response_model=list[DetectionRunResponse])
def list_detection_runs(
    request: Request,
    status: str | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> list[DetectionRunResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    from invoicetruth.discrepancyiq.repository import DetectionRunRepository

    runs_repo = DetectionRunRepository(db)
    runs, _ = runs_repo.list_runs(
        organization_id=context.organization_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )
    return [DetectionRunResponse.model_validate(r) for r in runs]


@router.get("/{run_id}", response_model=DetectionRunResponse)
def get_detection_run(
    request: Request,
    run_id: UUID,
    db: Session = Depends(get_session),
) -> DetectionRunResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    from invoicetruth.discrepancyiq.repository import DetectionRunRepository

    runs_repo = DetectionRunRepository(db)
    run = runs_repo.get_by_id(context.organization_id, run_id)
    if not run:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=404,
            code="run_not_found",
            title="Detection run not found",
            detail=f"Run {run_id} not found",
        )
    return DetectionRunResponse.model_validate(run)


@router.get("/{run_id}/results", response_model=list[DetectionResultResponse])
def get_detection_results(
    request: Request,
    run_id: UUID,
    is_discrepancy: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_session),
) -> list[DetectionResultResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    from invoicetruth.discrepancyiq.repository import DetectionResultRepository

    results_repo = DetectionResultRepository(db)
    results, _ = results_repo.get_by_run(
        organization_id=context.organization_id,
        run_id=run_id,
        is_discrepancy=is_discrepancy,
        page=page,
        page_size=page_size,
    )
    from invoicetruth.discrepancyiq.schemas import DetectionResultResponse

    return [DetectionResultResponse.model_validate(r) for r in results]


@router.post("/{run_id}/cancel")
def cancel_detection_run(
    request: Request,
    run_id: UUID,
    db: Session = Depends(get_session),
) -> dict[str, object]:
    """Cancel a detection run and remove any partial results (DIQ-003)."""
    from sqlalchemy import delete, select

    from invoicetruth.discrepancyiq.domain.models import DetectionResult, DetectionRun

    context, _, organization_id = _authorized_context(request, db, "discrepancy.detect")
    settings = getattr(request.app.state, "settings", None) or get_settings()
    _verify_csrf(request, db, context, settings)

    run = db.scalar(
        select(DetectionRun)
        .where(
            DetectionRun.id == run_id,
            DetectionRun.organization_id == organization_id,
        )
        .with_for_update()
    )
    if run is None:
        raise AppError(
            status=404,
            code="run_not_found",
            title="Detection run not found",
            detail=f"Run {run_id} not found",
        )
    if run.status in {"completed", "failed", "cancelled"}:
        raise AppError(
            status=409,
            code="run_not_cancellable",
            title="Detection run cannot be cancelled",
            detail=f"Run is already in terminal state '{run.status}'",
        )
    deleted = db.execute(
        delete(DetectionResult).where(
            DetectionResult.run_id == run_id,
            DetectionResult.organization_id == organization_id,
        )
    )
    run.status = "cancelled"
    db.commit()
    return {
        "run_id": str(run_id),
        "status": "cancelled",
        "partial_results_removed": int(deleted.rowcount or 0),
    }
