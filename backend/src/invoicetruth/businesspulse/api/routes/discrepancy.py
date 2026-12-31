"""BusinessPulse Discrepancy Intelligence API Routes.

P15-026 to P15-029 — Discrepancy & Risk Intelligence.

REST API for discrepancy analytics, exposure reporting, investigation performance,
and business risk indicators.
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
from invoicetruth.businesspulse.service.discrepancy_intelligence import (
    DiscrepancyIntelligenceService,
)
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/organizations", tags=["businesspulse-discrepancy"])


# =============================================================================
# SCHEMAS
# =============================================================================


class DiscrepancyAnalyticsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_category: dict[str, dict[str, str]]
    by_type: dict[str, dict[str, str]]
    by_severity: dict[str, dict[str, str]]
    by_status: dict[str, int]
    confidence_distribution: dict[str, int]
    detection_runs: dict[str, Any]
    as_of: datetime


class DiscrepancyTrendsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    monthly_trends: list[dict[str, Any]]
    as_of: datetime


class DiscrepancyBySourceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    source_modules: dict[str, dict[str, str]]
    as_of: datetime


class FinancialExposureResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    exposure_by_category: dict[str, str]
    exposure_by_type: dict[str, str]
    exposure_by_status: dict[str, str]
    top_findings: list[dict[str, Any]]
    top_entities: list[dict[str, str]]
    as_of: datetime


class ExposureByCategoryResponse(BaseModel):
    period: dict[str, str]
    currency: str
    categories: list[dict[str, Any]]
    as_of: datetime


class PotentialLossResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    breakdown: dict[str, str]
    as_of: datetime


class ExposureTrendsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    monthly_trends: list[dict[str, Any]]
    as_of: datetime


class DoubleCountingResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_findings: int
    source_records_with_multiple_findings: int
    potential_double_counted_exposure: str
    overlapping_details: list[dict[str, Any]]
    as_of: datetime


class InvestigationPerformanceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    summary: dict[str, Any]
    by_category: dict[str, dict[str, Any]]
    by_assignee: dict[str, dict[str, int]]
    as_of: datetime


class ResolutionOutcomesResponse(BaseModel):
    period: dict[str, str]
    currency: str
    decisions: dict[str, int]
    corrective_actions: dict[str, Any]
    resolutions: dict[str, Any]
    as_of: datetime


class InvestigationDurationResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_cases: int
    avg_duration_days: float
    median_duration_days: int
    max_duration_days: int
    min_duration_days: int
    distribution: dict[str, int]
    as_of: datetime


class PendingEvidenceResponse(BaseModel):
    period: dict[str, str]
    currency: str
    total_requests: int
    pending: int
    resolved: int
    resolution_rate: float
    by_assignee: dict[str, dict[str, int]]
    as_of: datetime


class RiskIndicatorsResponse(BaseModel):
    period: dict[str, str]
    currency: str
    overall_risk_score: float
    risk_level: str
    indicators: dict[str, Any]
    as_of: datetime


class RiskIndicatorDefinitionsResponse(BaseModel):
    indicators: list[dict[str, Any]]


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_discrepancy_service(
    db: Session = Depends(get_session),
) -> DiscrepancyIntelligenceService:
    return DiscrepancyIntelligenceService(db)


# =============================================================================
# P15-026 — FINANCIAL DISCREPANCY ANALYTICS
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/discrepancy/analytics",
    response_model=DiscrepancyAnalyticsResponse,
)
def get_discrepancy_analytics(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> DiscrepancyAnalyticsResponse:
    """Get comprehensive financial discrepancy analytics."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.discrepancy.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access discrepancy analytics",
        )

    return discrepancy_service.get_discrepancy_analytics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/discrepancy/trends",
    response_model=DiscrepancyTrendsResponse,
)
def get_discrepancy_trends(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> DiscrepancyTrendsResponse:
    """Track discrepancy trends over time."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.discrepancy.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access discrepancy trends",
        )

    return discrepancy_service.get_discrepancy_trends(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/discrepancy/by-source",
    response_model=DiscrepancyBySourceResponse,
)
def get_discrepancy_by_source(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> DiscrepancyBySourceResponse:
    """Analyze discrepancies by originating source module."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.discrepancy.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access discrepancy analytics",
        )

    return discrepancy_service.get_discrepancy_by_source_module(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =========================================================================
# P15-027 — FINANCIAL EXPOSURE & POTENTIAL LOSS ANALYTICS
# =========================================================================


@router.get(
    "/{organization_id}/businesspulse/discrepancy/exposure",
    response_model=FinancialExposureResponse,
)
def get_financial_exposure(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> FinancialExposureResponse:
    """Build financial exposure reporting."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.exposure.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access financial exposure",
        )

    return discrepancy_service.get_financial_exposure(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/discrepancy/exposure/by-category",
    response_model=ExposureByCategoryResponse,
)
def get_exposure_by_category(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> ExposureByCategoryResponse:
    """Get detailed exposure breakdown by category."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.exposure.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access exposure by category",
        )

    return discrepancy_service.get_exposure_by_category(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/discrepancy/exposure/potential-loss",
    response_model=PotentialLossResponse,
)
def get_potential_loss(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> PotentialLossResponse:
    """Analyze potential loss scenarios."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.exposure.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access potential loss analytics",
        )

    return discrepancy_service.get_potential_loss_analytics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/discrepancy/exposure/trends",
    response_model=ExposureTrendsResponse,
)
def get_exposure_trends(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> ExposureTrendsResponse:
    """Track exposure trends over time."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.exposure.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access exposure trends",
        )

    return discrepancy_service.get_exposure_trends(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/discrepancy/exposure/double-counting",
    response_model=DoubleCountingResponse,
)
def get_double_counting(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> DoubleCountingResponse:
    """Verify no double-counting in exposure calculations."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.exposure.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access double-counting prevention",
        )

    return discrepancy_service.get_double_counting_prevention(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =========================================================================
# P15-028 — INVESTIGATION PERFORMANCE & RESOLUTION ANALYTICS
# =========================================================================


@router.get(
    "/{organization_id}/businesspulse/discrepancy/investigations/performance",
    response_model=InvestigationPerformanceResponse,
)
def get_investigation_performance(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> InvestigationPerformanceResponse:
    """Analyze discrepancy investigation performance."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.investigation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access investigation analytics",
        )

    return discrepancy_service.get_investigation_performance(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/discrepancy/investigations/resolution-outcomes",
    response_model=ResolutionOutcomesResponse,
)
def get_resolution_outcomes(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> ResolutionOutcomesResponse:
    """Analyze investigation resolution outcomes."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.investigation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access resolution outcomes",
        )

    return discrepancy_service.get_resolution_outcomes(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/discrepancy/investigations/duration",
    response_model=InvestigationDurationResponse,
)
def get_investigation_duration(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> InvestigationDurationResponse:
    """Analyze investigation duration distributions."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.investigation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access investigation duration analytics",
        )

    return discrepancy_service.get_investigation_duration_analytics(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/discrepancy/investigations/pending-evidence",
    response_model=PendingEvidenceResponse,
)
def get_pending_evidence(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> PendingEvidenceResponse:
    """Track pending evidence requests in investigations."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.investigation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access evidence requests",
        )

    return discrepancy_service.get_pending_evidence_requests(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


# =========================================================================
# P15-029 — BUSINESS RISK INDICATOR FRAMEWORK
# =========================================================================


@router.get(
    "/{organization_id}/businesspulse/discrepancy/risk-indicators",
    response_model=RiskIndicatorsResponse,
)
def get_risk_indicators(
    organization_id: UUID,
    request: Request,
    period_start: date = Query(),
    period_end: date = Query(),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> RiskIndicatorsResponse:
    """Get comprehensive business risk indicators."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.risk.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access risk indicators",
        )

    return discrepancy_service.get_risk_indicators(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )


@router.get(
    "/{organization_id}/businesspulse/discrepancy/risk-indicators/definitions",
    response_model=RiskIndicatorDefinitionsResponse,
)
def get_risk_indicator_definitions(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    discrepancy_service: DiscrepancyIntelligenceService = Depends(
        lambda db=Depends(get_session): DiscrepancyIntelligenceService(db)
    ),
) -> RiskIndicatorDefinitionsResponse:
    """Get definitions and metadata for all risk indicators."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.risk.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access risk indicator definitions",
        )

    return discrepancy_service.get_risk_indicator_definitions(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
    )
