"""Focused verification tests for Phase 09 PurchaseVerify hardening fixes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from invoicetruth.purchaseverify.api import routes as pv_routes
from invoicetruth.purchaseverify.api.routes import (
    FindingDecisionInput,
    PurchaseInvoiceCreate,
    PurchaseOrderBulkItemsInput,
    PurchaseOrderCreate,
    PurchaseOrderItemInput,
    _csv_safe,
)


def test_purchase_order_currency_requires_iso_alpha_code() -> None:
    item = PurchaseOrderItemInput(
        description="Widget",
        quantity=Decimal("2"),
        unit_price=Decimal("10.00"),
    )
    valid = PurchaseOrderCreate(
        po_number="PO-1001",
        supplier_id=uuid4(),
        currency="usd",
        items=[item],
    )
    assert valid.currency == "usd"

    for bad_currency in ("12$", "US1", "EURO", ""):
        with pytest.raises(ValidationError):
            PurchaseOrderCreate(
                po_number="PO-1001",
                supplier_id=uuid4(),
                currency=bad_currency,
                items=[item],
            )


def test_purchase_invoice_currency_requires_iso_alpha_code() -> None:
    now = datetime.now(UTC)
    valid = PurchaseInvoiceCreate(
        document_id=uuid4(),
        supplier_id=uuid4(),
        invoice_number="INV-1001",
        invoice_date=now,
        due_date=now + timedelta(days=30),
        currency="INR",
        subtotal=Decimal("100.00"),
        tax_amount=Decimal("18.00"),
        discount_amount=Decimal("0.00"),
        total_amount=Decimal("118.00"),
    )
    assert valid.currency == "INR"

    with pytest.raises(ValidationError):
        PurchaseInvoiceCreate(
            document_id=uuid4(),
            supplier_id=uuid4(),
            invoice_number="INV-1001",
            invoice_date=now,
            currency="999",
            subtotal=Decimal("100.00"),
            total_amount=Decimal("100.00"),
        )


def test_finding_decision_input_rejects_invalid_decision() -> None:
    valid = FindingDecisionInput(decision="accepted", justification="Verified against PO.")
    assert valid.decision == "accepted"

    with pytest.raises(ValidationError):
        FindingDecisionInput(decision="auto_override", justification="Invalid")


def test_routes_use_for_update_and_normalized_duplicates_and_due_date_check() -> None:
    source = open(pv_routes.__file__, encoding="utf-8").read()
    assert ".with_for_update()" in source
    assert "normalized_po_number = payload.po_number.strip()" in source
    assert "normalized_invoice_number = payload.invoice_number.strip()" in source
    assert "payload.due_date < payload.invoice_date" in source
    assert "__import__(" not in source
    assert "uuid4().hex" in source
    assert "db.flush()" in source
    assert "/purchase-orders/{order_id}/items/bulk" in source
    assert "/purchase-orders/export" in source
    assert "/discrepancies/aging" in source


def test_csv_safe_neutralizes_formula_injection() -> None:
    assert _csv_safe("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert _csv_safe("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
    assert _csv_safe("-1+1") == "'-1+1"
    assert _csv_safe("@SUM(1,2)") == "'@SUM(1,2)"
    assert _csv_safe("Acme Supplies") == "Acme Supplies"


def test_bulk_items_input_validation() -> None:
    item = PurchaseOrderItemInput(
        description="Bolts",
        quantity=Decimal("10"),
        unit_price=Decimal("0.50"),
    )
    bulk = PurchaseOrderBulkItemsInput(items=[item, item])
    assert len(bulk.items) == 2

    with pytest.raises(ValidationError):
        PurchaseOrderBulkItemsInput(items=[])
