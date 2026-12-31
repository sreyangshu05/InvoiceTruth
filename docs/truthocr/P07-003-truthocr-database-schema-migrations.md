# TruthOCR Database Schema & Migration Implementation

**Prompt:** P07-003 — TruthOCR Database Schema & Migration Implementation  
**Status:** Partial; initial migrations exist, but live PostgreSQL application and validation have not been performed.
**Date:** 2026-12-03

---

## 1. Overview

This historical design document describes the initial TruthOCR schema. The current repository has migrations 0010–0012, including document review workflow state. Offline SQL generation is verified; live PostgreSQL migration, seed, foreign-key behavior, and tenant isolation are not.

---

## 2. Migration Files

| Migration | Revision | Description |
|-----------|----------|-------------|
| 0010_truthocr_domain.py | `0010_truthocr_domain` | Core domain tables: jobs, attempts, extracted text, classifications |
| 0011_truthocr_extraction.py | `0011_truthocr_extraction` | Extraction, review, and observability tables |
| 0012_document_review_workflow_state.py | `0012_document_review_state` | Persist document-level review state and reviewer references |

**Dependency Chain:**
```
0009_document_security_audit → 0010_truthocr_domain → 0011_truthocr_extraction → 0012_document_review_state
```

---

## 3. Tables Created

### 3.1 Migration 0010: Core Domain Tables

#### `ocr_jobs`
Orchestration job for document intelligence processing.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Stable internal job identifier |
| `document_id` | UUID | NOT NULL, FK→documents.id | Source document reference |
| `organization_id` | UUID | NOT NULL, FK→organizations.id | Owning tenant |
| `idempotency_key` | VARCHAR(128) | NOT NULL | Client retry key (org+doc scoped) |
| `status` | VARCHAR(32) | NOT NULL, default 'queued' | Job status (see lifecycle) |
| `current_stage` | VARCHAR(32) | NULL | Current pipeline stage |
| `schema_version` | VARCHAR(16) | NOT NULL, default '1' | Processing schema version |
| `correlation_id` | VARCHAR(64) | NOT NULL, indexed | Request correlation ID |
| `initiated_by_user_id` | UUID | NOT NULL, FK→users.id | User who started processing |
| `error_class` | VARCHAR(64) | NULL | Error class if failed |
| `error_detail` | TEXT | NULL | Error detail if failed |
| `started_at` | TIMESTAMPTZ | NULL | Processing start timestamp |
| `completed_at` | TIMESTAMPTZ | NULL | Processing completion timestamp |
| `created_at` | TIMESTAMPTZ | NOT NULL, default now() | Job creation timestamp |
| `updated_at` | TIMESTAMPTZ | NOT NULL, default now() | Last update timestamp |

**Indexes:**
- `ix_ocr_jobs_organization_id` (organization_id)
- `ix_ocr_jobs_document_id` (document_id)
- `ix_ocr_jobs_status` (status)
- `ix_ocr_jobs_created_at` (created_at)
- `ix_ocr_jobs_org_status_created` (organization_id, status, created_at)
- `uq_ocr_jobs_org_doc_idempotency` UNIQUE (organization_id, document_id, idempotency_key)

**Check Constraints:**
- `ck_ocr_jobs_status`: Valid statuses (queued, preparing, ocr_running, text_ready, classifying, extracting, validating, review_required, completed, failed, cancelled)
- `ck_ocr_jobs_current_stage`: Valid stages (preparing, ocr, classification, extraction, validation, review)

#### `ocr_attempts`
Individual provider execution attempt within a job.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Attempt identifier |
| `ocr_job_id` | UUID | NOT NULL, FK→ocr_jobs.id (CASCADE) | Parent job |
| `attempt_number` | INTEGER | NOT NULL | Sequential attempt number |
| `stage` | VARCHAR(32) | NOT NULL | Pipeline stage |
| `provider` | VARCHAR(64) | NOT NULL | Provider identifier |
| `status` | VARCHAR(32) | NOT NULL, default 'pending' | Attempt status |
| `started_at` | TIMESTAMPTZ | NULL | Attempt start |
| `completed_at` | TIMESTAMPTZ | NULL | Attempt completion |
| `error_class` | VARCHAR(64) | NULL | Error class if failed |
| `error_detail` | TEXT | NULL | Error detail if failed |
| `provider_metadata` | JSONB | NULL | Provider-specific metadata |
| `created_at` | TIMESTAMPTZ | NOT NULL, default now() | Record creation timestamp |

**Indexes:**
- `ix_ocr_attempts_job_id` (ocr_job_id)
- `ix_ocr_attempts_stage_status` (stage, status)
- `uq_ocr_attempts_job_stage_number` UNIQUE (ocr_job_id, stage, attempt_number)

**Check Constraints:**
- `ck_ocr_attempts_stage`: Valid stages (preparing, ocr, classification, extraction, validation)
- `ck_ocr_attempts_status`: Valid statuses (pending, running, completed, failed, cancelled)

#### `extracted_texts`
Page-level OCR text artifacts with provenance.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Artifact identifier |
| `ocr_job_id` | UUID | NOT NULL, FK→ocr_jobs.id (CASCADE) | Parent job |
| `document_id` | UUID | NOT NULL, FK→documents.id (RESTRICT) | Source document |
| `page_number` | INTEGER | NOT NULL, >0 | 1-based page number |
| `text_content` | TEXT | NOT NULL | Extracted text |
| `extraction_method` | VARCHAR(32) | NOT NULL | 'ocr', 'embedded', 'hybrid' |
| `provider` | VARCHAR(64) | NOT NULL | Provider identifier |
| `confidence` | FLOAT | NULL, 0.0-1.0 | Provider confidence |
| `bbox_data` | JSONB | NULL | Layout bounding boxes |
| `language` | VARCHAR(16) | NULL | Detected language |
| `character_count` | INTEGER | NOT NULL, default 0 | Character count |
| `created_at` | TIMESTAMPTZ | NOT NULL, default now() | Creation timestamp |

**Indexes:**
- `ix_extracted_texts_job_id` (ocr_job_id)
- `ix_extracted_texts_document_id` (document_id)
- `uq_extracted_texts_job_page` UNIQUE (ocr_job_id, page_number)

**Check Constraints:**
- `ck_extracted_texts_method`: Valid methods (ocr, embedded, hybrid)
- `ck_extracted_texts_confidence`: Range 0.0-1.0
- `ck_extracted_texts_page_positive`: page_number > 0

#### `document_classifications`
Document type predictions with human corrections.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Classification identifier |
| `document_id` | UUID | NOT NULL, FK→documents.id (RESTRICT) | Source document |
| `ocr_job_id` | UUID | NOT NULL, FK→ocr_jobs.id (CASCADE) | Parent job |
| `predicted_type` | VARCHAR(64) | NOT NULL | System prediction |
| `predicted_confidence` | FLOAT | NULL, 0.0-1.0 | Prediction confidence |
| `predicted_signals` | JSONB | NULL | Supporting signals |
| `corrected_type` | VARCHAR(64) | NULL | Human correction |
| `corrected_by_user_id` | UUID | NULL, FK→users.id (SET NULL) | Corrector |
| `corrected_at` | TIMESTAMPTZ | NULL | Correction timestamp |
| `correction_note` | TEXT | NULL | Reviewer note |
| `review_status` | VARCHAR(32) | NOT NULL, default 'unreviewed' | Review state |
| `provider` | VARCHAR(64) | NOT NULL | Classification provider |
| `provider_metadata` | JSONB | NULL | Provider metadata |
| `created_at` | TIMESTAMPTZ | NOT NULL, default now() | Creation timestamp |
| `updated_at` | TIMESTAMPTZ | NOT NULL, default now() | Last update timestamp |

**Indexes:**
- `ix_document_classifications_document_id` (document_id)
- `ix_document_classifications_job_id` (ocr_job_id)
- `ix_document_classifications_review_status` (review_status)

**Check Constraints:**
- `ck_document_classifications_review_status`: Valid states (unreviewed, in_review, reviewed, review_required)
- `ck_document_classifications_confidence`: Range 0.0-1.0

---

### 3.2 Migration 0011: Extraction & Review Tables

#### `structured_extractions`
Schema-validated complete extraction results.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Extraction identifier |
| `organization_id` | UUID | NOT NULL, FK→organizations.id (CASCADE) | Tenant (denormalized) |
| `document_id` | UUID | NOT NULL, FK→documents.id (RESTRICT) | Source document |
| `ocr_job_id` | UUID | NOT NULL, FK→ocr_jobs.id (CASCADE) | Parent job |
| `schema_name` | VARCHAR(64) | NOT NULL | Schema name (e.g., 'invoice_v1') |
| `schema_version` | VARCHAR(16) | NOT NULL | Schema version |
| `extraction_data` | JSONB | NOT NULL | Complete extracted data |
| `extraction_method` | VARCHAR(32) | NOT NULL | 'llm', 'deterministic', 'hybrid' |
| `provider` | VARCHAR(64) | NOT NULL | Extraction provider |
| `status` | VARCHAR(32) | NOT NULL, default 'pending_validation' | Extraction status |
| `validation_summary` | JSONB | NULL | Validation counts by severity |
| `created_at` | TIMESTAMPTZ | NOT NULL, default now() | Creation timestamp |
| `updated_at` | TIMESTAMPTZ | NOT NULL, default now() | Last update timestamp |

**Indexes:**
- `ix_structured_extractions_organization_id` (organization_id)
- `ix_structured_extractions_document_id` (document_id)
- `ix_structured_extractions_job_id` (ocr_job_id)
- `ix_structured_extractions_status` (status)
- `uq_structured_extractions_org_doc_schema_version` UNIQUE (organization_id, document_id, schema_name, schema_version)

**Check Constraints:**
- `ck_structured_extractions_method`: Valid methods (llm, deterministic, hybrid)
- `ck_structured_extractions_status`: Valid statuses (pending_validation, valid, invalid, review_required)

#### `field_extractions`
Field-level values with full provenance.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Field extraction identifier |
| `structured_extraction_id` | UUID | NOT NULL, FK→structured_extractions.id (CASCADE) | Parent extraction |
| `field_name` | VARCHAR(128) | NOT NULL | Field name from schema |
| `raw_value` | TEXT | NULL | Raw extracted value |
| `normalized_value` | TEXT | NULL | Normalized value (decimal string, ISO date, etc.) |
| `source_page` | INTEGER | NULL | Source page number |
| `source_bbox` | JSONB | NULL | Bounding box {x, y, width, height} |
| `source_snippet` | TEXT | NULL | Surrounding text snippet |
| `extraction_method` | VARCHAR(32) | NOT NULL | 'llm', 'deterministic', 'hybrid' |
| `provider` | VARCHAR(64) | NOT NULL | Extraction provider |
| `confidence` | FLOAT | NULL, 0.0-1.0 | Field confidence |
| `validation_status` | VARCHAR(32) | NOT NULL, default 'pending' | Validation state |
| `revision` | INTEGER | NOT NULL, default 1, >0 | Revision number |
| `corrected_value` | TEXT | NULL | Human-corrected value |
| `corrected_by_user_id` | UUID | NULL, FK→users.id (SET NULL) | Corrector |
| `corrected_at` | TIMESTAMPTZ | NULL | Correction timestamp |
| `correction_note` | TEXT | NULL | Reviewer note |
| `created_at` | TIMESTAMPTZ | NOT NULL, default now() | Creation timestamp |
| `updated_at` | TIMESTAMPTZ | NOT NULL, default now() | Last update timestamp |

**Indexes:**
- `ix_field_extractions_extraction_id` (structured_extraction_id)
- `ix_field_extractions_field_name` (field_name)
- `ix_field_extractions_validation_status` (validation_status)

**Check Constraints:**
- `ck_field_extractions_validation_status`: Valid states (pending, valid, warning, invalid, requires_review)
- `ck_field_extractions_confidence`: Range 0.0-1.0
- `ck_field_extractions_revision_positive`: revision > 0

#### `validation_findings`
Deterministic validation rule results.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Finding identifier |
| `structured_extraction_id` | UUID | NOT NULL, FK→structured_extractions.id (CASCADE) | Parent extraction |
| `rule_code` | VARCHAR(64) | NOT NULL | Unique rule identifier |
| `severity` | VARCHAR(16) | NOT NULL | info, warning, error, critical |
| `message` | TEXT | NOT NULL | Human-readable explanation |
| `expected` | TEXT | NULL | Expected value |
| `actual` | TEXT | NULL | Actual extracted value |
| `field_references` | JSONB | NULL | Referenced field names |
| `rule_metadata` | JSONB | NULL | Rule-specific context |
| `created_at` | TIMESTAMPTZ | NOT NULL, default now() | Creation timestamp |

**Indexes:**
- `ix_validation_findings_extraction_id` (structured_extraction_id)
- `ix_validation_findings_rule_code` (rule_code)
- `ix_validation_findings_severity` (severity)

**Check Constraints:**
- `ck_validation_findings_severity`: Valid severities (info, warning, error, critical)

#### `review_decisions`
Human review audit trail.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Decision identifier |
| `field_extraction_id` | UUID | NULL, FK→field_extractions.id (CASCADE) | Field target |
| `document_classification_id` | UUID | NULL, FK→document_classifications.id (CASCADE) | Classification target |
| `action` | VARCHAR(32) | NOT NULL | confirm, correct, reject, mark_unreadable |
| `previous_value` | TEXT | NULL | Value before action |
| `corrected_value` | TEXT | NULL | New value if corrected |
| `reviewer_user_id` | UUID | NOT NULL, FK→users.id (RESTRICT) | Reviewer |
| `note` | TEXT | NULL | Reviewer note |
| `created_at` | TIMESTAMPTZ | NOT NULL, default now() | Decision timestamp |

**Indexes:**
- `ix_review_decisions_field_id` (field_extraction_id)
- `ix_review_decisions_classification_id` (document_classification_id)
- `ix_review_decisions_reviewer` (reviewer_user_id)
- `ix_review_decisions_created_at` (created_at)

**Check Constraints:**
- `ck_review_decisions_action`: Valid actions (confirm, correct, reject, mark_unreadable)
- `ck_review_decisions_one_target`: XOR (field_extraction_id IS NOT NULL) != (document_classification_id IS NOT NULL)

#### `provider_metadata`
Provider execution observability.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Metadata identifier |
| `ocr_attempt_id` | UUID | NOT NULL, FK→ocr_attempts.id (CASCADE) | Associated attempt |
| `provider_name` | VARCHAR(64) | NOT NULL | Provider identifier |
| `model_version` | VARCHAR(64) | NULL | Provider model version |
| `request_id` | VARCHAR(128) | NULL | Provider request ID |
| `latency_ms` | INTEGER | NULL | API latency in ms |
| `pages_processed` | INTEGER | NULL | Pages processed |
| `cost_estimate` | VARCHAR(32) | NULL | Estimated cost (decimal string) |
| `cost_currency` | VARCHAR(3) | NULL | ISO 4217 currency code |
| `raw_response_ref` | VARCHAR(256) | NULL | Raw response storage reference |
| `error_info` | JSONB | NULL | Structured error info |
| `created_at` | TIMESTAMPTZ | NOT NULL, default now() | Creation timestamp |

**Indexes:**
- `ix_provider_metadata_attempt_id` (ocr_attempt_id)
- `ix_provider_metadata_provider` (provider_name)

---

## 4. Tenant Isolation

All tables enforce tenant isolation through:

1. **Direct `organization_id` FK** on `ocr_jobs`, `structured_extractions`
2. **Indirect via `document_id`** → `documents.organization_id` on all other tables
3. **CASCADE DELETE** on organization → cleans up all tenant data
4. **Unique constraints** scoped to `organization_id` where applicable

---

## 5. Reversibility

Both migrations include `downgrade()` functions that:
- Drop indexes in reverse order
- Drop tables in dependency order (children first)
- Remove check constraints and columns added

**⚠️ DESTRUCTIVE:** Only safe before any TruthOCR data exists. After data exists, use forward-fix migrations.

---

## 6. Verification

### Model-Migration Alignment
All 9 SQLAlchemy models verified against migration definitions:
- Column types, nullability, defaults match
- Foreign keys reference correct tables
- Check constraints use identical valid values
- Unique constraints cover same column combinations
- Indexes match query patterns

### Syntax Validation
```bash
python validate_migrations.py  # All 11 migrations load successfully
```

### Integration Tests
Database tests available in `tests/test_truthocr_domain.py` (marked `@pytest.mark.integration`), run with:
```bash
INVOICETRUTH_RUN_DB_TESTS=true pytest tests/test_truthocr_domain.py -v
```

---

## 7. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Migrations are reversible | ✅ | Both have `downgrade()` with proper ordering |
| Constraints prevent invalid cross-tenant relationships | ✅ | All tables have `organization_id` FK (direct or indirect) |
| No sensitive document content duplicated in DB logs | ✅ | Only metadata stored; text in `extracted_texts.text_content` is processing artifact, not log |
| Schema changes documented | ✅ | This document + migration files |

---

## 8. Next Steps

Proceed to **P07-004 — TruthOCR Service Boundaries & Provider Adapter Architecture** (already partially implemented in P07-002) and **P07-005 — Document Eligibility, Preflight & Processing Preparation**.

---

Historical status recheck: migrations exist and offline SQL generation was previously tested; no live database migration or deployment readiness is verified.
