# InvoiceTruth OCR & Document Intelligence Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-011 - OCR & Document Intelligence Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Decision summary

Adopt a provider-neutral, asynchronous document-intelligence pipeline in the Python worker tier. Route structured data and digitally generated PDFs through deterministic parsers first; use OCR/document-AI for image-only or scanned content; call a vision-language model only for a measured subset of ambiguous, low-confidence pages. Treat all machine output as a versioned candidate that is validated and, where needed, reviewed by a person. OCR and extraction results do not directly update financial ledgers or authorize reconciliation.

The architecture direction is selected; the specific OCR provider/model, locale coverage, privacy contract, and cost envelope are not. Those are governed by `D-05`, `D-07`, the representative-corpus benchmark, and provider terms. This preserves the existing technology-stack recommendation without treating an open decision as approved.

## 2. Scope and requirements

The service classifies and extracts from accepted PDFs/images, parses supported structured imports, and produces evidence-linked, versioned candidate fields. It supports:

- Document classes: Supplier Invoice, Customer Invoice, Purchase Order, Delivery Note/Challan, GRN, Credit Note, Debit Note, Payment Receipt, Bank Statement, and Non-Financial.
- Supplier/customer identity fields, tax identifiers, invoice/document numbers, dates, currency, totals, tax components, line items, discounts, PO references, and payment references.
- Multi-page PDFs and detection of page ranges containing multiple documents, without modifying the source file.
- Per-field confidence and source coordinates for the side-by-side preview, arithmetic checks, human correction, append-only versions, and safe retries.

These are grounded in `FR-DOC-03/04/05/06`, `BR-01/06`, `NFR-PRF-03`, `NFR-REL-02`, `NFR-CST-01`, and `PRV-03`. The source requirements are pending approval; especially, the latency and throughput numbers are proposed baselines.

## 3. Component boundaries

| Component | Responsibility | Must not do |
|---|---|---|
| Ingestion and document service | Confirm accepted immutable source/version, tenant/entity scope, status, and job eligibility | Send unvalidated/quarantined input to OCR |
| Classification worker | Classify the document and, for multi-document PDFs, propose page segments | Force low-confidence documents into a financial workflow |
| Text extraction/OCR adapters | Extract native PDF text or call an approved OCR/document-AI engine; return text/layout/tokens/coordinates and raw provider scores | Decide supplier identity, accounting correctness, or reconciliation outcome |
| Document extraction worker | Map evidence into the versioned InvoiceTruth schema, validate types and arithmetic, emit candidate values | Write authoritative invoice/payment records directly or silently correct source values |
| Entity-resolution module | Compare extracted partner identifiers/names with tenant-owned supplier/customer records and emit a separate match result | Fold entity-match confidence into OCR/field confidence |
| Review and correction service | Present evidence and create append-only human-reviewed extraction versions | Mutate originals or overwrite accepted historical versions |
| Reconciliation module | Consume explicitly accepted domain data and its own rules, discrepancy and approval state | Treat OCR/extraction confidence alone as a reconciliation status |
| Provider adapter and cost telemetry | Normalize provider calls, timeouts, usage, region/model versions, and cost data | Leak document content or credentials into logs/metrics |

Queue messages contain tenant-safe IDs and correlation information, not file bytes, passwords, arbitrary object keys, or extracted financial data. Workers reload authorized metadata and the exact immutable `DocumentVersion` before processing. See [Document Storage Architecture](./document-storage-architecture.md) and [Backend Module Boundaries](./backend-module-boundaries.md).

## 4. OCR technology evaluation

### Local/open-source engines

| Option | Suitable use | Advantages | Trade-offs and evaluation needs |
|---|---|---|---|
| Tesseract | CPU-based OCR baseline, offline/on-premise deployments, simpler print | Mature ecosystem, language packs, no per-page API fee, document bytes stay within controlled infrastructure | Invoice layout, tables, handwriting, and noisy phone images may need substantial preprocessing and separate extraction logic; InvoiceTruth owns model/runtime tuning, scaling, upgrades, and quality operations |
| PaddleOCR | Local OCR/layout candidate for multilingual and complex scanned-page experiments | Provides detection/recognition building blocks and broader document-layout tooling than a minimal OCR-only path; can avoid sending documents to an external OCR API | Model/runtime/GPU capacity, model/license review, region/script-specific quality, version pinning, and operations become InvoiceTruth's responsibility; benchmark actual invoice and challan corpus |

Neither local engine by itself provides authoritative invoice semantics, supplier resolution, or safe financial validation. Local execution removes per-page vendor charges but is not free: include compute, engineering, model operations, and support in cost comparisons.

### Managed commercial OCR/document AI candidates

| Candidate | Potential fit | Main trade-offs |
|---|---|---|
| Amazon Textract | Managed OCR, forms/tables, and expense-oriented extraction capabilities to benchmark | Per-page/feature pricing, provider-shaped output, regional availability and retention terms; may need custom mapping for InvoiceTruth schemas and target markets |
| Azure AI Document Intelligence | Managed layout, read, and document extraction capabilities to benchmark | Per-page/model pricing, region and model availability, provider-specific schemas, and service-version migration |
| Google Cloud Document AI | Managed OCR/layout and document-specific parser candidates to benchmark | Per-page/processor pricing, region and processor availability, provider-specific schemas, and data-processing terms |

Feature availability, language quality, prices, limits, and contract terms change by service, model, API version, and region. No vendor claim in this comparison substitutes for a current provider review. Benchmark each shortlisted model using the same labeled documents and compare exact-field accuracy, line-item accuracy, latency, failure rate, and cost per useful extraction.

### Deterministic parsing and vision-language models

- **Native PDF text extraction** is first choice for digitally generated PDFs; avoid OCR charges where the text/layout is usable. Validate reading order, columns, and table extraction rather than assuming embedded text is correct.
- **CSV/OFX/XML/JSON** imports use deterministic parsers and approved schemas, not OCR or an LLM. Malformed/unrecognized input goes to explicit failure/review.
- **Vision-language model (VLM)** is a selective fallback for a measured subset of pages/layouts that deterministic extraction/OCR cannot resolve. Restrict page/crop input, require schema-constrained output and evidence coordinates, validate every value, track model/prompt/token cost, and require human review for uncertain financial values. The model never performs reconciliation or silently invents missing values.

## 5. Recommended routing

1. Use the accepted document class and source type to select a versioned extraction profile.
2. Parse structured XML/JSON/CSV/OFX with deterministic parsers.
3. For PDFs, inspect each page: use native text/layout extraction if reliable; rasterize and OCR only pages needing it. Route standalone images through image normalization and OCR.
4. Run table/line-item extraction using an approved layout/document-AI adapter, then map provider output to the InvoiceTruth canonical schema.
5. Apply deterministic field/type checks, arithmetic checks, and confidence calibration. Route ambiguous or low-confidence fields/pages to review; only consider selective VLM fallback under the approved privacy/cost gate.
6. Publish an immutable extraction result and review state. Entity resolution and reconciliation consume separate versioned outputs.

Use an `OcrProvider`/`DocumentAiProvider` adapter contract so provider-specific transport, retries, model IDs, raw response storage, and costs do not leak into business modules. Keep provider-native output for reproducibility under tenant access controls and approved retention; keep a normalized canonical candidate for application use.

## 6. Language and locale strategy

The current PRD defines supported file formats but does not approve an OCR language matrix. Do not promise universal multilingual accuracy or infer document language from tenant geography. Resolve target launch markets (`D-01`) and residency (`D-07`), then define a versioned per-language/script support matrix using representative supplier invoices, delivery challans, scripts, print quality, and handwriting.

For each page, retain detected language/script candidates and confidence when available. Configure OCR languages from a bounded profile or validated detection, preserve raw text and original source, and flag uncertain/unsupported scripts for human review. Locale affects date, decimal/grouping separators, tax identifiers, and currency-symbol interpretation; when ambiguous, preserve raw text and leave the canonical value unresolved rather than guessing. Benchmark handwriting separately (`OQ-07`); raw photos remain evidence even when quantities must be keyed manually.

## 7. Image/PDF preparation and source mapping

- Never transform or overwrite the immutable source object. Create ephemeral working images or versioned derivatives.
- Correct EXIF orientation, detect rotation, deskew, normalize contrast/resolution, denoise cautiously, and crop page boundaries only in a reproducible preprocessing profile. Compare the transformed result with the raw source during corpus tests; aggressive cleanup may remove decimal points, fine print, or handwritten marks.
- Process PDF pages independently where practical and preserve original page numbers. Support mixed digital/scanned pages.
- Store preprocessing profile/version and map every output coordinate back to the original page coordinate system used by the preview. Use normalized page coordinates or polygons plus page dimensions; never return boxes that point only into an unshown transformed image.
- For multi-invoice PDFs, return proposed page ranges/segments linked to the same original document version. User confirmation or a calibrated policy is required before creating child logical documents; source pages remain unchanged and auditable.

## 8. Confidence and authority boundaries

Confidence values are distinct typed outputs, never a shared generic “AI confidence”:

1. **OCR confidence**: provider/local recognizer confidence for a token, line, or text region. It indicates recognition quality only.
2. **Field-extraction confidence**: confidence that a specific canonical field was correctly selected, parsed, and normalized from evidence. It is per field/line-item cell and records method/calibration version.
3. **Classification confidence**: confidence in the document class/page segmentation; controls routing to a schema or `Needs Classification`.
4. **Entity-matching confidence**: score produced by Entity Resolution when matching extracted partner evidence to a tenant's Supplier/Customer record. It is a different result with separate provenance.
5. **Reconciliation status**: categorical business state produced by matching rules, discrepancy state, approval, and settlement data. It is not a probability or OCR score.

Provider scores are not comparable by default. Persist raw score and provider semantics; use a calibration version tied to a labeled corpus before using standardized thresholds. Missing/unavailable confidence is `null`, not `1.0`. `BR-06` requires extraction, entity, and match confidence to each meet at least the configured threshold (minimum 95% baseline) and no discrepancies for automated reconcile/ready-to-pay; `D-09` still determines the default (95% versus 100%) and `D-08` determines user display. No aggregate score may hide a low-confidence critical amount, tax ID, date, or line.

## 9. Privacy, security, and resilience

- Send only accepted clean documents to an external processor; require approved region, encryption, DPA, zero-data-retention/no-training enterprise terms (`PRV-03`), and security review. D-05/D-07 remain gates.
- Use private service identities, TLS, tenant-safe metadata, strict provider timeouts, response-size limits, circuit breakers, and secret management. Do not log page images, OCR text, tax identifiers, invoice/payment values, passwords, API keys, or signed URLs.
- Preserve upload and human-review availability if a provider is down; retain accepted source bytes, queue jobs, expose status, retry idempotently, and allow manual entry/correction.
- Keep provider/model/version, input version/hash, schema/profile, language configuration, preprocessing, latency, page count, result status, and cost with each attempt.

## 10. Decision gates and benchmark

Before selecting production engines, compare Tesseract, PaddleOCR, and at least two eligible managed candidates on the same tenant-approved, representative corpus. Include digital PDFs, scans, rotated phone images, multi-page/multi-invoice PDFs, supported scripts, tables, low-quality delivery evidence, and difficult tax/amount examples. Include a human-labeled gold set and track field-level and line-item metrics rather than character error rate alone.

Decision gates:

- Resolve `D-01`, `D-05`, and `D-07`; approve provider data handling and supported locale/script matrix.
- Measure exact field accuracy, recall/precision, line-item row/column accuracy, arithmetic-check detection, false confidence, latency by page count, failure/timeout rate, and review minutes per document.
- Measure cost by document class, page count, fallback rate, retry rate, and tenant/plan; compare to the validated `NFR-CST-01` gross-margin target.
- Validate the proposed single-page PDF/image `p95 <= 15s` asynchronous target (`NFR-PRF-03`) and queue throughput under peak load. Treat multi-page and human-review latency separately.
- Select the least costly option that meets the validated quality/privacy/latency requirements, with a tested provider-switch/export path.

## 11. Related documents

- [Document Intelligence Pipeline](./document-intelligence-pipeline.md)
- [Extraction Schema](./extraction-schema.md)
- [Technology Stack Analysis](./technology-stack-analysis.md)
- [Final Technology Stack](./final-technology-stack.md)
- [Backend Architecture](./backend-architecture.md)
- [Entity Catalogue](./entity-catalogue.md)
- [Document Storage Architecture](./document-storage-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
