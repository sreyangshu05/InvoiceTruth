from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _authenticated_context, _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import (
    DashboardPreference,
    Document,
    DocumentAuditEvent,
    IdentityAuditEvent,
)
from invoicetruth.db.session import get_session
from invoicetruth.paymatch.domain.models import (
    BankTransaction,
    PaymentObligation,
    PaymentRecord,
    ReconciliationException,
)
from invoicetruth.purchaseverify.domain.models import PurchaseInvoice
from invoicetruth.workflowflow.domain.models import WorkflowAuditEvent, WorkflowTask

router = APIRouter(prefix="/api/v1/organizations", tags=["dashboard"])


class DashboardSummaryResponse(BaseModel):
    organization_id: UUID
    status: str
    reason_code: str | None
    metrics: dict[str, int | float | str | dict[str, str] | None]


class DocumentsReceivedMetricResponse(BaseModel):
    organization_id: UUID
    count: int
    period_start: date
    period_end: date
    time_zone: str
    as_of: datetime


class DocumentsAwaitingProcessingResponse(BaseModel):
    organization_id: UUID
    count: int
    as_of: datetime


class PaymentTrendPoint(BaseModel):
    day: date
    currency: str
    amount: str


class PaymentTrendResponse(BaseModel):
    organization_id: UUID
    period_start: date
    period_end: date
    time_zone: str
    items: list[PaymentTrendPoint]


class DashboardActivityItem(BaseModel):
    id: UUID
    event_type: str
    actor_label: str
    document_id: UUID | None = None
    target_type: str | None = None
    target_id: UUID | None = None
    occurred_at: datetime


class DashboardActivityResponse(BaseModel):
    organization_id: UUID
    period_start: date
    period_end: date
    time_zone: str
    items: list[DashboardActivityItem]


DASHBOARD_SECTIONS = frozenset(
    {
        "documentsReceived",
        "documentsAwaiting",
        "paymentObligations",
        "reconciliationKpi",
        "reconciliation",
        "financialTrend",
        "outstandingWork",
        "actionCenter",
        "recentActivity",
    }
)


class DashboardPreferencesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    visible_sections: list[str] = Field(max_length=len(DASHBOARD_SECTIONS))

    @model_validator(mode="after")
    def validate_sections(self) -> DashboardPreferencesRequest:
        if len(set(self.visible_sections)) != len(self.visible_sections):
            raise ValueError("Dashboard sections must be unique.")
        if invalid := set(self.visible_sections) - DASHBOARD_SECTIONS:
            raise ValueError(f"Unknown dashboard sections: {', '.join(sorted(invalid))}")
        return self


class DashboardPreferencesResponse(BaseModel):
    organization_id: UUID
    visible_sections: list[str]
    updated_at: datetime | None


@router.get("/{organization_id}/dashboard/summary", response_model=DashboardSummaryResponse)
def read_dashboard_summary(
    organization_id: UUID,
    request: Request,
    period_start: date | None = Query(default=None),
    period_end: date | None = Query(default=None),
    db: Session = Depends(get_session),
) -> DashboardSummaryResponse:
    tenant = _tenant_context(request, db, organization_id)
    authorization = AuthorizationService(db)
    if not authorization.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="organization.read",
    ):
        raise AppError(
            status=404,
            code="organization_unavailable",
            title="Organization unavailable",
            detail="The organization is unavailable.",
        )
    period_end = period_end or datetime.now(UTC).date()
    period_start = period_start or period_end - timedelta(days=29)
    if period_start > period_end or period_end == date.max:
        raise AppError(
            status=422,
            code="invalid_reporting_period",
            title="Invalid reporting period",
            detail="The period must be ordered and fit within UTC calendar dates.",
        )
    start = datetime.combine(period_start, time.min, tzinfo=UTC)
    end_exclusive = datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=UTC)
    documents_received = None
    documents_awaiting_processing = None
    if authorization.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="document.read",
    ):
        documents_received = int(
            db.scalar(
                select(func.count(Document.id)).where(
                    Document.organization_id == tenant.organization_id,
                    Document.is_deleted.is_(False),
                    Document.lifecycle_status.in_(
                        ("uploaded", "processing", "processing_failed", "ready", "archived")
                    ),
                    Document.created_at >= start,
                    Document.created_at < end_exclusive,
                )
            )
            or 0
        )
        documents_awaiting_processing = int(
            db.scalar(
                select(func.count(Document.id)).where(
                    Document.organization_id == tenant.organization_id,
                    Document.is_deleted.is_(False),
                    or_(
                        Document.processing_status == "pending",
                        and_(
                            Document.lifecycle_status == "uploaded",
                            Document.processing_status.is_(None),
                        ),
                    ),
                )
            )
            or 0
        )

    metrics: dict[str, int | float | str | dict[str, str] | None] = {
        "documents_received": documents_received,
        "documents_awaiting_processing": documents_awaiting_processing,
        "purchase_invoices": None,
        "invoice_balance_by_currency": {},
        "open_obligations": None,
        "overdue_obligations": None,
        "outstanding_amount_by_currency": {},
        "payments_in_period": None,
        "payment_amount_by_currency": {},
        "unmatched_bank_transactions": None,
        "reconciliation_exceptions": None,
        "assigned_tasks": None,
        "overdue_tasks": None,
    }
    if AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="payments.dashboard.view",
    ):
        invoice_totals = db.execute(
            select(
                PurchaseInvoice.currency,
                func.count(PurchaseInvoice.id),
                func.coalesce(func.sum(PurchaseInvoice.balance_due), 0),
            )
            .where(
                PurchaseInvoice.organization_id == tenant.organization_id,
                PurchaseInvoice.is_deleted.is_(False),
                PurchaseInvoice.status != "cancelled",
            )
            .group_by(PurchaseInvoice.currency)
        ).all()
        obligations = db.execute(
            select(
                PaymentObligation.currency,
                func.count(PaymentObligation.id),
                func.coalesce(func.sum(PaymentObligation.outstanding_amount), 0),
                func.sum(
                    case(
                        (
                            and_(
                                PaymentObligation.status.in_(("open", "partially_paid", "overdue")),
                                PaymentObligation.due_date.is_not(None),
                                PaymentObligation.due_date < datetime.now(UTC),
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
            )
            .where(
                PaymentObligation.organization_id == tenant.organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(("open", "partially_paid", "overdue")),
            )
            .group_by(PaymentObligation.currency)
        ).all()
        payments = db.execute(
            select(
                PaymentRecord.currency,
                func.count(PaymentRecord.id),
                func.coalesce(func.sum(PaymentRecord.amount), 0),
            )
            .where(
                PaymentRecord.organization_id == tenant.organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.payment_date >= start,
                PaymentRecord.payment_date < end_exclusive,
            )
            .group_by(PaymentRecord.currency)
        ).all()
        metrics.update(
            {
                "purchase_invoices": sum(int(row[1]) for row in invoice_totals),
                "invoice_balance_by_currency": {row[0]: str(row[2]) for row in invoice_totals},
                "open_obligations": sum(int(row[1]) for row in obligations),
                "overdue_obligations": sum(int(row[3] or 0) for row in obligations),
                "outstanding_amount_by_currency": {row[0]: str(row[2]) for row in obligations},
                "payments_in_period": sum(int(row[1]) for row in payments),
                "payment_amount_by_currency": {row[0]: str(row[2]) for row in payments},
                "unmatched_bank_transactions": int(
                    db.scalar(
                        select(func.count(BankTransaction.id)).where(
                            BankTransaction.organization_id == tenant.organization_id,
                            BankTransaction.is_deleted.is_(False),
                            BankTransaction.reconciliation_status.in_(
                                ("unmatched", "partially_matched")
                            ),
                        )
                    )
                    or 0
                ),
                "reconciliation_exceptions": int(
                    db.scalar(
                        select(func.count(ReconciliationException.id)).where(
                            ReconciliationException.organization_id == tenant.organization_id,
                            ReconciliationException.status.in_(
                                ("open", "acknowledged", "investigating", "escalated")
                            ),
                        )
                    )
                    or 0
                ),
            }
        )
    if AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="workflow.read",
    ):
        active_task_states = ("open", "assigned", "in_progress", "waiting", "blocked")
        metrics["assigned_tasks"] = int(
            db.scalar(
                select(func.count(WorkflowTask.id)).where(
                    WorkflowTask.organization_id == tenant.organization_id,
                    WorkflowTask.is_deleted.is_(False),
                    WorkflowTask.assignee_user_id == tenant.user_id,
                    WorkflowTask.status.in_(active_task_states),
                )
            )
            or 0
        )
        metrics["overdue_tasks"] = int(
            db.scalar(
                select(func.count(WorkflowTask.id)).where(
                    WorkflowTask.organization_id == tenant.organization_id,
                    WorkflowTask.is_deleted.is_(False),
                    WorkflowTask.assignee_user_id == tenant.user_id,
                    WorkflowTask.due_at.is_not(None),
                    WorkflowTask.due_at < datetime.now(UTC),
                    WorkflowTask.status.in_(active_task_states),
                )
            )
            or 0
        )
    return DashboardSummaryResponse(
        organization_id=tenant.organization_id,
        status="available",
        reason_code=None,
        metrics=metrics,
    )


@router.get(
    "/{organization_id}/dashboard/preferences",
    response_model=DashboardPreferencesResponse,
)
def read_dashboard_preferences(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> DashboardPreferencesResponse:
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="organization.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Dashboard access is not available for your role.",
        )
    preference = db.scalar(
        select(DashboardPreference).where(
            DashboardPreference.organization_id == tenant.organization_id,
            DashboardPreference.user_id == tenant.user_id,
        )
    )
    return DashboardPreferencesResponse(
        organization_id=tenant.organization_id,
        visible_sections=preference.visible_sections if preference else sorted(DASHBOARD_SECTIONS),
        updated_at=preference.updated_at if preference else None,
    )


@router.put(
    "/{organization_id}/dashboard/preferences",
    response_model=DashboardPreferencesResponse,
)
def write_dashboard_preferences(
    organization_id: UUID,
    request: Request,
    preferences: DashboardPreferencesRequest,
    db: Session = Depends(get_session),
) -> DashboardPreferencesResponse:
    _authenticated_context(request, db, mutation=True)
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="organization.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Dashboard access is not available for your role.",
        )
    preference = db.scalar(
        select(DashboardPreference).where(
            DashboardPreference.organization_id == tenant.organization_id,
            DashboardPreference.user_id == tenant.user_id,
        )
    )
    if preference is None:
        preference = DashboardPreference(
            organization_id=tenant.organization_id,
            user_id=tenant.user_id,
            visible_sections=preferences.visible_sections,
        )
        db.add(preference)
    else:
        preference.visible_sections = preferences.visible_sections
    db.commit()
    return DashboardPreferencesResponse(
        organization_id=tenant.organization_id,
        visible_sections=preference.visible_sections,
        updated_at=preference.updated_at,
    )


@router.get(
    "/{organization_id}/dashboard/metrics/payment-trend",
    response_model=PaymentTrendResponse,
)
def read_payment_trend(
    organization_id: UUID,
    request: Request,
    period_start: date | None = Query(default=None),
    period_end: date | None = Query(default=None),
    db: Session = Depends(get_session),
) -> PaymentTrendResponse:
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="payments.dashboard.view",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Payment trend data is unavailable for your role.",
        )
    period_end = period_end or datetime.now(UTC).date()
    period_start = period_start or period_end - timedelta(days=29)
    if period_start > period_end or period_end == date.max:
        raise AppError(
            status=422,
            code="invalid_reporting_period",
            title="Invalid reporting period",
            detail="The period must be ordered and fit within UTC calendar dates.",
        )
    start = datetime.combine(period_start, time.min, tzinfo=UTC)
    end_exclusive = datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=UTC)
    payment_date_utc = PaymentRecord.payment_date
    if db.get_bind().dialect.name == "postgresql":
        payment_date_utc = func.timezone("UTC", payment_date_utc)
    day_expression = func.date(payment_date_utc)
    rows = db.execute(
        select(
            day_expression.label("day"),
            PaymentRecord.currency,
            func.sum(PaymentRecord.amount),
        )
        .where(
            PaymentRecord.organization_id == tenant.organization_id,
            PaymentRecord.is_deleted.is_(False),
            PaymentRecord.payment_date >= start,
            PaymentRecord.payment_date < end_exclusive,
        )
        .group_by(day_expression, PaymentRecord.currency)
        .order_by(day_expression, PaymentRecord.currency)
    ).all()
    return PaymentTrendResponse(
        organization_id=tenant.organization_id,
        period_start=period_start,
        period_end=period_end,
        time_zone="UTC",
        items=[PaymentTrendPoint(day=row[0], currency=row[1], amount=str(row[2])) for row in rows],
    )


@router.get(
    "/{organization_id}/dashboard/metrics/documents-received",
    response_model=DocumentsReceivedMetricResponse,
)
def read_documents_received_metric(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    db: Session = Depends(get_session),
) -> DocumentsReceivedMetricResponse:
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="document.read",
    ):
        raise AppError(
            status=404,
            code="organization_unavailable",
            title="Organization unavailable",
            detail="The organization is unavailable.",
        )
    if period_start > period_end or period_end == date.max:
        raise AppError(
            status=422,
            code="invalid_reporting_period",
            title="Invalid reporting period",
            detail="The period must be ordered and fit within UTC calendar dates.",
        )

    start = datetime.combine(period_start, time.min, tzinfo=UTC)
    end_exclusive = datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=UTC)
    received_lifecycle_states = ("uploaded", "processing", "processing_failed", "ready", "archived")
    count = db.scalar(
        select(func.count(Document.id)).where(
            Document.organization_id == tenant.organization_id,
            Document.is_deleted.is_(False),
            Document.lifecycle_status.in_(received_lifecycle_states),
            Document.created_at >= start,
            Document.created_at < end_exclusive,
        )
    )
    return DocumentsReceivedMetricResponse(
        organization_id=tenant.organization_id,
        count=int(count or 0),
        period_start=period_start,
        period_end=period_end,
        time_zone="UTC",
        as_of=datetime.now(UTC),
    )


@router.get(
    "/{organization_id}/dashboard/metrics/documents-awaiting-processing",
    response_model=DocumentsAwaitingProcessingResponse,
)
def read_documents_awaiting_processing(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> DocumentsAwaitingProcessingResponse:
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="document.read",
    ):
        raise AppError(
            status=404,
            code="organization_unavailable",
            title="Organization unavailable",
            detail="The organization is unavailable.",
        )

    awaiting_states = or_(
        Document.processing_status == "pending",
        and_(
            Document.lifecycle_status == "uploaded",
            Document.processing_status.is_(None),
        ),
    )
    count = db.scalar(
        select(func.count(Document.id)).where(
            Document.organization_id == tenant.organization_id,
            Document.is_deleted.is_(False),
            awaiting_states,
        )
    )
    return DocumentsAwaitingProcessingResponse(
        organization_id=tenant.organization_id,
        count=int(count or 0),
        as_of=datetime.now(UTC),
    )


@router.get("/{organization_id}/dashboard/activity", response_model=DashboardActivityResponse)
def read_dashboard_activity(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    limit: int = Query(default=10, ge=1, le=25),
    db: Session = Depends(get_session),
) -> DashboardActivityResponse:
    tenant = _tenant_context(request, db, organization_id)
    authorization = AuthorizationService(db)
    can_read_documents = authorization.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="document.read",
    )
    can_read_audit = authorization.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="audit.read",
    )
    if not can_read_documents and not can_read_audit:
        raise AppError(
            status=404,
            code="organization_unavailable",
            title="Organization unavailable",
            detail="The organization is unavailable.",
        )
    if period_start > period_end or period_end == date.max:
        raise AppError(
            status=422,
            code="invalid_reporting_period",
            title="Invalid reporting period",
            detail="The period must be ordered and fit within UTC calendar dates.",
        )

    start = datetime.combine(period_start, time.min, tzinfo=UTC)
    end_exclusive = datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=UTC)
    items: list[DashboardActivityItem] = []
    if can_read_documents:
        rows = db.execute(
            select(DocumentAuditEvent, Document)
            .join(Document, Document.id == DocumentAuditEvent.document_id)
            .where(
                DocumentAuditEvent.organization_id == tenant.organization_id,
                Document.organization_id == tenant.organization_id,
                Document.is_deleted.is_(False),
                DocumentAuditEvent.outcome == "success",
                DocumentAuditEvent.occurred_at >= start,
                DocumentAuditEvent.occurred_at < end_exclusive,
            )
            .order_by(DocumentAuditEvent.occurred_at.desc(), DocumentAuditEvent.id.desc())
            .limit(limit)
        ).all()
        items.extend(
            DashboardActivityItem(
                id=event.id,
                event_type=event.event_type,
                actor_label=(
                    "System"
                    if event.actor_user_id is None
                    else "You"
                    if event.actor_user_id == tenant.user_id
                    else "A team member"
                ),
                document_id=document.id,
                target_type="document",
                target_id=document.id,
                occurred_at=event.occurred_at,
            )
            for event, document in rows
        )

    if can_read_audit:
        identity_events = db.scalars(
            select(IdentityAuditEvent)
            .where(
                IdentityAuditEvent.organization_id == tenant.organization_id,
                IdentityAuditEvent.outcome == "success",
                IdentityAuditEvent.occurred_at >= start,
                IdentityAuditEvent.occurred_at < end_exclusive,
            )
            .order_by(IdentityAuditEvent.occurred_at.desc(), IdentityAuditEvent.id.desc())
            .limit(limit)
        ).all()
        items.extend(
            DashboardActivityItem(
                id=event.id,
                event_type=event.event_type,
                actor_label=(
                    "System"
                    if event.actor_user_id is None
                    else "You"
                    if event.actor_user_id == tenant.user_id
                    else "A team member"
                ),
                target_type=(
                    "team"
                    if event.event_type.startswith(("organization.", "membership."))
                    else None
                ),
                occurred_at=event.occurred_at,
            )
            for event in identity_events
        )
        workflow_events = db.scalars(
            select(WorkflowAuditEvent)
            .where(
                WorkflowAuditEvent.organization_id == tenant.organization_id,
                WorkflowAuditEvent.outcome == "success",
                WorkflowAuditEvent.occurred_at >= start,
                WorkflowAuditEvent.occurred_at < end_exclusive,
            )
            .order_by(WorkflowAuditEvent.occurred_at.desc(), WorkflowAuditEvent.id.desc())
            .limit(limit)
        ).all()
        items.extend(
            DashboardActivityItem(
                id=event.id,
                event_type=f"workflow.{event.action}",
                actor_label=(
                    "System"
                    if event.actor_user_id is None
                    else "You"
                    if event.actor_user_id == tenant.user_id
                    else "A team member"
                ),
                target_type="task" if event.task_id else "workflow",
                target_id=event.task_id or event.execution_id or event.definition_id,
                occurred_at=event.occurred_at,
            )
            for event in workflow_events
        )
    items.sort(key=lambda item: item.occurred_at, reverse=True)
    return DashboardActivityResponse(
        organization_id=tenant.organization_id,
        period_start=period_start,
        period_end=period_end,
        time_zone="UTC",
        items=items[:limit],
    )
