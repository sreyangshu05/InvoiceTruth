# EntityLink Architecture

## Overview

EntityLink is the Entity Resolution module (Phase 08) of InvoiceTruth. It resolves business entity identities from TruthOCR extractions and DocumentHub documents, providing a unified supplier/customer directory with match review, duplicate detection, and audit history.

## Architecture Goals

1. **Tenant Isolation** - All entity data is strictly scoped to organization_id
2. **Provenance Preservation** - Every entity attribute traces back to source document/extraction
3. **Human-in-the-Loop** - Automated matching proposes, humans confirm/reject
4. **Reversibility** - Merges/splits are auditable and reversible
5. **Extensibility** - Pluggable matching providers, downstream event hooks

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      DocumentHub                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │  Documents  │  │  Upload UI  │  │  Library UI │             │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘             │
└─────────┼────────────────┼────────────────┼────────────────────┘
          │                │                │
          ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      TruthOCR (Phase 07)                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │   OCR       │  │Classification│  │ Extraction  │             │
│  │  Pipeline   │  │   Engine    │  │   Engine    │             │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘             │
└─────────┼────────────────┼────────────────┼────────────────────┘
          │                │                │
          ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      EntityLink (Phase 08)                        │
│                                                                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │  Ingestion   │  │  Matching    │  │   Review     │           │
│  │  Pipeline    │  │   Engine     │  │   Workspace  │           │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘           │
│         │                 │                 │                    │
│         ▼                 ▼                 ▼                    │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │              Entity Resolution Domain                        │ │
│  │  • Entities  • Roles  • Aliases  • Identifiers  • Addresses │ │
│  │  • Contacts  • Relationships  • Match Candidates/Decisions  │ │
│  │  • Merge/Split History  • Audit Events                       │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Downstream Modules (Future)                   │
│  PurchaseVerify  │  DeliveryProof  │  PayMatch  │  Reconciliation │
└─────────────────────────────────────────────────────────────────┘
```

## Core Components

### 1. Domain Layer (`invoicetruth.entitylink.domain`)
- **Models**: Entity, EntityRole, EntityAlias, EntityIdentifier, EntityAddress, EntityContact, EntityRelationship, IdentityCandidate, MatchCandidate, MatchDecision, MergeHistory, SplitHistory, EntityAuditEvent
- **Errors**: Domain-specific exceptions (EntityNotEligibleError, JobAlreadyExistsError, etc.)

### 2. Pipeline Layer (`invoicetruth.entitylink.pipeline`)
- **Eligibility**: Document validation, permissions, idempotency checks
- **Preparation**: Job creation, stage enqueuing
- **Ingestion**: TruthOCR extraction → IdentityCandidate creation
- **Normalization**: Deterministic name/address/phone/email/tax ID normalization
- **Alias Management**: Trading names with confirmation workflow
- **Identifier Management**: Tax IDs with format validation per jurisdiction
- **Address/Contact Management**: Structured addresses with verification

### 3. Matching Layer (`invoicetruth.entitylink.matching`)
- **Candidate Generation**: Tenant-scoped efficient candidate generation
- **Exact Matching**: Validated tax IDs, registration numbers
- **Name Matching**: Token Jaccard, Levenshtein, Jaro-Winkler, abbreviations
- **Address/Contact Matching**: Component-level similarity
- **Composite Matching**: Weighted signal combination with explainable categories
- **Confidence Calibration**: Configurable thresholds, conflict handling
- **Explanation**: Full evidence provenance for human review

### 4. Pipeline Stages (`invoicetruth.entitylink.pipeline.stages`)
- **Preparing**: Eligibility check, job creation
- **Ingestion**: TruthOCR extraction → IdentityCandidate creation
- **Normalization**: Deterministic field normalization
- **Matching**: Candidate generation → composite scoring
- **Review**: Human confirmation/rejection of matches
- **Validation**: Deterministic validation rules

### 5. API Layer (`invoicetruth.entitylink.api`)
- **Entity CRUD**: Create, read, update, search entities
- **Alias/Identifier/Address/Contact Management**: Full CRUD with verification
- **Matching API**: Candidate matching, explanation, decision recording
- **Search**: Multi-field entity search
- **Relationships**: Entity relationship management
- **Merge/Split**: Controlled merge/split with audit
- **Audit**: Entity audit history

### 6. Integration (`invoicetruth.entitylink.integration`)
- **DocumentHub Integration**: OCR trigger, status polling, extraction retrieval
- **Downstream Events**: Outbox pattern for downstream modules

### 7. Review (`invoicetruth.entitylink.review`)
- **Classification Review**: Correct/confirm/reject document types
- **Field Review**: Correct/confirm/reject/unreadable field values
- **Document Review**: Assign/complete document-level review
- **Reprocessing**: Trigger reprocessing after corrections

### 8. Audit (`invoicetruth.entitylink.audit`)
- **Audit Service**: Record/query entity audit events

### 8. Security (`invoicetruth.entitylink.security`)
- **Hardening**: Cross-tenant validation, artifact access, safe logging, prompt injection resistance, resource limits, document safety

## Data Flow

### Ingestion Flow
```
Document Upload → TruthOCR Processing → StructuredExtraction
                                    ↓
                            Ingest Identity Candidates
                                    ↓
                            Normalize (name/address/phone/email/tax_id)
                                    ↓
                            Generate Match Candidates
                                    ↓
                            Composite Match Scoring
                                    ↓
                            Human Review (if needed)
                                    ↓
                            Confirmed Match → Entity Creation/Linking
```

### Matching Flow
```
Identity Candidate → Candidate Generation (exact ID, name prefix, address, contact)
                         ↓
            Exact Identifier Match (tax ID, registration, external ID)
                         ↓
            Name Similarity (token Jaccard, Jaro-Winkler, abbreviations)
                         ↓
            Address/Contact Similarity (components, shared building detection)
                         ↓
            Composite Score (weighted: 40% ID, 25% name, 20% address, 15% contact)
                         ↓
            Category: HIGH/MEDIUM/LOW/CONFLICTING/NO_MATCH
                         ↓
            Action: AUTO_MATCH / REVIEW / REJECT / CREATE_NEW
```

## Security Model

1. **Tenant Isolation**: All tables have `organization_id` FK with RLS policies (migration 0018)
2. **Capability-Based Authorization**: `document.ocr`, `extraction.correct`, `document.read`, `document.manage`
3. **Cross-Tenant Validation**: All entity/artifact access validated against organization_id
4. **Audit Trail**: Immutable events for all entity operations
5. **Input Sanitization**: Prompt injection resistance, safe logging, data masking

## Integration Points

### DocumentHub
- `trigger_ocr_from_documenthub()` - Start OCR from DocumentHub UI
- `get_ocr_status_for_documenthub()` - Poll status for UI
- `get_extraction_for_documenthub()` - Retrieve extraction results
- `get_classification_for_documenthub()` - Get classification for UI

### TruthOCR
- Consumes `StructuredExtraction` → creates `IdentityCandidate`
- Uses `DocumentClassification` for role-aware extraction
- Field-level provenance from `FieldExtraction`

### Downstream (Future)
- **EvidenceVault**: Provenance storage
- **WorkflowFlow**: Review workflows
- **EntityLink**: Entity resolution
- **PurchaseVerify**: PO matching
- **DeliveryProof**: Delivery verification
- **PayMatch**: Payment matching

## Configuration

### Environment Variables
```bash
# EntityLink specific
INVOICETRUTH_ENTITYLINK_MATCHING_WEIGHTS='{"identifier":0.4,"name":0.25,"address":0.2,"contact":0.15}'
INVOICETRUTH_ENTITYLINK_THRESHOLDS='{"high":0.85,"medium":0.65,"low":0.4}'

# Matching provider selection
INVOICETRUTH_OCR_CLASSIFICATION_PROVIDER=rule_based
INVOICETRUTH_OCR_EXTRACTION_PROVIDER=rule_based
```

### Matching Thresholds (Configurable)
```python
DEFAULT_THRESHOLDS = {
    "high_confidence": 0.85,    # auto_match
    "medium_confidence": 0.65,  # review
    "low_confidence": 0.40,     # review/create_new
    "weights": {
        "identifier": 0.40,
        "name": 0.25,
        "address": 0.20,
        "contact": 0.15
    }
}
```

## Database Schema

Migration `0018_entitylink` creates 14 tables:
- `entities` - Master entity records
- `entity_roles` - Supplier/customer role assignments
- `entity_aliases` - Trading names, former names
- `entity_identifiers` - Tax IDs, registration numbers
- `entity_addresses` - Billing, shipping, registered addresses
- `entity_contacts` - Phone, email, fax, website, contact persons
- `entity_relationships` - Supplier/customer, parent/subsidiary
- `identity_candidates` - Extracted candidates from TruthOCR
- `match_candidates` - Proposed matches with scores
- `match_decisions` - Human review decisions
- `entity_relationships` - Explicit business relationships
- `merge_history` - Auditable merges
- `split_history` - Entity split recovery
- `entity_audit_events` - Immutable audit trail
- `entitylink_jobs` - Orchestration jobs

All tables have RLS policies via migration 0018 using `app.tenant_id` session variable.

## API Endpoints

### Entity Management
- `POST /api/v1/entitylink/entities` - Create entity
- `GET /api/v1/entitylink/entities` - List entities
- `GET /api/v1/entitylink/entities/{id}` - Get entity
- `PATCH /api/v1/entitylink/entities/{id}` - Update entity
- `POST /api/v1/entitylink/entities/search` - Search entities

### Alias/Identifier/Address/Contact Management
- `POST /api/v1/entitylink/entities/{id}/aliases` - Add aliases
- `POST /api/v1/entitylink/aliases/{id}/confirm` - Confirm alias
- `POST /api/v1/entitylink/aliases/{id}/reject` - Reject alias
- `POST /api/v1/entitylink/entities/{id}/identifiers` - Add identifiers
- `POST /api/v1/entitylink/identifiers/{id}/verify` - Verify identifier
- `POST /api/v1/entitylink/entities/{id}/addresses` - Add addresses
- `POST /api/v1/entitylink/entities/{id}/contacts` - Add contacts
- `POST /api/v1/addresses/{id}/verify` - Verify address
- `POST /api/v1/contacts/{id}/verify` - Verify contact

### Matching & Review
- `POST /api/v1/entitylink/candidates/{id}/match` - Run matching
- `POST /api/v1/entitylink/candidates/{id}/explain` - Get match explanation
- `POST /api/v1/entitylink/match-decisions` - Record match decision
- `POST /api/v1/entitylink/match-decisions/{id}/confirm` - Confirm match
- `POST /api/v1/entitylink/match-decisions/{id}/reject` - Reject match

### DocumentHub Integration
- `POST /api/v1/entitylink/documents/{id}/process` - Trigger OCR from DocumentHub

### Entity Relationships
- `POST /api/v1/entitylink/entities/{id}/relationships` - Add relationship

### Merge/Split
- `POST /api/v1/entitylink/entities/merge` - Merge entities
- `POST /api/v1/entitylink/entities/split` - Split entity

### Audit
- `GET /api/v1/entitylink/entities/{id}/audit` - Get audit history

## Deployment Considerations

1. **Database**: Run migration 0018_entitylink
2. **Providers**: Configure matching providers (rule_based, tesseract, pdf_text)
3. **Storage**: MinIO/S3 for document storage
4. **Queue**: PostgreSQL-based job queue for async processing
4. **Search**: PostgreSQL full-text search for entity search
5. **Monitoring**: Metrics endpoint for matching quality, queue depth, processing latency

## Testing

Run all tests:
```bash
backend\.venv\Scripts\python -m pytest backend/tests/ -k "entitylink" -v
```

Run specific test suites:
```bash
# Matching engine tests
backend\.venv\Scripts\python -m pytest backend/tests/test_truthocr_e2e.py -v

# API tests
backend\.venv\Scripts\python -m pytest backend/tests/test_entitylink_api.py -v

# Pipeline tests
backend\.venv\Scripts\python -m pytest backend/tests/test_entitylink_pipeline.py -v
```