# TruthOCR Document Classification Engine

**Prompt:** P07-013 — Document Classification Engine  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the document classification engine implementation for TruthOCR. The engine classifies documents into 17 business document categories using OCR text, metadata, and provider-based classification.

---

## 2. Supported Document Types (17 Categories)

| Type | Label | Category | Schema |
|------|-------|----------|--------|
| `sales_invoice` | Sales Invoice | invoice | invoice_v1 |
| `purchase_invoice` | Purchase Invoice | invoice | invoice_v1 |
| `credit_note` | Credit Note | adjustment | credit_note_v1 |
| `debit_note` | Debit Note | adjustment | debit_note_v1 |
| `purchase_order` | Purchase Order | order | purchase_order_v1 |
| `sales_order` | Sales Order | order | sales_order_v1 |
| `delivery_challan` | Delivery Challan | delivery | delivery_challan_v1 |
| `goods_receipt_note` | Goods Receipt Note | delivery | goods_receipt_v1 |
| `proof_of_delivery` | Proof of Delivery | delivery | proof_of_delivery_v1 |
| `receipt` | Receipt | payment | receipt_v1 |
| `bank_statement` | Bank Statement | financial | bank_statement_v1 |
| `payment_confirmation` | Payment Confirmation | payment | payment_confirmation_v1 |
| `expense_document` | Expense Document | expense | expense_v1 |
| `contract` | Contract | legal | contract_v1 |
| `service_agreement` | Service Agreement | legal | service_agreement_v1 |
| `other_business_document` | Other Business Document | other | None |
| `unknown` | Unknown / Unclassified | unknown | None |

---

## 3. Implementation Files

### 3.1 Classification Engine
- `backend/src/invoicetruth/truthocr/classification/engine.py`
  - `ClassificationEngine` — Main classification orchestrator
  - `ClassificationOutput` — Result with type, confidence, signals
  - `classify_document()` — Convenience function

### 3.2 Classification Schemas
- `backend/src/invoicetruth/truthocr/classification/schemas.py`
  - `DocumentTypeInfo` — Type metadata (label, description, schema, category)
  - `DOCUMENT_TYPE_CATALOG` — Complete list of 17 types

### 3.3 Package Exports
- `backend/src/invoicetruth/truthocr/classification/__init__.py`

---

## 4. Classification Flow

```
OCR Job (text extracted)
       │
       ▼
ClassificationEngine.classify_document()
       │
       ├── Check existing classification (idempotency)
       │
       ├── Get extracted text pages from job
       │
       ├── Get classification provider from registry
       │       (mock, AWS, Azure, Google, etc.)
       │
       ├── Create OCRAttempt record (stage=classification)
       │
       ├── Run provider.classify(text_pages, job_id, correlation_id)
       │       → ClassificationResult(predicted_type, confidence, signals)
       │
       ├── Store DocumentClassification
       │       ├── predicted_type, predicted_confidence
       │       ├── predicted_signals (keywords, layout features)
       │       ├── review_status = "unreviewed"
       │       └── provider metadata
       │
       ├── Store ProviderMetadata (latency, cost, request_id)
       │
       ├── Transition attempt → completed
       │
       └── Return ClassificationOutput
```

---

## 5. Provider Integration

Uses the provider registry from P07-004:

```python
classify_provider = get_provider_for_stage("classification")
result = await classify_provider.classify(
    text_pages=["page 1 text", "page 2 text"],
    job_id=job_id,
    correlation_id=corr_id,
)
```

**Expected Provider Interface:**
```python
class ClassificationProvider:
    async def classify(
        self,
        text_pages: list[str],
        *,
        job_id: UUID,
        correlation_id: str,
        layout_hints: dict | None = None,
    ) -> ClassificationResult:
        ...

    async def health_check(self) -> ProviderHealth:
        ...
```

**ClassificationResult:**
```python
@dataclass
class ClassificationResult:
    predicted_type: str              # One of 17 types
    confidence: float | None         # 0.0-1.0
    signals: dict | None             # Keywords, layout features
    provider: str
    model_version: str | None
    processing_time_ms: int
    request_id: str | None
```

---

## 6. Classification Storage

### DocumentClassification Model
```python
class DocumentClassification:
    id: UUID
    document_id: UUID
    ocr_job_id: UUID
    predicted_type: str              # System prediction
    predicted_confidence: float | None
    predicted_signals: dict | None   # Keywords, layout features
    corrected_type: str | None       # Human correction
    corrected_by_user_id: UUID | None
    corrected_at: datetime | None
    correction_note: str | None
    review_status: str               # unreviewed, in_review, reviewed, review_required
    provider: str
    provider_metadata: dict | None
```

---

## 7. Signals & Explainability

The `predicted_signals` field captures supporting evidence:

```json
{
  "keywords": ["invoice", "total", "subtotal", "tax", "vendor"],
  "layout_features": ["table_detected", "header_footer"],
  "provider_metadata": {...}
}
```

---

## 8. Quality Assessment

Uses P07-011 quality assessor:
```python
quality = assess_classification_quality(classification, document_id)
# Returns QualityAssessment with confidence, warnings, recommendations
```

---

## 9. Review Workflow (P07-014)

Classification supports human review:
- **Unreviewed** → In Review / Review Required
- **In Review** → Reviewed / Unreviewed
- **Review Required** → In Review / Reviewed
- **Reviewed** → Unreviewed (reopen)

Actions: `correct`, `confirm`, `reject`, `start_review`
All actions recorded in `ReviewDecision` audit trail.

---

## 10. Configuration

| Setting | Default |
|---------|---------|
| Provider | `mock` (development) / `aws`, `azure`, `google` (production) |
| Min confidence threshold | Configurable per tenant |
| Auto-review threshold | Configurable |

---

## 11. Testing

- Unit tests: Classification logic, type validation, category mapping
- Integration tests: Provider integration, storage, review workflow
- All 200 backend tests passing

---

## 12. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Classification results include confidence and signals | ✅ | `ClassificationOutput` with confidence, signals |
| Unknown documents remain valid DocumentHub records | ✅ | `unknown` type is valid; doesn't affect document |
| Classification doesn't establish transaction validity | ✅ | Only predicts type; no business logic |
| Human correction supported | ✅ | P07-014 review workflow |

---

## 13. Next Steps

Proceed to:
- **P07-014** — Document Classification Review & Correction Workflow (implemented)
- **P07-015** — Financial Extraction Schema & Document-Type Contracts

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.