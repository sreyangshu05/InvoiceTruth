"""Billing Usage API Routes.

P19-019 — Usage Metering Architecture & Event Model.
P19-020 — Usage Event Collection Engine.
P19-021 — Usage Aggregation & Metering Engine.
P19-022 — Usage Quota & Limit Enforcement Engine.
P19-023 — Usage Forecasting & Threshold Alerts.
P19-024 — Usage Correction, Dispute & Adjustment Management.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.service.entitlement_service import EntitlementService
from invoicetruth.billing.service.usage_metering_service import UsageMeteringService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing", tags=["billing-usage"])


# =============================================================================
# SCHEMAS
# =============================================================================


class UsageEventResponse(BaseModel):
    id: UUID
    organization_id: UUID
    subscription_id: UUID | None
    event_type: str
    metric_name: str
    quantity: str
    unit: str
    idempotency_key: str
    source_module: str
    correlation_id: str | None
    timestamp: str
    received_at: str
    billable: bool
    price_id: UUID | None
    metadata: dict[str, Any] | None
    created_at: str


class UsageAggregateResponse(BaseModel):
    id: UUID
    organization_id: UUID
    subscription_id: UUID | None
    price_id: UUID | None
    metric_name: str
    period_start: str
    period_end: str
    aggregation_period: str
    total_quantity: str
    billable_quantity: str
    included_units_used: str
    overage_units: str
    unit_price: str
    overage_price: str | None
    included_units: int | None
    currency: str
    base_amount: str
    overage_amount: str
    total_amount: str
    aggregation_version: int
    is_finalized: bool
    created_at: str
    updated_at: str


class QuotaCheckResponse(BaseModel):
    allowed: bool
    limit: int | None
    current_usage: int
    remaining: int | None
    reason: str | None
    warning: str | None


class QuotaStatusResponse(BaseModel):
    metric: str
    limit: int | None
    current_usage: int
    remaining: int | None
    percentage_used: float
    status: str


class ForecastResponse(BaseModel):
    metric: str
    forecast: list[dict[str, Any]]
    predicted_total: float
    confidence: str
    avg_daily_usage: float


class AlertResponse(BaseModel):
    metric: str
    level: str
    percentage: float
    message: str


class UsageEventCreateRequest(BaseModel):
    event_type: str = Field(min_length=1, max_length=100)
    metric_name: str = Field(min_length=1, max_length=100)
    quantity: Decimal = Field(default=Decimal(1), ge=0)
    unit: str = Field(default="count", min_length=1, max_length=50)
    subscription_id: UUID | None = None
    idempotency_key: str | None = None
    source_module: str = Field(default="unknown", min_length=1, max_length=100)
    correlation_id: str | None = None
    billable: bool = True
    price_id: UUID | None = None
    metadata: dict[str, Any] | None = None


class UsageEventBatchRequest(BaseModel):
    events: list[UsageEventCreateRequest] = Field(min_length=1, max_length=100)


class UsageAggregateRequest(BaseModel):
    organization_id: UUID
    period_start: date
    period_end: date
    subscription_id: UUID | None = None


class CorrectionRequest(BaseModel):
    corrected_quantity: Decimal = Field(ge=0)
    reason: str = Field(min_length=1, max_length=500)


class DisputeRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class ResolutionRequest(BaseModel):
    resolution: str = Field(min_length=1, max_length=500)


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_usage_metering_service(
    db: Session = Depends(get_session),
) -> UsageMeteringService:
    return UsageMeteringService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# USAGE EVENT ENDPOINTS
# =============================================================================

router = APIRouter(prefix="/api/v1/billing", tags=["billing-usage"])


@router.post("/usage/events", response_model=UsageEventResponse, status_code=201)
def record_usage_event(
    request: Request,
    event_data: UsageEventCreateRequest,
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> UsageEventResponse:
    """Record a usage event."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot record usage events",
        )

    event = usage_service.record_usage_event(
        organization_id=tenant.organization_id,
        event_type=event_data.event_type,
        metric_name=event_data.metric_name,
        quantity=event_data.quantity,
        unit=event_data.unit,
        subscription_id=event_data.subscription_id,
        idempotency_key=event_data.idempotency_key,
        source_module=event_data.source_module,
        correlation_id=event_data.correlation_id,
        billable=event_data.billable,
        price_id=event_data.price_id,
        metadata=event_data.metadata,
    )

    return UsageEventResponse(
        id=event.id,
        organization_id=event.organization_id,
        subscription_id=event.subscription_id,
        event_type=event.event_type,
        metric_name=event.metric_name,
        quantity=str(event.quantity),
        unit=event.unit,
        idempotency_key=event.idempotency_key,
        source_module=event.source_module,
        correlation_id=event.correlation_id,
        timestamp=event.timestamp.isoformat(),
        received_at=event.received_at.isoformat(),
        billable=event.billable,
        price_id=event.price_id,
        metadata=event.metadata,
        created_at=event.created_at.isoformat(),
    )


@router.post("/usage/events/batch", response_model=list[UsageEventResponse], status_code=201)
def record_usage_batch(
    request: Request,
    batch_data: UsageEventBatchRequest,
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[UsageEventResponse]:
    """Record multiple usage events in batch."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot record usage events",
        )

    events = usage_service.record_usage_batch(
        [
            {
                "organization_id": tenant.organization_id,
                "event_type": e.event_type,
                "metric_name": e.metric_name,
                "quantity": e.quantity,
                "unit": e.unit,
                "subscription_id": e.subscription_id,
                "idempotency_key": e.idempotency_key,
                "source_module": e.source_module,
                "correlation_id": e.correlation_id,
                "billable": e.billable,
                "price_id": e.price_id,
                "metadata": e.metadata,
            }
            for e in batch_data.events
        ]
    )

    return [
        UsageEventResponse(
            id=e.id,
            organization_id=e.organization_id,
            subscription_id=e.subscription_id,
            event_type=e.event_type,
            metric_name=e.metric_name,
            quantity=str(e.quantity),
            unit=e.unit,
            idempotency_key=e.idempotency_key,
            source_module=e.source_module,
            correlation_id=e.correlation_id,
            timestamp=e.timestamp.isoformat(),
            received_at=e.received_at.isoformat(),
            billable=e.billable,
            price_id=e.price_id,
            metadata=e.metadata,
            created_at=e.created_at.isoformat(),
        )
        for e in events
    ]


@router.get("/usage/events", response_model=list[UsageEventResponse])
def list_usage_events(
    request: Request,
    metric_name: str | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    billable: bool | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[UsageEventResponse]:
    """List usage events with filters."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read usage events",
        )

    events = usage_service.get_usage_events(
        organization_id=tenant.organization_id,
        metric_name=metric_name,
        start_date=start_date,
        end_date=end_date,
        billable=billable,
        limit=limit,
        offset=offset,
    )

    return [
        UsageEventResponse(
            id=e.id,
            organization_id=e.organization_id,
            subscription_id=e.subscription_id,
            event_type=e.event_type,
            metric_name=e.metric_name,
            quantity=str(e.quantity),
            unit=e.unit,
            idempotency_key=e.idempotency_key,
            source_module=e.source_module,
            correlation_id=e.correlation_id,
            timestamp=e.timestamp.isoformat(),
            received_at=e.received_at.isoformat(),
            billable=e.billable,
            price_id=e.price_id,
            metadata=e.metadata,
            created_at=e.created_at.isoformat(),
        )
        for e in events
    ]


@router.post("/usage/aggregates", response_model=list[UsageAggregateResponse], status_code=201)
def aggregate_usage(
    request: Request,
    aggregate_data: UsageAggregateRequest,
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[UsageAggregateResponse]:
    """Aggregate usage for a billing period."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.aggregate",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot aggregate usage",
        )

    aggregates = usage_service.aggregate_usage(
        organization_id=tenant.organization_id,
        period_start=aggregate_data.period_start,
        period_end=aggregate_data.period_end,
        subscription_id=aggregate_data.subscription_id,
    )

    return [
        UsageAggregateResponse(
            id=a.id,
            organization_id=a.organization_id,
            subscription_id=a.subscription_id,
            price_id=a.price_id,
            metric_name=a.metric_name,
            period_start=a.period_start.isoformat(),
            period_end=a.period_end.isoformat(),
            aggregation_period=a.aggregation_period,
            total_quantity=str(a.total_quantity),
            billable_quantity=str(a.billable_quantity),
            included_units_used=str(a.included_units_used),
            overage_units=str(a.overage_units),
            unit_price=str(a.unit_price),
            overage_price=str(a.overage_price) if a.overage_price else None,
            included_units=a.included_units,
            currency=a.currency,
            base_amount=str(a.base_amount),
            overage_amount=str(a.overage_amount),
            total_amount=str(a.total_amount),
            aggregation_version=a.aggregation_version,
            is_finalized=a.is_finalized,
            created_at=a.created_at.isoformat(),
            updated_at=a.updated_at.isoformat(),
        )
        for a in aggregates
    ]


@router.post("/usage/aggregates/finalize", response_model=dict[str, int])
def finalize_aggregates(
    request: Request,
    organization_id: UUID | None = Query(None),
    period_end: date = Query(...),
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, int]:
    """Finalize usage aggregates for a period."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.aggregate",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot finalize aggregates",
        )

    org_id = organization_id or tenant.organization_id
    count = usage_service.finalize_aggregates(org_id, period_end)
    return {"finalized": count}


@router.get("/usage/aggregates", response_model=list[UsageAggregateResponse])
def list_usage_aggregates(
    request: Request,
    subscription_id: UUID | None = Query(None),
    metric_name: str | None = Query(None),
    period_start: date | None = Query(None),
    period_end: date | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[UsageAggregateResponse]:
    """List usage aggregates with filters."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read usage aggregates",
        )

    aggregates = usage_service.get_usage_aggregates(
        organization_id=tenant.organization_id,
        subscription_id=subscription_id,
        metric_name=metric_name,
        period_start=period_start,
        period_end=period_end,
        limit=limit,
        offset=offset,
    )

    return [
        UsageAggregateResponse(
            id=a.id,
            organization_id=a.organization_id,
            subscription_id=a.subscription_id,
            price_id=a.price_id,
            metric_name=a.metric_name,
            period_start=a.period_start.isoformat(),
            period_end=a.period_end.isoformat(),
            aggregation_period=a.aggregation_period,
            total_quantity=str(a.total_quantity),
            billable_quantity=str(a.billable_quantity),
            included_units_used=str(a.included_units_used),
            overage_units=str(a.overage_units),
            unit_price=str(a.unit_price),
            overage_price=str(a.overage_price) if a.overage_price else None,
            included_units=a.included_units,
            currency=a.currency,
            base_amount=str(a.base_amount),
            overage_amount=str(a.overage_amount),
            total_amount=str(a.total_amount),
            aggregation_version=a.aggregation_version,
            is_finalized=a.is_finalized,
            created_at=a.created_at.isoformat(),
            updated_at=a.updated_at.isoformat(),
        )
        for a in aggregates
    ]


@router.get("/usage/summary", response_model=dict[str, Any])
def get_usage_summary(
    request: Request,
    period_start: date = Query(...),
    period_end: date = Query(...),
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, Any]:
    """Get usage summary for a period."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read usage summary",
        )

    return usage_service.get_usage_summary(
        organization_id=tenant.organization_id,
        period_start=period_start,
        period_end=period_end,
    )


# =========================================================================
# QUOTA ENFORCEMENT
# =========================================================================


@router.get("/usage/quota/check", response_model=QuotaCheckResponse)
def check_quota(
    request: Request,
    metric_name: str = Query(...),
    requested_quantity: int = Query(1, ge=1),
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> QuotaCheckResponse:
    """Check if quota allows requested usage."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.quota.check",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot check quota",
        )

    result = usage_service.check_quota(
        organization_id=tenant.organization_id,
        metric_name=metric_name,
        requested_quantity=requested_quantity,
    )

    return QuotaCheckResponse(**result)


@router.post("/usage/quota/enforce", response_model=dict[str, bool])
def enforce_quota(
    request: Request,
    metric_name: str = Query(...),
    quantity: int = Query(1, ge=1),
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Enforce quota - raises if not allowed."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.quota.enforce",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot enforce quota",
        )

    allowed = usage_service.enforce_quota(
        organization_id=tenant.organization_id,
        metric_name=metric_name,
        quantity=quantity,
    )

    return {"allowed": allowed}


@router.get("/usage/quota/status", response_model=list[QuotaStatusResponse])
def get_quota_status(
    request: Request,
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[QuotaStatusResponse]:
    """Get quota status for all metrics."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.quota.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read quota status",
        )

    return usage_service.get_quota_status(tenant.organization_id)


@router.post("/usage/quota/consume", response_model=dict[str, bool])
def consume_quota(
    request: Request,
    metric_name: str = Query(...),
    quantity: int = Query(1, ge=1),
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Consume quota for a metric."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.quota.consume",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot consume quota",
        )

    success = usage_service.consume_quota(
        organization_id=tenant.organization_id,
        metric_name=metric_name,
        quantity=quantity,
    )

    return {"success": success}


@router.post("/usage/quota/release", response_model=dict[str, bool])
def release_quota(
    request: Request,
    metric_name: str = Query(...),
    quantity: int = Query(1, ge=1),
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Release quota (for rollbacks)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.quota.release",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot release quota",
        )

    success = usage_service.release_quota(
        organization_id=tenant.organization_id,
        metric_name=metric_name,
        quantity=quantity,
    )

    return {"success": success}


# =========================================================================
# USAGE FORECASTING
# =========================================================================


@router.get("/usage/forecast/{metric_name}", response_model=ForecastResponse)
def forecast_usage(
    metric_name: str,
    request: Request,
    days_ahead: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ForecastResponse:
    """Forecast usage for a metric."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.forecast",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot forecast usage",
        )

    forecast = usage_service.forecast_usage(
        organization_id=tenant.organization_id,
        metric_name=metric_name,
        days_ahead=days_ahead,
    )

    return ForecastResponse(**forecast)


@router.get("/usage/alerts", response_model=list[AlertResponse])
def check_threshold_alerts(
    request: Request,
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[AlertResponse]:
    """Check for threshold alerts."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.alerts",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot check threshold alerts",
        )

    alerts = usage_service.check_threshold_alerts(tenant.organization_id)
    return [AlertResponse(**a) for a in alerts]


# =========================================================================
# USAGE CORRECTION & DISPUTES
# =========================================================================


@router.patch("/usage/events/{event_id}/correct", response_model=UsageEventResponse)
def correct_usage(
    event_id: UUID,
    request: Request,
    correction_data: CorrectionRequest,
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> UsageEventResponse:
    """Correct a usage event."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.correct",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot correct usage events",
        )

    event = usage_service.correct_usage(
        organization_id=tenant.organization_id,
        event_id=event_id,
        corrected_quantity=correction_data.corrected_quantity,
        reason=correction_data.reason,
        corrected_by=tenant.user_id,
    )

    return UsageEventResponse(
        id=event.id,
        organization_id=event.organization_id,
        subscription_id=event.subscription_id,
        event_type=event.event_type,
        metric_name=event.metric_name,
        quantity=str(event.quantity),
        unit=event.unit,
        idempotency_key=event.idempotency_key,
        source_module=event.source_module,
        correlation_id=event.correlation_id,
        timestamp=event.timestamp.isoformat(),
        received_at=event.received_at.isoformat(),
        billable=event.billable,
        price_id=event.price_id,
        metadata=event.metadata,
        created_at=event.created_at.isoformat(),
    )


@router.post("/usage/events/{event_id}/dispute", response_model=UsageEventResponse)
def dispute_usage(
    event_id: UUID,
    request: Request,
    dispute_data: DisputeRequest,
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> UsageEventResponse:
    """Dispute a usage event."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.dispute",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot dispute usage events",
        )

    event = usage_service.dispute_usage(
        organization_id=tenant.organization_id,
        event_id=event_id,
        reason=dispute_data.reason,
        disputed_by=tenant.user_id,
    )

    return UsageEventResponse(
        id=event.id,
        organization_id=event.organization_id,
        subscription_id=event.subscription_id,
        event_type=event.event_type,
        metric_name=event.metric_name,
        quantity=str(event.quantity),
        unit=event.unit,
        idempotency_key=event.idempotency_key,
        source_module=event.source_module,
        correlation_id=event.correlation_id,
        timestamp=event.timestamp.isoformat(),
        received_at=event.received_at.isoformat(),
        billable=event.billable,
        price_id=event.price_id,
        metadata=event.metadata,
        created_at=event.created_at.isoformat(),
    )


@router.post("/usage/events/{event_id}/resolve", response_model=UsageEventResponse)
def resolve_dispute(
    event_id: UUID,
    request: Request,
    resolution_data: ResolutionRequest,
    db: Session = Depends(get_session),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> UsageEventResponse:
    """Resolve a usage dispute."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.usage.resolve",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot resolve usage disputes",
        )

    event = usage_service.resolve_dispute(
        organization_id=tenant.organization_id,
        event_id=event_id,
        resolution=resolution_data.resolution,
        resolved_by=tenant.user_id,
    )

    return UsageEventResponse(
        id=event.id,
        organization_id=event.organization_id,
        subscription_id=event.subscription_id,
        event_type=event.event_type,
        metric_name=event.metric_name,
        quantity=str(event.quantity),
        unit=event.unit,
        idempotency_key=event.idempotency_key,
        source_module=event.source_module,
        correlation_id=event.correlation_id,
        timestamp=event.timestamp.isoformat(),
        received_at=event.received_at.isoformat(),
        billable=event.billable,
        price_id=event.price_id,
        metadata=event.metadata,
        created_at=event.created_at.isoformat(),
    )


def get_usage_metering_service(
    db: Session = Depends(get_session),
) -> UsageMeteringService:
    return UsageMeteringService(db)


def get_entitlement_service(
    db: Session = Depends(get_session),
) -> EntitlementService:
    return EntitlementService(db)
