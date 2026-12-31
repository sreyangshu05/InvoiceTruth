"""BusinessPulse Delivery Intelligence API Routes.

P15-018 to P15-021 — Delivery & Operational Intelligence.

REST API for delivery performance, supplier reliability, service completion,
and operational bottleneck analytics.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.businesspulse.service.delivery_intelligence import DeliveryIntelligenceService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/organizations", tags=["businesspulse-delivery"])


# =============================================================================
# SCHEMAS
# =============================================================================


class DeliveryPerformanceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    delivery_status: dict[str, Any]
    fill_rates: dict[str, float]
    rejection_analysis: dict[str, Any]
    delivery_timing: dict[str, Any]
    as_of: datetime


class FulfilmentReconciliationResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_line_items: int
    total_ordered_qty: str
    total_fulfilled_qty: str
    overall_fulfilment_pct: float
    line_items: list[dict[str, Any]]
    as_of: datetime


class PartialDeliveryResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    partial_deliveries: list[dict[str, Any]]
    supplier_partials: list[dict[str, Any]]
    as_of: datetime


class SupplierDeliveryReliabilityResponse(BaseModel):
    period: dict[str, str]
    currency: str
    supplier_count: int
    suppliers: list[dict[str, Any]]
    as_of: datetime


class SupplierOnTimeRateResponse(BaseModel):
    period: dict[str, str]
    currency: str
    suppliers: list[dict[str, Any]]
    as_of: datetime


class SupplierPartialFrequencyResponse(BaseModel):
    period: dict[str, str]
    currency: str
    suppliers: list[dict[str, Any]]
    as_of: datetime


class SupplierRejectionRateResponse(BaseModel):
    period: dict[str, str]
    currency: str
    suppliers: list[dict[str, Any]]
    as_of: datetime


class MissingReceiptEvidenceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_missing_receipts: int
    suppliers: list[dict[str, Any]]
    as_of: datetime


class DeliveryDiscrepancyTrendsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    monthly_trends: list[dict[str, Any]]
    as_of: datetime


class ServiceCompletionResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_supplier: list[dict[str, Any]]
    as_of: datetime


class MilestoneAnalyticsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_supplier: list[dict[str, Any]]
    as_of: datetime


class ServiceAcceptanceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_supplier: list[dict[str, Any]]
    as_of: datetime


class OutstandingDeliverablesResponse(BaseModel):
    as_of: str
    currency: str
    total_outstanding: int
    total_outstanding_value: str
    by_supplier: list[dict[str, Any]]
    as_of: datetime


class ProcessBottlenecksResponse(BaseModel):
    period: dict[str, str]
    currency: str
    bottlenecks: list[dict[str, Any]]
    bottleneck_count: int
    high_severity_count: int
    as_of: datetime


class ProcessEfficiencyResponse(BaseModel):
    period: dict[str, str]
    currency: str
    document_processing: dict[str, Any]
    ocr_review: dict[str, Any]
    entity_resolution: dict[str, Any]
    procurement_approval: dict[str, Any]
    delivery_verification: dict[str, Any]
    payment_reconciliation: dict[str, Any]
    discrepancy_investigation: dict[str, Any]
    final_resolution: dict[str, Any]
    as_of: datetime


class WorkflowPerformanceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    count: int
    avg_hours: float | None = None
    median_hours: float | None = None
    avg_days: float | None = None
    median_days: float | None = None
    max_hours: float | None = None
    max_days: float | None = None
    note: str | None = None
    as_of: datetime


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_delivery_service(
    db: Session = Depends(get_session),
) -> DeliveryIntelligenceService:
    return DeliveryIntelligenceService(db)


# =============================================================================
# P15-018 — DELIVERY & FULFILMENT PERFORMANCE ANALYTICS
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/delivery/performance",
    response_model=DeliveryPerformanceResponse,
)
def get_delivery_performance(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> DeliveryPerformanceResponse:
    """Get comprehensive delivery performance metrics."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.delivery.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access delivery analytics",
        )

    return delivery_service.get_delivery_performance(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/fulfilment-reconciliation",
    response_model=FulfilmentReconciliationResponse,
)
def get_fulfilment_reconciliation(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> FulfilmentReconciliationResponse:
    """Get detailed fulfilment reconciliation summary."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.delivery.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access fulfilment reconciliation",
        )

    return delivery_service.get_fulfilment_reconciliation_summary(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/partial-deliveries",
    response_model=PartialDeliveryResponse,
)
def get_partial_deliveries(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> PartialDeliveryResponse:
    """Analyze partial deliveries and shortfalls."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.delivery.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access partial delivery analysis",
        )

    return delivery_service.get_partial_delivery_analysis(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =============================================================================
# P15-019 — SUPPLIER DELIVERY RELIABILITY ANALYTICS
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/delivery/suppliers/reliability",
    response_model=SupplierDeliveryReliabilityResponse,
)
def get_supplier_delivery_reliability(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> SupplierDeliveryReliabilityResponse:
    """Analyze supplier delivery performance and reliability."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.supplier.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access supplier delivery reliability",
        )

    return delivery_service.get_supplier_delivery_reliability(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/suppliers/on-time-rate",
    response_model=SupplierOnTimeRateResponse,
)
def get_supplier_on_time_rate(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> SupplierOnTimeRateResponse:
    """Get on-time delivery rate by supplier."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.supplier.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access on-time delivery rate",
        )

    return delivery_service.get_supplier_on_time_delivery_rate(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/suppliers/partial-frequency",
    response_model=SupplierPartialFrequencyResponse,
)
def get_supplier_partial_frequency(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> SupplierPartialFrequencyResponse:
    """Get supplier partial delivery frequency."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.supplier.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access partial delivery frequency",
        )

    return delivery_service.get_supplier_partial_delivery_frequency(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/suppliers/rejection-rate",
    response_model=SupplierRejectionRateResponse,
)
def get_supplier_rejection_rate(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> SupplierRejectionRateResponse:
    """Get supplier rejection rates."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.supplier.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access rejection rate",
        )

    return delivery_service.get_supplier_rejection_rate(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/suppliers/missing-receipts",
    response_model=MissingReceiptEvidenceResponse,
)
def get_missing_receipts(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> MissingReceiptEvidenceResponse:
    """Identify shipments missing receipt evidence."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.supplier.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access missing receipt evidence",
        )

    return delivery_service.get_missing_receipt_evidence(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/suppliers/discrepancy-trends",
    response_model=DeliveryDiscrepancyTrendsResponse,
)
def get_delivery_discrepancy_trends(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> DeliveryDiscrepancyTrendsResponse:
    """Track delivery discrepancy trends over time."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.supplier.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access discrepancy trends",
        )

    return delivery_service.get_delivery_discrepancy_trends(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


# =============================================================================
# P15-020 — SERVICE COMPLETION & CONTRACTUAL MILESTONE ANALYTICS
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/delivery/services/completion",
    response_model=ServiceCompletionResponse,
)
def get_service_completion(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> ServiceCompletionResponse:
    """Analyze service completion and milestone performance."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.service.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access service completion analytics",
        )

    return delivery_service.get_service_completion_performance(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/services/milestones",
    response_model=MilestoneAnalyticsResponse,
)
def get_milestone_analytics(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> MilestoneAnalyticsResponse:
    """Analyze contractual milestone performance."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.service.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access milestone analytics",
        )

    return delivery_service.get_contractual_milestone_analytics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/services/acceptance",
    response_model=ServiceAcceptanceResponse,
)
def get_service_acceptance(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> ServiceAcceptanceResponse:
    """Analyze service acceptance rates and outcomes."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.service.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access acceptance analytics",
        )

    return delivery_service.get_service_acceptance_analytics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/services/outstanding",
    response_model=OutstandingDeliverablesResponse,
)
def get_outstanding_deliverables(
    organization_id: UUID,
    request: Request,
    as_of_date: date = Query(default_factory=date.today),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> OutstandingDeliverablesResponse:
    """Get outstanding service deliverables."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.service.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access outstanding deliverables",
        )

    return delivery_service.get_outstanding_service_deliverables(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        as_of_date=as_of_date,
        currency=currency,
    )


# =============================================================================
# P15-021 — OPERATIONAL BOTTLENECK & PROCESS EFFICIENCY ANALYTICS
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/delivery/operations/bottlenecks",
    response_model=ProcessBottlenecksResponse,
)
def get_process_bottlenecks(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> ProcessBottlenecksResponse:
    """Identify operational bottlenecks across workflows."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.operations.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access bottleneck analytics",
        )

    return delivery_service.get_process_bottlenecks(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/operations/efficiency",
    response_model=ProcessEfficiencyResponse,
)
def get_process_efficiency(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> ProcessEfficiencyResponse:
    """Get process efficiency metrics across workflows."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.operations.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access efficiency metrics",
        )

    return delivery_service.get_process_efficiency_metrics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/delivery/operations/workflow/{workflow_type}",
    response_model=WorkflowPerformanceResponse,
)
def get_workflow_performance(
    organization_id: UUID,
    request: Request,
    workflow_type: str,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    delivery_service: DeliveryIntelligenceService = Depends(
        lambda db=Depends(get_session): DeliveryIntelligenceService(db)
    ),
) -> WorkflowPerformanceResponse:
    """Get performance metrics for a specific workflow type."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.operations.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access workflow performance",
        )

    return delivery_service.get_workflow_performance_by_type(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        workflow_type=workflow_type,
        currency=currency,
    )
