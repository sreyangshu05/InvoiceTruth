# P13-009 — Dispute Evidence Management

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-009  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Current Evidence Management Assessment

InvoiceTruth foundation layer supports:

- Document storage (from DocumentHub)
- File upload infrastructure
- Object storage configuration
- Audit logging for all changes

**Gap:** No dispute-specific evidence management system exists. Phase 13-009 must define evidence collection, storage, and retrieval for dispute cases.

---

## 2. Evidence Management Overview

Evidence management allows investigators to collect, store, and retrieve supporting documents and communications related to dispute cases.

---

## 3. Evidence Types

| Type | Description | File Types |
|------|-------------|------------|
| Invoice copy | Original invoice document | PDF, Image |
| Delivery proof | Delivery challan/proof | PDF, Image |
| Bank statement | Bank transaction record | PDF, CSV, OFX |
| Payment record | Payment transaction record | PDF, Image |
| Email correspondence | Email thread with customer/vendor | EML, PDF, Screenshot |
| Screenshot | Screen capture of issue | PNG, JPG |
| Contract | Relevant contract document | PDF, DOC |
| Other | Any other supporting evidence | Any |

---

## 4. Evidence Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `evidence_type` | String(50) | Not nullable |
| `file_url` | String(500) | Object storage URL |
| `file_name` | String(255) | Original file name |
| `file_size` | Integer | File size in bytes |
| `file_type` | String(50) | MIME type |
| `description` | String(500) | Evidence description |
| `uploaded_by` | UUID | FK to users.id |
| `uploaded_at` | DateTime(timezone=True) | Default now |
| `is_verified` | Boolean | Default false |
| `verified_by` | UUID | FK to users.id |
| `verified_at` | DateTime(timezone=True) | — |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 5. Evidence Upload Flow

```
1. Investigator identifies need for evidence
2. Upload evidence file via dispute case page
3. System validates file type and size
4. System stores file in object storage
5. System creates evidence record
6. System notifies case stakeholders
7. Evidence available for review
```

---

## 6. File Upload Constraints

| Constraint | Value |
|------------|-------|
| Max file size | 25 MB per file |
| Allowed types | PDF, JPG, PNG, PNG, EML, DOC, DOCX, CSV, OFX |
| Max files per case | 50 |
| Total storage per case | 500 MB |

**Rule:** All upload constraints are configurable per organization — never hardcoded.

---

## 7. Evidence Verification

| Step | Description | Responsible |
|------|-------------|-------------|
| Upload | Investigator uploads evidence | Investigator |
| Review | Reviewer checks evidence quality | Reviewer |
| Verify | Mark evidence as verified | Reviewer |
| Reject | Mark evidence as rejected | Reviewer |
| Request more | Request additional evidence | Investigator |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_evidence` | Evidence documents |

### 8.2 Indexes / Constraints

- Index on `dispute_case_id` for case lookups
- Index on `evidence_type` for type-based queries
- Index on `uploaded_by` for uploader queries
- Index on `is_verified` for verification queries
- Index on `uploaded_at` for time-based queries
- Foreign key: `dispute_case_id` → `dispute_cases.id`
- Foreign key: `uploaded_by` → `users.id`
- Foreign key: `verified_by` → `users.id`
- Check constraint on file_size (> 0)

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET/POST /api/v1/disputes/evidence` — Evidence CRUD
- `GET/PUT/DELETE /api/v1/disputes/evidence/{id}` — Evidence detail
- `POST /api/v1/disputes/evidence/{id}/verify` — Verify evidence
- `POST /api/v1/disputes/evidence/{id}/reject` — Reject evidence
- `GET /api/v1/disputes/evidence/by-case/{case_id}` — Evidence by case
- `GET /api/v1/disputes/evidence/by-type/{type}` — Evidence by type
- `GET /api/v1/disputes/evidence/{id}/download` — Download evidence file
- `POST /api/v1/disputes/evidence/{id}/download-url` — Get signed download URL

### 10.2 Authorization

All endpoints require authenticated session + organization context + `dispute.read` or `dispute.manage` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P13-001 | Blueprint | Blueprint documented |
| P13-002 | Domain model | Domain models defined |
| P13-003 | Exception detection | Exception detection implemented |
| P13-004 | Dispute creation | Dispute creation implemented |
| P13-005 | Investigation workflow | Investigation workflow implemented |
| P13-006 | Resolution management | Resolution implemented |
| P13-007 | Escalation management | Escalation implemented |
| P13-008 | SLA tracking | SLA tracking implemented |
| **P13-009** | Evidence management | Evidence management implemented |
| P13-010 | Communication management | Communication implemented |
| P13-011 | Approval workflow | Approval workflow implemented |
| P13-012 | Dispute reporting | Reports generated |
| P13-013 | Dispute security | Security hardened |
| P13-014 | Dispute testing | Full test suite |
| P13-015 | Dispute API | APIs documented |
| P13-016 | Dispute schema | Schema migrated |
| P13-017 | Multi-tenant | Tenant isolation verified |
| P13-018 | Performance | Performance optimized |
| P13-019 | Integration | Integration with reconciliation verified |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. Evidence files stored securely in object storage with encryption
3. Evidence access requires appropriate dispute permissions
4. Reconciliation and PayMatch evidence records must never be conflated
5. All evidence actions must be auditable with actor, timestamp
6. Tenant isolation on all evidence queries
7. File size and type constraints enforced server-side

---

## 9. Immediate Next Steps

1. Review evidence types with stakeholders
2. Implement evidence CRUD
3. Add file upload with validation
4. Create evidence verification workflow
5. Implement signed download URLs
6. Add evidence notification system
7. Obtain sign-off on evidence management design