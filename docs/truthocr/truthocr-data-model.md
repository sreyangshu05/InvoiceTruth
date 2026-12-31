# TruthOCR Data Model

**Version:** 1.0  
**Date:** 2026-12-04  
**Status:** Partial; models and migrations exist, but live PostgreSQL migration and tenant-integrity validation remain outstanding.

---

## 1. Overview

This document describes the complete TruthOCR data model, including all database tables, relationships, and key constraints.

---

## 2. Entity Relationship Diagram

```
┌──────────────┐       ┌──────────────────┐       ┌──────────────────────┐
│ organizations│       │    documents     │       │      ocr_jobs        │
├──────────────┤       ├──────────────────┤       ├──────────────────────┤
│ id (PK)      │◀──────│ id (PK)          │◀──────│ id (PK)              │
│ name         │       │ org_id (FK)      │       │ document_id (FK)     │
│ slug         │       │ uploader_id (FK) │       │ org_id (FK)          │
└──────────────┘       │ storage_key      │       │ idempotency_key      │
                       │ checksum_sha256  │       │ status               │
                       │ lifecycle_status │       │ current_stage        │
                       └────────┬─────────┘       │ schema_version       │
                                │                │ correlation_id       │
                                ▼                │ initiated_by_user_id │
┌──────────────────────────────┴────────────────────────────────────────┐
│                         OCR Attempts                                    │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ ocr_attempts                                                    │  │
│  ├─────────────────────────────────────────────────────────────────┤  │
│  │ id (PK) │ ocr_job_id (FK) │ attempt_number │ stage │ provider  │  │
│  │ status  │ started_at      │ completed_at   │ error_class       │  │
│  └─────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
        ┌────────────────────────────────────────────────────────────────┐
        │                     Extracted Texts                             │
        │ ┌────────────────────────────────────────────────────────────┐ │
        │ │ extracted_texts                                            │ │
        │ ├────────────────────────────────────────────────────────────┤ │
        │ │ id (PK) │ ocr_job_id (FK) │ document_id (FK) │ page_num  │ │
        │ │ text_content │ extraction_method │ provider │ confidence  │ │
        │ │ bbox_data  │ language │ character_count │ created_at      │ │
        │ └────────────────────────────────────────────────────────────┘ │
        └────────────────────────────────────────────────────────────────┘
                                │
                ┌───────────────┼───────────────┐
                ▼               ▼               ▼
        ┌──────────────┐ ┌──────────────┐ ┌──────────────────┐
        │ Classification│ │ Extraction   │ │ Validation       │
        ├──────────────┤ ├──────────────┤ ├──────────────────┤
        │ document_classifications    │  │ structured_extractions │
        ├────────────────────────────┤ ├────────────────────────┤
        │ predicted_type, confidence  │  │ schema_name, version   │
        │ corrected_type, review_status│ │ extraction_data (JSONB)  │
        │ review_status               │  │ validation_summary       │
        └────────────────────────────┘ └──────────────────────────┘
                │                           │
                ▼                           ▼
        ┌───────────────┐           ┌───────────────────┐
        │ Field Level   │           │ Validation        │
        ├───────────────┤           ├───────────────────┤
        │ field_extractions         │ validation_findings │
        ├───────────────────────────┤ ├───────────────────┤
        │ raw/normalized_value      │ │ rule_code, severity │
        │ source_page, bbox, snippet│ │ expected/actual     │
        │ validation_status, rev    │ │ field_references    │
        └───────────────────────────┘ └───────────────────────┘
                │
                ▼
        ┌──────────────────┐
        │ Review Decisions │
        ├──────────────────┤
        │ review_decisions │
        ├──────────────────┤
        │ action (correct/ │
        │ confirm/reject/  │
        │ mark_unreadable) │
        │ previous/corrected│
        │ reviewer, note   │
        └──────────────────┘
```

---

## 2. Table Definitions

### 2.1 Core TruthOCR Tables

#### 2.1.1 `ocr_jobs`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Job identifier |
| `document_id` | UUID | FK → documents.id, NOT NULL | Source document |
| `organization_id` | UUID | FK → organizations.id, NOT NULL | Tenant |
| `idempotency_key` | VARCHAR(128) | NOT NULL, UNIQUE(org_id, doc_id, key) | Client retry key |
| `status` | VARCHAR(32) | NOT NULL, DEFAULT 'queued' | Job state |
| `current_stage` | VARCHAR(32) | NULLABLE | Current pipeline stage |
| `schema_version` | VARCHAR(16) | NOT NULL DEFAULT '1' | Processing schema version |
| `correlation_id` | VARCHAR(64) | NOT NULL | Request correlation |
| `initiated_by_user_id` | UUID | FK → users.id, NOT NULL | Initiator |
| `error_class` | VARCHAR(64) | NULLABLE | Error classification |
| `error_detail` | TEXT | NULLABLE | Error details |
| `started_at` | TIMESTAMPTZ | NULLABLE | Processing start |
| `completed_at` | TIMESTAMPTZ | NULLABLE | Processing complete |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Creation time |
| `updated_at` | TIMESTAMPTZ | DEFAULT now() | Last update |

**Indexes:**
- `ix_ocr_jobs_organization_id` (organization_id)
- `ix_ocr_jobs_document_id` (document_id)
- `ix_ocr_jobs_status` (status)
- `ix_ocr_jobs_created_at` (created_at)
- `ix_ocr_jobs_org_status_created` (org_id, status, created_at)
- `uq_ocr_jobs_org_doc_idempotency` (org_id, document_id, idempotency_key) UNIQUE

**Constraints:**
- `fk_ocr_jobs_document` → documents(id) ON DELETE RESTRICT
- `fk_ocr_jobs_organization` → organizations(id) ON DELETE CASCADE
- `fk_ocr_jobs_initiator` → users(id) ON DELETE RESTRICT
- `ck_ocr_jobs_status` ∈ {queued, preparing, ocr_running, text_ready, classifying, extracting, validating, review_required, completed, failed, cancelled}
- `ck_ocr_jobs_current_stage` ∈ {preparing, ocr, classification, extraction, validation, review}

---

#### 2.1.2 `ocr_attempts`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Attempt identifier |
| `ocr_job_id` | UUID | FK → ocr_jobs.id ON DELETE CASCADE | Parent job |
| `attempt_number` | INTEGER | NOT NULL | Sequential attempt |
| `stage` | VARCHAR(32) | NOT NULL | Pipeline stage |
| `provider` | VARCHAR(64) | NOT NULL | Provider identifier |
| `status` | VARCHAR(32) | NOT NULL DEFAULT 'pending' | Attempt state |
| `started_at` | TIMESTAMPTZ | NULLABLE | Start timestamp |
| `completed_at` | TIMESTAMPTZ | NULLABLE | Completion timestamp |
| `error_class` | VARCHAR(64) | NULLABLE | Error classification |
| `error_detail` | TEXT | NULLABLE | Error details |
| `provider_metadata` | JSONB | NULLABLE | Provider-specific data |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Creation time |

**Indexes:**
- `ix_ocr_attempts_job_id` (ocr_job_id)
- `ix_ocr_attempts_stage_status` (stage, status)
- `uq_ocr_attempts_job_stage_number` (ocr_job_id, stage, attempt_number) UNIQUE

**Constraints:**
- `fk_ocr_attempts_job` → ocr_jobs(id) ON DELETE CASCADE
- `ck_ocr_attempts_stage` ∈ {preparing, ocr, classification, extraction, validation}
- `ck_ocr_attempts_status` ∈ {pending, running, completed, failed, cancelled}
- `uq_ocr_attempts_job_stage_number` (ocr_job_id, stage, attempt_number) UNIQUE

---

#### 2.1.3 `extracted_texts`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Artifact identifier |
| `ocr_job_id` | UUID | FK → ocr_jobs.id ON DELETE CASCADE | Parent job |
| `document_id` | UUID | FK → documents.id ON DELETE RESTRICT | Source document |
| `page_number` | INTEGER | NOT NULL, > 0 | 1-based page number |
| `text_content` | TEXT | NOT NULL | Extracted text |
| `extraction_method` | VARCHAR(32) | NOT NULL | 'ocr' \| 'embedded' \| 'hybrid' |
| `provider` | VARCHAR(64) | NOT NULL | Provider identifier |
| `confidence` | FLOAT | NULLABLE, 0-1 | Provider confidence |
| `bbox_data` | JSONB | NULLABLE | Layout bounding boxes |
| `language` | VARCHAR(16) | NULLABLE | Detected language |
| `character_count` | INTEGER | NOT NULL DEFAULT 0 | Text length |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Creation time |

**Indexes:**
- `ix_extracted_texts_job_id` (ocr_job_id)
- `ix_extracted_texts_document_id` (document_id)
- `uq_extracted_texts_job_page` (ocr_job_id, page_number) UNIQUE

**Constraints:**
- `fk_extracted_texts_job` → ocr_jobs(id) ON DELETE CASCADE
- `fk_extracted_texts_document` → documents(id) ON DELETE RESTRICT
- `ck_extracted_texts_method` ∈ {'ocr', 'embedded', 'hybrid'}
- `ck_extracted_texts_confidence` ∈ [0, 1]
- `ck_extracted_texts_page_positive` (page_number > 0)
- `uq_extracted_texts_job_page` (ocr_job_id, page_number) UNIQUE

---

#### 2.1.4 `document_classifications`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Classification identifier |
| `document_id` | UUID | FK → documents.id ON DELETE RESTRICT | Source document |
| `ocr_job_id` | UUID | FK → ocr_jobs.id ON DELETE CASCADE | Parent job |
| `predicted_type` | VARCHAR(64) | NOT NULL | System prediction |
| `predicted_confidence` | FLOAT | NULLABLE, 0-1 | Prediction confidence |
| `predicted_signals` | JSONB | NULLABLE | Supporting signals |
| `corrected_type` | VARCHAR(64) | NULLABLE | Human correction |
| `corrected_by_user_id` | UUID | FK → users.id ON DELETE SET NULL | Corrector |
| `corrected_at` | TIMESTAMPTZ | NULLABLE | Correction time |
| `correction_note` | TEXT | NULLABLE | Reviewer note |
| `review_status` | VARCHAR(32) | NOT NULL DEFAULT 'unreviewed' | Review state |
| `provider` | VARCHAR(64) | NOT NULL | Classification provider |
| `provider_metadata` | JSONB | NULLABLE | Provider metadata |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Creation time |
| `updated_at` | TIMESTAMPTZ | DEFAULT now() | Last update |

**Indexes:**
- `ix_document_classifications_document_id` (document_id)
- `ix_document_classifications_job_id` (ocr_job_id)
- `ix_document_classifications_review_status` (review_status)

**Constraints:**
- `fk_document_classifications_document` → documents(id) ON DELETE RESTRICT
- `fk_document_classifications_job` → ocr_jobs(id) ON DELETE CASCADE
- `fk_document_classifications_corrector` → users(id) ON DELETE SET NULL
- `ck_document_classifications_review_status` ∈ {unreviewed, in_review, reviewed, review_required}
- `ck_document_classifications_confidence` ∈ [0, 1]

---

#### 2.1.5 `structured_extractions`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Extraction identifier |
| `organization_id` | UUID | FK → organizations.id ON DELETE CASCADE, NOT NULL | Tenant (denormalized) |
| `document_id` | UUID | FK → documents.id ON DELETE RESTRICT | Source document |
| `ocr_job_id` | UUID | FK → ocr_jobs.id ON DELETE CASCADE | Parent job |
| `schema_name` | VARCHAR(64) | NOT NULL | Schema name (e.g., 'invoice_v1') |
| `schema_version` | VARCHAR(16) | NOT NULL | Schema version |
| `extraction_data` | JSONB | NOT NULL | Complete extracted data |
| `extraction_method` | VARCHAR(32) | NOT NULL | 'llm' \| 'deterministic' \| 'hybrid' |
| `provider` | VARCHAR(64) | NOT NULL | Extraction provider |
| `status` | VARCHAR(32) | NOT NULL DEFAULT 'pending_validation' | Validation state |
| `validation_summary` | JSONB | NULLABLE | Validation counts by severity |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Creation time |
| `updated_at` | TIMESTAMPTZ | DEFAULT now() | Last update |

**Indexes:**
- `ix_structured_extractions_organization_id` (organization_id)
- `ix_structured_extractions_document_id` (document_id)
- `ix_structured_extractions_job_id` (ocr_job_id)
- `ix_structured_extractions_status` (status)
- `uq_structured_extractions_org_doc_schema_version` (org_id, document_id, schema_name, schema_version) UNIQUE

**Constraints:**
- `fk_structured_extractions_organization` → organizations(id) ON DELETE CASCADE
- `fk_structured_extractions_document` → documents(id) ON DELETE RESTRICT
- `fk_structured_extractions_job` → ocr_jobs(id) ON DELETE CASCADE
- `ck_structured_extractions_method` ∈ {'llm', 'deterministic', 'hybrid'}
- `ck_structured_extractions_status` ∈ {'pending_validation', 'valid', 'invalid', 'review_required'}
- `uq_structured_extractions_org_doc_schema_version` (org_id, document_id, schema_name, schema_version) UNIQUE

---

#### 2.1.6 `field_extractions`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Field extraction identifier |
| `structured_extraction_id` | UUID | FK → structured_extractions.id ON DELETE CASCADE | Parent extraction |
| `field_name` | VARCHAR(128) | NOT NULL | Field name from schema |
| `raw_value` | TEXT | NULLABLE | Raw extracted value |
| `normalized_value` | TEXT | NULLABLE | Normalized value |
| `source_page` | INTEGER | NULLABLE | Source page number |
| `source_bbox` | JSONB | NULLABLE | Bounding box {x,y,width,height} |
| `source_snippet` | TEXT | NULLABLE | Surrounding text context |
| `extraction_method` | VARCHAR(32) | NOT NULL | 'llm' \| 'deterministic' \| 'hybrid' |
| `provider` | VARCHAR(64) | NOT NULL | Extraction provider |
| `confidence` | FLOAT | NULLABLE, 0-1 | Field confidence |
| `validation_status` | VARCHAR(32) | NOT NULL DEFAULT 'pending' | Validation state |
| `revision` | INTEGER | NOT NULL DEFAULT 1 | Revision counter |
| `corrected_value` | TEXT | NULLABLE | Human correction |
| `corrected_by_user_id` | UUID | FK → users.id ON DELETE SET NULL | Corrector |
| `corrected_at` | TIMESTAMPTZ | NULLABLE | Correction time |
| `correction_note` | TEXT | NULLABLE | Reviewer note |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Creation time |
| `updated_at` | TIMESTAMPTZ | DEFAULT now() | Last update |

**Indexes:**
- `ix_field_extractions_extraction_id` (structured_extraction_id)
- `ix_field_extractions_field_name` (field_name)
- `ix_field_extractions_validation_status` (validation_status)

**Constraints:**
- `fk_field_extractions_extraction` → structured_extractions(id) ON DELETE CASCADE
- `fk_field_extractions_corrector` → users(id) ON DELETE SET NULL
- `ck_field_extractions_validation_status` ∈ {'pending', 'valid', 'warning', 'invalid', 'requires_review'}
- `ck_field_extractions_confidence` ∈ [0, 1]
- `ck_field_extractions_revision_positive` (revision > 0)

---

#### 2.1.6 `validation_findings`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Finding identifier |
| `structured_extraction_id` | UUID | FK → structured_extractions.id ON DELETE CASCADE | Parent extraction |
| `rule_code` | VARCHAR(64) | NOT NULL | Unique rule identifier |
| `severity` | VARCHAR(16) | NOT NULL | info \| warning \| error \| critical |
| `message` | TEXT | NOT NULL | Human-readable explanation |
| `expected` | TEXT | NULLABLE | Expected value |
| `actual` | TEXT | NULLABLE | Actual extracted value |
| `field_references` | JSONB | NULLABLE | Referenced field names |
| `rule_metadata` | JSONB | NULLABLE | Rule-specific context |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Creation time |

**Indexes:**
- `ix_validation_findings_extraction_id` (structured_extraction_id)
- `ix_validation_findings_rule_code` (rule_code)
- `ix_validation_findings_severity` (severity)

**Constraints:**
- `fk_validation_findings_extraction` → structured_extractions(id) ON DELETE CASCADE
- `ck_validation_findings_severity` ∈ {'info', 'warning', 'error', 'critical'}

---

#### 2.1.7 `review_decisions`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Decision identifier |
| `field_extraction_id` | UUID | FK → field_extractions.id ON DELETE CASCADE, NULLABLE | Field target |
| `document_classification_id` | UUID | FK → document_classifications.id ON DELETE CASCADE, NULLABLE | Classification target |
| `action` | VARCHAR(32) | NOT NULL | correct \| confirm \| reject \| mark_unreadable |
| `previous_value` | TEXT | NULLABLE | Value before action |
| `corrected_value` | TEXT | NULLABLE | New value (for corrections) |
| `reviewer_user_id` | UUID | FK → users.id ON DELETE RESTRICT, NOT NULL | Reviewer |
| `note` | TEXT | NULLABLE | Reviewer note |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Decision time |

**Indexes:**
- `ix_review_decisions_field_id` (field_extraction_id)
- `ix_review_decisions_classification_id` (document_classification_id)
- `ix_review_decisions_reviewer` (reviewer_user_id)
- `ix_review_decisions_created_at` (created_at)

**Constraints:**
- `fk_review_decisions_field` → field_extractions(id) ON DELETE CASCADE
- `fk_review_decisions_classification` → document_classifications(id) ON DELETE CASCADE
- `fk_review_decisions_reviewer` → users(id) ON DELETE RESTRICT
- `ck_review_decisions_action` ∈ {'correct', 'confirm', 'reject', 'mark_unreadable'}
- `ck_review_decisions_one_target` (field_id IS NOT NULL) != (classification_id IS NOT NULL)

---

#### 2.1.8 `provider_metadata`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default gen_random_uuid() | Metadata identifier |
| `ocr_attempt_id` | UUID | FK → ocr_attempts.id ON DELETE CASCADE | Parent attempt |
| `provider_name` | VARCHAR(64) | NOT NULL | Provider identifier |
| `model_version` | VARCHAR(64) | NULLABLE | Provider model version |
| `request_id` | VARCHAR(128) | NULLABLE | Provider request ID |
| `latency_ms` | INTEGER | NULLABLE | API latency (ms) |
| `pages_processed` | INTEGER | NULLABLE | Pages processed |
| `cost_estimate` | VARCHAR(32) | NULLABLE | Estimated cost (cents) |
| `cost_currency` | VARCHAR(3) | NULLABLE | ISO 4217 currency |
| `raw_response_ref` | VARCHAR(256) | NULLABLE | Raw response reference |
| `error_info` | JSONB | NULLABLE | Structured error info |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Creation time |

**Indexes:**
- `ix_provider_metadata_attempt_id` (ocr_attempt_id)
- `ix_provider_metadata_provider` (provider_name)

**Constraints:**
- `fk_provider_metadata_attempt` → ocr_attempts(id) ON DELETE CASCADE

---

## 3. Supporting Tables (Existing)

### 3.1 `documents` (Existing)

| Column | Type | Constraints |
|--------|------|-------------|
| `id` | UUID | PK |
| `organization_id` | UUID | FK → organizations.id ON DELETE CASCADE |
| `uploader_user_id` | UUID | FK → users.id ON DELETE RESTRICT |
| `original_filename` | VARCHAR(512) | NOT NULL |
| `storage_key` | VARCHAR(1024) | NOT NULL |
| `storage_bucket` | VARCHAR(255) | NOT NULL |
| `content_type` | VARCHAR(128) | NOT NULL |
| `file_size_bytes` | BIGINT | NOT NULL, ≥0 |
| `checksum_sha256` | CHAR(64) | NOT NULL |
| `category` | VARCHAR(64) | NULLABLE |
| `lifecycle_status` | VARCHAR(32) | NOT NULL DEFAULT 'pending_upload' |
| `security_scan_status` | VARCHAR(24) | NOT NULL DEFAULT 'quarantined' |
| `processing_status` | VARCHAR(32) | NULLABLE |
| `is_deleted` | BOOLEAN | DEFAULT FALSE |
| `deleted_at` | TIMESTAMPTZ | NULLABLE |

**Key Indexes:**
- `ix_documents_organization_id`
- `ix_documents_lifecycle_status`
- `ix_documents_processing_status`
- `ix_documents_organization_storage_key_uniq` (org_id, storage_key) UNIQUE WHERE is_deleted=false
- `ix_documents_org_idempotency_uniq` (org_id, idempotency_key) UNIQUE WHERE idempotency_key IS NOT NULL

---

#### 2.1.2 `organizations` (Existing)

| Column | Type | Constraints |
|--------|------|-------------|
| `id` | UUID | PK |
| `name` | VARCHAR(255) | NOT NULL |
| `slug` | VARCHAR(100) | NOT NULL, UNIQUE |
| `status` | VARCHAR(20) | NOT NULL DEFAULT 'active' |
| `country` | CHAR(2) | NULLABLE (ISO 3166-1) |
| `timezone` | VARCHAR(64) | NULLABLE |
| `default_currency` | CHAR(3) | NULLABLE (ISO 4217) |

---

#### 2.1.3 `users` (Existing)

| Column | Type | Constraints |
|--------|------|-------------|
| `id` | UUID | PK |
| `email` | VARCHAR(254) | NOT NULL |
| `email_lower` | VARCHAR(254) | NOT NULL, INDEX |
| `account_status` | VARCHAR(20) | NOT NULL DEFAULT 'active' |
| `verification_state` | VARCHAR(20) | NOT NULL DEFAULT 'unverified' |
| `is_deleted` | BOOLEAN | DEFAULT FALSE |

---

## 3. Relationships Summary

```
organizations (1) ──< (N) documents
organizations (1) ──< (N) ocr_jobs
organizations (1) ──< (N) structured_extractions
documents (1) ──< (N) ocr_jobs
documents (1) ──< (N) extracted_texts
documents (1) ──< (N) document_classifications
documents (1) ──< (N) structured_extractions
ocr_jobs (1) ──< (N) ocr_attempts
ocr_jobs (1) ──< (N) extracted_texts
ocr_jobs (1) ──< (1) document_classifications
ocr_jobs (1) ──< (1) structured_extractions
structured_extractions (1) ──< (N) field_extractions
structured_extractions (1) ──< (N) validation_findings
field_extractions (1) ──< (N) review_decisions
document_classifications (1) ──< (N) review_decisions
ocr_jobs (1) ──< (N) ocr_attempts
ocr_attempts (1) ──< (1) provider_metadata
```

---

## 4. Enumerations Reference

### 4.1 Job Status (`ocr_jobs.status`)

| Value | Description |
|-------|-------------|
| `queued` | Job created, awaiting worker |
| `preparing` | Eligibility checks, document retrieval |
| `ocr_running` | OCR provider executing |
| `text_ready` | OCR complete, text extracted |
| `classifying` | Document classification in progress |
| `extracting` | Structured extraction in progress |
| `validating` | Deterministic validation running |
| `review_required` | Human review needed |
| `completed` | All stages successful |
| `failed` | Unrecoverable error |
| `cancelled` | User/system cancelled |

### 4.2 Attempt Status (`ocr_attempts.status`)

| Value | Description |
|-------|-------------|
| `pending` | Queued, not started |
| `running` | Provider call in progress |
| `completed` | Provider returned successfully |
| `failed` | Provider error (may retry) |
| `cancelled` | Job cancelled during attempt |

### 4.3 Attempt Stage (`ocr_attempts.stage`)

| Value | Description |
|-------|-------------|
| `preparing` | Eligibility, retrieval |
| `ocr` | Text extraction |
| `classification` | Document type classification |
| `extraction` | Structured field extraction |
| `validation` | Deterministic validation |

### 4.4 Document Lifecycle (`documents.lifecycle_status`)

| Value | Description |
|-------|-------------|
| `pending_upload` | Upload initiated |
| `uploading` | File transfer in progress |
| `uploaded` | Stored, awaiting scan |
| `processing` | TruthOCR processing |
| `ready` | Processing complete |
| `archived` | Archived (read-only) |
| `deleted` | Soft deleted |

### 4.3 Security Scan (`documents.security_scan_status`)

| Value | Description |
|-------|-------------|
| `quarantined` | Awaiting scan |
| `clean` | Scan passed |
| `rejected` | Failed scan |
| `unavailable` | Scan service down |

### 4.4 Processing Status (`documents.processing_status`)

| Value | Description |
|-------|-------------|
| `pending` | Not started |
| `processing` | In progress |
| `completed` | Done |
| `failed` | Failed |
| `review_required` | Human review needed |

### 4.5 Classification Review Status

| Value | Description |
|-------|-------------|
| `unreviewed` | No human interaction |
| `in_review` | Under review |
| `reviewed` | Confirmed/corrected |
| `review_required` | Flagged for review |

### 4.6 Field Validation Status

| Value | Description |
|-------|-------------|
| `pending` | Not yet validated |
| `valid` | Passed validation |
| `warning` | Minor issue |
| `invalid` | Failed validation |
| `requires_review` | Human review needed |

### 4.7 Review Decision Actions

| Action | Description |
|--------|-------------|
| `correct` | Value corrected by human |
| `confirm` | Accepted as correct |
| `reject` | Rejected as incorrect |
| `mark_unreadable` | Field unreadable in source |

### 4.8 Validation Severity

| Level | Meaning |
|-------|---------|
| `info` | Informational, no action needed |
| `warning` | Potential issue, review recommended |
| `error` | Clear error, must fix |
| `critical` | Critical failure, blocks completion |

---

## 4. JSON/JSONB Schemas

### 5.1 `extracted_texts.bbox_data` (JSONB)

```json
{
  "blocks": [
    {
      "block_id": 1,
      "bbox": {"x": 100, "y": 200, "width": 400, "height": 50},
      "text": "Invoice Number: INV-123",
      "confidence": 0.95
    }
  ],
  "page_width": 612,
  "page_height": 792
}
```

### 5.2 `document_classifications.predicted_signals` (JSONB)

```json
{
  "keywords": ["invoice", "total", "subtotal", "tax"],
  "layout_features": ["table_detected", "header_footer"],
  "provider_metadata": {...}
}
```

### 5.3 `structured_extractions.extraction_data` (JSONB)

Per schema definition (e.g., `invoice_v1`)

### 5.4 `structured_extractions.validation_summary` (JSONB)

```json
{
  "error": 0,
  "warning": 1,
  "info": 2,
  "critical": 0
}
```

### 5.5 `field_extractions.source_bbox` (JSONB)

```json
{
  "x": 0.1,
  "y": 0.2,
  "width": 0.3,
  "height": 0.05
}
```

### 5.5 `validation_findings.rule_metadata` (JSONB)

```json
{
  "expected": "108.50",
  "actual": "109.00",
  "field_references": ["subtotal", "tax_amount", "total"]
}
```

### 5.5 `review_decisions.note` (TEXT)

Free-form reviewer notes.

### 5.6 `provider_metadata` (JSONB)

```json
{
  "latency_ms": 1250,
  "pages_processed": 3,
  "cost_estimate": "0.45",
  "cost_currency": "USD",
  "request_id": "req-abc123",
  "error_info": {"code": "RateLimit", "message": "Rate limit exceeded"}
}
```

---

## 7. Migration History

| Migration | Description |
|-----------|-------------|
| 0010_truthocr_domain | Core TruthOCR domain tables (jobs, attempts, texts, classifications) |
| 0011_truthocr_extraction | Extraction tables (extractions, fields, findings, reviews, metadata) |
| 0012_document_review_state | Persist document review assignee, reviewer, completion timestamp and note; extend review status |

---

*Data Model document version 1.0 — development schema reference; live PostgreSQL migration and tenant-integrity validation remain outstanding.*
