"""Verification tests for platform scaling, security, calibration, and propagation modules."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from invoicetruth.entitylink.pipeline.propagation import propagate_supplier_merge
from invoicetruth.platform.caching import InMemoryCache, tenant_cache_key
from invoicetruth.platform.sharding import ShardConfig, TenantShardRouter
from invoicetruth.platform.webauthn import WebAuthnChallengeStore
from invoicetruth.platform.webhooks import (
    build_document_status_webhook,
    validate_webhook_url,
    verify_webhook_signature,
)
from invoicetruth.truthocr.extraction.calibration import (
    ConfidenceCalibrator,
    validate_custom_fields,
)


def test_tenant_namespaced_cache_and_ttl() -> None:
    cache = InMemoryCache()
    org_a, org_b = uuid4(), uuid4()
    key_a = tenant_cache_key(org_a, "po", "1001")
    key_b = tenant_cache_key(org_b, "po", "1001")
    assert key_a != key_b

    cache.set(key_a, {"total": "42.00"}, ttl_seconds=60)
    assert cache.get(key_a) == {"total": "42.00"}
    assert cache.get(key_b) is None

    cache.delete(key_a)
    assert cache.get(key_a) is None


def test_tenant_shard_router_and_read_replica() -> None:
    shards = [
        ShardConfig("shard-0", "postgresql://w0/db", "postgresql://r0/db"),
        ShardConfig("shard-1", "postgresql://w1/db", "postgresql://r1/db"),
    ]
    router = TenantShardRouter(shards)
    org_id = uuid4()
    chosen = router.shard_for_tenant(org_id)
    assert chosen == router.shard_for_tenant(org_id)
    assert router.database_url(org_id, read_only=False) == chosen.writer_url
    assert router.database_url(org_id, read_only=True) == chosen.reader_url


def test_webauthn_challenge_is_single_use() -> None:
    store = WebAuthnChallengeStore(ttl_seconds=60)
    user_id = uuid4()
    challenge = store.issue(user_id, "registration")
    assert len(challenge.challenge_b64url) >= 40
    assert store.consume(user_id, "registration", "wrong") is False
    # Consumed on first attempt so replay fails
    challenge2 = store.issue(user_id, "registration")
    assert store.consume(user_id, "registration", challenge2.challenge_b64url) is True
    assert store.consume(user_id, "registration", challenge2.challenge_b64url) is False


def test_webhook_signing_and_ssrf_guard() -> None:
    raw, headers = build_document_status_webhook(
        organization_id=str(uuid4()),
        document_id=str(uuid4()),
        status="ready",
        secret="test-webhook-secret",
        event_id="evt_1",
    )
    assert verify_webhook_signature(raw, "test-webhook-secret", headers["X-InvoiceTruth-Signature"])
    assert not verify_webhook_signature(raw, "wrong-secret", headers["X-InvoiceTruth-Signature"])

    assert validate_webhook_url("https://hooks.example.com/invoicetruth") == (
        "https://hooks.example.com/invoicetruth"
    )
    for blocked in (
        "http://hooks.example.com/hook",
        "https://127.0.0.1/hook",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.5/hook",
        "https://localhost/hook",
    ):
        with pytest.raises(ValueError):
            validate_webhook_url(blocked)


def test_truthocr_confidence_calibration_and_custom_schema() -> None:
    cal = ConfidenceCalibrator(temperature=1.5, review_threshold=0.8)
    assert 0.0 < cal.calibrate(0.5) < 1.0
    assert abs(cal.calibrate(0.5) - 0.5) < 1e-4
    assert cal.needs_review(0.6) is True
    assert cal.needs_review(0.99) is False

    schema = {"cost_center": "string", "freight_fee": "number", "rush": "boolean"}
    assert (
        validate_custom_fields(
            schema, {"cost_center": "CC-1", "freight_fee": 12.5, "rush": True}
        )
        == []
    )
    errors = validate_custom_fields(
        schema,
        {"cost_center": 123, "freight_fee": True, "unknown": "x"},
    )
    assert len(errors) == 3


def test_entitylink_propagate_supplier_merge_same_id_noop() -> None:
    org_id, entity_id = uuid4(), uuid4()
    counts = propagate_supplier_merge(
        None,  # type: ignore[arg-type]
        organization_id=org_id,
        source_entity_id=entity_id,
        target_entity_id=entity_id,
        target_legal_name="Acme Corp",
    )
    assert counts == {"purchase_orders": 0, "purchase_invoices": 0, "shipments": 0}


def test_infra_artifacts_exist() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    hpa = (repo_root / "infrastructure" / "k8s" / "hpa.yaml").read_text(encoding="utf-8")
    assert "HorizontalPodAutoscaler" in hpa
    assert "invoicetruth-api-hpa" in hpa
    sql = (
        repo_root
        / "infrastructure"
        / "postgres"
        / "maintenance"
        / "scheduled_reindex_and_partitioning.sql"
    ).read_text(encoding="utf-8")
    assert "REINDEX TABLE CONCURRENTLY" in sql
    assert "PARTITION BY RANGE (occurred_at)" in sql
    assert "prevent_audit_mutation" in sql
