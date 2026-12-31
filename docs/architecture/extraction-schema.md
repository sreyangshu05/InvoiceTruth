# InvoiceTruth Document Extraction Schema

**Phase:** 01 - System Architecture  
**Prompt:** P01-011 - OCR & Document Intelligence Architecture  
**Status:** Proposed canonical schema for review  
**Date:** 2026-11-30

## 1. Schema principles

An extraction result is an immutable, versioned candidate derived from one immutable source `DocumentVersion`. It is not the financial ledger, a supplier identity, or a reconciliation decision. Every value must retain raw evidence, normalized value where safe, per-field extraction confidence, provenance, and review status.

The schema is provider-neutral and versioned independently from provider-native output. Preserve the raw uploaded document and source SHA-256 unchanged. Store values that may be financially significant as decimal strings and currencies as explicit codes; never use binary floating-point for money or quantities.

## 2. Result envelope

| Property | Type | Requirement |
|---|---|---|
| `schemaVersion` | string | Canonical schema version, e.g. `1.0`; every result is readable under its original version. |
| `extractionResultId` | opaque ID | Unique immutable result/attempt identifier. |
| `documentId`, `documentVersionId` | opaque IDs | Tenant-scoped logical document and exact input version. |
| `sourceSha256` | 64-character hex string | Hash of exact original bytes; checked against immutable storage. |
| `run` | object | Run ID, attempt, status, enqueue/start/finish times, reason (`initial`, `retry`, `reprocess`), and correlation ID. |
| `pipeline` | object | Classifier, parser, OCR/VLM provider and model IDs/versions, API version, preprocessing profile, language profile, prompt/config version if relevant, and region. |
| `classification` | object | Document class, class confidence, evidence, and review status. |
| `languagePages` | array | Per-page candidate language/script and detection confidence; missing/unsupported is explicit. |
| `pageSegments` | array | Proposed document page ranges for multi-document files, linked to source pages; not a modified binary. |
| `header` | object | Candidate document-wide fields. |
| `lineItems` | array | Ordered candidate line rows and per-cell provenance/confidence. |
| `validationChecks` | array | Named deterministic syntax/arithmetic checks with result and explanation. |
| `confidenceSummary` | object | Non-authoritative aggregate and calibration reference; never hides field scores or replaces other confidence types. |
| `review` | object | Overall review state and human correction/version references. |
| `usage` | object | Pages/units/tokens, provider cost, currency, and cost-estimation source where available. |

## 3. Field-value contract

Each extracted scalar or line-item cell uses the same conceptual `FieldValue<T>` contract:

| Property | Meaning |
|---|---|
| `rawValue` | Text as observed in the source region, preserving punctuation, separators, leading zeros, and original identifier formatting. Null only when no text was extracted. |
| `value` | Typed/canonical candidate. For monetary/quantity decimal values, serialize as a decimal string. Null when unresolved or ambiguous; never silently default. |
| `confidence` | Field-extraction confidence object described below; distinct from OCR score and entity-match score. |
| `provenance` | One or more source spans or explicit human/model derivation records. |
| `reviewStatus` | `unreviewed`, `accepted`, `human_corrected`, `rejected`, or `needs_review`. |
| `normalization` | Optional rules/profile/version used to derive `value` from `rawValue`. |

### Confidence object

Each confidence object contains:

- `score`: calibrated numeric value from 0 to 1, or null if not available/calibrated.
- `kind`: `ocr_token`, `ocr_region`, `classification`, or `field_extraction`.
- `rawProviderScore` and `rawProviderScale`: provider-native value/scale when provided.
- `calibrationId`: version of the labeled validation set/calibration used to map the score; null until validated.
- `method`: deterministic parser, OCR adapter, document model, VLM fallback, or human correction.

OCR confidence belongs to recognized tokens/regions and is linked through provenance. It is not copied into `FieldValue.confidence` as if they were the same score. A human correction is represented as a provenance/review event; do not manufacture a model score for it.

### Provenance object

For machine-derived values, include source `pageNumber` (1-based), bounding box/polygon in normalized coordinates on the original page, source-text span/token IDs when available, OCR result/reference, preprocessing transform ID, and derivation method/version. For human-corrected values, include actor membership, UTC timestamp, base extraction version, changed field, and optional source location. For deterministic structured imports, include source row/column or JSON/XML path and raw value.

## 4. Canonical field catalogue

| Field | Canonical representation | Notes |
|---|---|---|
| `documentType` | Enum | Controlled classes listed in `FR-DOC-03`; class score and classification review are separate from extraction confidence. |
| `supplier.name`, `customer.name` | Raw/canonical strings | Preserve observed legal/trading name. Do not assign a supplier/customer record in the extraction result. |
| `supplier.taxIdentifiers[]`, `customer.taxIdentifiers[]` | `{countryCode, identifierType, rawValue, normalizedValue}` | Keep leading zeros and raw punctuation. Syntax/registry verification result is separate. |
| `invoiceNumber`, `purchaseOrderReferences[]` | Raw/canonical strings | Preserve separators and leading zeros; normalization must be reversible/auditable. |
| `invoiceDate`, `dueDate` | ISO `YYYY-MM-DD` candidate plus raw date string | Leave `value` null with reason when locale/order is ambiguous or invalid; never infer an arbitrary date. |
| `currency` | ISO 4217 code plus raw symbol/text | Unknown/ambiguous remains null; do not use tenant base currency as a fallback. |
| `subtotal`, `totalAmount` | Decimal string + currency code | Preserve displayed raw value; calculations follow [Money and Currency Policy](./money-and-currency-policy.md). |
| `taxComponents[]` | Type, rate, taxable base, amount, currency | Support multiple jurisdiction-specific taxes (e.g. GST components); each amount/rate/base has its own field evidence and confidence. |
| `discounts[]` | Kind (`amount` or `percent`), raw/value, optional description | Percent and amount are different types; do not infer one from the other without a documented rule. |
| `lineItems[].description` | Raw/canonical string | Preserve row description; source location covers the original row/cell. |
| `lineItems[].quantity` | Decimal string + optional unit | Do not coerce to integer; preserve raw unit/quantity. |
| `lineItems[].unitPrice`, `lineItems[].lineAmount` | Decimal string + currency code | Each monetary cell has an independent confidence/provenance record. |
| `lineItems[].taxComponents[]`, `lineItems[].discounts[]` | Same typed structures as header taxes/discounts | Keep tax/discount allocation to the line when shown; do not fabricate allocations from a header total. |
| `paymentReferences[]` | Raw/canonical strings and reference type | Preserve UTR, cheque, bank, remittance, or other visible reference as text; identifiers may contain leading zeroes. |
| `validationChecks[]` | Named rule, status, values/references, message | `passed`, `failed`, `not_applicable`, or `not_evaluated`; checking arithmetic does not rewrite extracted values or increase confidence. |

All monetary fields must use a decimal representation compatible with the financial model's precision/rounding rules. Store rate and percentage values as decimal strings with an explicit unit/scale convention; version that convention with the schema.

## 5. Example candidate extraction

This is illustrative JSON (not a provider response or final JSON Schema). Monetary values and quantities are strings; confidence scores are not monetary values.

```json
{
  "schemaVersion": "1.0",
  "extractionResultId": "ext_01JEXAMPLE",
  "documentId": "doc_01JEXAMPLE",
  "documentVersionId": "dv_01JEXAMPLE",
  "sourceSha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "run": {
    "runId": "run_01JEXAMPLE",
    "attempt": 1,
    "status": "needs_review",
    "reason": "initial",
    "correlationId": "corr_01JEXAMPLE"
  },
  "pipeline": {
    "classifier": "classifier-name@version",
    "ocrProvider": "approved-adapter",
    "ocrModel": "model-name@version",
    "schemaProfile": "supplier-invoice@1.0",
    "preprocessingProfile": "scan-normalization@1"
  },
  "classification": {
    "documentType": "supplier_invoice",
    "confidence": {
      "score": 0.97,
      "kind": "classification",
      "rawProviderScore": 0.97,
      "rawProviderScale": "0..1",
      "calibrationId": "class-calibration@1",
      "method": "classifier"
    },
    "reviewStatus": "unreviewed"
  },
  "languagePages": [
    {
      "pageNumber": 1,
      "languageCandidates": [
        {
          "language": "en",
          "script": "Latn",
          "score": 0.94
        }
      ]
    }
  ],
  "header": {
    "supplier": {
      "name": {
        "rawValue": "Example Supplies Ltd",
        "value": "Example Supplies Ltd",
        "confidence": {
          "score": 0.96,
          "kind": "field_extraction",
          "rawProviderScore": 0.98,
          "rawProviderScale": "0..1",
          "calibrationId": "invoice-fields@1",
          "method": "document-model"
        },
        "provenance": [
          {
            "pageNumber": 1,
            "bbox": {
              "x": 0.08,
              "y": 0.1,
              "width": 0.35,
              "height": 0.04
            },
            "sourceText": "Example Supplies Ltd",
            "method": "ocr-layout"
          }
        ],
        "reviewStatus": "unreviewed"
      },
      "taxIdentifiers": []
    },
    "customer": {
      "name": null,
      "taxIdentifiers": []
    },
    "invoiceNumber": {
      "rawValue": "INV-00124",
      "value": "INV-00124",
      "confidence": {
        "score": 0.91,
        "kind": "field_extraction",
        "rawProviderScore": 0.92,
        "rawProviderScale": "0..1",
        "calibrationId": "invoice-fields@1",
        "method": "document-model"
      },
      "provenance": [
        {
          "pageNumber": 1,
          "bbox": {
            "x": 0.64,
            "y": 0.12,
            "width": 0.18,
            "height": 0.03
          },
          "sourceText": "INV-00124",
          "method": "ocr-layout"
        }
      ],
      "reviewStatus": "needs_review"
    },
    "invoiceDate": {
      "rawValue": "03/04/2026",
      "value": null,
      "confidence": {
        "score": null,
        "kind": "field_extraction",
        "rawProviderScore": 0.95,
        "rawProviderScale": "0..1",
        "calibrationId": null,
        "method": "document-model"
      },
      "provenance": [
        {
          "pageNumber": 1,
          "bbox": {
            "x": 0.63,
            "y": 0.16,
            "width": 0.19,
            "height": 0.03
          },
          "sourceText": "03/04/2026",
          "method": "ocr-layout"
        }
      ],
      "reviewStatus": "needs_review",
      "normalization": {
        "status": "ambiguous_locale",
        "profile": null
      }
    },
    "dueDate": null,
    "currency": {
      "rawValue": "$",
      "value": null,
      "confidence": {
        "score": null,
        "kind": "field_extraction",
        "rawProviderScore": null,
        "rawProviderScale": null,
        "calibrationId": null,
        "method": "document-model"
      },
      "provenance": [],
      "reviewStatus": "needs_review",
      "normalization": {
        "status": "ambiguous_currency",
        "profile": null
      }
    },
    "subtotal": null,
    "taxComponents": [],
    "totalAmount": null,
    "discounts": [],
    "paymentReferences": []
  },
  "lineItems": [],
  "validationChecks": [
    {
      "rule": "header_total_equals_subtotal_plus_tax",
      "status": "not_evaluated",
      "message": "Required currency and amount values are unresolved."
    }
  ],
  "confidenceSummary": {
    "calibrationId": "invoice-fields@1",
    "criticalFieldsComplete": false
  },
  "review": {
    "status": "needs_review",
    "baseExtractionResultId": null
  },
  "usage": {
    "pageCount": 1,
    "ocrPages": 1,
    "vlmPages": 0,
    "estimatedCost": null,
    "costCurrency": null
  }
}
```

In the production schema, each line-item cell and each tax component uses the same `FieldValue<T>` contract. Arrays retain source order and stable item IDs so reviewer corrections and diffs do not accidentally shift when a later extraction changes row segmentation.

## 6. Related but separate results

### Entity match

Entity Resolution consumes an accepted or review-approved name/tax identifier and emits a separate tenant-scoped result, for example:

```text
EntityMatchResult:
  extractionResultId
  fieldReferences[]
  candidateEntityId
  entityType: supplier | customer
  matchConfidence
  evidence[]
  status: unmatched | candidate | confirmed | needs_review
  modelOrRuleVersion
```

The entity record ID is not a field extracted from the source. Store the candidate/match evidence and human confirmation separately. A supplier name can be extracted confidently while still having no confidently resolved tenant entity.

### Reconciliation

Reconciliation owns its candidate, match score, discrepancy and approval outcomes. Its `status` is categorical, such as `unmatched`, `candidate`, `under_review`, `reconciled`, or `ready_to_pay`, and is derived from business data/rules rather than OCR/extraction confidence alone. A reconciled financial outcome does not change or erase the underlying OCR/extraction confidence.

## 7. Versioning and correction semantics

- Every initial processing run and intentional reprocess creates a distinct immutable `ExtractionResult` linked to the exact source `DocumentVersion`.
- Human corrections append a new result/version referencing the base result and retaining a complete field diff, old/new raw and canonical values, editor, timestamp, reason/policy, and optimistic concurrency version.
- Keep the machine-generated and human-corrected values distinguishable. A corrected value becomes the current reviewed candidate, not a rewrite of the OCR result.
- New schema/model output is compared with, not substituted for, the previously accepted result. High-impact differences require review and an explicit domain command before financial records change.
- A new binary upload creates a new `DocumentVersion`; extraction correction/reprocessing never creates or modifies original file bytes.

## 8. Related documents

- [OCR & Document Intelligence Architecture](./ocr-architecture.md)
- [Document Intelligence Pipeline](./document-intelligence-pipeline.md)
- [Document Storage Architecture](./document-storage-architecture.md)
- [Financial Data Model](./financial-data-model.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Money and Currency Policy](./money-and-currency-policy.md)
- [Entity Catalogue](./entity-catalogue.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
