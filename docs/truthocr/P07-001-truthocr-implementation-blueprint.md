# TruthOCR Implementation Blueprint

**Prompt:** P07-001 — TruthOCR Repository Audit & Implementation Blueprint  
**Status:** Draft — Awaiting Review  
**Date:** 2026-12-03

---

## 1. Executive Summary

This blueprint documents how TruthOCR (Document Intelligence, OCR & Structured Financial Data Extraction) integrates with the existing InvoiceTruth codebase, specifically DocumentHub (Phase 06). It identifies existing components to reuse, missing components to implement, proposed module boundaries, data flows, API/frontend integration points, required schema changes, security considerations, and dependency order for all Phase 07 prompts.

---

## 2. Existing Components to Reuse

### 2.1 DocumentHub (Phase 06) — Core Integration Point

| Component | Location | Reuse Strategy |
|-----------|----------|----------------|
| **Document Model** | `backend/src/invoicetruth/db/models.py:Document` | Extend with TruthOCR-specific fields via separate tables; do not overload Document lifecycle |
| **Document Repository** | `backend/src/invoicetruth/db/document_repository.py` | Use for document lookup, ownership verification, status checks |
| **Document Service** | `backend/src/invoicetruth/document/service.py` | Reuse upload/ingestion; add TruthOCR initiation endpoint |
| **Document Lifecycle** | `backend/src/invoicetruth/document/lifecycle.py` | Keep separate; TruthOCR has its own processing lifecycle |
| **Storage Adapter** | `backend/src/invoicetruth/storage/adapter.py` | Use for secure document retrieval by workers |
| **File Validation** | `backend/src/invoicetruth/document/validation.py` | Reuse for preflight format/size checks |
| **API Routes** | `backend/src/invoicetruth/api/routes/documents.py` | Extend with TruthOCR endpoints under `/api/v1/documents/{id}/ocr/*` |
| **Frontend DocumentHub** | `apps/web/src/pages/documenthub/DocumentHubPage.tsx` | Add OCR status column, "Process with TruthOCR" action, results navigation |

### 2.2 Job Queue Infrastructure (Phase 03/04)

| Component | Location | Reuse Strategy |
|-----------|----------|----------------|
| **Job Model** | `backend/src/invoicetruth/db/models.py:Job` | Define TruthOCR job types (`truthocr.ocr`, `truthocr.classify`, `truthocr.extract`, `truthocr.validate`) |
| **Job Repository** | `backend/src/invoicetruth/jobs/repository.py` | Use for enqueue, claim, complete, fail, dead-letter |
| **Job Worker** | `backend/src/invoicetruth/jobs/worker.py` | Extend with TruthOCR handlers |
| **Job Contracts** | `backend/src/invoicetruth/jobs/contracts.py` | Define TruthOCR payload/result schemas |
| **Handlers** | `backend/src/invoicetruth/jobs/handlers.py` | Register TruthOCR handlers in `HANDLERS` dict |

### 2.3 Authentication & Authorization

| Component | Location | Reuse Strategy |
|-----------|----------|----------------|
| **Authorization Service** | `backend/src/invoicetruth/auth/authorization.py` | Add TruthOCR capabilities: `document.ocr`, `extraction.read`, `extraction.correct`, `extraction.manage` |
| **Session Context** | `backend/src/invoicetruth/auth/session.py` | Use for tenant-scoped API access |
| **API Security** | `backend/src/invoicetruth/api/security.py` | Reuse CSRF, authentication middleware |

### 2.4 Database & Migration Infrastructure

| Component | Location | Reuse Strategy |
|-----------|----------|----------------|
| **Alembic** | `backend/alembic/` | Create new migrations for TruthOCR tables (0010+) |
| **Models Base** | `backend/src/invoicetruth/db/base.py` | Extend with TruthOCR models |
| **Session Management** | `backend/src/invoicetruth/db/session.py` | Use for worker and API sessions |

### 2.5 Frontend Infrastructure

| Component | Location | Reuse Strategy |
|-----------|----------|----------------|
| **Design System** | `apps/web/src/components/` | Use PageFrame, EmptyState, ErrorState, LoadingState, DataTable, feedback components |
| **Auth Context** | `apps/web/src/contexts/AuthContext.tsx` | Use for session, CSRF token |
| **Organization Context** | `apps/web/src/contexts/OrganizationContext.tsx` | Use for tenant context |
| **API Client Pattern** | `apps/web/src/pages/documenthub/DocumentHubPage.tsx` | Follow fetch-with-credentials pattern |

### 2.6 Observability & Configuration

| Component | Location | Reuse Strategy |
|-----------|----------|----------------|
| **Structured Logging** | `backend/src/invoicetruth/core/logging.py` | Use for TruthOCR job tracing |
| **Configuration** | `backend/src/invoicetruth/core/config.py` | Add TruthOCR settings (provider config, limits, timeouts) |
| **Error Handling** | `backend/src/invoicetruth/core/errors.py` | Use AppError for consistent error responses |
| **Money Model** | `contracts/typescript/money.ts` | Use DecimalString for financial values |

---

## 3. Missing Components to Implement

### 3.1 TruthOCR Domain Models (P07-002)

New SQLAlchemy models for:
- `OCRJob` — Processing job orchestrating the pipeline
- `OCRAttempt` — Individual provider execution attempt
- `ExtractedText` — Page-level OCR text artifacts
- `DocumentClassification` — Predicted + corrected document type
- `StructuredExtraction` — Schema-validated financial extraction
- `FieldExtraction` — Field-level values with provenance
- `ValidationFinding` — Deterministic validation results
- `ReviewDecision` — Human corrections/confirmations
- `ProviderMetadata` — Provider execution details

### 3.2 TruthOCR Database Migrations (P07-003)

New Alembic migrations (0010_truthocr_domain.py, 0011_truthocr_extraction.py, etc.) with:
- Tenant-scoped foreign keys to `organizations.id`
- Document references to `documents.id`
- Unique constraints preventing cross-tenant leakage
- Indexes for query patterns (by document, by job, by status)
- Soft-delete only where justified

### 3.3 Provider Adapter Architecture (P07-004)

Interfaces and base classes for:
- `OCRProvider` — Text extraction from images/PDFs
- `TextExtractionProvider` — Embedded PDF text extraction
- `ClassificationProvider` — Document type classification
- `ExtractionProvider` — Structured field extraction
- `LayoutAnalysisProvider` — Optional table/layout detection

Provider-neutral configuration, capability discovery, timeout handling, error mapping, retry eligibility, health reporting.

### 3.4 Processing Pipeline Services (P07-005 through P07-012)

- **Eligibility/Preflight** — Document authorization, format/size checks, duplicate prevention
- **Secure Retrieval** — Worker-only storage access via StorageAdapter
- **Preprocessing** — PDF text detection, image orientation/deskew/contrast
- **OCR Execution** — Provider adapter invocation, page-level text, bounding boxes
- **Hybrid PDF Strategy** — Embedded text + OCR fallback per page
- **Layout Preservation** — Consistent internal representation (page, block, line, word, bbox)
- **Quality Assessment** — OCR confidence, completeness, corruption signals
- **Retry/Idempotency** — Idempotency keys, exponential backoff, dead-letter handling

### 3.5 Classification & Extraction (P07-013 through P07-020)

- **Classification Engine** — Configurable document types with confidence
- **Classification Review** — Human correction workflow, audit trail
- **Extraction Schemas** — Versioned per document type (invoice, PO, receipt, etc.)
- **Field Extraction** — Schema-constrained LLM or deterministic parsing
- **Provenance Mapping** — Field → source page/region/bbox/provider
- **Financial Normalization** — Decimal-safe parsing, currency/date/quantity normalization
- **Line-Item Extraction** — Table reconstruction with source evidence
- **Validation Engine** — Deterministic rules (totals, tax, dates, consistency)

### 3.6 Human Review & UX (P07-021 through P07-025)

- **Processing API** — Start, status, results, reprocess, review endpoints
- **Queue/Status UI** — Real backend state, no fabricated progress
- **OCR Text Viewer** — Page navigation, search, bbox highlights, quality warnings
- **Extraction Workspace** — Fields, line items, confidence, evidence, corrections
- **Review Backend** — Field corrections, version history, audit trail

### 3.7 Security, Observability, Production (P07-026 through P07-032)

- **Tenant Isolation Tests** — Cross-tenant access prevention
- **Metrics** — Documents/pages processed, duration, errors, review rate, backlog
- **Cost Controls** — Page/document limits, rate-limit handling, tenant quotas
- **DocumentHub Integration** — Stable contracts for downstream modules
- **Test Suite** — Unit, integration, security, evaluation with ground truth
- **E2E Validation** — Complete workflow against real services
- **Documentation** — Architecture, lifecycle, data model, adapters, schemas, validation, API, security, testing, deployment, known limitations

---

## 4. Proposed TruthOCR Module Boundaries

```
backend/src/invoicetruth/
├── truthocr/
│   ├── __init__.py
│   ├── domain/
│   │   ├── __init__.py
│   │   ├── models.py           # SQLAlchemy models
│   │   ├── lifecycle.py        # OCR processing state machine
│   │   ├── schemas.py          # Pydantic schemas for API
│   │   └── errors.py           # TruthOCR-specific errors
│   ├── providers/
│   │   ├── __init__.py
│   │   ├── base.py             # Abstract provider interfaces
│   │   ├── ocr.py              # OCRProvider interface
│   │   ├── text.py             # TextExtractionProvider interface
│   │   ├── classify.py         # ClassificationProvider interface
│   │   ├── extract.py          # ExtractionProvider interface
│   │   ├── layout.py           # LayoutAnalysisProvider interface
│   │   ├── registry.py         # Provider discovery/selection
│   │   └── config.py           # Provider configuration
│   ├── preprocessing/
│   │   ├── __init__.py
│   │   ├── pdf.py              # PDF text detection, page classification
│   │   ├── image.py            # Orientation, deskew, contrast
│   │   └── pipeline.py         # Preprocessing orchestration
│   ├── pipeline/
│   │   ├── __init__.py
│   │   ├── eligibility.py      # Preflight checks
│   │   ├── retrieval.py        # Secure document retrieval
│   │   ├── ocr.py              # OCR execution service
│   │   ├── hybrid.py           # Embedded text + OCR fallback
│   │   ├── layout.py           # Layout normalization
│   │   ├── quality.py          # Quality assessment
│   │   └── retry.py            # Retry/idempotency logic
│   ├── classification/
│   │   ├── __init__.py
│   │   ├── engine.py           # Classification execution
│   │   ├── schemas.py          # Document type definitions
│   │   └── review.py           # Human correction service
│   ├── extraction/
│   │   ├── __init__.py
│   │   ├── schemas.py          # Versioned extraction schemas
│   │   ├── engine.py           # Structured extraction pipeline
│   │   ├── provenance.py       # Field-level evidence mapping
│   │   ├── normalization.py    # Financial value normalization
│   │   ├── line_items.py       # Table/line-item reconstruction
│   │   └── validation.py       # Deterministic validation rules
│   ├── review/
│   │   ├── __init__.py
│   │   ├── service.py          # Review workflow backend
│   │   ├── schemas.py          # Review API contracts
│   │   └── history.py          # Version/audit management
│   ├── jobs/
│   │   ├── __init__.py
│   │   ├── handlers.py         # Job handler implementations
│   │   ├── payloads.py         # Job payload/result schemas
│   │   └── orchestration.py    # Multi-stage job coordination
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py           # FastAPI routes
│   │   └── dependencies.py     # Auth/tenant dependencies
│   └── observability/
│       ├── __init__.py
│       ├── metrics.py          # Prometheus metrics
│       └── tracing.py          # Structured logging/tracing
```

**Frontend Module Boundaries:**
```
apps/web/src/pages/truthocr/
├── OCRProcessingPage.tsx       # Queue/status/progress
├── OCRTextViewerPage.tsx       # OCR text + document preview
├── ExtractionReviewPage.tsx    # Structured fields + line items
├── ClassificationReviewPage.tsx # Document type correction
├── components/
│   ├── OCRStatusBadge.tsx
│   ├── PageNavigator.tsx
│   ├── TextHighlighter.tsx
│   ├── FieldEditor.tsx
│   ├── LineItemTable.tsx
│   ├── ConfidenceIndicator.tsx
│   ├── EvidencePanel.tsx
│   └── ReviewActions.tsx
└── hooks/
    ├── useOCRJob.ts
    ├── useExtraction.ts
    └── useReview.ts
```

---

## 5. Data Flow: Document Upload → Structured Extraction

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│   Upload    │────▶│  DocumentHub │────▶│  TruthOCR API   │
│  (Frontend) │     │  (Storage)   │     │  (Initiate)     │
└─────────────┘     └──────────────┘     └────────┬────────┘
                                                   │
                                                   ▼
┌─────────────────────────────────────────────────────────────┐
│                    TruthOCR Job Queue                       │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────────┐  │
│  │ Eligible │─▶│ Retrieve │─▶│ Preprocess│─▶│   OCR      │  │
│  │  Check   │  │  Document│  │  (PDF/Img)│  │  Provider  │  │
│  └──────────┘  └──────────┘  └──────────┘  └─────┬──────┘  │
│                                                   │         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐       │         │
│  │ Validate │◀─│ Extract  │◀─│ Classify │◀──────┘         │
│  │  Rules   │  │  Fields  │  │ Document │                 │
│  └────┬─────┘  └────┬─────┘  └──────────┘                 │
│       │             │                                     │
│       ▼             ▼                                     │
│  ┌─────────────────────────────────────────────┐          │
│  │         Store Results & Provenance          │          │
│  │  (ExtractedText, Classification,            │          │
│  │   StructuredExtraction, FieldExtraction,   │          │
│  │   ValidationFinding, ProviderMetadata)     │          │
│  └─────────────────────────────────────────────┘          │
└─────────────────────────────────────────────────────────────┘
                                                   │
                                                   ▼
┌─────────────────────────────────────────────────────────────┐
│                    Human Review (Optional)                  │
│  • OCR Text Viewer        • Classification Correction       │
│  • Field Corrections      • Line Item Editing               │
│  • Review Decisions Stored with Audit Trail                 │
└─────────────────────────────────────────────────────────────┘
                                                   │
                                                   ▼
┌─────────────────────────────────────────────────────────────┐
│              Downstream Module Contracts                    │
│  • EvidenceVault provenance                                 │
│  • WorkflowFlow review actions                              │
│  • Future: EntityLink, PurchaseVerify, DeliveryProof, PayMatch
└─────────────────────────────────────────────────────────────┘
```

---

## 6. API & Frontend Integration Points

### 6.1 New API Endpoints (under `/api/v1/documents/{document_id}/ocr`)

| Method | Path | Purpose | Permission |
|--------|------|---------|------------|
| POST | `/process` | Start TruthOCR processing | `document.ocr` |
| GET | `/status` | Get processing status | `document.read` |
| GET | `/text` | Get extracted OCR text (paginated) | `extraction.read` |
| GET | `/classification` | Get document classification | `extraction.read` |
| GET | `/extraction` | Get structured extraction | `extraction.read` |
| GET | `/validation` | Get validation findings | `extraction.read` |
| POST | `/reprocess` | Request reprocessing | `document.ocr` |
| PATCH | `/classification` | Correct classification | `extraction.correct` |
| PATCH | `/fields/{field_id}` | Correct field value | `extraction.correct` |
| POST | `/fields/{field_id}/confirm` | Confirm field value | `extraction.correct` |
| GET | `/review/history` | Get review audit trail | `extraction.read` |

### 6.2 DocumentHub UI Integration

1. **Document List** — Add "Processing" column showing `processing_status` + "Process with TruthOCR" action for eligible documents
2. **Document Detail** — Add "OCR Results" tab with status, classification, extraction summary
3. **Navigation** — Links from Document Detail to OCR Text Viewer, Extraction Review, Classification Review

---

## 7. Required Schema Changes

### 7.1 Document Table Extensions (via new tables, not columns)

**Do NOT add columns to `documents` table.** TruthOCR data lives in separate tables with FK to `documents.id`.

### 7.2 New Tables (P07-003)

| Table | Purpose | Key Columns |
|-------|---------|-------------|
| `ocr_jobs` | Orchestration job per document | `id`, `document_id`, `organization_id`, `status`, `current_stage`, `idempotency_key`, `schema_version`, `created_at`, `updated_at` |
| `ocr_attempts` | Provider execution attempts | `id`, `ocr_job_id`, `attempt_number`, `provider`, `stage`, `status`, `started_at`, `completed_at`, `error_class`, `error_detail`, `provider_metadata` |
| `extracted_texts` | Page-level OCR text artifacts | `id`, `ocr_job_id`, `document_id`, `page_number`, `text_content`, `extraction_method`, `provider`, `confidence`, `bbox_data`, `language`, `created_at` |
| `document_classifications` | Predicted + corrected type | `id`, `document_id`, `ocr_job_id`, `predicted_type`, `predicted_confidence`, `corrected_type`, `corrected_by`, `corrected_at`, `review_status`, `signals` |
| `structured_extractions` | Schema-validated extraction | `id`, `document_id`, `ocr_job_id`, `schema_version`, `schema_name`, `extraction_data`, `extraction_method`, `provider`, `status`, `created_at` |
| `field_extractions` | Field-level values + provenance | `id`, `structured_extraction_id`, `field_name`, `raw_value`, `normalized_value`, `source_page`, `source_bbox`, `source_snippet`, `extraction_method`, `provider`, `confidence`, `validation_status`, `revision` |
| `validation_findings` | Deterministic rule results | `id`, `structured_extraction_id`, `rule_code`, `severity`, `message`, `expected`, `actual`, `field_references` |
| `review_decisions` | Human corrections | `id`, `field_extraction_id`, `action`, `previous_value`, `corrected_value`, `reviewer_user_id`, `note`, `created_at` |
| `provider_metadata` | Provider execution details | `id`, `ocr_attempt_id`, `provider_name`, `model_version`, `request_id`, `latency_ms`, `pages_processed`, `cost_estimate`, `raw_response_ref` |

### 7.3 Indexes & Constraints

- All tables: `organization_id` FK to `organizations.id` (tenant isolation)
- All tables: `document_id` FK to `documents.id` (provenance)
- Unique: `(organization_id, document_id, schema_version)` on `structured_extractions` for versioning
- Partial indexes for active (non-deleted) records

---

## 8. Security & Privacy Considerations

| Concern | Mitigation |
|---------|------------|
| **Cross-tenant document access** | All queries filter by `organization_id`; worker retrieves via StorageAdapter with document-scoped keys |
| **Provider credential leakage** | Credentials in config only; never logged; provider responses sanitized before storage |
| **Document content in logs** | Structured logging excludes OCR text, extracted values, financial data |
| **Prompt injection (LLM extraction)** | Schema-constrained output; document text as untrusted input; no tool execution from document content |
| **Temporary file cleanup** | Preprocessed files in temp storage with TTL; cleanup on success/failure |
| **Malformed/malicious documents** | File signature validation; size limits; sandboxed preprocessing; timeout enforcement |
| **OCR artifacts after document deletion** | Soft-delete cascades; artifacts retained for audit but access requires explicit admin authorization |
| **Financial data exposure** | Decimal strings (not floats); field-level authorization; audit trail for all access |

---

## 9. Dependency Order for Phase 07 Prompts

```
P07-001  Blueprint (this document)                    ───▶
P07-002  Domain Model & Processing Lifecycle           ───▶
P07-003  Database Schema & Migrations                  ───▶
P07-004  Provider Adapter Architecture                 ───▶
P07-005  Eligibility, Preflight & Preparation          ───▶
P07-006  Secure Document Retrieval for Workers         ───▶
P07-007  Preprocessing & Format Normalization          ───▶
P07-008  OCR Text Extraction Engine                    ───▶
P07-009  Embedded PDF Text + OCR Fallback              ───▶
P07-010  Page/Layout/Coordinate Preservation           ───▶
P07-011  OCR Quality Assessment & Confidence           ───▶
P07-012  Retry, Idempotency & Reliability              ───▶
        │
        ├──▶ P07-013 Document Classification Engine
        ├──▶ P07-014 Classification Review & Correction
        ├──▶ P07-015 Financial Extraction Schemas
        ├──▶ P07-016 Structured Field Extraction Engine
        ├──▶ P07-017 Field-Level Provenance & Evidence
        ├──▶ P07-018 Financial Normalization & Parsing
        ├──▶ P07-019 Line-Item Extraction & Tables
        ├──▶ P07-020 Validation Engine
        │
        ├──▶ P07-021 Processing API & Frontend Contracts
        ├──▶ P07-022 Processing Queue & Status UI
        ├──▶ P07-023 OCR Text Viewer & Evidence Panel
        ├──▶ P07-024 Structured Extraction Workspace
        ├──▶ P07-025 Human Review & Version History
        │
        ├──▶ P07-026 Tenant Isolation & Security Hardening
        ├──▶ P07-027 Observability, Metrics & Diagnostics
        ├──▶ P07-028 Provider Cost/Usage/Rate-Limit Controls
        ├──▶ P07-029 DocumentHub & Downstream Integration
        ├──▶ P07-030 Automated Testing & Quality Evaluation
        ├──▶ P07-031 End-to-End Validation
        └──▶ P07-032 Completion Gate & Documentation
```

**Parallelization Opportunities:**
- P07-013 through P07-020 can proceed in parallel after P07-012
- P07-021 through P07-025 can proceed in parallel after P07-020
- P07-026 through P07-029 can proceed in parallel after P07-025
- P07-030 and P07-031 after P07-029
- P07-032 last

---

## 10. Approved OCR Provider Status

**No OCR provider has been selected or approved.** The architecture requires a provider-neutral adapter (P07-004). Production activation requires:
1. Provider selection (e.g., AWS Textract, Azure Document Intelligence, Google Document AI, Tesseract, or commercial API)
2. Credential configuration in `Settings`
3. Provider-specific adapter implementation
4. Cost/rate-limit configuration (P07-028)
5. Evaluation against ground truth dataset (P07-030)

Development/staging can use a mock/test adapter implementing the interface for pipeline validation.

---

## 11. Key Architectural Decisions

| Decision | Rationale |
|----------|-----------|
| Separate OCR lifecycle from Document lifecycle | DocumentHub owns document identity; TruthOCR owns processing. Mixing creates coupling and invalid transitions. |
| Provider-neutral adapters | Avoids vendor lock-in; enables evaluation; supports multi-provider fallback. |
| Versioned extraction schemas | Schemas evolve; corrections must reference the schema version used. |
| Field-level provenance | Every extracted value traces to source page/region; enables review and audit. |
| Deterministic financial normalization | AI extracts; code normalizes/validates. No floating-point for money. |
| Human review before downstream consumption | Extraction ≠ verification. Downstream modules consume reviewed data. |
| No fabricated confidence scores | Confidence has documented meaning per signal; never a universal "correctness" percentage. |
| Idempotency at job + attempt level | Safe retries without duplicate authoritative records. |

---

## 12. Known Limitations (To Be Addressed in Later Phases)

1. **No provider selected** — Development uses mock adapter; production requires procurement decision.
2. **Handwriting/ICR not supported** — Current scope: printed text, tables, structured documents.
3. **Multi-language limited** — Provider-dependent; configuration required per tenant.
4. **Complex table reconstruction** — Irregular layouts, merged cells, multi-page tables need evaluation.
5. **Downstream reconciliation not implemented** — TruthOCR provides evidence; verification is Phase 08+.
6. **Real-time streaming not supported** — Batch async processing via job queue.
7. **No auto-classification training** — Rules/ML model configuration is manual per tenant.

---

## 13. Next Steps

1. **Review this blueprint** with architecture, security, and product owners.
2. **Approve provider-neutral approach** and document provider selection criteria.
3. **Begin P07-002** — Domain Model & Processing Lifecycle implementation.
4. **Create `docs/truthocr/` directory** for all Phase 07 documentation.

---

*This blueprint reflects the actual InvoiceTruth repository state as of 2026-12-03. All subsequent implementation tasks have clear dependencies on the components identified herein.*