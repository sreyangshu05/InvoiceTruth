# TruthOCR Validation Rules

**Version:** 1.0  
**Date:** 2026-12-04  
**Status:** Partial; deterministic rule code exists, but live/provider-backed output has not been validated.

---

## 1. Overview

This document describes the deterministic validation rules implemented in TruthOCR. Validation rules are schema-specific and produce `ValidationFinding` records with severity levels.

---

## 2. Validation Severity Levels

| Severity | Meaning | Extraction Status Impact |
|----------|---------|--------------------------|
| `info` | Informational, no action needed | No change |
| `warning` | Potential issue, review recommended | `review_required` |
| `error` | Clear error, must fix | `review_required` / `invalid` |
| `critical` | Fundamental problem, blocks completion | `invalid` |

---

## 2. Validation Rule Categories

### 2.1 Invoice Rules (`invoice_v1`)

| Rule Code | Description | Severity | Formula |
|-----------|-------------|----------|---------|
| `invoice.total_matches_subtotal_plus_tax` | Total equals subtotal + tax | `error` | `total == subtotal + tax_amount` |
| `invoice.line_items_sum_to_subtotal` | Line items sum to subtotal | `error` | `Σ line_total == subtotal` |
| `invoice.line_item_N.quantity_times_unit_price` | Qty × unit_price ≈ line_total | `warning` | `\|qty × unit_price - line_total\| ≤ 0.02` |
| `invoice.line_item_N.tax_calculation` | line_total × tax_rate ≈ tax_amount | `warning` | `\|line_total × tax_rate - tax_amount\| ≤ 0.02` |
| `invoice.due_date_after_invoice_date` | Due date ≥ invoice date | `error` | `due_date ≥ invoice_date` |
| `invoice.invoice_date_not_future` | Invoice date ≤ today | `warning` | `invoice_date ≤ today` |
| `invoice.invoice_date_not_too_old` | Invoice date ≥ 10 years ago | `info` | `invoice_date ≥ today - 10 years` |
| `invoice.currency_consistency` | All money fields same currency | `error` | All currency fields = document currency |
| `invoice.currency_format` | Valid ISO 4217 code | `error` | 3-letter ISO code |
| **Required Fields** | Required fields present | `error` | `invoice_number`, `invoice_date`, `supplier_name`, `customer_name`, `currency`, `total` |

---

### 2.2 Credit Note Rules (`credit_note_v1`)

| Rule Code | Description | Severity |
|-----------|-------------|----------|
| `credit_note.negative_total` | Total ≤ 0 | `warning` |
| `credit_note.original_invoice_reference` | Original invoice reference present | `warning` |
| `credit_note.line_items_sum_to_subtotal` | Σ line_total = subtotal | `error` |
| **Generic rules** | Date plausibility, currency, required fields | Various |

### 2.3 Debit Note Rules (`debit_note_v1`)

| Rule Code | Description | Severity |
|-----------|-------------|----------|
| `debit_note.original_invoice_reference` | Original invoice reference required | `warning` |
| `debit_note.line_items_sum_to_subtotal` | Σ line_total = subtotal | `error` |
| Generic rules | Date, currency, required fields | Various |

### 2.4 Purchase Order Rules (`purchase_order_v1`)

| Rule Code | Description | Severity |
|-----------|-------------|----------|
| `purchase_order.line_items_sum_to_subtotal` | Σ line_total = subtotal | `error` |
| `purchase_order.date_plausibility` | PO date not future, not too old | `warning` |
| Generic rules | Currency, required fields | Various |

---

## 3. Generic Validation Rules (All Schemas)

| Rule Code | Description | Severity |
|-----------|-------------|----------|
| `field.{name}.required` | Required field present | `warning` |
| `field.{name}.format` | Field matches expected format | `error` |

---

## 4. Rule Implementation Details

### 4.1 `_check_total_matches_subtotal_plus_tax`

```python
# Rule: invoice.total_matches_subtotal_plus_tax
subtotal = _get_decimal(data, "subtotal")
tax = _get_decimal(data, "tax_amount")
total = _get_decimal(data, "total")

if all present:
    expected = subtotal + tax
    if total != expected:
        return Finding(
            rule_code="invoice.total_matches_subtotal_plus_tax",
            severity="error",
            message=f"Total ({total}) != subtotal ({subtotal}) + tax ({tax}) = {expected}",
            expected=str(expected),
            actual=str(total),
            field_references=["subtotal", "tax_amount", "total"]
        )
```

**Severity:** `error`  
**Trigger:** `total != subtotal + tax_amount`  
**Fields:** `subtotal`, `tax_amount`, `total`

---

### 2.2 `_check_line_items_sum_to_subtotal`

```python
# Rule: invoice.line_items_sum_to_subtotal
line_items = data.get("line_items", [])
subtotal = _get_decimal(data, "subtotal")

if line_items and subtotal:
    line_sum = sum(_get_decimal_from_obj(item, "line_total") for item in line_items)
    if line_sum != subtotal:
        return Finding(
            rule_code="invoice.line_items_sum_to_subtotal",
            severity="error",
            message=f"Line items sum ({line_sum}) != subtotal ({subtotal})",
            expected=str(subtotal),
            actual=str(line_sum),
            field_references=["line_items", "subtotal"]
        )
```

**Severity:** `error`  
**Trigger:** `Σ line_total != subtotal`  
**Fields:** `line_items[*].line_total`, `subtotal`

---

### 2.3 `_check_line_item_calculations`

```python
# Per line item: qty × unit_price ≈ line_total
for i, item in enumerate(line_items):
    qty = _get_decimal_from_obj(item, "quantity")
    unit_price = _get_decimal_from_obj(item, "unit_price")
    line_total = _get_decimal_from_obj(item, "line_total")
    
    if all present:
        expected = qty * unit_price
        if abs(expected - line_total) > Decimal("0.02"):
            findings.append(Finding(
                rule_code=f"invoice.line_item_{i}.quantity_times_unit_price",
                severity="warning",
                message=f"Line {i+1}: qty ({qty}) × price ({unit_price}) = {expected}, but line_total is {line_total}",
                expected=str(expected),
                actual=str(line_total),
                field_references=[f"line_items[{i}].quantity", f"line_items[{i}].unit_price", f"line_items[{i}].line_total"]
            ))
```

**Severity:** `warning`  
**Tolerance:** ±0.02 (rounding)  
**Fields:** `line_items[N].quantity`, `line_items[N].unit_price`, `line_items[N].line_total`

---

### 2.4 `_check_tax_consistency`

```python
# Tax: line_total × tax_rate ≈ tax_amount
for i, item in enumerate(line_items):
    line_total = _get_decimal_from_obj(item, "line_total")
    tax_rate = _get_decimal_from_obj(item, "tax_rate")
    tax_amount = _get_decimal_from_obj(item, "tax_amount")
    
    if all present:
        expected = line_total * tax_rate
        if abs(expected - tax_amount) > Decimal("0.02"):
            findings.append(Finding(
                rule_code=f"invoice.line_item_{i}.tax_calculation",
                severity="warning",
                message=f"Line {i+1}: line_total ({line_total}) × tax_rate ({tax_rate}) = {expected}, but tax_amount is {tax_amount}",
                expected=str(expected),
                actual=str(tax_amount),
                field_references=[f"line_items[{i}].line_total", f"line_items[{i}].tax_rate", f"line_items[{i}].tax_amount"]
            ))
```

**Severity:** `warning`  
**Tolerance:** ±0.02  
**Fields:** `line_items[N].line_total`, `line_items[N].tax_rate`, `line_items[N].tax_amount`

---

### 2.5 `_check_date_plausibility`

```python
# Invoice date
if invoice_date_str:
    invoice_date = datetime.strptime(invoice_date_str, "%Y-%m-%d").date()
    if invoice_date > today:
        findings.append(Finding(
            rule_code="invoice.invoice_date_not_future",
            severity="warning",
            message=f"Invoice date ({invoice_date}) is in the future",
            field_references=["invoice_date"]
        ))
    if invoice_date < date(today.year - 10, 1, 1):
        findings.append(Finding(
            rule_code="invoice.invoice_date_not_too_old",
            severity="info",
            message=f"Invoice date ({invoice_date}) is more than 10 years ago",
            field_references=["invoice_date"]
        ))

# Due date vs invoice date
if invoice_date_str and due_date_str:
    invoice_date = datetime.strptime(invoice_date_str, "%Y-%m-%d").date()
    due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date()
    if due_date < invoice_date:
        findings.append(Finding(
            rule_code="invoice.due_date_after_invoice_date",
            severity="error",
            message=f"Due date ({due_date}) is before invoice date ({invoice_date})",
            field_references=["invoice_date", "due_date"]
        ))
```

**Severity:** `error` (due_date < invoice_date), `warning` (future invoice date)  
**Fields:** `invoice_date`, `due_date`

---

### 2.5 `_check_currency_consistency`

```python
currency = data.get("currency")
if currency:
    if len(currency) != 3 or not currency.isalpha():
        findings.append(Finding(
            rule_code="invoice.currency_format",
            severity="error",
            message=f"Currency '{currency}' is not a valid ISO 4217 code",
            field_references=["currency"]
        ))
    # Note: Cross-field currency consistency checked in generic validation
```

**Severity:** `error`  
**Fields:** All monetary fields must use same currency

---

### 2.6 `_check_required_fields`

```python
required_fields = {
    "invoice": ["invoice_number", "invoice_date", "supplier_name", "customer_name", "currency", "total"],
    "credit_note": ["credit_note_number", "credit_note_date", "original_invoice_reference", "supplier_name", "customer_name", "currency", "total"],
    "purchase_order": ["po_number", "po_date", "supplier_name", "buyer_name", "currency", "total"],
}

for field in required_fields.get(schema_type, []):
    value = data.get(field)
    if not value or (isinstance(value, str) and not value.strip()):
        findings.append(Finding(
            rule_code=f"{schema_type}.{field}.required",
            severity="error",
            message=f"Required field '{field}' is missing",
            field_references=[field]
        ))
```

**Severity:** `error`  
**Per-schema required fields**

---

### 2.7 Credit Note Specific

```python
# _check_credit_note_negative
total = _get_decimal(data, "total")
if total is not None and total > 0:
    return Finding(
        rule_code="credit_note.negative_total",
        severity="warning",
        message=f"Credit note total ({total}) is positive; expected negative or zero",
        expected="<= 0",
        actual=str(total),
        field_references=["total"]
    )

# _check_original_invoice_reference
ref = data.get("original_invoice_reference") or data.get("invoice_reference")
if not ref:
    return Finding(
        rule_code="credit_note.original_invoice_reference",
        severity="warning",
        message="Credit note does not reference original invoice",
        field_references=["original_invoice_reference"]
    )
```

---

## 3. Generic Validations (`_validate_generic`)

Applied to ALL document types:

```python
def _validate_generic(data, fields):
    findings = []
    
    # Empty required fields
    for field in fields:
        if field.validation_status == "pending":
            raw = field.raw_value
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                findings.append(Finding(
                    rule_code=f"field.{field.field_name}.required",
                    severity="warning",
                    message=f"Field '{field.field_name}' is empty or missing",
                    field_references=[field.field_name]
                ))
    
    return findings
```

---

## 4. Finding Output Format

```json
{
  "rule_code": "invoice.total_matches_subtotal_plus_tax",
  "severity": "error",
  "message": "Total (109.00) does not match subtotal (100.00) + tax (8.50) = 108.50",
  "expected": "108.50",
  "actual": "109.00",
  "field_references": ["subtotal", "tax_amount", "total"],
  "rule_metadata": {}
}
```

| Field | Type | Description |
|-------|------|-------------|
| `rule_code` | string | Unique rule identifier |
| `severity` | string | `info` \| `warning` \| `error` \| `critical` |
| `message` | string | Human-readable explanation |
| `expected` | string \| null | Expected value |
| `actual` | string \| null | Actual extracted value |
| `field_references` | string[] | Referenced field names |
| `rule_metadata` | object | Additional context |

---

## 4. Validation Execution

```python
def run_validation_rules(
    extraction_data: dict,
    field_extractions: list[FieldExtraction],
    schema_name: str
) -> list[dict]:
    findings = []
    
    if schema_name == "invoice_v1":
        findings.extend(_validate_invoice(data, fields))
    elif schema_name == "credit_note_v1":
        findings.extend(_validate_credit_note(data, fields))
    # ... other schemas
    
    # Always run generic validations
    findings.extend(_validate_generic(data, fields))
    
    return findings
```

---

## 5. Validation Summary Update

After validation, extraction status is updated:

```python
severity_counts = Counter(f["severity"] for f in findings)

if severity_counts["critical"] > 0 or severity_counts["error"] > 0:
    extraction.status = "review_required"
elif severity_counts["warning"] > 0:
    extraction.status = "review_required"
else:
    extraction.status = "valid"

extraction.validation_summary = dict(severity_counts)
```

**Status Mapping:**
| Findings | Status |
|----------|--------|
| No findings | `valid` |
| Only `info` | `valid` |
| Any `warning` | `review_required` |
| Any `error` | `review_required` |
| Any `critical` | `invalid` |

---

## 6. Custom Rule Extension

### Adding Custom Rules

1. Create validation function: `_check_my_rule(data, fields)`
2. Add to schema-specific validator (`_validate_invoice`, etc.)
3. Return `list[dict]` with required fields
4. Rule code follows pattern: `{schema}.{rule_name}`

### Example Custom Rule

```python
def _check_custom_discount_limit(data, fields):
    """Discount cannot exceed 50% of subtotal."""
    discount = _get_decimal(data, "discount_amount")
    subtotal = _get_decimal(data, "subtotal")
    
    if discount is not None and subtotal is not None and subtotal > 0:
        if discount / subtotal > Decimal("0.5"):
            return [{
                "rule_code": "invoice.discount_limit",
                "severity": "warning",
                "message": f"Discount ({discount}) exceeds 50% of subtotal ({subtotal})",
                "field_references": ["discount_amount", "subtotal"]
            }]
    return []
```

---

*Validation Rules document version 1.0 — TruthOCR Phase 07 Complete*
