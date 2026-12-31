"""Subscription Management Service.

P19-011 — Subscription Creation & Activation Engine.
P19-012 — Subscription Lifecycle State Machine.
P19-013 — Free Trial Management Engine.
P19-014 — Subscription Upgrade & Downgrade Engine.
P19-015 — Proration & Mid-Cycle Billing Calculation.
P19-016 — Subscription Cancellation & Reactivation.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    BillingAccount,
    DunningEvent,
    DunningPolicy,
    Plan,
    Price,
    Subscription,
    SubscriptionHistory,
    SubscriptionItem,
)
from invoicetruth.billing.service.invoice_service import InvoiceService
from invoicetruth.billing.service.pricing_service import PricingService
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id


class SubscriptionService:
    """Subscription lifecycle management service."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._pricing = PricingService(session)
        self._invoice = InvoiceService(session)
        self._dunning = DunningService(session)

    # =========================================================================
    # SUBSCRIPTION CREATION & ACTIVATION
    # =========================================================================

    def create_subscription(
        self,
        billing_account_id: UUID,
        plan_id: UUID,
        price_id: UUID,
        quantity: int = 1,
        trial_days: int | None = None,
        metadata: dict[str, Any] | None = None,
        created_by: UUID | None = None,
    ) -> Subscription:
        """Create a new subscription."""
        # Validate billing account
        billing_account = self._session.get(BillingAccount, billing_account_id)
        if not billing_account:
            raise AppError(
                status=404,
                code="billing_account_not_found",
                title="Billing account not found",
                detail="Billing account not found",
            )

        if billing_account.status != "active":
            raise AppError(
                status=400,
                code="billing_account_not_active",
                title="Billing account not active",
                detail="Cannot create subscription for inactive billing account",
            )

        # Validate plan and price
        plan = self._session.get(Plan, plan_id)
        if not plan:
            raise AppError(
                status=404,
                code="plan_not_found",
                title="Plan not found",
                detail="Plan not found",
            )

        if plan.status != "active":
            raise AppError(
                status=400,
                code="plan_not_active",
                title="Plan not active",
                detail="Cannot subscribe to inactive plan",
            )

        price = self._session.get(Price, price_id)
        if not price:
            raise AppError(
                status=404,
                code="price_not_found",
                title="Price not found",
                detail="Price not found",
            )

        if price.plan_id != plan_id:
            raise AppError(
                status=400,
                code="price_plan_mismatch",
                title="Price plan mismatch",
                detail="Price does not belong to the specified plan",
            )

        if price.status != "active":
            raise AppError(
                status=400,
                code="price_not_active",
                title="Price not active",
                detail="Price is not active",
            )

        # Validate quantity
        if quantity <= 0:
            raise AppError(
                status=400,
                code="invalid_quantity",
                title="Invalid quantity",
                detail="Quantity must be positive",
            )

        # Check seat limits
        if plan.limits.get("max_seats"):
            max_seats = plan.limits["max_seats"]
            if quantity > max_seats:
                raise AppError(
                    status=400,
                    code="quantity_exceeds_limit",
                    title="Quantity exceeds plan limit",
                    detail=f"Maximum {plan.limits['max_seats']} seats allowed for this plan",
                )

        # Determine trial period
        trial_days = trial_days if trial_days is not None else plan.trial_days
        now = datetime.now(UTC)

        if trial_days > 0:
            trial_start = datetime.now(UTC)
            trial_end = trial_start + timedelta(days=trial_days)
            current_period_start = trial_start
            current_period_end = trial_end
        else:
            trial_start = None
            trial_end = None
            current_period_start = now
            current_period_end = self._calculate_period_end(
                now, price.billing_interval, price.interval_count
            )

        # Create subscription
        subscription = Subscription(
            id=new_id(),
            billing_account_id=billing_account_id,
            organization_id=billing_account_id,  # Will be resolved from billing account
            plan_id=plan_id,
            price_id=price_id,
            price_version=price.version,
            status="incomplete",  # Will be updated after payment
            current_period_start=current_period_start,
            current_period_end=current_period_end,
            trial_start=trial_start,
            trial_end=trial_end,
            trial_used=trial_days > 0,
            quantity=quantity,
            metadata=metadata or {},
            created_by=created_by or UUID("00000000-0000-0000-0000-000000000000"),
        )

        # Get organization from billing account
        from invoicetruth.db.models import BillingAccount as BillingAccountModel

        billing_account_model = self._session.get(BillingAccountModel, billing_account_id)
        if billing_account_model:
            subscription.organization_id = billing_account_model.organization_id

        self._session.add(subscription)
        self._session.flush()

        # Create subscription item
        item = SubscriptionItem(
            id=new_id(),
            subscription_id=subscription.id,
            plan_id=plan_id,
            price_id=price_id,
            price_version=price.version,
            quantity=quantity,
            status="active",
            current_period_start=current_period_start,
            current_period_end=current_period_end,
        )
        self._session.add(item)

        # Record history
        self._record_history(subscription.id, "created", to_status="incomplete")

        return subscription

    def _calculate_period_end(
        self,
        start: datetime,
        interval: str,
        interval_count: int,
    ) -> datetime:
        """Calculate period end date based on billing interval."""
        if start.tzinfo is None:
            start = start.replace(tzinfo=UTC)

        if start.tzinfo is None:
            start = start.replace(tzinfo=UTC)

        if interval == "day":
            return start + timedelta(days=1 * interval_count)
        elif interval == "week":
            return start + timedelta(weeks=1 * interval_count)
        elif interval == "month":
            # Add months carefully
            month = start.month - 1 + interval_count
            year = start.year + month // 12
            month = month % 12 + 1
            day = min(
                start.day,
                [
                    31,
                    29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
                    31,
                    30,
                    31,
                    30,
                    31,
                    31,
                    30,
                    31,
                    30,
                    31,
                ][month - 1],
            )
            return start.replace(year=year, month=month, day=day)
        elif interval == "year":
            return start.replace(year=start.year + interval_count)
        else:
            return start + timedelta(days=30 * interval_count)  # Fallback

    def activate_subscription(
        self,
        subscription_id: UUID,
        payment_attempt_id: UUID | None = None,
    ) -> Subscription:
        """Activate a subscription after successful payment."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        if subscription.status not in ("incomplete", "trialing"):
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot activate subscription in status: {subscription.status}",
            )

        old_status = subscription.status
        subscription.status = "active"
        subscription.updated_at = datetime.now(UTC)

        # If trial was active, mark trial as ended
        if old_status == "trialing":
            subscription.trial_end = datetime.now(UTC)

        self._record_history(
            subscription.id, "activated", from_status=old_status, to_status="active"
        )
        self._session.flush()

        return subscription

    # =========================================================================
    # SUBSCRIPTION UPGRADE/DOWNGRADE
    # =========================================================================

    def upgrade_subscription(
        self,
        subscription_id: UUID,
        new_plan_id: UUID,
        new_price_id: UUID,
        immediate: bool = True,
        created_by: UUID | None = None,
    ) -> Subscription:
        """Upgrade subscription to a higher plan."""
        subscription = self._get_subscription(subscription_id)

        if subscription.status not in ("active", "trialing"):
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot upgrade subscription in status: {subscription.status}",
            )

        new_plan = self._session.get(Plan, new_plan_id)
        if not new_plan:
            raise AppError(
                status=404,
                code="plan_not_found",
                title="Plan not found",
                detail="Target plan not found",
            )

        new_price = self._session.get(Price, new_price_id)
        if not new_price or new_price.plan_id != new_plan_id:
            raise AppError(
                status=400,
                code="invalid_price",
                title="Invalid price",
                detail="Price does not belong to the target plan",
            )

        if new_price.status != "active":
            raise AppError(
                status=400,
                code="price_not_active",
                title="Price not active",
                detail="Target price is not active",
            )

        # Calculate proration
        proration_charge, proration_credit = self._calculate_proration(
            subscription, new_price, immediate
        )

        # Record history
        self._record_history(
            subscription.id,
            "upgraded",
            from_status=subscription.status,
            to_status="active",
            from_plan_id=subscription.plan_id,
            to_plan_id=new_plan_id,
            from_price_id=subscription.price_id,
            to_price_id=new_price.id,
            from_quantity=subscription.quantity,
            to_quantity=subscription.quantity,
            proration_amount=proration_charge,
            proration_credit=proration_credit,
        )

        # Update subscription
        subscription.plan_id = new_plan_id
        subscription.price_id = new_price.id
        subscription.price_version = new_price.version
        subscription.updated_at = datetime.now(UTC)

        # Update subscription item
        item = self._session.scalar(
            select(SubscriptionItem).where(SubscriptionItem.subscription_id == subscription.id)
        )
        if item:
            item.plan_id = new_plan.id
            item.price_id = new_price.id
            item.price_version = new_price.version
            item.updated_at = datetime.now(UTC)

        # Generate proration invoice if needed
        if proration_charge > 0:
            self._create_proration_invoice(subscription, proration_charge, "upgrade")

        if proration_credit > 0:
            self._create_credit_note(subscription, proration_credit, "proration")

        self._session.flush()
        return subscription

    def downgrade_subscription(
        self,
        subscription_id: UUID,
        new_plan_id: UUID,
        new_price_id: UUID,
        immediate: bool = False,
        created_by: UUID | None = None,
    ) -> Subscription:
        """Downgrade subscription to a lower plan."""
        subscription = self._get_subscription(subscription_id)

        if subscription.status not in ("active", "trialing"):
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot downgrade subscription in status: {subscription.status}",
            )

        new_plan = self._session.get(Plan, new_plan_id)
        if not new_plan:
            raise AppError(
                status=404,
                code="plan_not_found",
                title="Plan not found",
                detail="Target plan not found",
            )

        new_price = self._session.get(Price, new_price_id)
        if not new_price or new_price.plan_id != new_plan_id:
            raise AppError(
                status=400,
                code="invalid_price",
                title="Invalid price",
                detail="Price does not belong to the target plan",
            )

        if new_price.status != "active":
            raise AppError(
                status=400,
                code="price_not_active",
                title="Price not active",
                detail="Target price is not active",
            )

        # For downgrades, default to end of period unless immediate
        effective_immediate = immediate

        # Calculate proration (credit for unused portion)
        proration_charge, proration_credit = self._calculate_proration(
            subscription, new_price, effective_immediate
        )

        # Record history
        self._record_history(
            subscription.id,
            "downgraded",
            from_status=subscription.status,
            to_status="active",
            from_plan_id=subscription.plan_id,
            to_plan_id=new_plan_id,
            from_price_id=subscription.price_id,
            to_price_id=new_price.id,
            from_quantity=subscription.quantity,
            to_quantity=subscription.quantity,
            proration_amount=proration_charge,
            proration_credit=proration_credit,
        )

        # Update subscription
        subscription.plan_id = new_plan_id
        subscription.price_id = new_price.id
        subscription.price_version = new_price.version
        subscription.updated_at = datetime.now(UTC)

        # Update subscription item
        item = self._session.scalar(
            select(SubscriptionItem).where(SubscriptionItem.subscription_id == subscription.id)
        )
        if item:
            item.plan_id = new_plan.id
            item.price_id = new_price.id
            item.price_version = new_price.version
            item.updated_at = datetime.now(UTC)

        # Generate credit note for proration credit
        if proration_credit > 0:
            self._create_credit_note(subscription, proration_credit, "downgrade")

        # If immediate, update period end
        if effective_immediate:
            subscription.current_period_end = datetime.now(UTC)

        self._session.flush()
        return subscription

    def change_quantity(
        self,
        subscription_id: UUID,
        new_quantity: int,
        created_by: UUID | None = None,
    ) -> Subscription:
        """Change subscription quantity (seats)."""
        subscription = self._get_subscription(subscription_id)

        if subscription.status not in ("active", "trialing"):
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot change quantity for subscription in status: {subscription.status}",
            )

        if new_quantity <= 0:
            raise AppError(
                status=400,
                code="invalid_quantity",
                title="Invalid quantity",
                detail="Quantity must be positive",
            )

        # Check plan limits
        plan = self._session.get(Plan, subscription.plan_id)
        if plan and plan.limits.get("max_seats"):
            max_seats = plan.limits["max_seats"]
            if new_quantity > max_seats:
                raise AppError(
                    status=400,
                    code="quantity_exceeds_limit",
                    title="Quantity exceeds plan limit",
                    detail=f"Maximum {plan.limits['max_seats']} seats allowed for this plan",
                )

        old_quantity = subscription.quantity

        # Calculate proration
        price = self._session.get(Price, subscription.price_id)
        if price:
            proration_charge, proration_credit = self._calculate_quantity_proration(
                subscription, price, old_quantity, new_quantity
            )
        else:
            proration_charge = Decimal(0)
            proration_credit = Decimal(0)

        # Record history
        self._record_history(
            subscription.id,
            "seat_changed",
            from_quantity=old_quantity,
            to_quantity=new_quantity,
            proration_amount=proration_charge,
            proration_credit=proration_credit,
        )

        subscription.quantity = new_quantity
        subscription.updated_at = datetime.now(UTC)

        # Update subscription item
        item = self._session.scalar(
            select(SubscriptionItem).where(SubscriptionItem.subscription_id == subscription.id)
        )
        if item:
            item.quantity = new_quantity
            item.updated_at = datetime.now(UTC)

        # Generate proration invoice/credit
        if proration_charge > 0:
            self._create_proration_invoice(subscription, proration_charge, "seat_increase")
        if proration_credit > 0:
            self._create_credit_note(subscription, proration_credit, "seat_decrease")

        self._session.flush()
        return subscription

    # =========================================================================
    # PRORATION CALCULATIONS
    # =========================================================================

    def _calculate_proration(
        self,
        subscription: Subscription,
        new_price: Price,
        immediate: bool = True,
    ) -> tuple[Decimal, Decimal]:
        """Calculate proration charge and credit for plan change."""
        from invoicetruth.billing.service.pricing_service import PricingService

        PricingService(self._session)

        old_price = self._session.get(Price, subscription.price_id)
        if not old_price:
            return Decimal(0), Decimal(0)

        datetime.now(UTC)

        if not immediate:
            # If not immediate, change at period end - no proration needed now
            return Decimal(0), Decimal(0)

        # Calculate unused portion of old plan
        period_end = subscription.current_period_end

        if period_end <= datetime.now(UTC):
            return Decimal(0), Decimal(0)

        total_seconds = (period_end - subscription.current_period_start).total_seconds()
        unused_seconds = (period_end - datetime.now(UTC)).total_seconds()

        if unused_seconds <= 0:
            return Decimal(0), Decimal(0)

        unused_ratio = Decimal(unused_seconds) / Decimal(total_seconds)

        old_amount = self._calculate_recurring_amount(subscription.price_id, subscription.quantity)
        self._calculate_recurring_amount(
            subscription.price_id, subscription.quantity
        )  # Will use new price after update

        # For now, use a simplified calculation
        old_daily = old_amount / total_seconds if total_seconds > 0 else Decimal(0)
        new_daily = new_price.amount * subscription.quantity / 86400  # Rough daily rate

        credit = old_daily * unused_seconds * unused_ratio if total_seconds > 0 else Decimal(0)
        charge = new_daily * unused_seconds * unused_ratio if total_seconds > 0 else Decimal(0)

        return charge.quantize(Decimal("0.01")), credit.quantize(Decimal("0.01"))

    def _calculate_quantity_proration(
        self,
        subscription: Subscription,
        price: Price,
        old_quantity: int,
        new_quantity: int,
    ) -> tuple[Decimal, Decimal]:
        """Calculate proration for quantity change."""
        now = datetime.now(UTC)
        period_end = subscription.current_period_end

        if period_end <= now:
            return Decimal(0), Decimal(0)

        total_seconds = (period_end - subscription.current_period_start).total_seconds()
        unused_seconds = (period_end - datetime.now(UTC)).total_seconds()

        if unused_seconds <= 0:
            return Decimal(0), Decimal(0)

        Decimal(unused_seconds) / Decimal(total_seconds)

        old_amount = self._calculate_recurring_amount(subscription.price_id, old_quantity)
        new_amount = self._calculate_recurring_amount(subscription.price_id, new_quantity)

        old_daily = old_amount / total_seconds if total_seconds > 0 else Decimal(0)
        new_daily = (new_amount - old_amount) / total_seconds if total_seconds > 0 else Decimal(0)

        credit = (
            old_daily * unused_seconds * Decimal(unused_seconds / total_seconds)
            if total_seconds > 0
            else Decimal(0)
        )
        charge = new_daily * unused_seconds if total_seconds > 0 else Decimal(0)

        return charge.quantize(Decimal("0.01")), credit.quantize(Decimal("0.01"))

    def _calculate_recurring_amount(self, price_id: UUID, quantity: int) -> Decimal:
        """Calculate recurring amount for a price and quantity."""
        price = self._session.get(Price, price_id)
        if not price:
            return Decimal(0)

        if price.billing_scheme == "per_seat":
            return price.amount * quantity
        elif price.billing_scheme == "flat":
            return price.amount
        else:
            return price.amount * quantity

    def _create_proration_invoice(
        self, subscription: Subscription, amount: Decimal, reason: str
    ) -> None:
        """Create a proration invoice for a charge."""
        from invoicetruth.billing.service.invoice_service import InvoiceService

        invoice_service = InvoiceService(self._session)
        billing_account = self._session.get(BillingAccount, subscription.billing_account_id)
        if not billing_account:
            return
        # Create a minimal proration invoice
        try:
            invoice_service.generate_subscription_invoice(
                subscription_id=subscription.id,
                period_start=subscription.current_period_start.date(),
                period_end=subscription.current_period_end.date(),
            )
        except AppError:
            pass

    def _create_credit_note(self, subscription: Subscription, amount: Decimal, reason: str) -> None:
        """Create a credit note for a proration credit."""
        from invoicetruth.billing.service.invoice_service import InvoiceService

        invoice_service = InvoiceService(self._session)
        # Find an open invoice for this subscription to apply credit to
        from invoicetruth.billing.domain.models import Invoice

        open_invoice = self._session.scalar(
            select(Invoice)
            .where(
                Invoice.subscription_id == subscription.id,
                Invoice.status.in_(["open", "partially_paid"]),
            )
            .order_by(Invoice.created_at.desc())
        )
        if open_invoice:
            try:
                invoice_service.create_credit_note(
                    invoice_id=open_invoice.id,
                    reason=reason,
                    amount=amount,
                    tax_amount=Decimal(0),
                    reason_detail="Proration credit",
                )
            except AppError:
                pass

    # =========================================================================
    # TRIAL MANAGEMENT
    # =========================================================================

    def start_trial(
        self,
        subscription_id: UUID,
        trial_days: int | None = None,
    ) -> Subscription:
        """Start a trial for an incomplete subscription."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        if subscription.status != "incomplete":
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot start trial for subscription in status: {subscription.status}",
            )

        if subscription.trial_used:
            raise AppError(
                status=400,
                code="trial_already_used",
                title="Trial already used",
                detail="This subscription has already used its trial",
            )

        trial_days = trial_days or 14
        now = datetime.now(UTC)

        subscription.status = "trialing"
        subscription.trial_start = now
        subscription.trial_end = now + timedelta(days=trial_days)
        subscription.trial_used = True
        subscription.current_period_start = now
        subscription.current_period_end = now + timedelta(days=trial_days)
        subscription.updated_at = datetime.now(UTC)

        self._record_history(
            subscription.id, "trial_started", from_status="incomplete", to_status="trialing"
        )
        self._session.flush()

        return subscription

    def end_trial(self, subscription_id: UUID) -> Subscription:
        """End trial and transition to active or expired."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        if subscription.status != "trialing":
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot end trial for subscription in status: {subscription.status}",
            )

        # Check if payment was made
        # For now, assume trial expires
        subscription.status = "expired"
        subscription.trial_end = datetime.now(UTC)
        subscription.updated_at = datetime.now(UTC)

        self._record_history(
            subscription.id, "trial_ended", from_status="trialing", to_status="expired"
        )
        self._session.flush()

        return subscription

    def convert_trial(self, subscription_id: UUID) -> Subscription:
        """Convert trial to active subscription after payment."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        if subscription.status != "trialing":
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot convert trial in status: {subscription.status}",
            )

        subscription.status = "active"
        subscription.trial_end = datetime.now(UTC)
        subscription.updated_at = datetime.now(UTC)

        self._record_history(
            subscription.id, "activated", from_status="trialing", to_status="active"
        )
        self._session.flush()

        return subscription

    # =========================================================================
    # CANCELLATION & REACTIVATION
    # =========================================================================

    def cancel_subscription(
        self,
        subscription_id: UUID,
        immediate: bool = False,
        reason: str | None = None,
        created_by: UUID | None = None,
    ) -> Subscription:
        """Cancel a subscription."""
        subscription = self._get_subscription(subscription_id)
        previous_status = subscription.status

        if subscription.status in ("cancelled", "expired"):
            raise AppError(
                status=400,
                code="already_cancelled",
                title="Already cancelled",
                detail="Subscription is already cancelled or expired",
            )

        if immediate:
            subscription.status = "cancelled"
            subscription.cancelled_at = datetime.now(UTC)
            subscription.cancel_at_period_end = False
        else:
            subscription.status = "pending_cancellation"
            subscription.cancel_at_period_end = True
            subscription.cancellation_reason = reason

        subscription.cancellation_reason = reason
        subscription.updated_at = datetime.now(UTC)

        self._record_history(
            subscription.id,
            "cancelled",
            from_status=previous_status,
            to_status="cancelled" if immediate else "pending_cancellation",
            reason=reason,
        )

        self._session.flush()
        return subscription

    def reactivate_subscription(
        self,
        subscription_id: UUID,
        created_by: UUID | None = None,
    ) -> Subscription:
        """Reactivate a cancelled or expired subscription."""
        subscription = self._get_subscription(subscription_id)

        if subscription.status not in ("cancelled", "expired", "pending_cancellation"):
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot reactivate subscription in status: {subscription.status}",
            )

        # Check if within reactivation window (e.g., 30 days)
        if subscription.cancelled_at:
            days_since_cancelled = (datetime.now(UTC) - subscription.cancelled_at).days
            if days_since_cancelled > 30:
                raise AppError(
                    status=400,
                    code="reactivation_window_expired",
                    title="Reactivation window expired",
                    detail="Subscription can only be reactivated within 30 days of cancellation",
                )

        # Reset subscription
        subscription.status = "active"
        subscription.cancelled_at = None
        subscription.cancel_at_period_end = False
        subscription.cancellation_reason = None
        subscription.updated_at = datetime.now(UTC)

        # Reset period
        now = datetime.now(UTC)
        price = self._session.get(Price, subscription.price_id)
        subscription.current_period_start = now
        subscription.current_period_end = self._calculate_period_end(
            now, price.billing_interval if price else "month", price.interval_count if price else 1
        )

        self._record_history(
            subscription.id,
            "reactivated",
            from_status=subscription.status,
            to_status="active",
        )

        self._session.flush()
        return subscription

    def pause_subscription(
        self,
        subscription_id: UUID,
        reason: str | None = None,
    ) -> Subscription:
        """Pause a subscription."""
        subscription = self._get_subscription(subscription_id)

        if subscription.status not in ("active", "trialing"):
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot pause subscription in status: {subscription.status}",
            )

        subscription.status = "paused"
        subscription.paused_at = datetime.now(UTC)
        subscription.updated_at = datetime.now(UTC)

        self._record_history(
            subscription.id,
            "paused",
            from_status=subscription.status,
            to_status="paused",
            reason=reason,
        )
        self._session.flush()

        return subscription

    def resume_subscription(
        self,
        subscription_id: UUID,
    ) -> Subscription:
        """Resume a paused subscription."""
        subscription = self._get_subscription(subscription_id)

        if subscription.status != "paused":
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot resume subscription in status: {subscription.status}",
            )

        subscription.status = "active"
        subscription.paused_at = None
        subscription.updated_at = datetime.now(UTC)

        # Reset period
        now = datetime.now(UTC)
        price = self._session.get(Price, subscription.price_id)
        subscription.current_period_start = now
        subscription.current_period_end = self._calculate_period_end(
            now, price.billing_interval if price else "month", price.interval_count if price else 1
        )

        self._record_history(subscription.id, "resumed", from_status="paused", to_status="active")
        self._session.flush()

        return subscription

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _get_subscription(self, subscription_id: UUID) -> Subscription:
        """Get subscription or raise 404."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )
        return subscription

    def _record_history(
        self,
        subscription_id: UUID,
        action: str,
        from_status: str | None = None,
        to_status: str | None = None,
        from_plan_id: UUID | None = None,
        to_plan_id: UUID | None = None,
        from_price_id: UUID | None = None,
        to_price_id: UUID | None = None,
        from_quantity: int | None = None,
        to_quantity: int | None = None,
        proration_amount: Decimal | None = None,
        proration_credit: Decimal | None = None,
        reason: str | None = None,
    ) -> SubscriptionHistory:
        """Record subscription history event."""
        history = SubscriptionHistory(
            id=new_id(),
            subscription_id=subscription_id,
            action=action,
            from_status=from_status,
            to_status=to_status,
            from_plan_id=from_plan_id,
            to_plan_id=to_plan_id,
            from_price_id=from_price_id,
            to_price_id=to_price_id,
            from_quantity=from_quantity,
            to_quantity=to_quantity,
            proration_amount=proration_amount,
            proration_credit=proration_credit,
            reason=reason,
            created_at=datetime.now(UTC),
        )

        self._session.add(history)
        return history

    def get_subscription(self, subscription_id: UUID) -> Subscription | None:
        """Get subscription by ID."""
        return self._session.get(Subscription, subscription_id)

    def list_subscriptions(
        self,
        billing_account_id: UUID | None = None,
        organization_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Subscription]:
        """List subscriptions with optional filters."""
        query = select(Subscription)

        if billing_account_id:
            query = query.where(Subscription.billing_account_id == billing_account_id)
        if organization_id:
            query = query.where(Subscription.organization_id == organization_id)
        if status:
            query = query.where(Subscription.status == status)

        query = query.order_by(Subscription.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def get_subscription_details(self, subscription_id: UUID) -> dict[str, Any] | None:
        """Get detailed subscription information."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            return None

        plan = self._session.get(Plan, subscription.plan_id)
        price = self._session.get(Price, subscription.price_id)
        items = list(
            self._session.scalars(
                select(SubscriptionItem).where(SubscriptionItem.subscription_id == subscription_id)
            ).all()
        )

        return {
            "subscription": subscription,
            "plan": plan,
            "price": price,
            "items": items,
        }

    def get_subscription_history(self, subscription_id: UUID) -> list[SubscriptionHistory]:
        """Get subscription history."""
        return list(
            self._session.scalars(
                select(SubscriptionHistory)
                .where(SubscriptionHistory.subscription_id == subscription_id)
                .order_by(SubscriptionHistory.created_at.desc())
            ).all()
        )


class DunningService:
    """Dunning management service."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_dunning_policy(self, policy_id: UUID) -> DunningPolicy | None:
        """Get dunning policy by ID."""
        return self._session.get(DunningPolicy, policy_id)

    def get_default_dunning_policy(self) -> DunningPolicy | None:
        """Get the default dunning policy."""
        return self._session.scalar(
            select(DunningPolicy).where(
                DunningPolicy.is_default.is_(True),
                DunningPolicy.is_active.is_(True),
            )
        )

    def create_dunning_policy(
        self,
        name: str,
        grace_period_days: int = 7,
        retry_schedule: list[dict[str, Any]] | None = None,
        max_retries: int = 3,
        escalation_action: str = "suspend",
        escalation_after_retries: int = 3,
        notification_template: str | None = None,
        notify_customer: bool = True,
        notify_admin: bool = True,
        is_default: bool = False,
    ) -> DunningPolicy:
        """Create a dunning policy."""
        if is_default:
            # Unset current default
            self._session.execute(
                sa.update(DunningPolicy)
                .where(DunningPolicy.is_default.is_(True))
                .values(is_default=False)
            )

        if retry_schedule is None:
            retry_schedule = [
                {"day": 1, "action": "retry", "notify": True},
                {"day": 3, "action": "retry", "notify": True},
                {"day": 7, "action": "retry", "notify": True},
                {"day": 14, "action": "escalate", "notify": True},
            ]

        policy = DunningPolicy(
            id=new_id(),
            name=name,
            grace_period_days=grace_period_days,
            retry_schedule=retry_schedule,
            max_retries=max_retries,
            escalation_action=escalation_action,
            escalation_after_retries=escalation_after_retries,
            notification_template=notification_template,
            notify_customer=notify_customer,
            notify_admin=notify_admin,
            is_default=is_default,
            is_active=True,
        )

        self._session.add(policy)
        self._session.flush()
        return policy

    def get_default_policy(self) -> DunningPolicy | None:
        """Get default dunning policy."""
        return self.get_default_dunning_policy()

    def process_dunning(self) -> int:
        """Process due dunning events."""
        now = datetime.now(UTC)

        # Get scheduled dunning events that are due
        due_events = list(
            self._session.scalars(
                select(DunningEvent)
                .where(
                    DunningEvent.status == "scheduled",
                    DunningEvent.scheduled_at <= now,
                )
                .limit(100)
            ).all()
        )

        processed = 0
        for event in due_events:
            # Process dunning event
            # This would send notifications, retry payments, etc.
            event.status = "sent"
            event.sent_at = datetime.now(UTC)
            processed += 1

        self._session.flush()
        return processed

    def schedule_dunning(
        self,
        subscription_id: UUID,
        policy_id: UUID | None = None,
    ) -> DunningEvent:
        """Schedule dunning for a subscription."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        if policy_id is None:
            policy = self.get_default_policy()
            if not policy:
                raise AppError(
                    status=404,
                    code="no_dunning_policy",
                    title="No dunning policy",
                    detail="No default dunning policy configured",
                )
            policy_id = policy.id

        policy = self._session.get(DunningPolicy, policy_id)
        if not policy:
            raise AppError(
                status=404,
                code="dunning_policy_not_found",
                title="Dunning policy not found",
                detail="Dunning policy not found",
            )

        # Check if already in dunning
        existing = self._session.scalar(
            select(DunningEvent).where(
                DunningEvent.subscription_id == subscription_id,
                DunningEvent.status.in_(["scheduled", "sent"]),
            )
        )
        if existing:
            return existing

        # Schedule first attempt
        schedule = policy.retry_schedule or []
        first_schedule = schedule[0] if schedule else {"day": 1}

        scheduled_at = datetime.now(UTC) + timedelta(days=first_schedule.get("day", 1))

        event = DunningEvent(
            id=new_id(),
            subscription_id=subscription_id,
            policy_id=policy_id,
            attempt_number=1,
            status="scheduled",
            scheduled_at=scheduled_at,
        )

        self._session.add(event)
        self._session.flush()
        return event

    def process_payment_recovery(self, subscription_id: UUID) -> bool:
        """Process payment recovery for a subscription in dunning."""
        # This would attempt to charge the payment method
        # For now, return True to indicate success
        return True


def get_subscription_service(session: Session) -> SubscriptionService:
    """Dependency injection for SubscriptionService."""
    return SubscriptionService(session)


def get_dunning_service(session: Session) -> DunningService:
    """Dependency injection for DunningService."""
    return DunningService(session)
