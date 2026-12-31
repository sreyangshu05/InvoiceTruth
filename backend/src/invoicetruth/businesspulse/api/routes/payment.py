"""BusinessPulse Payment Intelligence API Routes.

P15-022 to P15-025 — Payment & Reconciliation Intelligence.

REST API for payment performance, settlement, delays, collection efficiency,
and reconciliation analytics.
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
from invoicetruth.businesspulse.service.payment_intelligence import PaymentIntelligenceService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/organizations", tags=["businesspulse-payment"])


# =============================================================================
# SCHEMAS
# =============================================================================


class PaymentPerformanceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_payment_type: dict[str, dict[str, str]]
    by_financial_account: dict[str, dict[str, str]]
    by_status: dict[str, dict[str, str]]
    as_of: datetime


class SettlementAnalyticsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_status: dict[str, dict[str, str]]
    by_type: dict[str, dict[str, str]]
    as_of: datetime


class PaymentExceptionResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    failures_by_error_class: dict[str, dict[str, str]]
    chargeback_reasons: dict[str, int]
    as_of: datetime


class PaymentDelayResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_payment_type: dict[str, dict[str, Any]]
    as_of: datetime


class CollectionEfficiencyResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    aging: dict[str, str]
    as_of: datetime


class SupplierPaymentDelaysResponse(BaseModel):
    period: dict[str, str]
    currency: str
    suppliers: list[dict[str, Any]]
    as_of: datetime


class CustomerCollectionDelaysResponse(BaseModel):
    period: dict[str, str]
    currency: str
    customers: list[dict[str, Any]]
    as_of: datetime


class ReconciliationPerformanceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    as_of: datetime


class MatchingPerformanceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    confidence_distribution: dict[str, int]
    as_of: datetime


class ReconciliationExceptionsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_type: dict[str, int]
    by_severity: dict[str, int]
    as_of: datetime


class ReconciliationCompletionTimeResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    as_of: datetime


class ReconciliationAccuracyResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    as_of: datetime


class DataQualityResponse(BaseModel):
    period: dict[str, str]
    currency: str
    metrics: dict[str, Any]
    as_of: datetime


class DuplicateDetectionResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_transactions: int
    duplicates_found: int
    duplicate_rate: float
    as_of: datetime


class UnmatchedTransactionResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    as_of: datetime


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_payment_service(
    db: Session = Depends(get_session),
) -> PaymentIntelligenceService:
    return PaymentIntelligenceService(db)


# =============================================================================
# P15-022 — PAYMENT PERFORMANCE & SETTLEMENT ANALYTICS
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/payment/performance",
    response_model=PaymentPerformanceResponse,
)
def get_payment_performance(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> PaymentPerformanceResponse:
    """Get comprehensive payment performance metrics."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.payment.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access payment analytics",
        )

    return payment_service.get_payment_performance(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/settlement",
    response_model=SettlementAnalyticsResponse,
)
def get_settlement_analytics(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> SettlementAnalyticsResponse:
    """Analyze settlement performance and verification."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.payment.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access settlement analytics",
        )

    return payment_service.get_settlement_analytics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/exceptions",
    response_model=PaymentExceptionResponse,
)
def get_payment_exceptions(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> PaymentExceptionResponse:
    """Analyze payment exceptions and failures."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.payment.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access payment exceptions",
        )

    return payment_service.get_payment_exception_analysis(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =========================================================================
# P15-023 — PAYMENT DELAY & COLLECTION EFFICIENCY ANALYTICS
# =========================================================================


@router.get(
    "/{organization_id}/businesspulse/payment/delays",
    response_model=PaymentDelayResponse,
)
def get_payment_delays(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> PaymentDelayResponse:
    """Analyze payment timing and delays."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.payment.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access payment delay analytics",
        )

    return payment_service.get_payment_delay_analytics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/collection-efficiency",
    response_model=CollectionEfficiencyResponse,
)
def get_collection_efficiency(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> CollectionEfficiencyResponse:
    """Analyze collection efficiency for receivables."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.receivables.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access collection efficiency",
        )

    return payment_service.get_collection_efficiency(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/supplier-delays",
    response_model=SupplierPaymentDelaysResponse,
)
def get_supplier_payment_delays(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> SupplierPaymentDelaysResponse:
    """Analyze payment delays by supplier."""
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
            detail="Cannot access supplier payment delays",
        )

    return payment_service.get_supplier_payment_delays(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/customer-delays",
    response_model=CustomerCollectionDelaysResponse,
)
def get_customer_delays(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    customer_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> CustomerCollectionDelaysResponse:
    """Analyze collection delays from customers."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.receivables.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access customer collection delays",
        )

    return payment_service.get_customer_collection_delays(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        customer_entity_id=customer_entity_id,
        currency=currency,
    )


# =========================================================================
# P15-024 — BANK RECONCILIATION PERFORMANCE ANALYTICS
# =========================================================================


@router.get(
    "/{organization_id}/businesspulse/payment/reconciliation/performance",
    response_model=ReconciliationPerformanceResponse,
)
def get_reconciliation_performance(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> ReconciliationPerformanceResponse:
    """Get bank reconciliation performance metrics."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.reconciliation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access reconciliation analytics",
        )

    return payment_service.get_reconciliation_performance(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/reconciliation/matching",
    response_model=MatchingPerformanceResponse,
)
def get_matching_performance(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> MatchingPerformanceResponse:
    """Get matching engine performance metrics."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.reconciliation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access matching performance",
        )

    return payment_service.get_matching_performance(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/reconciliation/exceptions",
    response_model=ReconciliationExceptionsResponse,
)
def get_reconciliation_exceptions(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> ReconciliationExceptionsResponse:
    """Analyze reconciliation exceptions and resolution."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.reconciliation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access reconciliation exceptions",
        )

    return payment_service.get_reconciliation_exceptions(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/reconciliation/completion-time",
    response_model=ReconciliationCompletionTimeResponse,
)
def get_reconciliation_completion_time(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> ReconciliationCompletionTimeResponse:
    """Analyze reconciliation completion times."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.reconciliation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access reconciliation completion times",
        )

    return payment_service.get_reconciliation_completion_time(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =========================================================================
# P15-025 — RECONCILIATION ACCURACY & DATA QUALITY ANALYTICS
# =========================================================================


@router.get(
    "/{organization_id}/businesspulse/payment/reconciliation/accuracy",
    response_model=ReconciliationAccuracyResponse,
)
def get_reconciliation_accuracy(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> ReconciliationAccuracyResponse:
    """Measure reconciliation accuracy and data quality."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.reconciliation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access reconciliation accuracy",
        )

    return payment_service.get_reconciliation_accuracy(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/reconciliation/data-quality",
    response_model=DataQualityResponse,
)
def get_data_quality(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> DataQualityResponse:
    """Get data quality metrics for reconciliation sources."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.reconciliation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access data quality metrics",
        )

    return payment_service.get_data_quality_metrics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/reconciliation/duplicates",
    response_model=DuplicateDetectionResponse,
)
def get_duplicate_detection(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> DuplicateDetectionResponse:
    """Detect and measure duplicate transactions."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.reconciliation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access duplicate detection",
        )

    return payment_service.get_duplicate_detection_rate(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/payment/reconciliation/unmatched",
    response_model=UnmatchedTransactionResponse,
)
def get_unmatched_transactions(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    payment_service: PaymentIntelligenceService = Depends(
        lambda db=Depends(get_session): PaymentIntelligenceService(db)
    ),
) -> UnmatchedTransactionResponse:
    """Analyze unmatched transactions."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.reconciliation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access unmatched transactions",
        )

    return payment_service.get_unmatched_transaction_analysis(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )
