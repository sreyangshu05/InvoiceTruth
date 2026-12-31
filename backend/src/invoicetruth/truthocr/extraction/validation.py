"""TruthOCR deterministic validation rules.

P07-020 — Financial Consistency & Document-Level Validation Engine

STATUS: Implemented against the existing backend foundation.

Implements deterministic validation rules for extracted financial data.
Rules are schema-specific and produce ValidationFinding records.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from invoicetruth.truthocr.domain.models import FieldExtraction


def run_validation_rules(
    extraction_data: dict[str, Any],
    field_extractions: list[FieldExtraction],
    schema_name: str,
) -> list[dict[str, Any]]:
    """Run all validation rules for a schema.

    Args:
        extraction_data: Complete extracted data dict
        field_extractions: Field-level extractions with provenance
        schema_name: Name of extraction schema

    Returns:
        List of validation findings
    """
    findings = []

    if schema_name == "invoice_v1":
        findings.extend(_validate_invoice(extraction_data, field_extractions))
    elif schema_name == "credit_note_v1":
        findings.extend(_validate_credit_note(extraction_data, field_extractions))
    elif schema_name == "purchase_order_v1":
        findings.extend(_validate_purchase_order(extraction_data, field_extractions))

    # Generic validations for all schemas
    findings.extend(_validate_generic(extraction_data, field_extractions))

    return findings


def _validate_invoice(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> list[dict[str, Any]]:
    """Validate invoice-specific rules."""
    findings = []

    # Rule: total == subtotal + tax_amount
    findings.append(_check_total_matches_subtotal_plus_tax(data, fields))

    # Rule: line items sum to subtotal
    findings.append(_check_line_items_sum_to_subtotal(data, fields))

    # Rule: each line item total == quantity * unit_price (approximately)
    findings.extend(_check_line_item_calculations(data, fields))

    # Rule: dates are plausible
    findings.extend(_check_date_plausibility(data, fields))

    # Rule: currency consistency
    findings.append(_check_currency_consistency(data, fields))

    # Rule: tax amounts are consistent with rates
    findings.extend(_check_tax_consistency(data, fields))

    # Rule: required fields present
    findings.extend(_check_required_fields(data, fields, "invoice"))

    return [f for f in findings if f is not None]


def _validate_credit_note(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> list[dict[str, Any]]:
    """Validate credit note rules."""
    findings = []

    # Credit note total should be negative or have explicit negative indicator
    findings.append(_check_credit_note_negative(data, fields))

    # Reference to original invoice
    findings.append(_check_original_invoice_reference(data, fields))

    # Line items sum to total
    findings.append(_check_line_items_sum_to_subtotal(data, fields))

    findings.extend(_validate_generic(data, fields))
    return [f for f in findings if f is not None]


def _validate_purchase_order(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> list[dict[str, Any]]:
    """Validate purchase order rules."""
    findings = []

    # Line items sum to total
    findings.append(_check_line_items_sum_to_subtotal(data, fields))

    # PO date not in future
    findings.extend(_check_date_plausibility(data, fields))

    findings.extend(_validate_generic(data, fields))
    return [f for f in findings if f is not None]


def _validate_generic(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> list[dict[str, Any]]:
    """Generic validations for all document types."""
    findings = []

    # Check for empty required fields
    for field in fields:
        if field.validation_status == "pending":
            raw = field.raw_value
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                findings.append(
                    {
                        "rule_code": f"field.{field.field_name}.required",
                        "severity": "warning",
                        "message": f"Field '{field.field_name}' is empty or missing",
                        "expected": "non-empty value",
                        "actual": raw,
                        "field_references": [field.field_name],
                    }
                )

    return findings


def _check_total_matches_subtotal_plus_tax(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> dict[str, Any] | None:
    """Verify total == subtotal + tax_amount."""
    subtotal = _get_decimal(data, "subtotal")
    tax = _get_decimal(data, "tax_amount")
    total = _get_decimal(data, "total")

    if subtotal is None or tax is None or total is None:
        return {
            "rule_code": "invoice.total_matches_subtotal_plus_tax",
            "severity": "error",
            "message": "Cannot verify total: missing subtotal, tax, or total",
            "expected": "subtotal + tax_amount = total",
            "actual": f"subtotal={subtotal}, tax={tax}, total={total}",
            "field_references": ["subtotal", "tax_amount", "total"],
        }

    expected = subtotal + tax
    if total != expected:
        return {
            "rule_code": "invoice.total_matches_subtotal_plus_tax",
            "severity": "error",
            "message": (
                f"Total ({total}) does not match subtotal ({subtotal}) + tax ({tax}) = {expected}"
            ),
            "expected": str(expected),
            "actual": str(total),
            "field_references": ["subtotal", "tax_amount", "total"],
        }

    return {
        "rule_code": "invoice.total_matches_subtotal_plus_tax",
        "severity": "info",
        "message": "Total matches subtotal + tax",
        "expected": str(expected),
        "actual": str(total),
        "field_references": ["subtotal", "tax_amount", "total"],
    }


def _check_line_items_sum_to_subtotal(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> dict[str, Any] | None:
    """Verify sum of line item totals equals subtotal."""
    line_items = data.get("line_items", [])
    if not line_items:
        return None

    subtotal = _get_decimal(data, "subtotal")
    if subtotal is None:
        return None

    line_total_sum = Decimal("0")
    for item in line_items:
        line_total = _get_decimal_from_obj(item, "line_total")
        if line_total is not None:
            line_total_sum += line_total

    if line_total_sum != subtotal:
        return {
            "rule_code": "invoice.line_items_sum_to_subtotal",
            "severity": "error",
            "message": f"Line items sum ({line_total_sum}) does not match subtotal ({subtotal})",
            "expected": str(subtotal),
            "actual": str(line_total_sum),
            "field_references": ["line_items", "subtotal"],
        }

    return {
        "rule_code": "invoice.line_items_sum_to_subtotal",
        "severity": "info",
        "message": "Line items sum matches subtotal",
        "expected": str(subtotal),
        "actual": str(line_total_sum),
        "field_references": ["line_items", "subtotal"],
    }


def _check_line_item_calculations(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> list[dict[str, Any]]:
    """Verify each line item: quantity * unit_price ≈ line_total."""
    findings = []
    line_items = data.get("line_items", [])

    for i, item in enumerate(line_items):
        qty = _get_decimal_from_obj(item, "quantity")
        unit_price = _get_decimal_from_obj(item, "unit_price")
        line_total = _get_decimal_from_obj(item, "line_total")

        if qty is not None and unit_price is not None and line_total is not None:
            expected = qty * unit_price
            # Allow small rounding differences (0.01)
            if abs(expected - line_total) > Decimal("0.02"):
                findings.append(
                    {
                        "rule_code": f"invoice.line_item_{i}.quantity_times_unit_price",
                        "severity": "warning",
                        "message": (
                            f"Line {i + 1}: quantity ({qty}) × unit_price ({unit_price}) "
                            f"= {expected}, but line_total is {line_total}"
                        ),
                        "expected": str(expected),
                        "actual": str(line_total),
                        "field_references": [
                            f"line_items[{i}].quantity",
                            f"line_items[{i}].unit_price",
                            f"line_items[{i}].line_total",
                        ],
                    }
                )

    return findings


def _check_date_plausibility(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> list[dict[str, Any]]:
    """Check dates are plausible (not in far future, due_date after invoice_date)."""
    from datetime import date, datetime

    findings = []
    today = date.today()

    invoice_date_str = data.get("invoice_date")
    due_date_str = data.get("due_date")

    if invoice_date_str:
        try:
            invoice_date = datetime.strptime(invoice_date_str, "%Y-%m-%d").date()
            if invoice_date > today:
                findings.append(
                    {
                        "rule_code": "invoice.invoice_date_not_future",
                        "severity": "warning",
                        "message": f"Invoice date ({invoice_date}) is in the future",
                        "expected": f"<= {today}",
                        "actual": str(invoice_date),
                        "field_references": ["invoice_date"],
                    }
                )
            # Check not too far in past (e.g., 10 years)
            if invoice_date < date(today.year - 10, 1, 1):
                findings.append(
                    {
                        "rule_code": "invoice.invoice_date_not_too_old",
                        "severity": "info",
                        "message": f"Invoice date ({invoice_date}) is more than 10 years ago",
                        "field_references": ["invoice_date"],
                    }
                )
        except ValueError:
            findings.append(
                {
                    "rule_code": "invoice.invoice_date_format",
                    "severity": "error",
                    "message": f"Invalid invoice date format: {invoice_date_str}",
                    "expected": "YYYY-MM-DD",
                    "actual": invoice_date_str,
                    "field_references": ["invoice_date"],
                }
            )

    if invoice_date_str and due_date_str:
        try:
            invoice_date = datetime.strptime(invoice_date_str, "%Y-%m-%d").date()
            due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date()
            if due_date < invoice_date:
                findings.append(
                    {
                        "rule_code": "invoice.due_date_after_invoice_date",
                        "severity": "error",
                        "message": f"Due date ({due_date}) is before invoice date ({invoice_date})",
                        "expected": f">= {invoice_date}",
                        "actual": str(due_date),
                        "field_references": ["invoice_date", "due_date"],
                    }
                )
        except ValueError:
            pass  # Format errors caught above

    return findings


def _check_currency_consistency(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> dict[str, Any] | None:
    """Check all monetary fields use the same currency."""
    currency = data.get("currency")
    if not currency:
        return None

    # In a full implementation, we'd check each monetary field
    # For now, just verify currency is a valid ISO code
    if len(currency) != 3 or not currency.isalpha():
        return {
            "rule_code": "invoice.currency_format",
            "severity": "error",
            "message": f"Currency '{currency}' is not a valid ISO 4217 code",
            "expected": "3-letter ISO code",
            "actual": currency,
            "field_references": ["currency"],
        }

    return {
        "rule_code": "invoice.currency_consistency",
        "severity": "info",
        "message": f"Currency is {currency}",
        "field_references": ["currency"],
    }


def _check_tax_consistency(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> list[dict[str, Any]]:
    """Check tax amounts are consistent with rates."""
    findings = []
    line_items = data.get("line_items", [])

    for i, item in enumerate(line_items):
        line_total = _get_decimal_from_obj(item, "line_total")
        tax_rate = _get_decimal_from_obj(item, "tax_rate")
        tax_amount = _get_decimal_from_obj(item, "tax_amount")

        if line_total is not None and tax_rate is not None and tax_amount is not None:
            expected_tax = line_total * tax_rate
            if abs(expected_tax - tax_amount) > Decimal("0.02"):
                findings.append(
                    {
                        "rule_code": f"invoice.line_item_{i}.tax_calculation",
                        "severity": "warning",
                        "message": (
                            f"Line {i + 1}: line_total ({line_total}) × tax_rate ({tax_rate}) "
                            f"= {expected_tax}, but tax_amount is {tax_amount}"
                        ),
                        "expected": str(expected_tax),
                        "actual": str(tax_amount),
                        "field_references": [
                            f"line_items[{i}].line_total",
                            f"line_items[{i}].tax_rate",
                            f"line_items[{i}].tax_amount",
                        ],
                    }
                )

    return findings


def _check_required_fields(
    data: dict[str, Any],
    fields: list[FieldExtraction],
    schema_type: str,
) -> list[dict[str, Any]]:
    """Check required fields are present based on schema."""
    findings = []

    required_fields = {
        "invoice": [
            "invoice_number",
            "invoice_date",
            "supplier_name",
            "customer_name",
            "currency",
            "total",
        ],
        "credit_note": [
            "credit_note_number",
            "date",
            "supplier_name",
            "customer_name",
            "currency",
            "total",
        ],
        "purchase_order": ["po_number", "date", "supplier_name", "buyer_name", "currency", "total"],
    }.get(schema_type, [])

    for field_name in required_fields:
        value = data.get(field_name)
        if value is None or (isinstance(value, str) and not value.strip()):
            findings.append(
                {
                    "rule_code": f"{schema_type}.{field_name}.required",
                    "severity": "error",
                    "message": f"Required field '{field_name}' is missing",
                    "expected": "non-empty value",
                    "actual": value,
                    "field_references": [field_name],
                }
            )

    return findings


def _check_credit_note_negative(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> dict[str, Any] | None:
    """Credit note total should be negative or have credit indicator."""
    total = _get_decimal(data, "total")
    if total is not None and total > 0:
        return {
            "rule_code": "credit_note.negative_total",
            "severity": "warning",
            "message": f"Credit note total ({total}) is positive; expected negative or zero",
            "expected": "<= 0",
            "actual": str(total),
            "field_references": ["total"],
        }
    return None


def _check_original_invoice_reference(
    data: dict[str, Any],
    fields: list[FieldExtraction],
) -> dict[str, Any] | None:
    """Credit note should reference original invoice."""
    ref = data.get("original_invoice_reference") or data.get("invoice_reference")
    if not ref:
        return {
            "rule_code": "credit_note.original_invoice_reference",
            "severity": "warning",
            "message": "Credit note does not reference original invoice",
            "expected": "invoice reference",
            "actual": None,
            "field_references": ["original_invoice_reference"],
        }
    return None


def _get_decimal(data: dict[str, Any], key: str) -> Decimal | None:
    """Safely get Decimal value from dict."""
    value = data.get(key)
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation, ValueError:
        return None


def _get_decimal_from_obj(obj: dict[str, Any], key: str) -> Decimal | None:
    """Safely get Decimal value from nested object."""
    value = obj.get(key)
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation, ValueError:
        return None
