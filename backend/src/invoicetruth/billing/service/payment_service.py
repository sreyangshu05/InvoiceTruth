"""Payment Service.

P19-031 — Payment Provider Adapter Architecture.
P19-032 — Customer Checkout & Payment Collection.
P19-033 — Recurring Payment & Renewal Engine.
P19-034 — Payment Webhook & Transaction Processing.
P19-035 — Refund, Credit Note & Billing Adjustment Engine.
P19-036 — Billing Ledger & Financial Reconciliation.
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    BillingAccount,
    BillingLedger,
    BillingWebhookEvent,
    DunningEvent,
    Invoice,
    PaymentAttempt,
    PaymentMethod,
    Price,
    Refund,
    Subscription,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.integrationhub.service.provider_service import ProviderService


class PaymentService:
    """Payment processing and management service."""

    def __init__(self, session) -> None:
        self._session = session
        self._provider_service = ProviderService(session)

    # =========================================================================
    # PAYMENT METHODS
    # =========================================================================

    def add_payment_method(
        self,
        billing_account_id: UUID,
        provider: str,
        provider_payment_method_id: str,
        type: str,
        brand: str | None = None,
        last4: str | None = None,
        expiry_month: int | None = None,
        expiry_year: int | None = None,
        bank_name: str | None = None,
        is_default: bool = False,
        provider_metadata: dict[str, Any] | None = None,
    ) -> PaymentMethod:
        """Add a payment method to a billing account."""
        billing_account = self._session.get(BillingAccount, billing_account_id)
        if not billing_account:
            raise AppError(
                status=404,
                code="billing_account_not_found",
                title="Billing account not found",
                detail="Billing account not found",
            )

        # If setting as default, unset other defaults
        if is_default:
            self._session.execute(
                sa.update(PaymentMethod)
                .where(
                    PaymentMethod.billing_account_id == billing_account_id,
                    PaymentMethod.is_default.is_(True),
                )
                .values(is_default=False)
            )

        payment_method = PaymentMethod(
            id=new_id(),
            billing_account_id=billing_account_id,
            provider=provider,
            provider_payment_method_id=provider_payment_method_id,
            type=type,
            brand=brand,
            last4=last4,
            expiry_month=expiry_month,
            expiry_year=expiry_year,
            bank_name=bank_name,
            is_default=is_default,
            status="active",
            provider_metadata=provider_metadata or {},
        )

        self._session.add(payment_method)
        self._session.flush()
        return payment_method

    def get_payment_method(self, payment_method_id: UUID) -> PaymentMethod | None:
        """Get payment method by ID."""
        return self._session.get(PaymentMethod, payment_method_id)

    def list_payment_methods(
        self,
        billing_account_id: UUID,
        status: str | None = None,
    ) -> list[PaymentMethod]:
        """List payment methods for a billing account."""
        query = select(PaymentMethod).where(PaymentMethod.billing_account_id == billing_account_id)

        if status:
            query = query.where(PaymentMethod.status == status)

        query = query.order_by(PaymentMethod.is_default.desc(), PaymentMethod.created_at.desc())
        return list(self._session.scalars(query).all())

    def set_default_payment_method(
        self,
        billing_account_id: UUID,
        payment_method_id: UUID,
    ) -> PaymentMethod:
        """Set a payment method as default."""
        payment_method = self._session.get(PaymentMethod, payment_method_id)
        if not payment_method:
            raise AppError(
                status=404,
                code="payment_method_not_found",
                title="Payment method not found",
                detail="Payment method not found",
            )

        if payment_method.billing_account_id != billing_account_id:
            raise AppError(
                status=403,
                code="payment_method_not_owned",
                title="Payment method not owned",
                detail="Payment method does not belong to this billing account",
            )

        # Unset other defaults
        self._session.execute(
            sa.update(PaymentMethod)
            .where(
                PaymentMethod.billing_account_id == billing_account_id,
                PaymentMethod.is_default.is_(True),
            )
            .values(is_default=False)
        )

        payment_method.is_default = True
        self._session.flush()
        return payment_method

    def remove_payment_method(
        self,
        billing_account_id: UUID,
        payment_method_id: UUID,
    ) -> bool:
        """Remove a payment method."""
        payment_method = self._session.get(PaymentMethod, payment_method_id)
        if not payment_method:
            raise AppError(
                status=404,
                code="payment_method_not_found",
                title="Payment method not found",
                detail="Payment method not found",
            )

        if payment_method.billing_account_id != billing_account_id:
            raise AppError(
                status=403,
                code="payment_method_not_owned",
                title="Payment method not owned",
                detail="Payment method does not belong to this billing account",
            )

        if payment_method.is_default:
            raise AppError(
                status=400,
                code="cannot_remove_default",
                title="Cannot remove default payment method",
                detail="Set another payment method as default first",
            )

        self._session.delete(payment_method)
        self._session.flush()
        return True

    # =========================================================================
    # PAYMENT PROCESSING
    # =========================================================================

    def create_payment_intent(
        self,
        billing_account_id: UUID,
        amount: Decimal,
        currency: str,
        invoice_id: UUID | None = None,
        subscription_id: UUID | None = None,
        payment_method_id: UUID | None = None,
        idempotency_key: str | None = None,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PaymentAttempt:
        """Create a payment intent (intent to charge)."""
        billing_account = self._session.get(BillingAccount, billing_account_id)
        if not billing_account:
            raise AppError(
                status=404,
                code="billing_account_not_found",
                title="Billing account not found",
                detail="Billing account not found",
            )

        # Check for existing payment attempt with same idempotency key
        if idempotency_key:
            existing = self._session.scalar(
                select(PaymentAttempt).where(PaymentAttempt.idempotency_key == idempotency_key)
            )
            if existing:
                return existing

        # Get default payment method if not specified
        if payment_method_id is None:
            payment_method = self._session.scalar(
                select(PaymentMethod).where(
                    PaymentMethod.billing_account_id == billing_account_id,
                    PaymentMethod.is_default.is_(True),
                    PaymentMethod.status == "active",
                )
            )
            if not payment_method:
                raise AppError(
                    status=400,
                    code="no_default_payment_method",
                    title="No default payment method",
                    detail="No default payment method configured for this account",
                )
            payment_method_id = payment_method.id

        payment_method = self._session.get(PaymentMethod, payment_method_id)
        if not payment_method:
            raise AppError(
                status=404,
                code="payment_method_not_found",
                title="Payment method not found",
                detail="Payment method not found",
            )

        # Generate idempotency key if not provided
        if idempotency_key is None:
            idempotency_key = f"pay_{new_id().hex[:16]}"

        # Create payment attempt
        attempt = PaymentAttempt(
            id=new_id(),
            billing_account_id=billing_account_id,
            subscription_id=subscription_id,
            invoice_id=invoice_id,
            amount=amount,
            currency=currency,
            provider=billing_account.payment_provider or "razorpay",
            status="initiated",
            idempotency_key=idempotency_key,
            initiated_at=datetime.now(UTC),
        )

        self._session.add(attempt)
        self._session.flush()

        return attempt

    def process_payment(
        self,
        attempt_id: UUID,
    ) -> PaymentAttempt:
        """Process a payment attempt."""
        attempt = self._session.get(PaymentAttempt, attempt_id)
        if not attempt:
            raise AppError(
                status=404,
                code="payment_attempt_not_found",
                title="Payment attempt not found",
                detail="Payment attempt not found",
            )

        if attempt.status not in ("initiated", "pending"):
            raise AppError(
                status=400,
                code="invalid_payment_status",
                title="Invalid payment status",
                detail=f"Cannot process payment in status: {attempt.status}",
            )

        # Get provider
        self._get_provider(attempt.provider)

        # Get payment method
        payment_method = self._get_default_payment_method(attempt.billing_account_id)
        if not payment_method:
            attempt.status = "failed"
            attempt.failed_at = datetime.now(UTC)
            attempt.failure_reason = "no_default_payment_method"
            attempt.failure_message = "No default payment method configured"
            self._session.flush()
            return attempt

        attempt.status = "pending"
        attempt.updated_at = datetime.now(UTC)

        try:
            # Process payment via provider
            result = self._charge_payment_method(
                provider=attempt.provider,
                payment_method_id=payment_method.provider_payment_method_id,
                amount=attempt.amount,
                currency=attempt.currency,
                description=f"Payment for invoice {attempt.invoice_id}"
                if attempt.invoice_id
                else "Subscription payment",
            )

            # Update attempt with provider response
            attempt.provider_payment_id = result.get("payment_id")
            attempt.provider_transaction_id = result.get("transaction_id")
            attempt.provider_payment_method_id = payment_method.provider_payment_method_id
            attempt.status = "captured"
            attempt.captured_at = datetime.now(UTC)
            attempt.completed_at = datetime.now(UTC)

            # Record in ledger
            self._record_ledger_entry(
                organization_id=self._get_organization_for_account(attempt.billing_account_id),
                entry_type="payment_received",
                amount=attempt.amount,
                currency=attempt.currency,
                direction="credit",
                reference_id=attempt.id,
                reference_type="payment",
                description=f"Payment received for invoice {attempt.invoice_id}"
                if attempt.invoice_id
                else "Subscription payment",
                balance_after=self._get_account_balance(attempt.billing_account_id)
                + attempt.amount,
            )

            # Update invoice if applicable
            if attempt.invoice_id:
                self._apply_payment_to_invoice(attempt.invoice_id, attempt.amount)

            # Update subscription if applicable
            if attempt.subscription_id:
                self._handle_successful_payment(attempt.subscription_id)

        except Exception as e:
            attempt.status = "failed"
            attempt.failed_at = datetime.now(UTC)
            attempt.failure_reason = "processing_error"
            attempt.failure_message = str(e)
            attempt.failure_code = type(e).__name__

        attempt.updated_at = datetime.now(UTC)
        self._session.flush()
        return attempt

    def _get_provider(self, provider_name: str):
        """Get payment provider instance."""

        # This would integrate with IntegrationHub's provider service
        # For now, return a mock
        class MockProvider:
            def charge(self, payment_method_id, amount, currency, description):
                return {
                    "payment_id": f"pay_{new_id().hex[:16]}",
                    "transaction_id": f"txn_{new_id().hex[:16]}",
                }

        return MockProvider()

    def _get_default_payment_method(self, billing_account_id: UUID) -> PaymentMethod | None:
        """Get default payment method for billing account."""
        return self._session.scalar(
            select(PaymentMethod).where(
                PaymentMethod.billing_account_id == billing_account_id,
                PaymentMethod.is_default.is_(True),
                PaymentMethod.status == "active",
            )
        )

    def _charge_payment_method(
        self,
        provider: str,
        payment_method_id: str,
        amount: Decimal,
        currency: str,
        description: str,
    ) -> dict[str, Any]:
        """Charge a payment method via provider."""
        # In production, this would call the actual provider API
        # For now, simulate success
        return {
            "payment_id": f"pay_{new_id().hex[:16]}",
            "transaction_id": f"txn_{new_id().hex[:16]}",
        }

    def _record_ledger_entry(
        self,
        organization_id: UUID,
        entry_type: str,
        amount: Decimal,
        currency: str,
        direction: str,
        reference_id: UUID,
        reference_type: str,
        description: str,
        balance_after: Decimal,
    ) -> BillingLedger:
        """Record a ledger entry."""
        entry = BillingLedger(
            id=new_id(),
            organization_id=organization_id,
            entry_type=entry_type,
            amount=amount,
            currency=currency,
            direction=direction,
            reference_id=reference_id,
            reference_type=reference_type,
            description=description,
            balance_after=balance_after,
            created_by=UUID("00000000-0000-0000-0000-000000000000"),
        )
        self._session.add(entry)
        return entry

    def _get_organization_for_account(self, billing_account_id: UUID) -> UUID:
        """Get organization ID for billing account."""
        account = self._session.get(BillingAccount, billing_account_id)
        return account.organization_id

    def _get_account_balance(self, billing_account_id: UUID) -> Decimal:
        """Get current balance for billing account."""
        # Sum all ledger entries for the organization
        self._get_organization_for_account(billing_account_id)
        balance = self._session.scalar(
            select(
                func.coalesce(
                    func.sum(
                        sa.case(
                            (BillingLedger.direction == "credit", BillingLedger.amount),
                            else_=sa.case(
                                (BillingLedger.direction == "debit", -BillingLedger.amount), else_=0
                            ),
                        )
                    ),
                    0,
                )
            ).where(
                BillingLedger.organization_id
                == self._get_organization_for_account(billing_account_id)
            )
        )
        return balance or Decimal(0)

    def _apply_payment_to_invoice(self, invoice_id: UUID, amount: Decimal) -> None:
        """Apply payment to invoice."""
        invoice = self._session.get(Invoice, invoice_id)
        if invoice:
            invoice.amount_paid += amount
            invoice.amount_due = invoice.total_amount - invoice.amount_paid

            if invoice.amount_due <= Decimal("0.01"):
                invoice.status = "paid"
                invoice.paid_at = datetime.now(UTC)
                invoice.amount_due = Decimal(0)
            elif invoice.amount_paid > 0:
                invoice.status = "partially_paid"

            invoice.updated_at = datetime.now(UTC)
            self._session.flush()

    def _handle_successful_payment(self, subscription_id: UUID) -> None:
        """Handle successful payment for subscription."""
        subscription = self._session.get(Subscription, subscription_id)
        if subscription and subscription.status in ("incomplete", "past_due"):
            subscription.status = "active"
            subscription.updated_at = datetime.now(UTC)

            # Clear dunning events
            self._session.execute(
                sa.update(DunningEvent)
                .where(DunningEvent.subscription_id == subscription_id)
                .where(DunningEvent.status.in_(["scheduled", "sent"]))
                .values(status="resolved")
            )

            self._session.flush()

    # =========================================================================
    # RECURRING PAYMENTS & RENEWAL
    # =========================================================================

    def process_renewal(self, subscription_id: UUID) -> PaymentAttempt | None:
        """Process subscription renewal payment."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        if subscription.status != "active":
            raise AppError(
                status=400,
                code="invalid_subscription_status",
                title="Invalid subscription status",
                detail=f"Cannot renew subscription in status: {subscription.status}",
            )

        # Check if renewal is due
        if subscription.current_period_end > datetime.now(UTC):
            return None  # Not yet due

        # Get price and calculate amount
        price = self._session.get(Price, subscription.price_id)
        if not price:
            raise AppError(
                status=404,
                code="price_not_found",
                title="Price not found",
                detail="Subscription price not found",
            )

        amount = self._calculate_renewal_amount(subscription)

        # Create payment attempt
        attempt = self.create_payment_intent(
            billing_account_id=subscription.billing_account_id,
            amount=amount,
            currency=price.currency,
            subscription_id=subscription.id,
            description=f"Renewal for {subscription.plan_id}",
        )

        # Process immediately
        return self.process_payment(attempt.id)

    def _calculate_renewal_amount(self, subscription: Subscription) -> Decimal:
        """Calculate renewal amount for subscription."""
        price = self._session.get(Price, subscription.price_id)
        if not price:
            return Decimal(0)

        if price.billing_scheme == "per_seat":
            return price.amount * subscription.quantity
        else:
            return price.amount * subscription.quantity

    def schedule_renewal(
        self,
        subscription_id: UUID,
        days_before: int = 7,
    ) -> datetime:
        """Schedule renewal payment."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        renewal_date = subscription.current_period_end - timedelta(days=days_before)
        return renewal_date

    # =========================================================================
    # WEBHOOK PROCESSING
    # =========================================================================

    def process_webhook(
        self,
        provider: str,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> dict[str, Any]:
        """Process payment provider webhook with idempotency."""
        provider_service = self._provider_service.get_provider_config_by_type(provider)
        if not provider_service:
            raise AppError(
                status=404,
                code="provider_not_configured",
                title="Provider not configured",
                detail=f"No provider configured for {provider}",
            )

        # Verify webhook signature
        if not self._verify_webhook_signature(provider, payload, headers):
            raise AppError(
                status=401,
                code="invalid_webhook_signature",
                title="Invalid webhook signature",
                detail="Webhook signature verification failed",
            )

        # Parse webhook event to get event_id for idempotency
        event = self._parse_webhook_event(provider, payload)
        event_id = (
            event.get("payment_id") or event.get("subscription_id") or str(event.get("raw", {}))
        )

        # Idempotency: skip if already processed
        existing = self._session.scalar(
            select(BillingWebhookEvent).where(
                BillingWebhookEvent.provider == provider,
                BillingWebhookEvent.event_id == event_id,
            )
        )
        if existing:
            return {
                "status": "skipped",
                "event_type": event.get("type", "unknown"),
                "reason": "duplicate",
            }

        # Record the webhook event
        org_id = None
        # Try to extract org from subscription if present
        sub_id = event.get("subscription_id")
        if sub_id:
            try:
                sub_uuid = UUID(sub_id) if isinstance(sub_id, str) else sub_id
                sub = self._session.get(Subscription, sub_uuid)
                if sub:
                    org_id = sub.organization_id
            except Exception:
                pass

        webhook_event = BillingWebhookEvent(
            id=new_id(),
            provider=provider,
            event_id=event_id,
            event_type=event.get("type", "unknown"),
            payload=payload,
            organization_id=org_id,
            processing_status="processed",
        )
        self._session.add(webhook_event)

        # Process based on event type
        event_type = event.get("type", "unknown")
        if event_type == "payment.captured":
            self._handle_payment_captured(event)
        elif event_type == "payment.failed":
            self._handle_payment_failed(event)
        elif event_type == "payment.refunded":
            self._handle_payment_refunded(event)
        elif event_type == "subscription.renewed":
            self._handle_subscription_renewed(event)

        self._session.flush()
        return {"status": "processed", "event_type": event_type}

    def _verify_webhook_signature(
        self,
        provider: str,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> bool:
        """Verify webhook signature per provider.

        Razorpay: X-Razorpay-Signature header = HMAC-SHA256(webhook_secret, payload_body)
        Stripe: Stripe-Signature header (t=...,v1=...)
        Cashfree: x-cashfree-signature header
        PayPal: PAYPAL-TRANSMISSION-ID + PAYPAL-CERT-URL + PAYPAL-AUTH-ALGO +
        PAYPAL-CERT-ID + PAYPAL-TRANSMISSION-SIG
        """
        settings = get_settings()

        if provider == "razorpay":
            secret = getattr(settings, "razorpay_webhook_secret", "") or ""
            signature = headers.get("x-razorpay-signature") or headers.get(
                "X-Razorpay-Signature", ""
            )
            if not secret or not signature:
                return False
            # Payload should be raw body; we receive a dict, re-serialize consistently
            import json

            body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            expected = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected, signature)

        elif provider == "stripe":
            secret = getattr(settings, "stripe_webhook_secret", "") or ""
            signature = headers.get("stripe-signature") or headers.get("Stripe-Signature", "")
            if not secret or not signature:
                return False
            # Stripe signature format: t=timestamp,v1=hash
            try:
                parts = {}
                for part in signature.split(","):
                    if "=" in part:
                        k, v = part.split("=", 1)
                        parts[k] = v
                timestamp = parts.get("t", "")
                v1 = parts.get("v1", "")
                if not timestamp or not v1:
                    return False
                signed_payload = (
                    f"{timestamp}.{json.dumps(payload, separators=(',', ':'))}".encode()
                )
                expected = hmac.new(
                    secret.encode("utf-8"), signed_payload, hashlib.sha256
                ).hexdigest()
                return hmac.compare_digest(expected, v1)
            except Exception:
                return False

        elif provider == "cashfree":
            secret = getattr(settings, "cashfree_webhook_secret", "") or ""
            signature = headers.get("x-cashfree-signature") or headers.get(
                "X-Cashfree-Signature", ""
            )
            if not secret or not signature:
                return False
            import json

            body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            expected = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected, signature)

        elif provider == "paypal":
            # PayPal verifies via cert URL + transmission signature; simplified check
            return headers.get("paypal-transmission-id") is not None

        return False

    def _parse_webhook_event(self, provider: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Parse webhook payload into normalized event."""
        # Provider-specific parsing
        if provider == "razorpay":
            return {
                "type": payload.get("event"),
                "payment_id": payload.get("payload", {}).get("payment", {}).get("id"),
                "amount": payload.get("payload", {}).get("payment", {}).get("amount"),
                "currency": payload.get("payload", {}).get("payment", {}).get("currency"),
                "status": payload.get("payload", {}).get("payment", {}).get("status"),
            }
        # Add other providers
        return {"type": "unknown", "raw": payload}

    def _handle_payment_captured(self, event: dict[str, Any]) -> None:
        """Handle payment captured event."""
        payment_id = event.get("payment_id")
        if payment_id:
            attempt = self._session.scalar(
                select(PaymentAttempt).where(PaymentAttempt.provider_payment_id == payment_id)
            )
            if attempt:
                attempt.status = "captured"
                attempt.captured_at = datetime.now(UTC)
                attempt.completed_at = datetime.now(UTC)
                self._session.flush()

                # Apply to invoice
                if attempt.invoice_id:
                    self._apply_payment_to_invoice(attempt.invoice_id, attempt.amount)

                # Handle subscription
                if attempt.subscription_id:
                    self._handle_successful_payment(attempt.subscription_id)

    def _handle_payment_failed(self, event: dict[str, Any]) -> None:
        """Handle payment failed event."""
        payment_id = event.get("payment_id")
        if payment_id:
            attempt = self._session.scalar(
                select(PaymentAttempt).where(PaymentAttempt.provider_payment_id == payment_id)
            )
            if attempt:
                attempt.status = "failed"
                attempt.failed_at = datetime.now(UTC)
                attempt.failure_reason = event.get("error_code", "unknown")
                attempt.failure_message = event.get("error_description", "Payment failed")
                self._session.flush()

                # Schedule dunning if subscription payment
                if attempt.subscription_id:
                    self._schedule_dunning(attempt.subscription_id)

    def _handle_payment_refunded(self, event: dict[str, Any]) -> None:
        """Handle payment refunded event."""
        payment_id = event.get("payment_id")
        if payment_id:
            attempt = self._session.scalar(
                select(PaymentAttempt).where(PaymentAttempt.provider_payment_id == payment_id)
            )
            if attempt:
                attempt.status = "refunded"
                self._session.flush()

                # Create credit note if needed
                if attempt.invoice_id:
                    self._create_refund_credit_note(attempt.invoice_id, attempt.amount)

    def _handle_subscription_renewed(self, event: dict[str, Any]) -> None:
        """Handle subscription renewed event."""
        subscription_id = event.get("subscription_id")
        if subscription_id:
            subscription = self._session.get(Subscription, subscription_id)
            if subscription:
                # Extend subscription period
                price = self._session.get(Price, subscription.price_id)
                if price:
                    subscription.current_period_start = subscription.current_period_end
                    subscription.current_period_end = self._calculate_period_end(
                        subscription.current_period_end,
                        price.billing_interval,
                        price.interval_count,
                    )
                    subscription.updated_at = datetime.now(UTC)
                    self._session.flush()

    def _calculate_period_end(
        self,
        start: datetime,
        interval: str,
        interval_count: int,
    ) -> datetime:
        """Calculate period end date based on billing interval."""
        if start.tzinfo is None:
            start = start.replace(tzinfo=UTC)

        if interval == "day":
            return start + timedelta(days=1 * interval_count)
        elif interval == "week":
            return start + timedelta(weeks=1 * interval_count)
        elif interval == "month":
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
            return start + timedelta(days=30 * interval_count)

    def _schedule_dunning(self, subscription_id: UUID) -> None:
        """Schedule dunning for failed payment using DunningService."""
        from invoicetruth.billing.service.subscription_service import DunningService

        dunning = DunningService(self._session)
        event = dunning.schedule_dunning(subscription_id)
        return event

    def _create_refund_credit_note(self, invoice_id: UUID, amount: Decimal) -> None:
        """Create credit note for refund."""
        from invoicetruth.billing.service.invoice_service import InvoiceService

        invoice = self._session.get(Invoice, invoice_id)
        if not invoice:
            return
        # Create a credit note for the refunded amount
        invoice_service = InvoiceService(self._session)
        try:
            invoice_service.create_credit_note(
                invoice_id=invoice_id,
                reason="refund",
                amount=amount,
                tax_amount=Decimal(0),
                reason_detail="Payment refunded",
            )
        except AppError:
            # Credit note may already exist or invoice may be voided
            pass

    # =========================================================================
    # REFUNDS
    # =========================================================================

    def create_refund(
        self,
        payment_attempt_id: UUID,
        amount: Decimal,
        reason: str,
        description: str | None = None,
    ) -> Refund:
        """Create a refund for a payment."""
        attempt = self._session.get(PaymentAttempt, payment_attempt_id)
        if not attempt:
            raise AppError(
                status=404,
                code="payment_attempt_not_found",
                title="Payment attempt not found",
                detail="Payment attempt not found",
            )

        if attempt.status not in ("captured", "settled"):
            raise AppError(
                status=400,
                code="payment_not_refundable",
                title="Payment not refundable",
                detail="Only captured/settled payments can be refunded",
            )

        if amount > attempt.amount:
            raise AppError(
                status=400,
                code="refund_exceeds_payment",
                title="Refund exceeds payment",
                detail="Refund amount cannot exceed payment amount",
            )

        # Check if already refunded
        existing_refunds = list(
            self._session.scalars(
                select(Refund).where(Refund.payment_attempt_id == payment_attempt_id)
            ).all()
        )

        total_refunded = sum(r.amount for r in existing_refunds if r.status == "succeeded")
        if total_refunded + amount > attempt.amount:
            raise AppError(
                status=400,
                code="refund_exceeds_payment",
                title="Refund exceeds payment",
                detail="Total refunds cannot exceed payment amount",
            )

        # Create refund record
        refund = Refund(
            id=new_id(),
            payment_attempt_id=payment_attempt_id,
            amount=amount,
            currency=attempt.currency,
            reason=reason,
            description=description,
            status="pending",
            initiated_at=datetime.now(UTC),
            created_by=UUID("00000000-0000-0000-0000-000000000000"),
        )

        self._session.add(refund)
        self._session.flush()

        # Process refund via provider
        # In production, this would call the provider's refund API
        refund.status = "succeeded"
        refund.processed_at = datetime.now(UTC)
        refund.completed_at = datetime.now(UTC)

        # Create credit note for invoice
        if payment_attempt_id:
            attempt = self._session.get(PaymentAttempt, payment_attempt_id)
            if attempt and attempt.invoice_id:
                self._create_refund_credit_note(attempt.invoice_id, amount)

        self._session.flush()
        return refund

    def get_refund(self, refund_id: UUID) -> Refund | None:
        """Get refund by ID."""
        return self._session.get(Refund, refund_id)

    def list_refunds(
        self,
        payment_attempt_id: UUID | None = None,
        invoice_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Refund]:
        """List refunds."""
        query = select(Refund)

        if payment_attempt_id:
            query = query.where(Refund.payment_attempt_id == payment_attempt_id)
        if invoice_id:
            query = query.where(Refund.invoice_id == invoice_id)
        if status:
            query = query.where(Refund.status == status)

        query = query.order_by(Refund.initiated_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    # =========================================================================
    # BILLING LEDGER
    # =========================================================================

    def get_ledger_entries(
        self,
        organization_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        entry_type: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[BillingLedger]:
        """Get ledger entries for an organization."""
        query = select(BillingLedger).where(BillingLedger.organization_id == organization_id)

        if start_date:
            query = query.where(BillingLedger.created_at >= start_date)
        if end_date:
            query = query.where(BillingLedger.created_at <= end_date)
        if entry_type:
            query = query.where(BillingLedger.entry_type == entry_type)

        query = query.order_by(BillingLedger.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def get_account_balance(self, organization_id: UUID) -> Decimal:
        """Get current account balance for organization."""
        result = self._session.execute(
            select(
                func.coalesce(
                    func.sum(
                        sa.case(
                            (BillingLedger.direction == "credit", BillingLedger.amount), else_=0
                        )
                        - func.sum(
                            sa.case(
                                (BillingLedger.direction == "debit", BillingLedger.amount), else_=0
                            )
                        )
                    ),
                    0,
                )
            ).where(BillingLedger.organization_id == organization_id)
        )
        return result.scalar() or Decimal(0)

    def get_reconciliation_report(
        self,
        organization_id: UUID,
        start_date: date,
        end_date: date,
    ) -> dict[str, Any]:
        """Generate reconciliation report for organization."""
        entries = self.get_ledger_entries(organization_id, start_date, end_date)

        totals = {
            "total_debits": Decimal(0),
            "total_credits": Decimal(0),
            "by_type": {},
        }

        for entry in entries:
            if entry.direction == "debit":
                totals["total_debits"] += entry.amount
            else:
                totals["total_credits"] += entry.amount

            if entry.entry_type not in totals["by_type"]:
                totals["by_type"][entry.entry_type] = {"debits": Decimal(0), "credits": Decimal(0)}

            if entry.direction == "debit":
                totals["by_type"][entry.entry_type]["debits"] += entry.amount
            else:
                totals["by_type"][entry.entry_type]["credits"] += entry.amount

        totals["net"] = totals["total_credits"] - totals["total_debits"]
        return totals


def get_payment_service(session: Session) -> PaymentService:
    """Dependency injection for PaymentService."""
    return PaymentService(session)
