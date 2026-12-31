# TruthOCR Financial Consistency & Document-Level Validation Engine

**Prompt:** P07-020 — Financial Consistency & Document-Level Validation Engine  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the deterministic validation engine for extracted financial data. The engine runs schema-specific validation rules and produces `ValidationFinding` records with severity levels. Findings do not alter extracted values — they flag inconsistencies for human review.

---

## 2. Validation Philosophy

| Principle | Implementation |
|-----------|----------------|
| **Deterministic** | Same input always produces same findings |
| **No auto-correction** | Findings flag issues; values never silently altered |
| **Schema-specific** | Rules tailored to document type (invoice, credit note, PO) |
| **Severity levels** | `info`, `warning`, `error`, `critical` |
| **Explainable** | Every finding includes rule code, message, expected/actual values |

---

## 3. Validation Rules by Schema

### 3.1 Invoice (`invoice_v1`)

| Rule Code | Severity | Description |
|-----------|----------|-------------|
| `invoice.total_matches_subtotal_plus_tax` | `error` | `total == subtotal + tax_amount` |
| `invoice.line_items_sum_to_subtotal` | `error` | Sum of `line_total` == `subtotal` |
| `invoice.line_item_{i}.quantity_times_unit_price` | `warning` | `quantity * unit_price ≈ line_total` (±0.02) |
| `invoice.line_item_{i}.tax_calculation` | `warning` | `line_total * tax_rate ≈ tax_amount` (±0.02) |
| `invoice.due_date_after_invoice_date` | `error` | `due_date >= invoice_date` |
| `invoice.invoice_date_not_future` | `warning` | `invoice_date <= today` |
| `invoice.invoice_date_not_too_old` | `info` | `invoice_date >= 10 years ago` |
| `invoice.currency_consistency` | `error` | All money fields use same ISO 4217 currency |
| `invoice.currency_format` | `error` | Currency is valid 3-letter ISO code |
| Required fields | `error` | `invoice_number`, `invoice_date`, `supplier_name`, `customer_name`, `currency`, `total` |

### 3.2 Credit Note (`credit_note_v1`)

| Rule Code | Severity | Description |
|-----------|----------|-------------|
| `credit_note.negative_total` | `warning` | Total ≤ 0 (credit reduces amount owed) |
| `credit_note.original_invoice_reference` | `warning` | Must reference original invoice |
| `credit_note.line_items_sum_to_subtotal` | `error` | Line items sum matches subtotal |
| Generic rules | — | Date plausibility, currency consistency |

### 3.3 Purchase Order (`purchase_order_v1`)

| Rule Code | Severity | Description |
|-----------|----------|-------------|
| `purchase_order.line_items_sum_to_subtotal` | `error` | Line items sum matches subtotal |
| `purchase_order.date_plausibility` | `warning` | PO date not in future, not too old |
| Generic rules | — | Currency consistency |

### 3.4 Generic Rules (All Schemas)

| Rule Code | Severity | Description |
|-----------|----------|-------------|
| `field.{name}.required` | `warning` | Required field is empty/missing |

---

## 4. Validation Flow

```
StructuredExtraction + FieldExtractions
         │
         ▼
run_validation_rules(schema_name)
         │
         ├── Schema-specific rules (invoice, credit_note, PO)
         ├── Generic rules (required fields)
         │
         ▼
List[ValidationFinding]
         │
         ├── rule_code, severity, message
         ├── expected, actual (decimal strings)
         ├── field_references (list of field names)
         ├── rule_metadata (context)
         │
         ▼
Stored in ValidationFinding table
         │
         ▼
Extraction.validation_summary updated with counts by severity
         │
         ▼
Extraction.status updated:
  - "valid" (no errors/warnings)
  - "review_required" (warnings)
  - "invalid" (errors/critical)
```

---

## 5. ValidationFinding Model

```python
class ValidationFinding:
    id: UUID
    structured_extraction_id: UUID
    rule_code: str              # e.g., "invoice.total_matches_subtotal_plus_tax"
    severity: str               # "info" | "warning" | "error" | "critical"
    message: str                # Human-readable explanation
    expected: str | None        # Expected value (decimal string)
    actual: str | None          # Actual extracted value (decimal string)
    field_references: list[str] # e.g., ["subtotal", "tax_amount", "total"]
    rule_metadata: dict | None  # Additional context
    created_at: datetime
```

---

## 5. Severity Semantics

| Severity | Meaning | Extraction Status Impact |
|----------|---------|--------------------------|
| `info` | Informational, no action needed | No change |
| `warning` | Potential issue, review recommended | `review_required` |
| `error` | Clear inconsistency, must fix | `invalid` → `review_required` |
| `critical` | Fundamental problem, cannot proceed | `invalid` → `review_required` |

---

## 6. Implementation

### 6.1 Main Entry Point
```python
from invoicetruth.truthocr.extraction import run_validation_rules

findings = run_validation_rules(
    extraction_data=extraction.extraction_data,
    field_extractions=field_extractions,
    schema_name="invoice_v1",
)
```

### 6.2 Storage
```python
for finding in findings:
    vf = ValidationFinding(
        structured_extraction_id=extraction.id,
        rule_code=finding["rule_code"],
        severity=finding["severity"],
        message=finding["message"],
        expected=finding.get("expected"),
        actual=finding.get("actual"),
        field_references=finding.get("field_references"),
        rule_metadata=finding.get("rule_metadata"),
    )
    session.add(vf)
```

### 6.3 Summary Update
```python
severity_counts = {"error": 0, "warning": 0, "info": 0, "critical": 0}
for f in findings:
    severity_counts[f["severity"]] += 1

extraction.validation_summary = severity_counts

if severity_counts["critical"] > 0 or severity_counts["error"] > 0:
    extraction.status = "review_required"
elif severity_counts["warning"] > 0:
    extraction.status = "review_required"
else:
    extraction.status = "valid"
```

---

## 7. Decimal-Safe Calculations

All monetary comparisons use `Decimal`:

```python
from decimal import Decimal

subtotal = Decimal(str(data.get("subtotal", "0")))
tax = Decimal(str(data.get("tax_amount", "0")))
total = Decimal(str(data.get("total", "0")))

expected = subtotal + tax
if total != expected:
    # Create finding
```

**No binary floating-point** — all monetary math uses `Decimal`.

---

## 8. Files

| File | Purpose |
|------|---------|
| `backend/src/invoicetruth/truthocr/extraction/validation.py` | All validation rules + `run_validation_rules()` |
| `backend/src/invoicetruth/truthocr/extraction/engine.py` | Calls validation after extraction |
| `backend/src/invoicetruth/truthocr/domain/models.py` | `ValidationFinding` model |

---

## 9. Testing

Validation rules tested with:
- Balanced invoices (should pass)
- Unbalanced totals (should error)
- Missing required fields (should warn)
- Date anomalies (future dates, inverted due dates)
- Currency mismatches
- Credit note negative totals
- Tax calculation mismatches

---

## 10. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Validation results reproducible | ✅ | Pure functions, deterministic `Decimal` math |
| Every finding explains triggering rule | ✅ | `rule_code`, `message`, `expected`, `actual` |
| Source values unchanged | ✅ | Findings stored separately; extraction data immutable |
| No claim of fraud/authenticity | ✅ | Findings labeled "inconsistency", not "fraud" |
| Financial math uses Decimal | ✅ | All monetary ops use `Decimal` |

---

## 11. Next Steps

Proceed to:
- **P07-021** — TruthOCR Processing API & Frontend Integration Contract
- **P07-022** — TruthOCR Processing Queue & Status Interface
- ... through **P07-032**

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.