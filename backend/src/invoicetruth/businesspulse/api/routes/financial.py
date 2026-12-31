"""BusinessPulse Financial Intelligence API Routes.

P15-007 to P15-012 — Financial Intelligence & Analytics.

REST API for revenue, expenses, cash position, receivables, payables, cash flow, and period
comparisons.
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
from invoicetruth.businesspulse.service.financial_intelligence import FinancialIntelligenceService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/organizations", tags=["businesspulse-financial"])


# =============================================================================
# SCHEMAS
# =============================================================================


class RevenueAnalyticsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_customer: list[dict[str, Any]]
    aging: dict[str, str]
    collection_trends: list[dict[str, Any]]
    as_of: datetime


class InvoicedRevenueResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_status: dict[str, dict[str, str]]
    by_supplier: dict[str, dict[str, str]]
    as_of: datetime


class CustomerReceiptsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_receipts: str
    count: int
    receipts: list[dict[str, Any]]
    as_of: datetime


class CollectionTrendsResponse(BaseModel):
    months: int
    currency: str
    trends: list[dict[str, Any]]
    as_of: datetime


class ExpenseAnalyticsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_supplier: list[dict[str, Any]]
    as_of: datetime


class SupplierObligationsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_supplier: list[dict[str, Any]]
    as_of: datetime


class PaymentFeesResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_fees: str
    fee_count: int
    by_category: dict[str, dict[str, str]]
    as_of: datetime


class CashPositionResponse(BaseModel):
    as_of: str
    currency: str
    summary: dict[str, Any]
    by_account: list[dict[str, Any]]
    recent_transactions_30d: int
    pending_obligations_30d: int
    as_of_dt: datetime


class AccountBalancesResponse(BaseModel):
    currency: str | None
    accounts_by_currency: dict[str, list[dict[str, Any]]]
    total_accounts: int
    as_of: datetime


class PendingPaymentsResponse(BaseModel):
    days_ahead: int
    currency: str
    total_pending: str
    obligation_count: int
    by_due_date: dict[str, list[dict[str, Any]]]
    as_of: datetime


class OutstandingReceivablesResponse(BaseModel):
    as_of: str
    currency: str
    total_outstanding: str
    obligation_count: int
    aging: dict[str, str]
    by_customer: list[dict[str, Any]]
    as_of_dt: datetime


class OutstandingPayablesResponse(BaseModel):
    as_of: str
    currency: str
    total_outstanding: str
    obligation_count: int
    aging: dict[str, str]
    by_supplier: list[dict[str, Any]]
    as_of_dt: datetime


class AgingBucketsResponse(BaseModel):
    as_of: str
    currency: str
    obligation_type: str
    aging: dict[str, str]
    as_of_dt: datetime


class OverdueAnalysisResponse(BaseModel):
    as_of: str
    currency: str
    overdue_receivables: dict[str, Any]
    overdue_payables: dict[str, Any]
    as_of_dt: datetime


class CashFlowResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    credits_by_type: dict[str, str]
    debits_by_type: dict[str, str]
    daily_cash_flow: list[dict[str, Any]]
    as_of: datetime


class PeriodComparisonResponse(BaseModel):
    current_period: dict[str, str]
    comparison_period: dict[str, str]
    comparison_type: str
    currency: str
    metrics: dict[str, Any]
    as_of: datetime


class TrendAnalysisResponse(BaseModel):
    metric_codes: list[str]
    periods: int
    granularity: str
    currency: str
    results: dict[str, Any]
    as_of: datetime


class CustomPeriodComparisonResponse(BaseModel):
    period_a: dict[str, str]
    period_b: dict[str, str]
    currency: str
    metrics: dict[str, Any]
    as_of: datetime


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_financial_service(
    db: Session = Depends(get_session),
) -> FinancialIntelligenceService:
    return FinancialIntelligenceService(db)


# =============================================================================
# REVENUE & INCOMING PAYMENT ANALYTICS (P15-007)
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/financial/revenue",
    response_model=RevenueAnalyticsResponse,
)
def get_revenue_analytics(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    customer_entity_id: UUID | None = Query(None),
    department: str | None = Query(None),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> RevenueAnalyticsResponse:
    """Get revenue analytics for incoming payments."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.revenue.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access revenue analytics",
        )

    return financial_service.get_revenue_analytics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
        customer_entity_id=customer_entity_id,
        department=department,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/invoiced-revenue",
    response_model=InvoicedRevenueResponse,
)
def get_invoiced_revenue(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> InvoicedRevenueResponse:
    """Get invoiced revenue from PurchaseVerify invoices."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.revenue.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access invoiced revenue",
        )

    return financial_service.get_invoiced_revenue(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/customer-receipts",
    response_model=CustomerReceiptsResponse,
)
def get_customer_receipts(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    customer_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> CustomerReceiptsResponse:
    """Get detailed customer payment receipts."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.revenue.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access payment receipts",
        )

    return financial_service.get_customer_payment_receipts(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        customer_entity_id=customer_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/collection-trends",
    response_model=CollectionTrendsResponse,
)
def get_collection_trends(
    organization_id: UUID,
    request: Request,
    months: int = Query(12, ge=1, le=36),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> CollectionTrendsResponse:
    """Get collection trends over time."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.revenue.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access collection trends",
        )

    return financial_service.get_collection_trends(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        months=months,
        currency=currency,
    )


# =============================================================================
# EXPENSE & OUTGOING PAYMENT ANALYTICS (P15-008)
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/financial/expenses",
    response_model=ExpenseAnalyticsResponse,
)
def get_expense_analytics(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    supplier_entity_id: UUID | None = Query(None),
    department: str | None = Query(None),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> ExpenseAnalyticsResponse:
    """Get expense and outgoing payment analytics."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.expenses.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access expense analytics",
        )

    return financial_service.get_expense_analytics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
        supplier_entity_id=supplier_entity_id,
        department=department,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/supplier-obligations",
    response_model=SupplierObligationsResponse,
)
def get_supplier_obligations(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> SupplierObligationsResponse:
    """Get supplier obligations (approved payables)."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.payables.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access supplier obligations",
        )

    return financial_service.get_supplier_obligations(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/payment-fees",
    response_model=PaymentFeesResponse,
)
def get_payment_fees(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> PaymentFeesResponse:
    """Get payment fees and bank charges analytics."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.expenses.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access payment fees",
        )

    return financial_service.get_payment_fees_analytics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =============================================================================
# CASH POSITION & LIQUIDITY VISIBILITY (P15-009)
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/financial/cash-position",
    response_model=CashPositionResponse,
)
def get_cash_position(
    organization_id: UUID,
    request: Request,
    as_of_date: date = Query(default_factory=date.today),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> CashPositionResponse:
    """Get cash position and liquidity visibility."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.cash.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access cash position",
        )

    return financial_service.get_cash_position(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        as_of_date=as_of_date,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/account-balances",
    response_model=AccountBalancesResponse,
)
def get_account_balances(
    organization_id: UUID,
    request: Request,
    currency: str | None = Query(None, pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> AccountBalancesResponse:
    """Get all financial account balances."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.cash.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access account balances",
        )

    return financial_service.get_account_balances(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/pending-payments",
    response_model=PendingPaymentsResponse,
)
def get_pending_payments(
    organization_id: UUID,
    request: Request,
    days_ahead: int = Query(30, ge=1, le=365),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> PendingPaymentsResponse:
    """Get pending payments and obligations."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.cash.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access pending payments",
        )

    return financial_service.get_pending_payments(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        days_ahead=days_ahead,
        currency=currency,
    )


# =============================================================================
# OUTSTANDING RECEIVABLES & PAYABLES ANALYTICS (P15-010)
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/financial/outstanding-receivables",
    response_model=OutstandingReceivablesResponse,
)
def get_outstanding_receivables(
    organization_id: UUID,
    request: Request,
    as_of_date: date = Query(default_factory=date.today),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> OutstandingReceivablesResponse:
    """Get outstanding receivables with aging buckets."""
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
            detail="Cannot access receivables",
        )

    return financial_service.get_outstanding_receivables(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        as_of_date=as_of_date,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/outstanding-payables",
    response_model=OutstandingPayablesResponse,
)
def get_outstanding_payables(
    organization_id: UUID,
    request: Request,
    as_of_date: date = Query(default_factory=date.today),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> OutstandingPayablesResponse:
    """Get outstanding payables with aging buckets."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.payables.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access payables",
        )

    return financial_service.get_outstanding_payables(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        as_of_date=as_of_date,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/aging",
    response_model=AgingBucketsResponse,
)
def get_aging_buckets(
    organization_id: UUID,
    request: Request,
    as_of_date: date = Query(default_factory=date.today),
    obligation_type: str = Query("receivable", pattern="^(receivable|payable)$"),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> AgingBucketsResponse:
    """Get detailed aging bucket analysis."""
    tenant = _tenant_context(request, db, organization_id)
    capability = (
        "analytics.receivables.read"
        if obligation_type == "receivable"
        else "analytics.payables.read"
    )
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability=capability,
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access aging analysis",
        )

    return financial_service.get_aging_buckets(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        as_of_date=as_of_date,
        obligation_type=obligation_type,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/overdue-analysis",
    response_model=OverdueAnalysisResponse,
)
def get_overdue_analysis(
    organization_id: UUID,
    request: Request,
    as_of_date: date = Query(default_factory=date.today),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> OverdueAnalysisResponse:
    """Analyze overdue receivables and payables."""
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
            detail="Cannot access overdue analysis",
        )

    return financial_service.get_overdue_analysis(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        as_of_date=as_of_date,
        currency=currency,
    )


# =============================================================================
# CASH FLOW ANALYSIS & HISTORICAL MOVEMENT (P15-011)
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/financial/cash-flow",
    response_model=CashFlowResponse,
)
def get_cash_flow(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> CashFlowResponse:
    """Get historical cash flow analysis."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.cash.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access cash flow analysis",
        )

    return financial_service.get_cash_flow_analysis(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/cash-movements",
    response_model=CashFlowResponse,
)
def get_cash_movements(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> CashFlowResponse:
    """Get historical cash movements with categorization."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.cash.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access cash movements",
        )

    return financial_service.get_historical_cash_movements(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =============================================================================
# FINANCIAL PERIOD COMPARISON & TREND ANALYSIS (P15-012)
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/financial/period-comparison",
    response_model=PeriodComparisonResponse,
)
def get_period_comparison(
    organization_id: UUID,
    request: Request,
    current_start: date = Query(),
    current_end: date = Query(),
    comparison_type: str = Query("previous_period", pattern="^(previous_period|mom|qoq|yoy)$"),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> PeriodComparisonResponse:
    """Compare financial metrics across periods."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.financial.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access period comparison",
        )

    return financial_service.get_period_comparison(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        current_start=current_start,
        current_end=current_end,
        comparison_type=comparison_type,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/trend-analysis",
    response_model=TrendAnalysisResponse,
)
def get_trend_analysis(
    organization_id: UUID,
    request: Request,
    metric_codes: list[str] = Query(...),
    periods: int = Query(12, ge=1, le=36),
    granularity: str = Query("monthly", pattern="^(monthly|quarterly|annually)$"),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> TrendAnalysisResponse:
    """Get trend analysis for specified metrics over multiple periods."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.financial.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access trend analysis",
        )

    return financial_service.get_trend_analysis(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        metric_codes=metric_codes,
        periods=periods,
        granularity=granularity,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/financial/custom-period-comparison",
    response_model=CustomPeriodComparisonResponse,
)
def get_custom_period_comparison(
    organization_id: UUID,
    request: Request,
    period_a_start: date = Query(),
    period_a_end: date = Query(),
    period_b_start: date = Query(),
    period_b_end: date = Query(),
    metric_codes: list[str] = Query(...),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    financial_service: FinancialIntelligenceService = Depends(
        lambda db=Depends(get_session): FinancialIntelligenceService(db)
    ),
) -> CustomPeriodComparisonResponse:
    """Compare two arbitrary periods."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.financial.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access period comparison",
        )

    return financial_service.get_custom_period_comparison(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_a_start=period_a_start,
        period_a_end=period_a_end,
        period_b_start=period_b_start,
        period_b_end=period_b_end,
        metric_codes=metric_codes,
        currency=currency,
    )
