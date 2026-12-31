"""BusinessPulse Procurement Intelligence API Routes.

P15-013 to P15-017 — Procurement & Supplier Intelligence.

REST API for procurement performance, supplier analytics, concentration analysis,
price trends, and cycle time metrics.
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
from invoicetruth.businesspulse.service.procurement_intelligence import (
    ProcurementIntelligenceService,
)
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/organizations", tags=["businesspulse-procurement"])


# =============================================================================
# SCHEMAS
# =============================================================================


class ProcurementPerformanceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    po_by_status: dict[str, dict[str, str]]
    invoice_by_status: dict[str, dict[str, str]]
    match_results: dict[str, int]
    findings_by_severity: dict[str, int]
    department_distribution: dict[str, dict[str, str]]
    supplier_distribution: dict[str, dict[str, str]]
    as_of: datetime


class ProcurementDiscrepanciesResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_findings: int
    by_type: dict[str, int]
    decision_outcomes: dict[str, int]
    findings: list[dict[str, Any]]
    as_of: datetime


class SupplierPerformanceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    supplier_count: int
    suppliers: list[dict[str, Any]]
    as_of: datetime


class SupplierDeliveryReliabilityResponse(BaseModel):
    period: dict[str, str]
    currency: str
    suppliers: list[dict[str, Any]]
    as_of: datetime


class SupplierDiscrepancyFrequencyResponse(BaseModel):
    period: dict[str, str]
    currency: str
    suppliers: list[dict[str, Any]]
    as_of: datetime


class SupplierCreditFrequencyResponse(BaseModel):
    period: dict[str, str]
    currency: str
    suppliers: list[dict[str, Any]]
    as_of: datetime


class SupplierConcentrationResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_spend: str
    supplier_count: int
    hhi: str
    hhi_interpretation: str
    top5_share_pct: str
    top10_share_pct: str
    suppliers: list[dict[str, Any]]
    as_of: datetime


class SupplierDependencyResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_po_value: str
    total_invoice_value: str
    supplier_count: int
    high_dependency_count: int
    suppliers: list[dict[str, Any]]
    as_of: datetime


class CategoryConcentrationResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_spend: str
    category_count: int
    categories: list[dict[str, Any]]
    as_of: datetime


class PriceTrendsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    product_count: int
    products: list[dict[str, Any]]
    as_of: datetime


class SupplierPriceComparisonResponse(BaseModel):
    period: dict[str, str]
    currency: str
    product_id: str
    supplier_count: int
    suppliers: list[dict[str, Any]]
    as_of: datetime


class CategoryCostTrendsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    categories: list[dict[str, Any]]
    as_of: datetime


class ProcurementCycleTimesResponse(BaseModel):
    period: dict[str, str]
    currency: str
    requisition_to_approval: dict[str, Any]
    po_approval: dict[str, Any]
    invoice_verification: dict[str, Any]
    receipt_to_acceptance: dict[str, Any]
    as_of: datetime


class ApprovalEfficiencyResponse(BaseModel):
    period: dict[str, str]
    currency: str
    approval_outcomes: dict[str, int]
    requisition_outcomes: dict[str, int]
    revision_count: int
    revision_rate: float
    as_of: datetime


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_procurement_service(
    db: Session = Depends(get_session),
) -> ProcurementIntelligenceService:
    return ProcurementIntelligenceService(db)


# =============================================================================
# P15-013 — PROCUREMENT PERFORMANCE ANALYTICS
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/procurement/performance",
    response_model=ProcurementPerformanceResponse,
)
def get_procurement_performance(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> ProcurementPerformanceResponse:
    """Get comprehensive procurement performance metrics."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.procurement.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access procurement analytics",
        )

    return procurement_service.get_procurement_performance(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/procurement/discrepancies",
    response_model=ProcurementDiscrepanciesResponse,
)
def get_procurement_discrepancies(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> ProcurementDiscrepanciesResponse:
    """Get procurement discrepancies and verification findings."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.procurement.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access procurement discrepancies",
        )

    return procurement_service.get_procurement_discrepancies(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =============================================================================
# P15-014 — SUPPLIER PERFORMANCE INTELLIGENCE
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/procurement/suppliers/performance",
    response_model=SupplierPerformanceResponse,
)
def get_supplier_performance(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> SupplierPerformanceResponse:
    """Get supplier performance metrics."""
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
            detail="Cannot access supplier performance",
        )

    return procurement_service.get_supplier_performance(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/procurement/suppliers/delivery-reliability",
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
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> SupplierDeliveryReliabilityResponse:
    """Analyze supplier delivery performance."""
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
            detail="Cannot access delivery reliability",
        )

    return procurement_service.get_supplier_delivery_reliability(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/procurement/suppliers/discrepancy-frequency",
    response_model=SupplierDiscrepancyFrequencyResponse,
)
def get_supplier_discrepancy_frequency(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> SupplierDiscrepancyFrequencyResponse:
    """Get supplier invoice discrepancy frequency."""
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
            detail="Cannot access supplier discrepancies",
        )

    return procurement_service.get_supplier_discrepancy_frequency(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/procurement/suppliers/credit-frequency",
    response_model=SupplierCreditFrequencyResponse,
)
def get_supplier_credit_frequency(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> SupplierCreditFrequencyResponse:
    """Get supplier credit note frequency."""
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
            detail="Cannot access credit notes",
        )

    return procurement_service.get_supplier_credit_frequency(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


# =============================================================================
# P15-015 — SUPPLIER CONCENTRATION & DEPENDENCY ANALYSIS
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/procurement/suppliers/concentration",
    response_model=SupplierConcentrationResponse,
)
def get_supplier_concentration(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> SupplierConcentrationResponse:
    """Analyze supplier spend concentration and dependency."""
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
            detail="Cannot access concentration analysis",
        )

    return procurement_service.get_supplier_concentration(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/procurement/suppliers/dependency",
    response_model=SupplierDependencyResponse,
)
def get_supplier_dependency(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> SupplierDependencyResponse:
    """Analyze supplier dependency risk."""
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
            detail="Cannot access dependency analysis",
        )

    return procurement_service.get_supplier_dependency(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/procurement/categories/concentration",
    response_model=CategoryConcentrationResponse,
)
def get_category_concentration(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> CategoryConcentrationResponse:
    """Analyze procurement category concentration."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.procurement.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access category concentration",
        )

    return procurement_service.get_category_concentration(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =============================================================================
# P15-016 — PURCHASE PRICE & COST TREND ANALYTICS
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/procurement/prices/trends",
    response_model=PriceTrendsResponse,
)
def get_price_trends(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    product_id: UUID | None = Query(None),
    category: str | None = Query(None),
    supplier_entity_id: UUID | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> PriceTrendsResponse:
    """Analyze purchase price trends."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.procurement.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access price trends",
        )

    return procurement_service.get_price_trends(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        product_id=product_id,
        category=category,
        supplier_entity_id=supplier_entity_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/procurement/prices/supplier-comparison",
    response_model=SupplierPriceComparisonResponse,
)
def get_supplier_price_comparison(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    product_id: UUID = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> SupplierPriceComparisonResponse:
    """Compare prices across suppliers for a product."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.procurement.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access price comparison",
        )

    return procurement_service.get_supplier_price_comparison(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        product_id=product_id,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/procurement/prices/category-trends",
    response_model=CategoryCostTrendsResponse,
)
def get_category_cost_trends(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> CategoryCostTrendsResponse:
    """Analyze cost trends by procurement category."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.procurement.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access category cost trends",
        )

    return procurement_service.get_cost_trends_by_category(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =============================================================================
# P15-017 — PROCUREMENT CYCLE TIME & APPROVAL EFFICIENCY
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/procurement/cycle-times",
    response_model=ProcurementCycleTimesResponse,
)
def get_procurement_cycle_times(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> ProcurementCycleTimesResponse:
    """Analyze procurement workflow cycle times."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.procurement.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access cycle time analytics",
        )

    return procurement_service.get_procurement_cycle_times(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/procurement/approval-efficiency",
    response_model=ApprovalEfficiencyResponse,
)
def get_approval_efficiency(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    procurement_service: ProcurementIntelligenceService = Depends(
        lambda db=Depends(get_session): ProcurementIntelligenceService(db)
    ),
) -> ApprovalEfficiencyResponse:
    """Analyze approval efficiency and bottlenecks."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.procurement.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access approval efficiency",
        )

    return procurement_service.get_approval_efficiency(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )
