"""Tests for IntegrationHub persistent webhook idempotency and distributed rate limiter."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import create_engine

from invoicetruth.integrationhub.service.persistence import (
    PROVIDER_SYNC_LIMITS,
    PersistentRateLimiter,
    PersistentWebhookIdempotencyStore,
)


def test_persistent_webhook_idempotency_is_tenant_scoped_and_deduplicates() -> None:
    engine = create_engine("sqlite+pysqlite://")
    store = PersistentWebhookIdempotencyStore(engine, default_ttl_seconds=300)
    org_a, org_b = uuid4(), uuid4()

    assert (
        store.claim(organization_id=org_a, provider="stripe", idempotency_key="evt_123") is True
    )
    # Duplicate in same tenant/provider is rejected
    assert (
        store.claim(organization_id=org_a, provider="stripe", idempotency_key="evt_123") is False
    )
    # Same key in different tenant is allowed
    assert (
        store.claim(organization_id=org_b, provider="stripe", idempotency_key="evt_123") is True
    )

    with pytest.raises(ValueError):
        store.claim(organization_id=org_a, provider="stripe", idempotency_key="   ")


def test_persistent_rate_limiter_enforces_fixed_window_and_resets() -> None:
    engine = create_engine("sqlite+pysqlite://")
    limiter = PersistentRateLimiter(engine)

    d1 = limiter.check("plaid:org1", limit=2, window_seconds=60, now_epoch=1200)
    d2 = limiter.check("plaid:org1", limit=2, window_seconds=60, now_epoch=1210)
    d3 = limiter.check("plaid:org1", limit=2, window_seconds=60, now_epoch=1220)
    assert (d1.allowed, d2.allowed, d3.allowed) == (True, True, False)
    assert d3.retry_after_seconds == 40

    # Next window allows again
    d4 = limiter.check("plaid:org1", limit=2, window_seconds=60, now_epoch=1260)
    assert d4.allowed is True
    assert d4.count == 1


def test_provider_sync_limits_documented() -> None:
    assert PROVIDER_SYNC_LIMITS["plaid"]["max_history_days"] == 730
    assert PROVIDER_SYNC_LIMITS["plaid"]["cursor_ttl_days"] == 30
    assert {"plaid", "quickbooks", "xero", "stripe", "razorpay", "local_demo"} <= set(
        PROVIDER_SYNC_LIMITS
    )
