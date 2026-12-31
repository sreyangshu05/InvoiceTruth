# P13-002 — Dispute & Exception Domain Model

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-002  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Domain Model Assessment

InvoiceTruth foundation layer supports:

- Organization model (tenant entity)
- Auth/authorization for dispute capabilities
- Reconciliation engine models (from Phase 12)
- Audit logging for all changes

**Gap:** No dispute & exception domain models exist. Phase 13-002 must define them.

---

## 2. Dispute Case Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `case_number` | String(100) | Unique per organization |
| `title` | String(255) | Dispute title |
| `description` | Text | Dispute description |
| `dispute_type` | String(50) | invoice, payment, credit_note, refund, duplicate, amount |
| `status` | String(20) | open, investigating, resolved, rejected, closed |
| `priority` | String(20) | low, medium, high, critical |
| `severity` | String(20) | low, medium, high, critical |
| `customer_id` | UUID | FK to users.id (customer raising dispute) |
| `related_match_id` | UUID | FK to reconciliation_matches.id |
| `related_invoice_id` | UUID | FK to invoices.id |
| `related_payment_id` | UUID | FK to payment_attempts.id |
| `disputed_amount` | Numeric(19,4) | Amount in dispute |
| `currency` | String(3) | ISO 4217 |
| `resolved_amount` | Numeric(19,4) | Resolved amount |
| `resolution_type` | String(50) | credit, refund, adjustment, explanation, rejection |
| `resolution_reason` | String(500) | Reason for resolution |
| `resolved_by` | UUID | FK to users.id |
| `resolved_at` | DateTime(timezone=True) | Resolution timestamp |
| `due_date` | DateTime(timezone=True) | SLA due date |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 3. Exception Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `exception_type` | String(50) | amount_mismatch, missing_delivery, duplicate, price_mismatch, etc. |
| `severity` | String(20) | low, medium, high, critical |
| `source_document_id` | UUID | Reference to source document |
| `related_match_id` | UUID | FK to reconciliation_matches.id |
| `description` | Text | Exception description |
| `status` | String(20) | open, investigating, resolved, dismissed |
| `detected_at` | DateTime(timezone=True) | Detection timestamp |
| `detected_by` | String(50) | system, user, audit |
| `resolved_at` | DateTime(timezone=True) | Resolution timestamp |
| `resolution` | String(500) | Resolution notes |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 4. Investigation Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `investigator_id` | UUID | FK to users.id |
| `investigation_notes` | Text | Investigation notes |
| `evidence_reviewed` | JSONB | List of evidence reviewed |
| `findings` | Text | Investigation findings |
| `started_at` | DateTime(timezone=True) | Default now |
| `completed_at` | DateTime(timezone=True) | Completion timestamp |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 5. Resolution Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `resolution_type` | String(50) | credit, refund, adjustment, explanation, rejection |
| `resolution_amount` | Numeric(19,4) | Resolution amount |
| `currency` | String(3) | ISO 4217 |
| `resolution_notes` | Text | Resolution notes |
| `approved_by` | UUID | FK to users.id |
| `approved_at` | DateTime(timezone=True) | Approval timestamp |
| `implemented_at` | DateTime(timezone=True) | Implementation timestamp |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 6. Escalation Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `escalation_level` | Integer | 1, 2, 3, etc. |
| `escalated_to` | UUID | FK to users.id |
| `escalation_reason` | String(500) | Reason for escalation |
| `escalated_at` | DateTime(timezone=True) | Default now |
| `resolved_at` | DateTime(timezone=True) | Resolution timestamp |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 7. Evidence Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `evidence_type` | String(50) | document, email, screenshot, other |
| `file_url` | String(500) | Object storage URL |
| `description` | String(500) | Evidence description |
| `uploaded_by` | UUID | FK to users.id |
| `uploaded_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 8. Communication Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `communication_type` | String(50) | email, phone, chat, letter |
| `direction` | String(20) | inbound, outbound |
| `subject` | String(255) | Communication subject |
| `content` | Text | Communication content |
| `sent_by` | UUID | FK to users.id |
| `sent_to` | String(255) | Recipient |
| `sent_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 9. SLA Configuration Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `dispute_type` | String(50) | Type of dispute |
| `priority` | String(20) | Priority level |
| `sla_hours` | Integer | SLA in hours |
| `escalation_hours` | Integer | Escalation in hours |
| `is_active` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 10. Database Implementation Plan

### 10.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_cases` | Dispute case records |
| `dispute_exceptions` | Exception records |
| `dispute_investigations` | Investigation records |
| `dispute_resolutions` | Resolution records |
| `dispute_escalations` | Escalation records |
| `dispute_evidence` | Evidence documents |
| `dispute_communications` | Communication logs |
| `dispute_sla_configs` | SLA configuration |

### 10.2 Indexes / Constraints

- Unique constraint on `case_number` per organization
- Index on `(organization_id, status)` for case queries
- Index on `priority` for priority-based queries
- Index on `severity` for severity-based queries
- Index on `due_date` for SLA queries
- Index on `dispute_type` for type-based queries
- Foreign keys with RESTRICT/CASCADE
- Check constraints on priority, severity, status enums

---

## 11. API Implementation Plan

### 11.1 Endpoint Groups

- `GET/POST /api/v1/disputes/cases` — Dispute case CRUD
- `GET/PUT/DELETE /api/v1/disputes/cases/{id}` — Dispute case detail
- `GET/POST /api/v1/disputes/exceptions` — Exception management
- `GET/POST /api/v1/disputes/investigations` — Investigation management
- `GET/POST /api/v1/disputes/resolutions` — Resolution management
- `GET/POST /api/v1/disputes/escalations` — Escalation management
- `GET/POST /api/v1/disputes/evidence` — Evidence management
- `GET/POST /api/v1/disputes/communications` — Communication logs
- `GET/POST /api/v1/disputes/sla-configs` — SLA configuration
- `GET /api/v1/disputes/reports` — Dispute reports

### 11.2 Authorization

All endpoints require authenticated session + organization context + relevant capability (`dispute.read`, `dispute.manage`, `dispute.adjust`, `dispute.approve`).

---

## 12. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P13-001 | Blueprint | Blueprint documented |
| **P13-002** | Domain model | Domain models defined; schema planned |
| P13-003 | Exception detection | Exception detection implemented |
| P13-004 | Dispute creation | Dispute creation implemented |
| P13-005 | Investigation workflow | Investigation workflow implemented |
| P13-006 | Resolution management | Resolution implemented |
| P13-007 | Escalation management | Escalation implemented |
| P13-008 | SLA tracking | SLA tracking implemented |
| P13-009 | Evidence management | Evidence management implemented |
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

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)`
2. All currency codes must be ISO 4217 (String(3))
3. Tenant isolation on all dispute tables (`organization_id` FK)
4. Reconciliation and PayMatch dispute records must never be conflated
5. All monetary fields use `Numeric(19,4)`
6. Timestamps are `DateTime(timezone=True)`
7. `metadata` renamed to `meta_data` (SQLAlchemy reserve)

---

## 9. Immediate Next Steps

1. Review domain model definitions with stakeholders
2. Implement database migrations for new tables
3. Create ORM models for dispute entities
4. Add SLA configuration management
5. Implement basic CRUD APIs for all entities
6. Obtain design sign-off on domain model