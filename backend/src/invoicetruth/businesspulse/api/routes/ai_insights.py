"""BusinessPulse AI Insights API Routes.

P15-034 — AI-Powered Business Insights & Natural Language Analytics
P15-035 — Automated Executive Summary & Business Intelligence Narratives

REST API for natural language queries, AI-generated insights, and executive summaries.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.businesspulse.service.ai_insights import AIInsightsService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/organizations", tags=["businesspulse-ai"])


# =============================================================================
# SCHEMAS
# =============================================================================


class NaturalLanguageQueryRequest(BaseModel):
    query_text: str = Field(..., min_length=1, max_length=1000)
    max_results: int = Field(50, ge=1, le=500)


class NaturalLanguageQueryResponse(BaseModel):
    query_id: UUID
    query_text: str
    generated_sql: str
    executed_sql: str
    result_summary: dict[str, Any]
    evidence: dict[str, Any]
    status: str
    as_of: datetime


class InsightGenerationRequest(BaseModel):
    period_start: date = Field()
    period_end: date = Field()
    currency: str = Field("USD", pattern="^[A-Z]{3}$")
    insight_types: list[str] | None = Field(
        default=None,
        description="Types: trend, anomaly, correlation, recommendation, summary, risk_alert",
    )


class InsightResponse(BaseModel):
    insight_id: UUID
    type: str
    title: str
    narrative: str
    confidence_score: float
    supporting_metrics: list[dict[str, Any]] | None
    evidence_records: list[dict[str, Any]] | None
    status: str


class InsightsGenerationResponse(BaseModel):
    period: dict[str, str]
    currency: str
    insights_generated: int
    insights: list[InsightResponse]
    as_of: datetime


class ExecutiveSummaryRequest(BaseModel):
    period_start: date = Field()
    period_end: date = Field()
    currency: str = Field("USD", pattern="^[A-Z]{3}$")


class ExecutiveSummaryResponse(BaseModel):
    period: dict[str, str]
    currency: str
    narrative_sections: list[dict[str, Any]]
    key_metrics: dict[str, str]
    as_of: datetime


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_ai_insights_service(
    db: Session = Depends(get_session),
) -> AIInsightsService:
    return AIInsightsService(db)


# =============================================================================
# P15-034 — AI-POWERED BUSINESS INSIGHTS & NATURAL LANGUAGE ANALYTICS
# =============================================================================


@router.post(
    "/{organization_id}/businesspulse/ai/query",
    response_model=NaturalLanguageQueryResponse,
)
def execute_natural_language_query(
    organization_id: UUID,
    request: Request,
    payload: NaturalLanguageQueryRequest,
    db: Session = Depends(get_session),
    ai_service: AIInsightsService = Depends(lambda db=Depends(get_session): AIInsightsService(db)),
) -> NaturalLanguageQueryResponse:
    """Execute a natural language query against InvoiceTruth data."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.insight.query",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot execute AI queries",
        )

    return ai_service.execute_natural_language_query(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        query_text=payload.query_text,
        max_results=payload.max_results,
    )


@router.post(
    "/{organization_id}/businesspulse/ai/insights",
    response_model=InsightsGenerationResponse,
)
def generate_business_insights(
    organization_id: UUID,
    request: Request,
    payload: InsightGenerationRequest,
    db: Session = Depends(get_session),
    ai_service: AIInsightsService = Depends(lambda db=Depends(get_session): AIInsightsService(db)),
) -> InsightsGenerationResponse:
    """Generate AI-powered business insights for a period."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.insight.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot generate AI insights",
        )

    return ai_service.generate_business_insights(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=payload.period_start,
        period_end=payload.period_end,
        currency=payload.currency,
        insight_types=payload.insight_types,
    )


# =============================================================================
# P15-035 — AUTOMATED EXECUTIVE SUMMARY & BUSINESS INTELLIGENCE NARRATIVES
# =============================================================================


@router.post(
    "/{organization_id}/businesspulse/ai/executive-summary",
    response_model=ExecutiveSummaryResponse,
)
def generate_executive_summary(
    organization_id: UUID,
    request: Request,
    payload: ExecutiveSummaryRequest,
    db: Session = Depends(get_session),
    ai_service: AIInsightsService = Depends(lambda db=Depends(get_session): AIInsightsService(db)),
) -> ExecutiveSummaryResponse:
    """Generate automated executive summary with business intelligence narratives."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.insight.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot generate executive summary",
        )

    return ai_service.generate_executive_summary(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=payload.period_start,
        period_end=payload.period_end,
        currency=payload.currency,
    )


# =============================================================================
# INSIGHT QUERY HISTORY
# =============================================================================


class InsightQueryHistoryResponse(BaseModel):
    queries: list[dict[str, Any]]
    total: int


@router.get(
    "/{organization_id}/businesspulse/ai/queries",
    response_model=InsightQueryHistoryResponse,
)
def get_insight_query_history(
    organization_id: UUID,
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    ai_service: AIInsightsService = Depends(lambda db=Depends(get_session): AIInsightsService(db)),
) -> InsightQueryHistoryResponse:
    """Get natural language query history for the organization."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.insight.query",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access query history",
        )

    # This would query the InsightQuery table
    # For now return empty structure
    return InsightQueryHistoryResponse(queries=[], total=0)


@router.get(
    "/{organization_id}/businesspulse/ai/insights",
    response_model=InsightsGenerationResponse,
)
def list_insights(
    organization_id: UUID,
    request: Request,
    period_start: date | None = Query(None),
    period_end: date | None = Query(None),
    insight_type: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    ai_service: AIInsightsService = Depends(lambda db=Depends(get_session): AIInsightsService(db)),
) -> InsightsGenerationResponse:
    """List generated insights for the organization."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.insight.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot list insights",
        )

    # This would query the BusinessInsight table
    # For now return empty structure
    return InsightsGenerationResponse(
        period={
            "start": period_start.isoformat() if period_start else "",
            "end": period_end.isoformat() if period_end else "",
        },
        currency="USD",
        insights_generated=0,
        insights=[],
        as_of=datetime.now(UTC).isoformat(),
    )
