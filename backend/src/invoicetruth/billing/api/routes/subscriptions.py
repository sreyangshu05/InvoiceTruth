"""Billing Subscriptions API Routes.

P19-011 — Subscription Creation & Activation Engine.
P19-012 — Subscription Lifecycle State Machine.
P19-013 — Free Trial Management Engine.
P19-014 — Subscription Upgrade & Downgrade Engine.
P19-015 — Proration & Mid-Cycle Billing Calculation.
P19-016 — Subscription Cancellation & Reactivation.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.service.subscription_service import SubscriptionService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing", tags=["billing-subscriptions"])


# =============================================================================
# SCHEMAS
# =============================================================================


class SubscriptionResponse(BaseModel):
    id: UUID
    billing_account_id: UUID
    organization_id: UUID
    plan_id: UUID
    price_id: UUID
    price_version: int
    status: str
    current_period_start: str
    current_period_end: str
    trial_start: str | None
    trial_end: str | None
    trial_used: bool
    cancel_at_period_end: bool
    cancelled_at: str | None
    cancellation_reason: str | None
    quantity: int
    cancel_at: str | None
    paused_at: str | None
    metadata: dict[str, Any] | None
    created_at: str
    updated_at: str


class SubscriptionCreateRequest(BaseModel):
    billing_account_id: UUID
    plan_id: UUID
    price_id: UUID
    quantity: int = Field(default=1, ge=1)
    trial_days: int | None = Field(default=None, ge=0)
    metadata: dict[str, Any] | None = None


class SubscriptionActivateRequest(BaseModel):
    payment_attempt_id: UUID | None = None


class SubscriptionUpgradeRequest(BaseModel):
    new_plan_id: UUID
    new_price_id: UUID
    immediate: bool = True


class SubscriptionDowngradeRequest(BaseModel):
    new_plan_id: UUID
    new_price_id: UUID
    immediate: bool = False


class SubscriptionQuantityChangeRequest(BaseModel):
    new_quantity: int = Field(ge=1)


class SubscriptionCancelRequest(BaseModel):
    immediate: bool = False
    reason: str | None = None


class SubscriptionReactivateRequest(BaseModel):
    pass


class SubscriptionPauseRequest(BaseModel):
    reason: str | None = None


class SubscriptionHistoryResponse(BaseModel):
    id: UUID
    subscription_id: UUID
    action: str
    from_status: str | None
    to_status: str | None
    from_plan_id: UUID | None
    to_plan_id: UUID | None
    from_price_id: UUID | None
    to_price_id: UUID | None
    from_quantity: int | None
    to_quantity: int | None
    proration_amount: str | None
    proration_credit: str | None
    reason: str | None
    created_at: str


class SubscriptionDetailResponse(BaseModel):
    subscription: SubscriptionResponse
    plan: dict[str, Any] | None
    price: dict[str, Any] | None
    items: list[dict[str, Any]]


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_subscription_service(
    db: Session = Depends(get_session),
) -> SubscriptionService:
    return SubscriptionService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# SUBSCRIPTION ENDPOINTS
# =============================================================================

router = APIRouter(prefix="/api/v1/billing", tags=["billing-subscriptions"])


@router.post("/subscriptions", response_model=SubscriptionResponse, status_code=201)
def create_subscription(
    request: Request,
    subscription_data: SubscriptionCreateRequest,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Create a new subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create subscriptions",
        )

    subscription = subscription_service.create_subscription(
        billing_account_id=subscription_data.billing_account_id,
        plan_id=subscription_data.plan_id,
        price_id=subscription_data.price_id,
        quantity=subscription_data.quantity,
        trial_days=subscription_data.trial_days,
        metadata=subscription_data.metadata,
        created_by=tenant.user_id,
    )

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.get("/subscriptions", response_model=list[SubscriptionResponse])
def list_subscriptions(
    request: Request,
    billing_account_id: UUID | None = Query(None),
    organization_id: UUID | None = Query(None),
    status: str | None = Query(
        None,
        pattern="^(incomplete|trialing|active|past_due|paused|pending_cancellation|cancelled|expired|suspended)$",
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[SubscriptionResponse]:
    """List subscriptions."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read subscriptions",
        )

    subscriptions = subscription_service.list_subscriptions(
        billing_account_id=billing_account_id,
        organization_id=organization_id or tenant.organization_id,
        status=status,
        limit=limit,
        offset=offset,
    )

    return [
        SubscriptionResponse(
            id=s.id,
            billing_account_id=s.billing_account_id,
            organization_id=s.organization_id,
            plan_id=s.plan_id,
            price_id=s.price_id,
            price_version=s.price_version,
            status=s.status,
            current_period_start=s.current_period_start.isoformat(),
            current_period_end=s.current_period_end.isoformat(),
            trial_start=s.trial_start.isoformat() if s.trial_start else None,
            trial_end=s.trial_end.isoformat() if s.trial_end else None,
            trial_used=s.trial_used,
            cancel_at_period_end=s.cancel_at_period_end,
            cancelled_at=s.cancelled_at.isoformat() if s.cancelled_at else None,
            cancellation_reason=s.cancellation_reason,
            quantity=s.quantity,
            cancel_at=s.cancel_at.isoformat() if s.cancel_at else None,
            paused_at=s.paused_at.isoformat() if s.paused_at else None,
            metadata=s.metadata,
            created_at=s.created_at.isoformat(),
            updated_at=s.updated_at.isoformat(),
        )
        for s in subscriptions
    ]


@router.get("/subscriptions/{subscription_id}", response_model=SubscriptionResponse)
def get_subscription(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Get a subscription by ID."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read subscriptions",
        )

    subscription = subscription_service.get_subscription(subscription_id)
    if not subscription:
        raise AppError(
            status=404,
            code="subscription_not_found",
            title="Subscription not found",
            detail="Subscription not found",
        )

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.get("/subscriptions/{subscription_id}/detail", response_model=SubscriptionDetailResponse)
def get_subscription_detail(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionDetailResponse:
    """Get detailed subscription information."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read subscription details",
        )

    detail = subscription_service.get_subscription_details(subscription_id)
    if not detail:
        raise AppError(
            status=404,
            code="subscription_not_found",
            title="Subscription not found",
            detail="Subscription not found",
        )

    subscription = detail["subscription"]
    plan = detail.get("plan")
    price = detail.get("price")
    items = detail.get("items", [])

    return SubscriptionDetailResponse(
        subscription=SubscriptionResponse(
            id=subscription.id,
            billing_account_id=subscription.billing_account_id,
            organization_id=subscription.organization_id,
            plan_id=subscription.plan_id,
            price_id=subscription.price_id,
            price_version=subscription.price_version,
            status=subscription.status,
            current_period_start=subscription.current_period_start.isoformat(),
            current_period_end=subscription.current_period_end.isoformat(),
            trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
            trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
            trial_used=subscription.trial_used,
            cancel_at_period_end=subscription.cancel_at_period_end,
            cancelled_at=subscription.cancelled_at.isoformat()
            if subscription.cancelled_at
            else None,
            cancellation_reason=subscription.cancellation_reason,
            quantity=subscription.quantity,
            cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
            paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
            metadata=subscription.metadata,
            created_at=subscription.created_at.isoformat(),
            updated_at=subscription.updated_at.isoformat(),
        ),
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
        items=[
            {
                "id": str(item.id),
                "plan_id": str(item.plan_id),
                "price_id": str(item.price_id),
                "price_version": item.price_version,
                "quantity": item.quantity,
                "status": item.status,
                "current_period_start": item.current_period_start.isoformat(),
                "current_period_end": item.current_period_end.isoformat(),
            }
            for item in items
        ],
    )


@router.post("/subscriptions/{subscription_id}/activate", response_model=SubscriptionResponse)
def activate_subscription(
    subscription_id: UUID,
    request: Request,
    activation_data: SubscriptionActivateRequest,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Activate a subscription after successful payment."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot activate subscriptions",
        )

    subscription = subscription_service.activate_subscription(
        subscription_id=subscription_id,
        payment_attempt_id=activation_data.payment_attempt_id,
    )

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.post("/subscriptions/{subscription_id}/trial/start", response_model=SubscriptionResponse)
def start_trial(
    subscription_id: UUID,
    request: Request,
    trial_days: int | None = Query(None, ge=1),
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Start a trial for an incomplete subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot start trial",
        )

    subscription = subscription_service.start_trial(subscription_id, trial_days)

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat(),
        trial_end=subscription.trial_end.isoformat(),
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.post("/subscriptions/{subscription_id}/trial/convert", response_model=SubscriptionResponse)
def convert_trial(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Convert trial to active subscription after payment."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot convert trial",
        )

    subscription = subscription_service.convert_trial(subscription_id)

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.post("/subscriptions/{subscription_id}/upgrade", response_model=SubscriptionResponse)
def upgrade_subscription(
    subscription_id: UUID,
    request: Request,
    upgrade_data: SubscriptionUpgradeRequest,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Upgrade subscription to a higher plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot upgrade subscription",
        )

    subscription = subscription_service.upgrade_subscription(
        subscription_id=subscription_id,
        new_plan_id=upgrade_data.new_plan_id,
        new_price_id=upgrade_data.new_price_id,
        immediate=upgrade_data.immediate,
        created_by=tenant.user_id,
    )

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.post("/subscriptions/{subscription_id}/downgrade", response_model=SubscriptionResponse)
def downgrade_subscription(
    subscription_id: UUID,
    request: Request,
    downgrade_data: SubscriptionDowngradeRequest,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Downgrade subscription to a lower plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot downgrade subscription",
        )

    subscription = subscription_service.downgrade_subscription(
        subscription_id=subscription_id,
        new_plan_id=downgrade_data.new_plan_id,
        new_price_id=downgrade_data.new_price_id,
        immediate=downgrade_data.immediate,
        created_by=tenant.user_id,
    )

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.post("/subscriptions/{subscription_id}/quantity", response_model=SubscriptionResponse)
def change_quantity(
    subscription_id: UUID,
    request: Request,
    quantity_data: SubscriptionQuantityChangeRequest,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Change subscription quantity (seats)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot change subscription quantity",
        )

    subscription = subscription_service.change_quantity(
        subscription_id=subscription_id,
        new_quantity=quantity_data.new_quantity,
        created_by=tenant.user_id,
    )

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.post("/subscriptions/{subscription_id}/cancel", response_model=SubscriptionResponse)
def cancel_subscription(
    subscription_id: UUID,
    request: Request,
    cancel_data: SubscriptionCancelRequest,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Cancel a subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot cancel subscription",
        )

    subscription = subscription_service.cancel_subscription(
        subscription_id=subscription_id,
        immediate=cancel_data.immediate,
        reason=cancel_data.reason,
        created_by=tenant.user_id,
    )

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.post("/subscriptions/{subscription_id}/reactivate", response_model=SubscriptionResponse)
def reactivate_subscription(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Reactivate a cancelled or expired subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot reactivate subscription",
        )

    subscription = subscription_service.reactivate_subscription(
        subscription_id=subscription_id,
        created_by=tenant.user_id,
    )

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.post("/subscriptions/{subscription_id}/pause", response_model=SubscriptionResponse)
def pause_subscription(
    subscription_id: UUID,
    request: Request,
    pause_data: SubscriptionPauseRequest,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Pause a subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot pause subscription",
        )

    subscription = subscription_service.pause_subscription(
        subscription_id=subscription_id,
        reason=pause_data.reason,
    )

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.post("/subscriptions/{subscription_id}/resume", response_model=SubscriptionResponse)
def resume_subscription(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionResponse:
    """Resume a paused subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot resume subscription",
        )

    subscription = subscription_service.resume_subscription(subscription_id)

    return SubscriptionResponse(
        id=subscription.id,
        billing_account_id=subscription.billing_account_id,
        organization_id=subscription.organization_id,
        plan_id=subscription.plan_id,
        price_id=subscription.price_id,
        price_version=subscription.price_version,
        status=subscription.status,
        current_period_start=subscription.current_period_start.isoformat(),
        current_period_end=subscription.current_period_end.isoformat(),
        trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
        trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
        trial_used=subscription.trial_used,
        cancel_at_period_end=subscription.cancel_at_period_end,
        cancelled_at=subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        cancellation_reason=subscription.cancellation_reason,
        quantity=subscription.quantity,
        cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
        paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
        metadata=subscription.metadata,
        created_at=subscription.created_at.isoformat(),
        updated_at=subscription.updated_at.isoformat(),
    )


@router.get(
    "/subscriptions/{subscription_id}/history", response_model=list[SubscriptionHistoryResponse]
)
def get_subscription_history(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[SubscriptionHistoryResponse]:
    """Get subscription history."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read subscription history",
        )

    history = subscription_service.get_subscription_history(subscription_id)
    return [
        SubscriptionHistoryResponse(
            id=h.id,
            subscription_id=h.subscription_id,
            action=h.action,
            from_status=h.from_status,
            to_status=h.to_status,
            from_plan_id=h.from_plan_id,
            to_plan_id=h.to_plan_id,
            from_price_id=h.from_price_id,
            to_price_id=h.to_price_id,
            from_quantity=h.from_quantity,
            to_quantity=h.to_quantity,
            proration_amount=str(h.proration_amount) if h.proration_amount else None,
            proration_credit=str(h.proration_credit) if h.proration_credit else None,
            reason=h.reason,
            created_at=h.created_at.isoformat(),
        )
        for h in history
    ]


@router.get("/subscriptions/{subscription_id}/details", response_model=SubscriptionDetailResponse)
def get_subscription_details(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    subscription_service: SubscriptionService = Depends(get_subscription_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> SubscriptionDetailResponse:
    """Get detailed subscription information."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read subscription details",
        )

    detail = subscription_service.get_subscription_details(subscription_id)
    if not detail:
        raise AppError(
            status=404,
            code="subscription_not_found",
            title="Subscription not found",
            detail="Subscription not found",
        )

    subscription = detail["subscription"]
    plan = detail.get("plan")
    price = detail.get("price")
    items = detail.get("items", [])

    return SubscriptionDetailResponse(
        subscription=SubscriptionResponse(
            id=subscription.id,
            billing_account_id=subscription.billing_account_id,
            organization_id=subscription.organization_id,
            plan_id=subscription.plan_id,
            price_id=subscription.price_id,
            price_version=subscription.price_version,
            status=subscription.status,
            current_period_start=subscription.current_period_start.isoformat(),
            current_period_end=subscription.current_period_end.isoformat(),
            trial_start=subscription.trial_start.isoformat() if subscription.trial_start else None,
            trial_end=subscription.trial_end.isoformat() if subscription.trial_end else None,
            trial_used=subscription.trial_used,
            cancel_at_period_end=subscription.cancel_at_period_end,
            cancelled_at=subscription.cancelled_at.isoformat()
            if subscription.cancelled_at
            else None,
            cancellation_reason=subscription.cancellation_reason,
            quantity=subscription.quantity,
            cancel_at=subscription.cancel_at.isoformat() if subscription.cancel_at else None,
            paused_at=subscription.paused_at.isoformat() if subscription.paused_at else None,
            metadata=subscription.metadata,
            created_at=subscription.created_at.isoformat(),
            updated_at=subscription.updated_at.isoformat(),
        ),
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
        items=[
            {
                "id": str(item.id),
                "plan_id": str(item.plan_id),
                "price_id": str(item.price_id),
                "price_version": item.price_version,
                "quantity": item.quantity,
                "status": item.status,
                "current_period_start": item.current_period_start.isoformat(),
                "current_period_end": item.current_period_end.isoformat(),
            }
            for item in items
        ],
    )


def get_subscription_service(
    db: Session = Depends(get_session),
) -> SubscriptionService:
    return SubscriptionService(db)
