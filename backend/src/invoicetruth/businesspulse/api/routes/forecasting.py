"""BusinessPulse Forecasting API Routes.

P15-030 to P15-035 — Forecasting & AI-Assisted Intelligence.

REST API for forecasting readiness, cash flow forecasting, receivables/payables
forecasting, supplier forecasting, AI-powered insights, and executive summaries.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.businesspulse.service.forecasting import ForecastingReadinessService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/organizations", tags=["businesspulse-forecasting"])


# =============================================================================
# SCHEMAS
# =============================================================================


class ReadinessReport(BaseModel):
    metric_code: str
    total_periods: int
    periods_with_data: int
    completeness_pct: float
    missing_periods: int
    outliers_count: int
    seasonality_detected: bool
    trend_stability: str
    min_periods_for_forecast: int
    recommended_model_types: list[str]
    readiness_score: float


class ReadinessAssessmentResponse(BaseModel):
    organization_id: UUID
    assessment_date: datetime
    lookback_months: int
    currency: str
    overall_readiness_score: float
    metrics_ready_for_forecasting: int
    total_metrics_assessed: int
    metric_reports: list[ReadinessReport]
    recommendations: list[str]
    as_of: datetime


class HistoricalDataSummaryResponse(BaseModel):
    organization_id: UUID
    lookback_months: int
    currency: str
    metrics: dict[str, Any]
    as_of: datetime


class ForecastRequest(BaseModel):
    metric_codes: list[str] = Field(..., min_length=1)
    lookback_months: int = Field(24, ge=6, le=60)
    currency: str = Field("USD", pattern="^[A-Z]{3}$")


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_forecasting_service(
    db: Session = Depends(get_session),
) -> ForecastingReadinessService:
    return ForecastingReadinessService(db)


# =============================================================================
# P15-030 — HISTORICAL DATA PREPARATION & FORECASTING READINESS
# =============================================================================


@router.post(
    "/{organization_id}/businesspulse/forecasting/readiness",
    response_model=ReadinessAssessmentResponse,
)
def assess_forecasting_readiness(
    organization_id: UUID,
    request: Request,
    payload: ForecastRequest,
    db: Session = Depends(get_session),
    forecasting_service: ForecastingReadinessService = Depends(
        lambda db=Depends(get_session): ForecastingReadinessService(db)
    ),
) -> ReadinessAssessmentResponse:
    """Assess whether historical data supports forecasting for given metrics."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.forecast.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access forecasting readiness",
        )

    return forecasting_service.assess_forecasting_readiness(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        metric_codes=payload.metric_codes,
        lookback_months=payload.lookback_months,
        currency=payload.currency,
    )


@router.get(
    "/{organization_id}/businesspulse/forecasting/historical-data",
    response_model=HistoricalDataSummaryResponse,
)
def get_historical_data_summary(
    organization_id: UUID,
    request: Request,
    metric_codes: list[str] = Query(...),
    lookback_months: int = Query(24, ge=6, le=60),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    forecasting_service: ForecastingReadinessService = Depends(
        lambda db=Depends(get_session): ForecastingReadinessService(db)
    ),
) -> HistoricalDataSummaryResponse:
    """Get summary of available historical data for metrics."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.forecast.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access historical data summary",
        )

    return forecasting_service.get_historical_data_summary(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        metric_codes=metric_codes,
        lookback_months=lookback_months,
        currency=currency,
    )
