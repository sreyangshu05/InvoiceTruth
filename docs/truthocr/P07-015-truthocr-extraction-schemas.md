# TruthOCR Financial Extraction Schema & Document-Type Contracts

**Prompt:** P07-015 — Financial Extraction Schema & Document-Type Contracts  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the structured extraction schemas for supported financial document types. Each schema is a versioned JSON Schema (Draft 2020-12) with field definitions, types, validation rules, and document-type contracts.

---

## 2. Schema Design Principles

| Principle | Implementation |
|-----------|----------------|
| **Versioned** | Each schema has `title` (e.g., `invoice_v1`) and `version` (semver) |
| **Decimal-safe money** | All monetary fields use string pattern `^-?\d+(\.\d+)?$` |
| **ISO standards** | Dates (ISO 8601), Currencies (ISO 4217), Countries (ISO 3166) |
| **No fabricated fields** | Only fields that can be extracted; optional fields are truly optional |
| **Type-specific** | Each document type has its own schema; no forcing invoice fields onto receipts |
| **Line items as arrays** | Structured line items with quantity, unit, price, tax, totals |
| **Validation** | JSON Schema validation + custom rules (totals, dates, consistency) |

---

## 3. Supported Document Types & Schemas (15 Schemas)

| Document Type | Schema | Category | Key Fields |
|---------------|--------|----------|------------|
| `sales_invoice` | `invoice_v1` | Invoice | invoice_number, dates, supplier/customer, line_items, subtotal, tax, total, payment_terms, PO ref |
| `purchase_invoice` | `invoice_v1` | Invoice | Same as sales_invoice |
| `credit_note` | `credit_note_v1` | Adjustment | credit_note_number, original_invoice_ref, reason, line_items, total |
| `debit_note` | `debit_note_v1` | Adjustment | debit_note_number, original_invoice_ref, reason, line_items, total |
| `purchase_order` | `purchase_order_v1` | Order | po_number, dates, supplier/buyer, line_items, total, delivery_terms |
| `sales_order` | `sales_order_v1` | Order | so_number, dates, seller/buyer, line_items, total, customer_po_ref |
| `delivery_challan` | `delivery_challan_v1` | Delivery | challan_number, dates, sender/receiver, line_items, vehicle, driver |
| `goods_receipt_note` | `goods_receipt_v1` | Delivery | grn_number, po_ref, supplier/receiver, line_items (ordered/received qty), inspection_status |
| `proof_of_delivery` | `proof_of_delivery_v1` | Delivery | pod_number, dates, sender/receiver, signature, items_delivered, carrier |
| `receipt` | `receipt_v1` | Payment | receipt_number, dates, payer/payee, amount, payment_method, purpose |
| `bank_statement` | `bank_statement_v1` | Financial | account, period, opening/closing balance, transactions (date, desc, debit, credit, balance) |
| `payment_confirmation` | `payment_confirmation_v1` | Payment | confirmation_number, dates, payer/payee, amount, method, status, fees |
| `expense_document` | `expense_v1` | Expense | report_number, employee, expenses[] (date, category, amount), totals, approval_status |
| `contract` | `contract_v1` | Legal | contract_number, dates, parties, type, value, payment/renewal/termination terms |
| `service_agreement` | `service_agreement_v1` | Legal | agreement_number, dates, provider/client, service_desc, fee_structure, amount |
| `other_business_document` | `generic_v1` | Other | document_type, extracted_fields (flexible) |
| `unknown` | `generic_v1` | Unknown | Same as generic |

---

## 4. Core Field Definitions

### 4.1 Money Field
```json
{
  "type": "string",
  "pattern": "^-?\\d+(\\.\\d+)?$",
  "description": "Monetary amount as decimal string (e.g., '1234.56')"
}
```

### 4.2 Date Field
```json
{
  "type": "string",
  "format": "date",
  "description": "ISO 8601 date (YYYY-MM-DD)"
}
```

### 4.3 Currency Field
```json
{
  "type": "string",
  "pattern": "^[A-Z]{3}$",
  "description": "ISO 4217 currency code"
}
```

### 4.4 Line Item Schema
```json
{
  "type": "object",
  "properties": {
    "description": {"type": "string"},
    "quantity": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "unit": {"type": "string"},
    "unit_price": {"$ref": "#/$defs/money"},
    "discount": {"$ref": "#/$defs/money"},
    "tax_rate": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "tax_amount": {"$ref": "#/$defs/money"},
    "line_total": {"$ref": "#/$defs/money"},
    "product_code": {"type": "string"},
    "line_number": {"type": "integer", "minimum": 1}
  },
  "required": ["description", "quantity", "unit_price", "line_total"]
}
```

---

## 5. Schema Registry

### 5.1 Accessing Schemas
```python
from invoicetruth.truthocr.extraction import (
    get_schema,
    get_schema_for_document_type,
    list_schemas,
    validate_extraction_data,
)

# Get schema by name
invoice_schema = get_schema("invoice_v1")

# Get schema for document type
schema = get_schema_for_document_type("sales_invoice")

# List all schemas
schemas = list_schemas()
# [{"name": "invoice_v1", "title": "invoice_v1", "version": "1.0.0"}, ...]

# Validate extraction data
errors = validate_extraction_data("invoice_v1", extracted_data)
# [] if valid, ["field: error message"] if invalid
```

### 5.2 Schema Registry Structure
```python
SCHEMA_REGISTRY = {
    "invoice_v1": INVOICE_SCHEMA_V1,
    "credit_note_v1": CREDIT_NOTE_SCHEMA_V1,
    "debit_note_v1": DEBIT_NOTE_SCHEMA_V1,
    "purchase_order_v1": PURCHASE_ORDER_SCHEMA_V1,
    "sales_order_v1": SALES_ORDER_SCHEMA_V1,
    "delivery_challan_v1": DELIVERY_CHALLAN_SCHEMA_V1,
    "goods_receipt_v1": GOODS_RECEIPT_SCHEMA_V1,
    "proof_of_delivery_v1": PROOF_OF_DELIVERY_SCHEMA_V1,
    "receipt_v1": RECEIPT_SCHEMA_V1,
    "bank_statement_v1": BANK_STATEMENT_SCHEMA_V1,
    "payment_confirmation_v1": PAYMENT_CONFIRMATION_SCHEMA_V1,
    "expense_v1": EXPENSE_SCHEMA_V1,
    "contract_v1": CONTRACT_SCHEMA_V1,
    "service_agreement_v1": SERVICE_AGREEMENT_SCHEMA_V1,
    "generic_v1": GENERIC_SCHEMA_V1,
}
```

### 5.3 Document Type to Schema Mapping
```python
DOCUMENT_TYPE_TO_SCHEMA = {
    "sales_invoice": "invoice_v1",
    "purchase_invoice": "invoice_v1",
    "credit_note": "credit_note_v1",
    "debit_note": "debit_note_v1",
    "purchase_order": "purchase_order_v1",
    "sales_order": "sales_order_v1",
    "delivery_challan": "delivery_challan_v1",
    "goods_receipt_note": "goods_receipt_v1",
    "proof_of_delivery": "proof_of_delivery_v1",
    "receipt": "receipt_v1",
    "bank_statement": "bank_statement_v1",
    "payment_confirmation": "payment_confirmation_v1",
    "expense_document": "expense_v1",
    "contract": "contract_v1",
    "service_agreement": "service_agreement_v1",
    "other_business_document": "generic_v1",
    "unknown": "generic_v1",
}
```

---

## 6. Implementation Files

| File | Purpose |
|------|---------|
| `backend/src/invoicetruth/truthocr/extraction/schemas.py` | All 15 schemas + registry + validation |
| `backend/src/invoicetruth/truthocr/extraction/engine.py` | Extraction engine using schemas |
| `backend/src/invoicetruth/truthocr/extraction/provenance.py` | Field-level provenance tracking |
| `backend/src/invoicetruth/truthocr/extraction/__init__.py` | Package exports |

---

## 7. Usage Examples

### 7.1 Get Schema for Document Type
```python
from invoicetruth.truthocr.extraction import get_schema_for_document_type

schema = get_schema_for_document_type("sales_invoice")
# Returns invoice_v1 schema dict
```

### 7.2 Validate Extracted Data
```python
from invoicetruth.truthocr.extraction import validate_extraction_data

extracted = {
    "invoice_number": "INV-123",
    "invoice_date": "2026-01-15",
    "supplier_name": "Acme Corp",
    "customer_name": "Global Inc",
    "currency": "USD",
    "line_items": [...],
    "total": "3792.08"
}

errors = validate_extraction_data("invoice_v1", extracted)
if errors:
    print("Validation failed:", errors)
```

### 7.3 List Available Schemas
```python
from invoicetruth.truthocr.extraction import list_schemas

schemas = list_schemas()
# [{"name": "invoice_v1", "title": "invoice_v1", "version": "1.0.0"}, ...]
```

---

## 8. Validation Rules (Beyond JSON Schema)

JSON Schema validates structure; additional rules in `validation.py`:

| Rule | Description |
|------|-------------|
| `invoice.total_matches_subtotal_plus_tax` | `total == subtotal + tax_amount` |
| `invoice.line_items_sum_to_subtotal` | Sum of line totals == subtotal |
| `invoice.line_item_quantity_times_unit_price` | `quantity * unit_price ≈ line_total` |
| `invoice.due_date_after_invoice_date` | `due_date >= invoice_date` |
| `invoice.currency_consistency` | All money fields use same currency |
| `credit_note.negative_total` | Credit note total ≤ 0 |
| `credit_note.original_invoice_reference` | Must reference original invoice |

---

## 9. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Schemas are versioned | ✅ | Each schema has `version` field (semver) |
| Optional fields remain optional | ✅ | Only required fields in `required` array |
| Unsupported fields not fabricated | ✅ | `additionalProperties: false`, no defaults |
| Each field has clear type & validation | ✅ | JSON Schema with patterns, formats, enums |
| Type-specific schemas (not invoice-only) | ✅ | 15 distinct schemas for 17 document types |

---

## 10. Next Steps

Proceed to:
- **P07-016** — Structured Field Extraction Engine (implemented in `engine.py`)
- **P07-017** — Field-Level Provenance & Evidence Mapping (implemented in `provenance.py`)
- **P07-018** — Financial Value Normalization & Deterministic Parsing
- **P07-019** — Line-Item Extraction & Table Reconstruction
- **P07-020** — Financial Consistency & Document-Level Validation Engine (implemented in `validation.py`)

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.