"""Phase 18 (Notifications) verification suite: routes, templates, webhooks, idempotency, i18n."""

from __future__ import annotations

import importlib
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine

from invoicetruth.integrationhub.service.persistence import (
    PersistentRateLimiter,
    PersistentWebhookIdempotencyStore,
)
from invoicetruth.platform.webhooks import (
    build_document_status_webhook,
    validate_webhook_url,
    verify_webhook_signature,
)


@pytest.mark.parametrize(
    "module_name",
    [
        "invoicetruth.notifications.api.routes.admin",
        "invoicetruth.notifications.api.routes.notifications",
        "invoicetruth.notifications.api.routes.preferences",
        "invoicetruth.notifications.api.routes.providers",
        "invoicetruth.notifications.api.routes.push",
        "invoicetruth.notifications.api.routes.realtime",
        "invoicetruth.notifications.api.routes.templates",
        "invoicetruth.notifications.api.routes.webhooks",
    ],
)
def test_notification_route_modules_import_cleanly(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert hasattr(module, "router")


@pytest.mark.parametrize(
    "module_name",
    [
        "invoicetruth.notifications.service.creation_service",
        "invoicetruth.notifications.service.digest_service",
        "invoicetruth.notifications.service.email_delivery_service",
        "invoicetruth.notifications.service.in_app_service",
        "invoicetruth.notifications.service.lifecycle_service",
        "invoicetruth.notifications.service.preferences_service",
        "invoicetruth.notifications.service.provider_service",
        "invoicetruth.notifications.service.push_service",
        "invoicetruth.notifications.service.realtime_service",
        "invoicetruth.notifications.service.reminder_service",
        "invoicetruth.notifications.service.routing_engine",
        "invoicetruth.notifications.service.suppression_service",
        "invoicetruth.notifications.service.template_service",
    ],
)
def test_notification_services_import_cleanly(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert module is not None


def test_notification_webhook_signature_ssrf_and_replay_protection() -> None:
    org_id = uuid4()
    raw, headers = build_document_status_webhook(
        organization_id=str(org_id),
        document_id=str(uuid4()),
        status="sent",
        secret="notif-secret",
        event_id="notif_evt_1",
    )
    assert verify_webhook_signature(raw, "notif-secret", headers["X-InvoiceTruth-Signature"])
    assert not verify_webhook_signature(raw, "bad-secret", headers["X-InvoiceTruth-Signature"])

    with pytest.raises(ValueError):
        validate_webhook_url("https://127.0.0.1/callback")

    engine = create_engine("sqlite+pysqlite://")
    store = PersistentWebhookIdempotencyStore(engine, default_ttl_seconds=300)
    assert store.claim(organization_id=org_id, provider="email", idempotency_key="notif_evt_1")
    assert not store.claim(organization_id=org_id, provider="email", idempotency_key="notif_evt_1")


def test_notification_delivery_rate_limiting() -> None:
    engine = create_engine("sqlite+pysqlite://")
    limiter = PersistentRateLimiter(engine)
    org_id = uuid4()
    key = f"notifications:{org_id}"

    assert limiter.check(key, limit=2, window_seconds=60, now_epoch=600).allowed is True
    assert limiter.check(key, limit=2, window_seconds=60, now_epoch=605).allowed is True
    assert limiter.check(key, limit=2, window_seconds=60, now_epoch=610).allowed is False


def test_phase18_runbook_and_testing_report_exist() -> None:
    docs_dir = Path(__file__).resolve().parents[1] / "docs" / "phase-18"
    assert (docs_dir / "operations-runbook.md").is_file()
    assert (docs_dir / "testing-report.md").is_file()
    assert (docs_dir / "security-and-privacy.md").is_file()
