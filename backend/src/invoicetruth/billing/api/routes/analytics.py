"""Billing Analytics API Routes.

P19-042 — Revenue Analytics & Subscription Intelligence.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.service.revenue_analytics_service import RevenueAnalyticsService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing/analytics", tags=["billing-analytics"])


# =============================================================================
# SCHEMAS
# =============================================================================


class RevenueSnapshotResponse(BaseModel):
    id: UUID
    organization_id: UUID | None
    date: str
    snapshot_type: str
    mrr: str
    arr: str
    new_mrr: str
    expansion_mrr: str
    contraction_mrr: str
    churned_mrr: str
    reactivation_mrr: str
    proration_mrr: str
    active_subscriptions: int
    trialing_subscriptions: int
    past_due_subscriptions: int
    paused_subscriptions: int
    pending_cancellation_subscriptions: int
    cancelled_subscriptions: int
    expired_subscriptions: int
    new_subscriptions: int
    churned_subscriptions: int
    reactivated_subscriptions: int
    upgraded_subscriptions: int
    downgraded_subscriptions: int
    gross_revenue: str
    net_revenue: str
    refunded_revenue: str
    recognized_revenue: str
    deferred_revenue: str
    usage_revenue: str
    overage_revenue: str
    subscription_revenue: str
    arpu: str | None
    arpa: str | None
    ltv_estimate: str | None
    logo_churn_rate: str | None
    revenue_churn_rate: str | None
    net_revenue_retention: str | None
    gross_revenue_retention: str | None
    payment_recovery_rate: str | None
    recovered_mrr: str
    outstanding_receivables: str
    overdue_receivables: str
    created_at: str


class MRRMovementResponse(BaseModel):
    id: UUID
    organization_id: UUID
    subscription_id: UUID
    date: str
    movement_type: str
    amount: str
    mrr_before: str
    mrr_after: str
    metadata: dict[str, Any] | None
    created_at: str


class ChurnEventResponse(BaseModel):
    id: UUID
    organization_id: UUID
    subscription_id: UUID
    churn_date: str
    churn_type: str
    mrr_lost: str
    reason: str | None
    feedback: str | None
    win_back_attempted: bool
    win_back_successful: bool | None
    created_at: str


class RevenueWaterfallResponse(BaseModel):
    starting_mrr: str
    new_business: str
    expansion: str
    contraction: str
    churn: str
    reactivation: str
    proration: str
    ending_mrr: str


class ChurnAnalysisResponse(BaseModel):
    period: dict[str, str]
    total_churned: int
    by_type: dict[str, dict[str, Any]]
    by_reason: dict[str, dict[str, Any]]
    total_mrr_lost: str
    average_mrr_lost: str


class LTVEstimateResponse(BaseModel):
    ltv_estimate: str
    avg_arpu: str
    avg_churn_rate: str


class RevenueExportResponse(BaseModel):
    period: dict[str, str]
    snapshots: list[dict[str, Any]]


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_revenue_analytics_service(
    db: Session = Depends(get_session),
) -> RevenueAnalyticsService:
    return RevenueAnalyticsService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# REVENUE SNAPSHOTS
# =========================================================================

router = APIRouter(prefix="/api/v1/billing/analytics", tags=["billing-analytics"])


@router.get("/snapshots", response_model=list[RevenueSnapshotResponse])
def list_revenue_snapshots(
    request: Request,
    organization_id: UUID | None = Query(None),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    snapshot_type: str = Query("daily", pattern="^(daily|weekly|monthly)$"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> list[RevenueSnapshotResponse]:
    """List revenue snapshots."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.analytics.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read revenue analytics",
        )

    org_id = organization_id or tenant.organization_id

    from sqlalchemy import select

    from invoicetruth.billing.domain.models import RevenueSnapshot

    query = select(RevenueSnapshot).where(RevenueSnapshot.snapshot_type == snapshot_type)

    if org_id:
        query = query.where(RevenueSnapshot.organization_id == org_id)
    else:
        query = query.where(RevenueSnapshot.organization_id.is_(None))

    if start_date:
        query = query.where(RevenueSnapshot.date >= start_date)
    if end_date:
        query = query.where(RevenueSnapshot.date <= end_date)

    query = query.order_by(RevenueSnapshot.date.desc()).limit(limit).offset(offset)
    snapshots = list(db.scalars(query).all())

    return [
        RevenueSnapshotResponse(
            id=s.id,
            organization_id=s.organization_id,
            date=s.date.isoformat(),
            snapshot_type=s.snapshot_type,
            mrr=str(s.mrr),
            arr=str(s.arr),
            new_mrr=str(s.new_mrr),
            expansion_mrr=str(s.expansion_mrr),
            contraction_mrr=str(s.contraction_mrr),
            churned_mrr=str(s.churned_mrr),
            reactivation_mrr=str(s.reactivation_mrr),
            proration_mrr=str(s.proration_mrr),
            active_subscriptions=s.active_subscriptions,
            trialing_subscriptions=s.trialing_subscriptions,
            past_due_subscriptions=s.past_due_subscriptions,
            paused_subscriptions=s.paused_subscriptions,
            pending_cancellation_subscriptions=s.pending_cancellation_subscriptions,
            cancelled_subscriptions=s.cancelled_subscriptions,
            expired_subscriptions=s.expired_subscriptions,
            new_subscriptions=s.new_subscriptions,
            churned_subscriptions=s.churned_subscriptions,
            reactivated_subscriptions=s.reactivated_subscriptions,
            upgraded_subscriptions=s.upgraded_subscriptions,
            downgraded_subscriptions=s.downgraded_subscriptions,
            gross_revenue=str(s.gross_revenue),
            net_revenue=str(s.net_revenue),
            refunded_revenue=str(s.refunded_revenue),
            recognized_revenue=str(s.recognized_revenue),
            deferred_revenue=str(s.deferred_revenue),
            usage_revenue=str(s.usage_revenue),
            overage_revenue=str(s.overage_revenue),
            subscription_revenue=str(s.subscription_revenue),
            arpu=str(s.arpu) if s.arpu else None,
            arpa=str(s.arpa) if s.arpa else None,
            ltv_estimate=str(s.ltv_estimate) if s.ltv_estimate else None,
            logo_churn_rate=str(s.logo_churn_rate) if s.logo_churn_rate else None,
            revenue_churn_rate=str(s.revenue_churn_rate) if s.revenue_churn_rate else None,
            net_revenue_retention=str(s.net_revenue_retention) if s.net_revenue_retention else None,
            gross_revenue_retention=str(s.gross_revenue_retention)
            if s.gross_revenue_retention
            else None,
            payment_recovery_rate=str(s.payment_recovery_rate) if s.payment_recovery_rate else None,
            recovered_mrr=str(s.recovered_mrr),
            outstanding_receivables=str(s.outstanding_receivables),
            overdue_receivables=str(s.overdue_receivables),
            created_at=s.created_at.isoformat(),
        )
        for s in snapshots
    ]


@router.post("/snapshots/generate", response_model=RevenueSnapshotResponse)
def generate_snapshot(
    request: Request,
    organization_id: UUID | None = Query(None),
    snapshot_date: date | None = Query(None),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> RevenueSnapshotResponse:
    """Generate a revenue snapshot for a specific date."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.analytics.generate",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot generate revenue snapshots",
        )

    org_id = organization_id or tenant.organization_id
    snapshot_date = snapshot_date or date.today()

    snapshot = revenue_service.generate_daily_snapshot(org_id, snapshot_date)

    return RevenueSnapshotResponse(
        id=snapshot.id,
        organization_id=snapshot.organization_id,
        date=snapshot.date.isoformat(),
        snapshot_type=snapshot.snapshot_type,
        mrr=str(snapshot.mrr),
        arr=str(snapshot.arr),
        new_mrr=str(snapshot.new_mrr),
        expansion_mrr=str(snapshot.expansion_mrr),
        contraction_mrr=str(snapshot.contraction_mrr),
        churned_mrr=str(snapshot.churned_mrr),
        reactivation_mrr=str(snapshot.reactivation_mrr),
        proration_mrr=str(snapshot.proration_mrr),
        active_subscriptions=snapshot.active_subscriptions,
        trialing_subscriptions=snapshot.trialing_subscriptions,
        past_due_subscriptions=snapshot.past_due_subscriptions,
        paused_subscriptions=snapshot.paused_subscriptions,
        pending_cancellation_subscriptions=snapshot.pending_cancellation_subscriptions,
        cancelled_subscriptions=snapshot.cancelled_subscriptions,
        expired_subscriptions=snapshot.expired_subscriptions,
        new_subscriptions=snapshot.new_subscriptions,
        churned_subscriptions=snapshot.churned_subscriptions,
        reactivated_subscriptions=snapshot.reactivated_subscriptions,
        upgraded_subscriptions=snapshot.upgraded_subscriptions,
        downgraded_subscriptions=snapshot.downgraded_subscriptions,
        gross_revenue=str(snapshot.gross_revenue),
        net_revenue=str(snapshot.net_revenue),
        refunded_revenue=str(snapshot.refunded_revenue),
        recognized_revenue=str(snapshot.recognized_revenue),
        deferred_revenue=str(snapshot.deferred_revenue),
        usage_revenue=str(snapshot.usage_revenue),
        overage_revenue=str(snapshot.overage_revenue),
        subscription_revenue=str(snapshot.subscription_revenue),
        arpu=str(snapshot.arpu) if snapshot.arpu else None,
        arpa=str(snapshot.arpa) if snapshot.arpa else None,
        ltv_estimate=str(snapshot.ltv_estimate) if snapshot.ltv_estimate else None,
        logo_churn_rate=str(snapshot.logo_churn_rate) if snapshot.logo_churn_rate else None,
        revenue_churn_rate=str(snapshot.revenue_churn_rate)
        if snapshot.revenue_churn_rate
        else None,
        net_revenue_retention=str(snapshot.net_revenue_retention)
        if snapshot.net_revenue_retention
        else None,
        gross_revenue_retention=str(snapshot.gross_revenue_retention)
        if snapshot.gross_revenue_retention
        else None,
        payment_recovery_rate=str(snapshot.payment_recovery_rate)
        if snapshot.payment_recovery_rate
        else None,
        recovered_mrr=str(snapshot.recovered_mrr),
        outstanding_receivables=str(snapshot.outstanding_receivables),
        overdue_receivables=str(snapshot.overdue_receivables),
        created_at=snapshot.created_at.isoformat(),
    )


@router.post("/snapshots/generate-range", response_model=dict[str, int])
def generate_snapshots_range(
    request: Request,
    start_date: date = Query(...),
    end_date: date = Query(...),
    organization_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> dict[str, int]:
    """Generate snapshots for a date range."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.analytics.generate",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot generate revenue snapshots",
        )

    count = revenue_service.generate_snapshots_for_range(start_date, end_date, organization_id)

    return {"generated": count}


# =========================================================================
# MRR MOVEMENTS
# =========================================================================


@router.get("/mrr/movements", response_model=list[MRRMovementResponse])
def list_mrr_movements(
    request: Request,
    organization_id: UUID | None = Query(None),
    subscription_id: UUID | None = Query(None),
    movement_type: str | None = Query(
        None, pattern="^(new_business|expansion|contraction|churn|reactivation|proration)$"
    ),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> list[MRRMovementResponse]:
    """List MRR movements."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.analytics.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read MRR movements",
        )

    org_id = organization_id or tenant.organization_id

    movements = revenue_service.get_mrr_movements(
        organization_id=org_id,
        subscription_id=subscription_id,
        movement_type=movement_type,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )

    return [
        MRRMovementResponse(
            id=m.id,
            organization_id=m.organization_id,
            subscription_id=m.subscription_id,
            date=m.date.isoformat(),
            movement_type=m.movement_type,
            amount=str(m.amount),
            mrr_before=str(m.mrr_before),
            mrr_after=str(m.mrr_after),
            metadata=m.metadata,
            created_at=m.created_at.isoformat(),
        )
        for m in movements
    ]


@router.get("/mrr/waterfall", response_model=RevenueWaterfallResponse)
def get_mrr_waterfall(
    request: Request,
    organization_id: UUID | None = Query(None),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> RevenueWaterfallResponse:
    """Get MRR waterfall analysis."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.analytics.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read MRR waterfall",
        )

    org_id = organization_id or tenant.organization_id

    waterfall = revenue_service.get_mrr_waterfall(org_id, start_date, end_date)

    return RevenueWaterfallResponse(
        starting_mrr=str(waterfall["starting_mrr"]),
        new_business=str(waterfall["new_business"]),
        expansion=str(waterfall["expansion"]),
        contraction=str(waterfall["contraction"]),
        churn=str(waterfall["churn"]),
        reactivation=str(waterfall["reactivation"]),
        proration=str(waterfall["proration"]),
        ending_mrr=str(waterfall["ending_mrr"]),
    )


# =========================================================================
# CHURN ANALYSIS
# =========================================================================


@router.get("/churn/events", response_model=list[ChurnEventResponse])
def list_churn_events(
    request: Request,
    organization_id: UUID | None = Query(None),
    churn_type: str | None = Query(None, pattern="^(voluntary|involuntary|downgrade|non_renewal)$"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> list[ChurnEventResponse]:
    """List churn events."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.analytics.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read churn events",
        )

    org_id = organization_id or tenant.organization_id

    events = revenue_service.get_churn_events(
        organization_id=org_id,
        churn_type=churn_type,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )

    return [
        ChurnEventResponse(
            id=e.id,
            organization_id=e.organization_id,
            subscription_id=e.subscription_id,
            churn_date=e.churn_date.isoformat(),
            churn_type=e.churn_type,
            mrr_lost=str(e.mrr_lost),
            reason=e.reason,
            feedback=e.feedback,
            win_back_attempted=e.win_back_attempted,
            win_back_successful=e.win_back_successful,
            created_at=e.created_at.isoformat(),
        )
        for e in events
    ]


@router.get("/churn/analysis", response_model=ChurnAnalysisResponse)
def get_churn_analysis(
    request: Request,
    organization_id: UUID | None = Query(None),
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> ChurnAnalysisResponse:
    """Get churn analysis for a period."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.analytics.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read churn analysis",
        )

    org_id = organization_id or tenant.organization_id

    analysis = revenue_service.get_churn_analysis(org_id, start_date, end_date)

    return ChurnAnalysisResponse(
        period=analysis["period"],
        total_churned=analysis["total_churned"],
        by_type=analysis["by_type"],
        by_reason=analysis["by_reason"],
        total_mrr_lost=str(analysis["total_mrr_lost"]),
        average_mrr_lost=str(analysis["average_mrr_lost"]),
    )


# =========================================================================
# COHORT & LTV
# =========================================================================


@router.get("/cohorts", response_model=dict[str, Any])
def get_cohort_analysis(
    request: Request,
    organization_id: UUID | None = Query(None),
    cohort_month: date | None = Query(None),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> dict[str, Any]:
    """Get cohort retention analysis."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.analytics.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read cohort analysis",
        )

    org_id = organization_id or tenant.organization_id
    return revenue_service.get_cohort_analysis(org_id, cohort_month)


@router.get("/ltv/estimate", response_model=LTVEstimateResponse)
def estimate_ltv(
    request: Request,
    organization_id: UUID | None = Query(None),
    plan_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> LTVEstimateResponse:
    """Estimate customer lifetime value."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.analytics.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot estimate LTV",
        )

    org_id = organization_id or tenant.organization_id
    ltv_estimate = revenue_service.estimate_ltv(org_id, plan_id)

    # Get supporting metrics
    from sqlalchemy import func, select

    from invoicetruth.billing.domain.models import RevenueSnapshot

    avg_arpu = db.scalar(
        select(func.avg(RevenueSnapshot.arpu)).where(
            RevenueSnapshot.date >= date.today() - timedelta(days=30)
        )
    ) or Decimal(0)

    avg_churn = db.scalar(
        select(func.avg(RevenueSnapshot.revenue_churn_rate)).where(
            RevenueSnapshot.date >= date.today() - timedelta(days=30)
        )
    ) or Decimal("0.05")

    return LTVEstimateResponse(
        ltv_estimate=str(ltv_estimate),
        avg_arpu=str(avg_arpu),
        avg_churn_rate=str(avg_churn),
    )


# =========================================================================
# EXPORT
# =========================================================================


@router.get("/export", response_model=RevenueExportResponse)
def export_revenue_data(
    request: Request,
    format: str = Query("json", pattern="^(json|csv)$"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    organization_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> RevenueExportResponse:
    """Export revenue data."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.analytics.export",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot export revenue data",
        )

    org_id = organization_id or tenant.organization_id

    if start_date is None:
        start_date = date.today() - timedelta(days=30)
    if end_date is None:
        end_date = date.today()

    export = revenue_service.export_revenue_data(org_id, start_date, end_date, format)

    return RevenueExportResponse(
        period=export["period"],
        snapshots=export["snapshots"],
    )


def get_revenue_analytics_service(
    db: Session = Depends(get_session),
) -> RevenueAnalyticsService:
    return RevenueAnalyticsService(db)
