"""Phase 19 Billing verification suite: HMAC webhooks, real PDF, dunning, entitlements."""

from __future__ import annotations

import importlib
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine

from invoicetruth.billing.service.integrations import (
    build_dunning_notification_event,
    enforce_usage_entitlement,
    render_invoice_pdf,
    verify_billing_webhook,
)
from invoicetruth.core.errors import AppError
from invoicetruth.integrationhub.service.persistence import PersistentWebhookIdempotencyStore
from invoicetruth.platform.webhooks import sign_webhook_payload


@pytest.mark.parametrize(
    "module_name",
    [
        "invoicetruth.billing.api.routes.addons",
        "invoicetruth.billing.api.routes.admin",
        "invoicetruth.billing.api.routes.analytics",
        "invoicetruth.billing.api.routes.coupons",
        "invoicetruth.billing.api.routes.discounts",
        "invoicetruth.billing.api.routes.invoices",
        "invoicetruth.billing.api.routes.payments",
        "invoicetruth.billing.api.routes.prices",
        "invoicetruth.billing.api.routes.products",
        "invoicetruth.billing.api.routes.subscriptions",
        "invoicetruth.billing.api.routes.tax",
        "invoicetruth.billing.api.routes.usage",
        "invoicetruth.billing.api.routes.webhooks",
    ],
)
def test_billing_route_modules_import_cleanly(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert hasattr(module, "router")


def test_verify_billing_webhook_checks_hmac_and_replay() -> None:
    engine = create_engine("sqlite+pysqlite://")
    store = PersistentWebhookIdempotencyStore(engine, default_ttl_seconds=300)
    org_id = uuid4()
    payload = b'{"event":"invoice.paid"}'
    sig = sign_webhook_payload(payload, "billing-secret")

    assert (
        verify_billing_webhook(
            payload=payload,
            secret="billing-secret",
            signature="bad-sig",
            provider="stripe",
            organization_id=org_id,
            idempotency_key="evt_paid_1",
            idempotency_store=store,
        )
        is False
    )
    assert (
        verify_billing_webhook(
            payload=payload,
            secret="billing-secret",
            signature=sig,
            provider="stripe",
            organization_id=org_id,
            idempotency_key="evt_paid_1",
            idempotency_store=store,
        )
        is True
    )
    # Replay rejected
    assert (
        verify_billing_webhook(
            payload=payload,
            secret="billing-secret",
            signature=sig,
            provider="stripe",
            organization_id=org_id,
            idempotency_key="evt_paid_1",
            idempotency_store=store,
        )
        is False
    )


def test_render_invoice_pdf_produces_valid_pdf() -> None:
    pdf = render_invoice_pdf(
        invoice_number="INV-2026-001",
        customer_name="Acme Corp",
        currency="USD",
        line_items=[
            {
                "description": "Pro Plan",
                "quantity": 1,
                "unit_price": "99.00",
                "amount": "99.00",
            }
        ],
        total_amount=Decimal("99.00"),
    )
    assert pdf.startswith(b"%PDF-1.4")
    assert b"INV-2026-001" in pdf
    assert b"%%EOF" in pdf


def test_dunning_event_and_entitlement_enforcement() -> None:
    event = build_dunning_notification_event(
        organization_id=uuid4(),
        invoice_id=uuid4(),
        invoice_number="INV-2026-002",
        attempt_number=2,
        amount_due=Decimal("49.00"),
        currency="usd",
    )
    assert event["event_type"] == "billing.invoice.dunning"
    assert event["variables"]["currency"] == "USD"

    enforce_usage_entitlement(metric="documents", current_usage=9, limit=10, requested=1)
    enforce_usage_entitlement(metric="documents", current_usage=100, limit=None, requested=1)

    with pytest.raises(AppError) as exc_info:
        enforce_usage_entitlement(metric="documents", current_usage=10, limit=10, requested=1)
    assert exc_info.value.status == 402
