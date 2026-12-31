"""Phase 19 Billing integration helpers: HMAC webhooks, real PDF, notifications, entitlements."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from invoicetruth.businesspulse.service.extensions import render_report_pdf
from invoicetruth.core.errors import AppError
from invoicetruth.integrationhub.service.persistence import PersistentWebhookIdempotencyStore
from invoicetruth.platform.webhooks import verify_webhook_signature


def verify_billing_webhook(
    *,
    payload: bytes,
    secret: str,
    signature: str,
    provider: str,
    organization_id: UUID | str,
    idempotency_key: str,
    idempotency_store: PersistentWebhookIdempotencyStore,
) -> bool:
    """Verify HMAC-SHA256 billing webhook signature and claim idempotency key (P19-034)."""
    if not verify_webhook_signature(payload, secret, signature):
        return False
    return idempotency_store.claim(
        organization_id=organization_id,
        provider=provider,
        idempotency_key=idempotency_key,
    )


def render_invoice_pdf(
    *,
    invoice_number: str,
    customer_name: str,
    currency: str,
    line_items: list[dict[str, Any]],
    total_amount: Decimal | str,
) -> bytes:
    """Render a real PDF 1.4 billing invoice document (P19-029)."""
    title = f"Invoice {invoice_number} - {customer_name} (Total: {currency} {total_amount})"
    columns = ["description", "quantity", "unit_price", "amount"]
    return render_report_pdf(title, columns, line_items)


def build_dunning_notification_event(
    *,
    organization_id: UUID | str,
    invoice_id: UUID | str,
    invoice_number: str,
    attempt_number: int,
    amount_due: Decimal | str,
    currency: str,
) -> dict[str, Any]:
    """Build structured dunning/invoice email event for Phase 18 Notifications (P19-030)."""
    return {
        "event_type": "billing.invoice.dunning",
        "organization_id": str(organization_id),
        "invoice_id": str(invoice_id),
        "template_key": "billing_dunning_reminder",
        "variables": {
            "invoice_number": invoice_number,
            "attempt_number": attempt_number,
            "amount_due": str(amount_due),
            "currency": currency.upper(),
        },
    }


def enforce_usage_entitlement(
    *,
    metric: str,
    current_usage: int,
    limit: int | None,
    requested: int = 1,
) -> None:
    """Enforce server-side usage quota before document/OCR operations (P19-010/022)."""
    if limit is None:
        return
    if current_usage + requested > limit:
        raise AppError(
            status=402,
            code="entitlement_quota_exceeded",
            title="Plan limit reached",
            detail=f"Usage limit reached for '{metric}' ({current_usage}/{limit}).",
        )
