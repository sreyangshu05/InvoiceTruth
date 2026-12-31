# InvoiceTruth Document Intelligence Pipeline

**Phase:** 01 - System Architecture  
**Prompt:** P01-011 - OCR & Document Intelligence Architecture  
**Status:** Proposed workflow for review  
**Date:** 2026-11-30

## 1. Pipeline overview

The pipeline begins only after the document is accepted, validated, malware-scanned, and registered as an immutable version. It runs asynchronously and records each stage and attempt. The original source remains the evidence of record; OCR, extraction, normalization, and corrections are versioned derived data.

### Processing stages

1. **Eligibility and tenant context**
   - Consume an outbox/queue reference containing tenant ID, document ID/version ID, job ID, and correlation ID.
   - Reload metadata and verify tenant/entity scope, object status, source SHA-256, retention/deletion state, and authorization for the worker identity.
   - Reject stale, quarantined, deleted, or hash-mismatched inputs with an explicit terminal/blocked state.

2. **Page inspection and classification**
   - Inspect digital text availability, page count, orientation, image quality, and mixed digital/scanned pages.
   - Predict one of the controlled classes: Supplier Invoice, Customer Invoice, Purchase Order, Delivery Note/Challan, GRN, Credit Note, Debit Note, Payment Receipt, Bank Statement, or Non-Financial.
   - Produce class score and evidence; below a calibrated class threshold goes to `needs_classification`, never a forced invoice schema.
   - Detect possible document boundaries in multi-page PDFs. Return page ranges as suggestions, retain the original page mapping, and require review/policy approval before splitting into child logical documents.

3. **Language, script, and locale**
   - Detect candidate language/script per page only where supported by the selected model; record model/version and score.
   - Choose a bounded extraction profile based on document class, detected script, and the tenant's approved locale configuration. Do not infer a legal/financial locale solely from tenant region.
   - Where locale or language is unsupported/ambiguous, preserve raw evidence and route to review.

4. **Preprocessing and text acquisition**
   - Structured CSV/OFX/XML/JSON: use deterministic, schema-specific parsers.
   - Digital PDF: extract embedded text and layout first; OCR only unreadable/scanned pages.
   - Scanned PDF/image: prepare an ephemeral working copy (orientation, deskew, contrast/resolution, denoise) and invoke the approved local or managed OCR adapter.
   - Keep original bytes immutable. Version the preprocessing profile and map token/field coordinates to the original page used by the viewer.

5. **Classification-specific extraction**
   - Apply a versioned document schema to header values, tax components, line items, totals, and payment references.
   - Preserve raw source strings separately from normalized/canonical values. Store evidence spans, page, and boxes for each extracted value.
   - Provider-native models may suggest structured fields; normalize through the adapter into the canonical [Extraction Schema](./extraction-schema.md).
   - Use a selective VLM fallback only where a documented confidence/coverage rule permits, the provider has approved privacy/residency terms, and cost budget allows. Mark VLM-derived output; never silently treat it as verified.

6. **Field normalization and validation**
   - Parse dates only when locale is unambiguous; normalize valid values to ISO `YYYY-MM-DD` while retaining raw text.
   - Normalize currencies to ISO 4217 only when identifiable; never substitute the tenant's base currency for an ambiguous symbol.
   - Store monetary values as exact decimal strings plus currency. Do not use binary floating-point or perform financial rounding in OCR workers.
   - Validate tax identifiers by configured country/type syntax where available without claiming external verification. Record validation status separately from extraction confidence.
   - Check line extensions, discounts, taxable bases, tax sums, subtotal, and total under the applicable currency/rounding policy. A mismatch creates a validation finding and review requirement; do not silently alter extracted amounts.

7. **Confidence calibration and review routing**
   - Persist OCR token/region confidence, classification confidence, and field-level extraction confidence as separate scores with raw provider score and calibration version.
   - Route missing/ambiguous critical fields, weak evidence, arithmetic inconsistencies, unsupported locale, low classification confidence, multi-document segmentation uncertainty, and low-confidence line rows to `needs_review`.
   - Never calculate entity match confidence in this stage. Entity Resolution later produces a separate `EntityMatchResult`. Reconciliation status is produced only by the reconciliation domain.

8. **Persist extraction result**
   - Create a new immutable `ExtractionResult` per processing attempt, including input document version/hash, parser/OCR/VLM provider/model/version, schema/profile version, timestamps, status, page/language metadata, fields, evidence, validation results, confidence/calibration, and cost metadata.
   - In one database transaction, persist the result, update only the document's current processing pointer/status, and write an audit/outbox event. Do not rewrite an earlier result or accepted domain record.
   - Mark the result `extracted` only when the data is structurally complete enough for the applicable profile; use `needs_review` where human action is needed.

9. **Human verification and correction**
   - Present the immutable original/secure preview side-by-side with candidate values. Clicking a field highlights its source region; allow zoom/rotation and page navigation.
   - The reviewer may accept, edit, clear, or flag individual fields/line cells. Show raw value, normalized value, confidence, validation finding, source location, and prior value.
   - Store every correction in a new append-only extraction version with editor membership, UTC time, changed fields/diff, reason where policy requires, base version, and optimistic concurrency token. Human values carry `human_corrected` provenance; they do not overwrite OCR output or original bytes.
   - Re-run deterministic validations after corrections. If a financial domain record is updated, do so through its owning module's command with audit and concurrency checks; never let a correction silently change a posted payment or settled/reconciled state.
   - Enforce segregation of duties at later discrepancy/approval actions (`BR-07`); an extractor/editor must not gain approval rights through the review flow.

10. **Entity matching and reconciliation handoff**
    - Send accepted supplier/customer name and tax-ID candidates to the tenant-scoped Entity Resolution module. It returns candidate IDs, match confidence, evidence, and review status separately.
    - Reconciliation receives only accepted/domain-validated data plus entity match and its own match results. It owns discrepancy/status/approval decisions.
    - The `BR-06` automatic action gate requires every applicable extraction/entity/match confidence threshold and zero discrepancies. `D-09` controls the final default threshold; the pipeline never uses OCR confidence as a proxy for any other score.

## 2. State and retry model

Proposed extraction states:

| State | Meaning |
|---|---|
| `queued` | Durable job waiting for a worker. |
| `running` | A processing attempt is active; heartbeat/lease prevents abandoned work from appearing complete. |
| `needs_classification` | Class or page segmentation is uncertain; user action required. |
| `needs_review` | Candidate extraction exists but one or more fields/validation checks need human verification. |
| `extracted` | Candidate output is structurally complete for its profile; this does not mean reconciled or financially approved. |
| `failed_retryable` | Transient provider, worker, rate-limit, or storage error; safe retry is scheduled. |
| `failed_permanent` | Unsupported/corrupt input or exhausted attempts requiring user/operations action. |
| `dead_lettered` | Retry budget exhausted and job captured for monitored diagnosis/replay. |
| `cancelled` | User/authorized policy cancelled processing; immutable source remains subject to retention. |

Use at-least-once delivery with idempotent transitions. The same execution key (document version + run ID) must not create duplicate results when a worker restarts. A retry of an interrupted run resumes/reuses that run identity where safe; an intentional reprocess creates a new run and a new `ExtractionResult`.

Follow `NFR-REL-02`: retry transient failures up to three times with exponential backoff, then dead-letter and notify/alert. Use timeouts, bounded response size, provider rate-limit handling, and circuit breakers. Do not retry deterministic validation failures as if they were provider outages. On provider outage, leave accepted documents available for manual review and preserve queued work.

## 3. Reprocessing and model/schema evolution

- Reprocess by explicit action, policy, or documented model/schema migration. Record requester/system reason, source version/hash, provider/model, config, parser/preprocessing version, and run time.
- New model output becomes a new candidate `ExtractionResult`; it does not overwrite prior extraction, human corrections, approved financial records, reconciliation decisions, or audit history.
- If an extraction was previously reviewed, compare new output field-by-field with the current accepted version and require review for material changes, especially supplier identity, invoice number, dates, tax, totals, currency, and line amounts.
- Keep schema versions explicit. Migrate stored results through additive versioned readers/writers; never reinterpret an old stored value without retaining its old schema, raw value, and source evidence.
- Changing provider/model should be reversible: keep adapter configuration version, compare on a shadow/corpus run first, and canary only after accuracy/privacy/cost gates pass.

## 4. Confidence model and review rules

| Signal | Producer | Unit | Used for |
|---|---|---|---|
| OCR confidence | OCR engine | Token/line/region | Indicates recognizer certainty about text only. |
| Classification confidence | Classifier | Document/page class or segment | Routes to a class-specific schema or `needs_classification`. |
| Field extraction confidence | Extraction mapper/model | Individual typed field/cell | Routes field-level human review and may contribute to the extraction part of `BR-06`. |
| Entity-match confidence | Entity Resolution | Candidate supplier/customer match | Resolves a partner identity; never substituted for field confidence. |
| Reconciliation status | Reconciliation domain | Categorical state plus separate match evidence | Expresses business outcome, discrepancies, approvals, and settlement; never a confidence score. |

A field confidence should account for recognition evidence, source alignment, parsing/normalization validity, and model output, with a documented calibration method. It must not be increased merely because an arithmetic check passed. Arithmetic consistency, identifier syntax, and other validation checks are separate named results.

Set review thresholds per field/profile using a labeled validation set and false-acceptance cost; no universal numeric field threshold is approved by the PRD. For the `BR-06` auto-action gate, all applicable extraction, entity-resolution, and transaction-matching confidence components must meet the configured threshold (at least the 95% baseline in BR-06) and there must be no discrepancy. Reconciliation status itself remains categorical and is not one of those confidence values. `D-09` still decides whether the initial default is 95% or 100%. A low score or absent score never becomes a valid score by fallback.

## 5. Failure and recovery handling

| Failure | Response |
|---|---|
| OCR/provider timeout, 429/5xx, or outage | Record provider error class and attempt; back off/circuit-break; leave source and job durable; expose processing status and manual review option. |
| Worker crash after provider success | Retry idempotently using run ID; deduplicate provider call/result where supported; never duplicate accepted versions. |
| Unsupported/uncertain language or layout | Preserve raw evidence; set `needs_review` or `failed_permanent` with user-actionable reason; do not invent canonical values. |
| Corrupt, encrypted, or malware-blocked file | Follow ingestion security state; do not send to OCR. Password-required handling is in the ingestion workflow. |
| Arithmetic mismatch or ambiguous date/currency | Persist candidate and validation findings; route for correction; never silently normalize or balance totals. |
| Object missing or checksum mismatch | Block processing, mark integrity/storage failure, alert, and run storage recovery; do not return empty extraction success. |
| Provider output malformed/schema-invalid | Store safe error metadata and provider request ID; reject output, retry only if transient, otherwise review/fail visibly. |
| External VLM/privacy/cost gate not met | Skip VLM; keep OCR/deterministic candidate and send unresolved fields to human review. |

## 6. Cost and operational monitoring

Record per run and tenant-safe aggregate:

- Provider, model, API version, region, document class, supported language/script, page count, OCR pages, VLM pages/crops, request count, token/page units, retry count, and estimated/actual provider charge.
- Queue wait, processing duration, per-stage latency, p50/p95/p99, timeout/rate-limit/error rates, pages/minute, and completion/dead-letter counts.
- Field/header accuracy and line-item precision/recall against labeled data, review rate, correction rate, false-acceptance rate, cost per accepted/useful extraction, and cost per tenant/plan.
- Cost breakdown for preprocessing/worker compute, external OCR, VLM fallback, storage/egress, retries, and support/review labor where measurable.

Never put PII, invoice/payment amounts, tax IDs, raw OCR text, filenames, signed URLs, or document content in logs, metric labels, or traces. Respect `NFR-OBS-01` correlation IDs and tenant access controls for detailed usage.

Apply configurable budgets/alerts and fallback policies by plan/tenant only after `D-03` pricing is approved. Limit VLM use to eligible cases, alert when fallback/retry rates exceed validated bounds, and do not silently truncate processing to meet cost targets. Evaluate the `NFR-CST-01` gross-margin target against actual document/page mix and validated pricing.

## 7. Acceptance and validation criteria

Build a labeled corpus with document class, locale/script, page boundaries, source boxes, header fields, tax components, each line-item cell, and expert-reviewed canonical values. Validate:

- Classification and non-financial routing; multi-document page segmentation and reviewer override.
- OCR and field accuracy separately, including raw score calibration and confidence/error correlation.
- Tax, currency, date, invoice number, supplier ID, totals, discounts, and payment reference extraction with exact-decimal and ambiguity behavior.
- Bounding-box alignment on original rotated/scanned pages; multi-page and mixed digital/scanned PDF rendering.
- Per-line-item precision/recall and tax/total arithmetic mismatch detection without silent correction.
- Human corrections produce append-only `v2+`, full diff/editor/timestamp, preserve `v1` and source SHA-256, and respect optimistic locking.
- Provider outage, rate limiting, worker restart, retries/DLQ/replay, and explicit reprocessing create no duplicate or lost versions.
- Tenant isolation and external-provider privacy terms; cost/latency by page count, class, provider, language, and fallback.
- Single-page PDF/image processing latency target `p95 <= 15s` is a proposed async baseline, validated against actual provider/region and representative workload.

## 8. Related documents

- [OCR & Document Intelligence Architecture](./ocr-architecture.md)
- [Extraction Schema](./extraction-schema.md)
- [Document Storage Architecture](./document-storage-architecture.md)
- [Document Ingestion Workflow](./document-ingestion-workflow.md)
- [Financial Data Model](./financial-data-model.md)
- [Money and Currency Policy](./money-and-currency-policy.md)
- [Entity Catalogue](./entity-catalogue.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
