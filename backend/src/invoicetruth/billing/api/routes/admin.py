"""Billing Admin API Routes.

P19-041 — AdminControl Billing Administration Workspace.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.domain.models import (
    BillingAccount,
    Invoice,
    PaymentAttempt,
    Plan,
    Price,
    Subscription,
    SubscriptionHistory,
)
from invoicetruth.billing.service.addon_service import AddonService
from invoicetruth.billing.service.adjustment_service import AdjustmentService
from invoicetruth.billing.service.coupon_service import CouponService
from invoicetruth.billing.service.discount_service import DiscountService
from invoicetruth.billing.service.invoice_service import InvoiceService
from invoicetruth.billing.service.payment_service import PaymentService
from invoicetruth.billing.service.revenue_analytics_service import RevenueAnalyticsService
from invoicetruth.billing.service.subscription_service import SubscriptionService
from invoicetruth.billing.service.tax_service import TaxService
from invoicetruth.billing.service.usage_metering_service import UsageMeteringService
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import Organization
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin/billing", tags=["admin-billing"])


# =============================================================================
# SCHEMAS
# =============================================================================


class AdminDashboardResponse(BaseModel):
    total_organizations: int
    active_subscriptions: int
    trial_subscriptions: int
    past_due_subscriptions: int
    cancelled_subscriptions: int
    total_mrr: str
    total_arr: str
    new_mrr: str
    expansion_mrr: str
    contraction_mrr: str
    churned_mrr: str
    gross_revenue: str
    net_revenue: str
    refunded_revenue: str
    outstanding_receivables: str
    overdue_receivables: str
    active_users: int
    invoice_volume: int
    payment_success_rate: float
    average_revenue_per_user: str
    churn_rate: float


class SubscriptionAdminResponse(BaseModel):
    id: UUID
    organization_id: UUID
    organization_name: str
    plan_id: UUID
    plan_name: str
    price_id: UUID
    status: str
    current_period_start: str
    current_period_end: str
    trial_end: str | None
    cancel_at_period_end: bool
    cancelled_at: str | None
    quantity: int
    billing_account_id: UUID
    created_at: str
    updated_at: str


class InvoiceAdminResponse(BaseModel):
    id: UUID
    invoice_number: str
    organization_id: UUID
    organization_name: str
    status: str
    issue_date: str
    due_date: str
    total_amount: str
    amount_paid: str
    amount_due: str
    currency: str
    created_at: str


class RevenueAnalyticsResponse(BaseModel):
    period_start: str
    period_end: str
    total_mrr: str
    total_arr: str
    new_mrr: str
    expansion_mrr: str
    contraction_mrr: str
    churned_mrr: str
    net_new_mrr: str
    active_subscriptions: int
    new_subscriptions: int
    churned_subscriptions: int
    churn_rate: float
    net_revenue_retention: float
    gross_revenue: str
    net_revenue: str
    refunded_revenue: str


class SubscriptionAdminDetailResponse(BaseModel):
    subscription: dict
    plan: dict | None
    price: dict | None
    organization: dict | None
    billing_account: dict | None
    invoices: list[dict]
    payments: list[dict]
    history: list[dict]


class CouponAdminResponse(BaseModel):
    id: UUID
    code: str
    name: str
    discount_type: str
    discount_value: str
    duration: str
    max_redemptions: int | None
    redemption_count: int
    is_active: bool
    valid_from: str
    valid_until: str | None
    created_at: str


class UsageAdminResponse(BaseModel):
    organization_id: UUID
    organization_name: str
    metric_name: str
    total_quantity: str
    billable_quantity: str
    overage_units: str
    total_amount: str
    period_start: str
    period_end: str


class BillingAdjustmentAdminResponse(BaseModel):
    id: UUID
    organization_id: UUID
    organization_name: str
    billing_account_id: UUID
    subscription_id: UUID | None
    invoice_id: UUID | None
    adjustment_type: str
    amount: str
    currency: str
    reason: str
    status: str
    created_at: str
    approved_at: str | None
    applied_at: str | None


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_subscription_service(
    db: Session = Depends(get_session),
) -> SubscriptionService:
    return SubscriptionService(db)


def get_invoice_service(
    db: Session = Depends(get_session),
) -> InvoiceService:
    return InvoiceService(db)


def get_payment_service(
    db: Session = Depends(get_session),
) -> PaymentService:
    return PaymentService(db)


def get_revenue_analytics_service(
    db: Session = Depends(get_session),
) -> RevenueAnalyticsService:
    return RevenueAnalyticsService(db)


def get_usage_metering_service(
    db: Session = Depends(get_session),
) -> UsageMeteringService:
    return UsageMeteringService(db)


def get_coupon_service(
    db: Session = Depends(get_session),
) -> CouponService:
    return CouponService(db)


def get_discount_service(
    db: Session = Depends(get_session),
) -> DiscountService:
    return DiscountService(db)


def get_addon_service(
    db: Session = Depends(get_session),
) -> AddonService:
    return AddonService(db)


def get_adjustment_service(
    db: Session = Depends(get_session),
) -> AdjustmentService:
    return AdjustmentService(db)


def get_tax_service(
    db: Session = Depends(get_session),
) -> TaxService:
    return TaxService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# DASHBOARD
# =============================================================================

router = APIRouter(prefix="/api/v1/admin/billing", tags=["admin-billing"])


@router.get("/dashboard", response_model=AdminDashboardResponse)
def get_admin_dashboard(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    payment_service: PaymentService = Depends(get_payment_service),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
) -> AdminDashboardResponse:
    """Get billing administration dashboard."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.dashboard",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access billing admin dashboard",
        )

    # Get latest revenue snapshot
    from sqlalchemy import func, select

    from invoicetruth.billing.domain.models import RevenueSnapshot

    latest_snapshot = db.scalar(
        select(RevenueSnapshot)
        .where(RevenueSnapshot.organization_id.is_(None))
        .order_by(RevenueSnapshot.date.desc())
    )

    # Get subscription counts
    from invoicetruth.billing.domain.models import Subscription

    sub_counts = dict(
        db.execute(
            select(Subscription.status, func.count(Subscription.id)).group_by(Subscription.status)
        ).all()
    )

    # Get invoice counts
    from invoicetruth.billing.domain.models import Invoice

    invoice_stats = dict(
        db.execute(
            select(Invoice.status, func.count(Invoice.id))
            .where(Invoice.issue_date >= date.today() - timedelta(days=30))
            .group_by(Invoice.status)
        ).all()
    )

    return AdminDashboardResponse(
        total_organizations=db.scalar(select(func.count(Organization.id))) or 0,
        active_subscriptions=sub_counts.get("active", 0),
        trial_subscriptions=sub_counts.get("trialing", 0),
        past_due_subscriptions=sub_counts.get("past_due", 0),
        cancelled_subscriptions=sub_counts.get("cancelled", 0),
        total_mrr=str(latest_snapshot.mrr) if latest_snapshot else "0",
        total_arr=str(latest_snapshot.arr) if latest_snapshot else "0",
        new_mrr=str(latest_snapshot.new_mrr) if latest_snapshot else "0",
        expansion_mrr=str(latest_snapshot.expansion_mrr) if latest_snapshot else "0",
        contraction_mrr=str(latest_snapshot.contraction_mrr) if latest_snapshot else "0",
        churned_mrr=str(latest_snapshot.churned_mrr) if latest_snapshot else "0",
        gross_revenue=str(latest_snapshot.gross_revenue) if latest_snapshot else "0",
        net_revenue=str(latest_snapshot.net_revenue) if latest_snapshot else "0",
        refunded_revenue=str(latest_snapshot.refunded_revenue) if latest_snapshot else "0",
        outstanding_receivables=str(latest_snapshot.outstanding_receivables)
        if latest_snapshot
        else "0",
        overdue_receivables=str(latest_snapshot.overdue_receivables) if latest_snapshot else "0",
        active_users=0,  # Would query from user table
        invoice_volume=sum(invoice_stats.values()) if invoice_stats else 0,
        payment_success_rate=0.95,  # Would calculate from payment data
        average_revenue_per_user=str(latest_snapshot.arpa) if latest_snapshot else "0",
        churn_rate=float(latest_snapshot.revenue_churn_rate) if latest_snapshot else 0.0,
    )


# =========================================================================
# SUBSCRIPTION ADMIN
# =========================================================================


@router.get("/subscriptions", response_model=list[SubscriptionAdminResponse])
def list_subscriptions_admin(
    request: Request,
    organization_id: UUID | None = Query(None),
    status: str | None = Query(
        None,
        pattern="^(incomplete|trialing|active|past_due|paused|pending_cancellation|cancelled|expired|suspended)$",
    ),
    plan_id: UUID | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
) -> list[SubscriptionAdminResponse]:
    """List all subscriptions (admin view)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.subscriptions.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read subscriptions",
        )

    from sqlalchemy.orm import joinedload

    from invoicetruth.billing.domain.models import Subscription

    query = select(Subscription).options(
        joinedload(Subscription.plan),
        joinedload(Subscription.organization),
    )

    if organization_id:
        query = query.where(Subscription.organization_id == organization_id)
    elif tenant.organization_id:
        query = query.where(Subscription.organization_id == tenant.organization_id)

    if status:
        query = query.where(Subscription.status == status)
    if plan_id:
        query = query.where(Subscription.plan_id == plan_id)

    query = query.order_by(Subscription.created_at.desc()).limit(limit).offset(offset)

    subscriptions = db.scalars(query).all()

    result = []
    for sub in subscriptions:
        result.append(
            SubscriptionAdminResponse(
                id=sub.id,
                organization_id=sub.organization_id,
                organization_name=sub.organization.name if sub.organization else "Unknown",
                plan_id=sub.plan_id,
                plan_name=sub.plan.name if sub.plan else "Unknown",
                price_id=sub.price_id,
                status=sub.status,
                current_period_start=sub.current_period_start.isoformat(),
                current_period_end=sub.current_period_end.isoformat(),
                trial_end=sub.trial_end.isoformat() if sub.trial_end else None,
                cancel_at_period_end=sub.cancel_at_period_end,
                cancelled_at=sub.cancelled_at.isoformat() if sub.cancelled_at else None,
                quantity=sub.quantity,
                billing_account_id=sub.billing_account_id,
                created_at=sub.created_at.isoformat(),
                updated_at=sub.updated_at.isoformat(),
            )
        )

    return result


@router.get("/subscriptions/{subscription_id}", response_model=SubscriptionAdminDetailResponse)
def get_subscription_admin(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    payment_service: PaymentService = Depends(get_payment_service),
) -> SubscriptionAdminDetailResponse:
    """Get subscription admin details."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.subscriptions.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read subscription details",
        )

    subscription = db.get(Subscription, subscription_id)
    if not subscription:
        raise AppError(
            status=404,
            code="subscription_not_found",
            title="Subscription not found",
            detail="Subscription not found",
        )

    # Get related data
    plan = db.get(Plan, subscription.plan_id)
    price = db.get(Price, subscription.price_id)
    org = db.get(Organization, subscription.organization_id)
    billing_account = db.get(BillingAccount, subscription.billing_account_id)

    invoices = list(
        db.scalars(
            select(Invoice)
            .where(Invoice.subscription_id == subscription_id)
            .order_by(Invoice.created_at.desc())
        ).all()
    )

    payments = list(
        db.scalars(
            select(PaymentAttempt)
            .where(PaymentAttempt.subscription_id == subscription_id)
            .order_by(PaymentAttempt.initiated_at.desc())
        ).all()
    )

    history = list(
        db.scalars(
            select(SubscriptionHistory)
            .where(SubscriptionHistory.subscription_id == subscription_id)
            .order_by(SubscriptionHistory.created_at.desc())
        ).all()
    )

    return SubscriptionAdminDetailResponse(
        subscription={
            "id": str(subscription.id),
            "status": subscription.status,
            "current_period_start": subscription.current_period_start.isoformat(),
            "current_period_end": subscription.current_period_end.isoformat(),
            "trial_start": subscription.trial_start.isoformat()
            if subscription.trial_start
            else None,
            "trial_end": subscription.trial_end.isoformat() if subscription.trial_end else None,
            "trial_used": subscription.trial_used,
            "cancel_at_period_end": subscription.cancel_at_period_end,
            "cancelled_at": subscription.cancelled_at.isoformat()
            if subscription.cancelled_at
            else None,
            "quantity": subscription.quantity,
            "cancellation_reason": subscription.cancellation_reason,
            "paused_at": subscription.paused_at.isoformat() if subscription.paused_at else None,
            "cancel_at": subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        },
        plan={
            "id": str(plan.id),
            "name": plan.name,
            "interval": plan.interval,
            "interval_count": plan.interval_count,
            "trial_days": plan.trial_days,
            "features": plan.features,
            "limits": plan.limits,
        }
        if plan
        else None,
        price={
            "id": str(price.id),
            "amount": str(price.amount),
            "currency": price.currency,
            "billing_interval": price.billing_interval,
            "interval_count": price.interval_count,
            "type": price.type,
            "billing_scheme": price.billing_scheme,
        }
        if price
        else None,
        organization={
            "id": str(org.id),
            "name": org.name,
            "slug": org.slug,
        }
        if org
        else None,
        billing_account={
            "id": str(billing_account.id),
            "legal_name": billing_account.legal_name,
            "status": billing_account.status,
        }
        if billing_account
        else None,
        invoices=[
            {
                "id": str(inv.id),
                "invoice_number": inv.invoice_number,
                "status": inv.status,
                "total_amount": str(inv.total_amount),
                "amount_due": str(inv.amount_due),
                "issue_date": inv.issue_date.isoformat(),
                "due_date": inv.due_date.isoformat(),
            }
            for inv in invoices
        ],
        payments=[
            {
                "id": str(p.id),
                "amount": str(p.amount),
                "currency": p.currency,
                "provider": p.provider,
                "status": p.status,
                "initiated_at": p.initiated_at.isoformat(),
            }
            for p in payments
        ],
        history=[
            {
                "id": str(h.id),
                "action": h.action,
                "from_status": h.from_status,
                "to_status": h.to_status,
                "from_plan_id": str(h.from_plan_id) if h.from_plan_id else None,
                "to_plan_id": str(h.to_plan_id) if h.to_plan_id else None,
                "proration_amount": str(h.proration_amount) if h.proration_amount else None,
                "proration_credit": str(h.proration_credit) if h.proration_credit else None,
                "created_at": h.created_at.isoformat(),
            }
            for h in history
        ],
    )


# =========================================================================
# INVOICE ADMIN
# =========================================================================


@router.get("/invoices", response_model=list[InvoiceAdminResponse])
def list_invoices_admin(
    request: Request,
    organization_id: UUID | None = Query(None),
    status: str | None = Query(
        None, pattern="^(draft|open|paid|partially_paid|void|uncollectible|credit_note)$"
    ),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    invoice_service: InvoiceService = Depends(get_invoice_service),
) -> list[InvoiceAdminResponse]:
    """List all invoices (admin view)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.invoices.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read invoices",
        )

    from sqlalchemy.orm import joinedload

    from invoicetruth.billing.domain.models import Invoice

    query = select(Invoice).options(joinedload(Invoice.organization))

    if organization_id:
        query = query.where(Invoice.organization_id == organization_id)
    elif tenant.organization_id:
        query = query.where(Invoice.organization_id == tenant.organization_id)

    if status:
        query = query.where(Invoice.status == status)
    if start_date:
        query = query.where(Invoice.issue_date >= start_date)
    if end_date:
        query = query.where(Invoice.issue_date <= end_date)

    query = query.order_by(Invoice.created_at.desc()).limit(limit).offset(offset)

    invoices = db.scalars(query).all()

    return [
        InvoiceAdminResponse(
            id=inv.id,
            invoice_number=inv.invoice_number,
            organization_id=inv.organization_id,
            organization_name=inv.organization.name if inv.organization else "Unknown",
            status=inv.status,
            issue_date=inv.issue_date.isoformat(),
            due_date=inv.due_date.isoformat(),
            total_amount=str(inv.total_amount),
            amount_paid=str(inv.amount_paid),
            amount_due=str(inv.amount_due),
            currency=inv.currency,
            created_at=inv.created_at.isoformat(),
        )
        for inv in invoices
    ]


# =========================================================================
# REVENUE ANALYTICS
# =========================================================================


@router.get("/analytics/revenue", response_model=RevenueAnalyticsResponse)
def get_revenue_analytics(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    organization_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    revenue_service: RevenueAnalyticsService = Depends(get_revenue_analytics_service),
) -> RevenueAnalyticsResponse:
    """Get revenue analytics."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.analytics.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read revenue analytics",
        )

    org_id = organization_id or tenant.organization_id

    # Get latest snapshot
    from datetime import date, timedelta

    from sqlalchemy import select

    from invoicetruth.billing.domain.models import RevenueSnapshot

    end_date = date.today()
    start_date = end_date - timedelta(days=days)

    snapshots = list(
        db.scalars(
            select(RevenueSnapshot)
            .where(
                RevenueSnapshot.organization_id == org_id
                if org_id
                else RevenueSnapshot.organization_id.is_(None),
                RevenueSnapshot.date >= start_date,
                RevenueSnapshot.date <= end_date,
            )
            .order_by(RevenueSnapshot.date)
        ).all()
    )

    if not snapshots:
        return RevenueAnalyticsResponse(
            period_start=start_date.isoformat(),
            period_end=end_date.isoformat(),
            total_mrr="0",
            total_arr="0",
            new_mrr="0",
            expansion_mrr="0",
            contraction_mrr="0",
            churned_mrr="0",
            net_new_mrr="0",
            active_subscriptions=0,
            new_subscriptions=0,
            churned_subscriptions=0,
            churn_rate=0.0,
            net_revenue_retention=0.0,
            gross_revenue="0",
            net_revenue="0",
            refunded_revenue="0",
        )

    latest = snapshots[-1]

    return RevenueAnalyticsResponse(
        period_start=start_date.isoformat(),
        period_end=end_date.isoformat(),
        total_mrr=str(latest.mrr),
        total_arr=str(latest.arr),
        new_mrr=str(latest.new_mrr),
        expansion_mrr=str(latest.expansion_mrr),
        contraction_mrr=str(latest.contraction_mrr),
        churned_mrr=str(latest.churned_mrr),
        net_new_mrr=str(
            latest.new_mrr
            + latest.expansion_mrr
            - latest.contraction_mrr
            - latest.churned_mrr
            + latest.reactivation_mrr
        ),
        active_subscriptions=latest.active_subscriptions,
        new_subscriptions=sum(s.new_subscriptions for s in snapshots),
        churned_subscriptions=sum(s.churned_subscriptions for s in snapshots),
        churn_rate=float(latest.revenue_churn_rate) if latest.revenue_churn_rate else 0.0,
        net_revenue_retention=0.0,
        gross_revenue=str(latest.gross_revenue),
        net_revenue=str(latest.net_revenue),
        refunded_revenue=str(latest.refunded_revenue),
    )


# =========================================================================
# COUPON ADMIN
# =========================================================================


@router.get("/coupons", response_model=list[CouponAdminResponse])
def list_coupons_admin(
    request: Request,
    is_active: bool | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    coupon_service: CouponService = Depends(get_coupon_service),
) -> list[CouponAdminResponse]:
    """List all coupons (admin view)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.coupons.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read coupons",
        )

    coupons = coupon_service.list_coupons(
        is_active=is_active,
        limit=limit,
        offset=offset,
    )

    return [
        CouponAdminResponse(
            id=c.id,
            code=c.code,
            name=c.name,
            discount_type=c.discount_type,
            discount_value=str(c.discount_value),
            duration=c.duration,
            max_redemptions=c.max_redemptions,
            redemption_count=c.redemption_count,
            is_active=c.is_active,
            valid_from=c.valid_from.isoformat(),
            valid_until=c.valid_until.isoformat() if c.valid_until else None,
            created_at=c.created_at.isoformat(),
        )
        for c in coupons
    ]


# =========================================================================
# USAGE ADMIN
# =========================================================================


@router.get("/usage", response_model=list[UsageAdminResponse])
def list_usage_admin(
    request: Request,
    organization_id: UUID | None = Query(None),
    metric_name: str | None = Query(None),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    usage_service: UsageMeteringService = Depends(get_usage_metering_service),
) -> list[UsageAdminResponse]:
    """List usage aggregates (admin view)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.usage.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read usage data",
        )

    org_id = organization_id or tenant.organization_id

    aggregates = usage_service.get_usage_aggregates(
        organization_id=org_id,
        metric_name=metric_name,
        period_start=start_date,
        period_end=end_date,
        limit=limit,
        offset=offset,
    )

    from invoicetruth.db.models import Organization

    return [
        UsageAdminResponse(
            organization_id=a.organization_id,
            organization_name=db.get(Organization, a.organization_id).name
            if db.get(Organization, a.organization_id)
            else "Unknown",
            metric_name=a.metric_name,
            total_quantity=str(a.total_quantity),
            billable_quantity=str(a.billable_quantity),
            overage_units=str(a.overage_units),
            total_amount=str(a.total_amount),
            period_start=a.period_start.isoformat(),
            period_end=a.period_end.isoformat(),
        )
        for a in aggregates
    ]


# =========================================================================
# BILLING ADJUSTMENTS ADMIN
# =========================================================================


@router.get("/adjustments", response_model=list[BillingAdjustmentAdminResponse])
def list_adjustments_admin(
    request: Request,
    organization_id: UUID | None = Query(None),
    status: str | None = Query(None, pattern="^(pending|approved|applied|rejected|cancelled)$"),
    adjustment_type: str | None = Query(None, pattern="^(credit|charge|waiver|write_off)$"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    adjustment_service: AdjustmentService = Depends(get_adjustment_service),
) -> list[BillingAdjustmentAdminResponse]:
    """List billing adjustments (admin view)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.adjustments.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read billing adjustments",
        )

    org_id = organization_id or tenant.organization_id

    adjustments = adjustment_service.list_adjustments(
        organization_id=org_id,
        status=status,
        adjustment_type=adjustment_type,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )

    from invoicetruth.db.models import Organization

    return [
        BillingAdjustmentAdminResponse(
            id=adj.id,
            organization_id=adj.organization_id,
            organization_name=db.get(Organization, adj.organization_id).name
            if db.get(Organization, adj.organization_id)
            else "Unknown",
            billing_account_id=adj.billing_account_id,
            subscription_id=adj.subscription_id,
            invoice_id=adj.invoice_id,
            adjustment_type=adj.adjustment_type,
            amount=str(adj.amount),
            currency=adj.currency,
            reason=adj.reason,
            status=adj.status,
            created_at=adj.created_at.isoformat(),
            approved_at=adj.approved_at.isoformat() if adj.approved_at else None,
            applied_at=adj.applied_at.isoformat() if adj.applied_at else None,
        )
        for adj in adjustments
    ]


@router.post("/adjustments/{adjustment_id}/approve", response_model=dict[str, str])
def approve_adjustment(
    adjustment_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    adjustment_service: AdjustmentService = Depends(get_adjustment_service),
) -> dict[str, str]:
    """Approve a billing adjustment."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.adjustments.approve",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot approve billing adjustments",
        )

    adjustment_service.approve_adjustment(adjustment_id, tenant.user_id)
    return {"status": "approved", "adjustment_id": str(adjustment_id)}


@router.post("/adjustments/{adjustment_id}/reject", response_model=dict[str, str])
def reject_adjustment(
    adjustment_id: UUID,
    request: Request,
    reason: str = Query(..., min_length=1, max_length=500),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    adjustment_service: AdjustmentService = Depends(get_adjustment_service),
) -> dict[str, str]:
    """Reject a billing adjustment."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.adjustments.reject",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot reject billing adjustments",
        )

    adjustment_service.reject_adjustment(adjustment_id, tenant.user_id, reason)
    return {"status": "rejected", "adjustment_id": str(adjustment_id)}


@router.post("/adjustments/{adjustment_id}/apply", response_model=dict[str, str])
def apply_adjustment(
    adjustment_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    adjustment_service: AdjustmentService = Depends(get_adjustment_service),
) -> dict[str, str]:
    """Apply an approved adjustment."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.adjustments.apply",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot apply billing adjustments",
        )

    adjustment_service.apply_adjustment(adjustment_id, tenant.user_id)
    return {"status": "applied", "adjustment_id": str(adjustment_id)}


@router.get("/adjustments/stats", response_model=dict[str, Any])
def get_adjustment_stats(
    request: Request,
    organization_id: UUID | None = Query(None),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    adjustment_service: AdjustmentService = Depends(get_adjustment_service),
) -> dict[str, Any]:
    """Get adjustment statistics."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.admin.adjustments.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read adjustment stats",
        )

    org_id = organization_id or tenant.organization_id

    return adjustment_service.get_adjustment_stats(
        organization_id=org_id,
        start_date=start_date,
        end_date=end_date,
    )


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)
