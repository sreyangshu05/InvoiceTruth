"""Focused verification tests for Phase 10 DeliveryProof hardening fixes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from invoicetruth.deliveryproof.api import routes as dp_routes
from invoicetruth.deliveryproof.api.routes import ShipmentCreate, _csv_safe


def test_shipment_tracking_url_allows_only_http_https() -> None:
    now = datetime.now(UTC)
    valid = ShipmentCreate(
        purchase_order_id=uuid4(),
        shipment_number="SHP-1001",
        dispatch_date=now,
        expected_delivery_date=now + timedelta(days=3),
        tracking_url="https://carrier.example.com/track/12345",
    )
    assert valid.tracking_url == "https://carrier.example.com/track/12345"

    for bad_url in (
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "ftp://carrier.example.com/file",
        "not-a-url",
    ):
        with pytest.raises(ValidationError):
            ShipmentCreate(
                purchase_order_id=uuid4(),
                shipment_number="SHP-1001",
                dispatch_date=now,
                tracking_url=bad_url,
            )


def test_deliveryproof_csv_safe_neutralizes_formula_injection() -> None:
    assert _csv_safe("=HYPERLINK('http://evil')") == "'=HYPERLINK('http://evil')"
    assert _csv_safe("+1234") == "'+1234"
    assert _csv_safe("-1234") == "'-1234"
    assert _csv_safe("@SUM(A1)") == "'@SUM(A1)"
    assert _csv_safe("SHP-1001") == "SHP-1001"


def test_deliveryproof_routes_have_locking_batching_and_new_endpoints() -> None:
    source = open(dp_routes.__file__, encoding="utf-8").read()
    assert ".with_for_update()" in source
    assert "group_by(DeliveryEvent.shipment_id)" in source
    assert "normalized_source_ref = payload.source_reference.strip()" in source
    assert "payload.expected_delivery_date < payload.dispatch_date" in source
    assert "/shipments/export" in source
    assert "/purchase-orders/{purchase_order_id}/timeline" in source
