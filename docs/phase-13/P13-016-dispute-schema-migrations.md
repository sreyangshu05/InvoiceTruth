# P13-016 — Dispute & Exception Schema & Migrations

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-016  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Migration Assessment

InvoiceTruth foundation layer supports:

- Alembic migrations through `0034` (from Phase 19 billing)
- Decimal-safe monetary fields (`Numeric(19,4)`)
- Timezone-aware timestamps (`DateTime(timezone=True)`)
- ISO 4217 currency codes (`String(3)`)
- Tenant isolation (`organization_id` FK on all tables)
- `metadata` renamed to `meta_data` (SQLAlchemy reserve)

**Gap:** No dispute migration files exist. Phase 13-016 must define all database schema changes for the dispute management system.

---

## 2. Migration Plan Overview

| Migration | Tables Created/Modified | Description |
|-----------|------------------------|-------------|
| `0053_dispute_cases.py` | dispute_cases | Dispute case records |
| `0054_dispute_exceptions.py` | dispute_exceptions | Exception records |
| `0055_dispute_investigations.py` | dispute_investigations | Investigation records |
| `0056_dispute_resolutions.py` | dispute_resolutions | Resolution records |
| `0057_dispute_escalations.py` | dispute_escalations | Escalation records |
| `0058_dispute_evidence.py` | dispute_evidence | Evidence documents |
| `0059_dispute_communications.py` | dispute_communications | Communication logs |
| `0060_dispute_sla.py` | dispute_sla_configs | SLA configuration |
| `0061_dispute_communication_templates.py` | dispute_communication_templates | Communication templates |
| `0062_dispute_approvals.py` | dispute_approvals | Approval records |
| `0063_dispute_approval_rules.py` | dispute_approval_rules | Approval rule configuration |
| `0064_dispute_reporting.py` | dispute_report_snapshots, dispute_report_schedules | Reporting tables |
| `0065_dispute_security.py` | dispute_security_events | Security event tables |

---

## 3. Core Entity Schemas

### 3.1 Dispute Cases

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, not nullable |
| `case_number` | String(100) | Unique per organization |
| `title` | String(255) | Not nullable |
| `description` | Text | Not nullable |
| `dispute_type` | String(50) | Not nullable |
| `status` | String(20) | Default open |
| `priority` | String(20) | Not nullable |
| `severity` | String(20) | Not nullable |
| `customer_id` | UUID | FK to users.id |
| `related_match_id` | UUID | FK to reconciliation_matches.id |
| `related_invoice_id` | UUID | FK to invoices.id |
| `related_payment_id` | UUID | FK to payment_attempts.id |
| `disputed_amount` | Numeric(19,4) | >= 0 |
| `currency` | String(3) | ISO 4217 |
| `resolved_amount` | Numeric(19,4) | >= 0 |
| `resolution_type` | String(50) | — |
| `resolution_reason` | String(500) | — |
| `resolved_by` | UUID | FK to users.id |
| `resolved_at` | DateTime(timezone=True) | — |
| `due_date` | DateTime(timezone=True) | SLA due date |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 3.2 Dispute Exceptions

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `exception_type` | String(50) | Not nullable |
| `severity` | String(20) | Not nullable |
| `source_document_id` | UUID | Reference to source document |
| `related_match_id` | UUID | FK to reconciliation_matches.id |
| `description` | Text | Not nullable |
| `status` | String(20) | Default open |
| `detected_at` | DateTime(timezone=True) | Default now |
| `detected_by` | String(50) | system, user, audit |
| `resolved_at` | DateTime(timezone=True) | — |
| `resolution` | String(500) | — |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.3 Dispute Investigations

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `investigator_id` | UUID | FK to users.id |
| `investigation_notes` | Text | Investigation notes |
| `evidence_reviewed` | JSONB | List of evidence reviewed |
| `findings` | Text | Investigation findings |
| `recommendation` | String(500) | Recommended resolution |
| `started_at` | DateTime(timezone=True) | Default now |
| `completed_at` | DateTime(timezone=True) | — |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.4 Dispute Resolutions

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `resolution_type` | String(50) | Not nullable |
| `resolution_amount` | Numeric(19,4) | >= 0 |
| `currency` | String(3) | ISO 4217 |
| `resolution_notes` | Text | Resolution notes |
| `approved_by` | UUID | FK to users.id |
| `approved_at` | DateTime(timezone=True) | — |
| `implemented_at` | DateTime(timezone=True) | — |
| `implementation_notes` | Text | Implementation notes |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.5 Dispute Escalations

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `escalation_level` | Integer | Not nullable |
| `escalated_to` | UUID | FK to users.id |
| `escalation_reason` | String(500) | Not nullable |
| `escalated_at` | DateTime(timezone=True) | Default now |
| `resolved_at` | DateTime(timezone=True) | — |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.6 Dispute Evidence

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

### 3.7 Dispute Communications

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `communication_type` | String(50) | Not nullable |
| `direction` | String(20) | Not nullable |
| `subject` | String(255) | Communication subject |
| `content` | Text | Communication content |
| `sent_by` | UUID | FK to users.id |
| `sent_to` | String(255) | Recipient |
| `sent_at` | DateTime(timezone=True) | Default now |
| `delivery_status` | String(50) | sent, delivered, read, failed |
| `template_id` | UUID | Reference to template |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.8 Dispute SLA Configs

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `dispute_type` | String(50) | Type of dispute |
| `priority` | String(20) | Priority level |
| `sla_hours` | Integer | SLA resolution time in hours |
| `escalation_hours` | Integer | Escalation time in hours |
| `warning_hours` | Integer | Warning time before SLA breach |
| `is_active` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 3.9 Dispute Communication Templates

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `template_name` | String(255) | Not nullable |
| `template_type` | String(50) | Not nullable |
| `channel` | String(20) | email, sms, letter |
| `subject_template` | String(255) | Subject line template |
| `body_template` | Text | Body template with variables |
| `is_active` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 3.10 Dispute Approvals

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `resolution_id` | UUID | FK to dispute_resolutions.id |
| `approver_id` | UUID | FK to users.id |
| `approval_level` | Integer | Not nullable |
| `status` | String(20) | pending, approved, rejected, revision_needed, escalated |
| `approval_notes` | Text | Approver notes |
| `requested_at` | DateTime(timezone=True) | Default now |
| `responded_at` | DateTime(timezone=True) | Response timestamp |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.11 Dispute Approval Rules

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `dispute_type` | String(50) | Type of dispute |
| `min_amount` | Numeric(19,4) | Minimum amount |
| `max_amount` | Numeric(19,4) | Maximum amount |
| `approver_role` | String(50) | Required approver role |
| `is_active` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 3.12 Dispute Reporting

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `report_type` | String(50) | kpi, trend, resolution, vendor, sla |
| `period_start` | DateTime(timezone=True) | Period start |
| `period_end` | DateTime(timezone=True) | Period end |
| `report_data` | JSONB | Computed report data |
| `generated_at` | DateTime(timezone=True) | Default now |
| `generated_by` | UUID | FK to users.id |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.13 Dispute Security Events

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `event_type` | String(50) | unauthorized_access, override_attempt, etc. |
| `user_id` | UUID | FK to users.id |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `description` | String(500) | Event description |
| `severity` | String(20) | low, medium, high, critical |
| `ip_address` | String(45) | Client IP address |
| `timestamp` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |

---

## 4. Indexes / Constraints

| Table | Index | Description |
|-------|-------|-------------|
| `dispute_cases` | `(organization_id, case_number)` | Unique case number per org |
| `dispute_cases` | `(organization_id, status)` | Status queries |
| `dispute_cases` | `priority` | Priority queries |
| `dispute_cases` | `severity` | Severity queries |
| `dispute_cases` | `due_date` | SLA queries |
| `dispute_exceptions` | `(organization_id, status)` | Status queries |
| `dispute_exceptions` | `exception_type` | Type queries |
| `dispute_exceptions` | `severity` | Severity queries |
| `dispute_investigations` | `dispute_case_id` | Case lookups |
| `dispute_investigations` | `investigator_id` | Investigator queries |
| `dispute_resolutions` | `dispute_case_id` | Case lookups |
| `dispute_resolutions` | `resolution_type` | Type queries |
| `dispute_escalations` | `dispute_case_id` | Case lookups |
| `dispute_escalations` | `escalation_level` | Level queries |
| `dispute_evidence` | `dispute_case_id` | Case lookups |
| `dispute_evidence` | `evidence_type` | Type queries |
| `dispute_communications` | `dispute_case_id` | Case lookups |
| `dispute_communications` | `communication_type` | Type queries |
| `dispute_communications` | `direction` | Direction queries |
| `dispute_sla_configs` | `(organization_id, dispute_type, priority)` | Config queries |
| `dispute_approvals` | `dispute_case_id` | Case lookups |
| `dispute_approvals` | `approver_id` | Approver queries |
| `dispute_approvals` | `status` | Status queries |
| `dispute_report_snapshots` | `(organization_id, report_type, period_start)` | Report queries |
| `dispute_security_events` | `(organization_id, severity, timestamp)` | Security queries |

All tables: Foreign key `organization_id` → `organizations.id`

---

## 5. Downgrade Paths

Each migration includes a `downgrade()` function that drops indexes and tables in reverse dependency order.

**Rule:** All migrations must have tested downgrade paths.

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
| P13-009 | Evidence management | Evidence management implemented |
| P13-010 | Communication management | Communication implemented |
| P13-011 | Approval workflow | Approval workflow implemented |
| P13-012 | Dispute reporting | Reports generated |
| P13-013 | Dispute security | Security hardened |
| P13-014 | Dispute testing | Full test suite |
| P13-015 | Dispute API | APIs documented |
| **P13-016** | Database schema & migrations | All migrations created; parse cleanly; apply without errors |
| P13-017 | Multi-tenant | Tenant isolation verified |
| P13-018 | Performance | Performance optimized |
| P13-019 | Integration | Integration with reconciliation verified |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)`
2. All currency codes must be ISO 4217 (`String(3)` with check constraint)
3. All timestamps must be `DateTime(timezone=True)`
4. `metadata` renamed to `meta_data` (SQLAlchemy reserve)
5. Tenant isolation on all dispute tables (`organization_id` FK)
6. All migrations must parse cleanly
7. All migrations must have downgrade paths
8. Reconciliation and PayMatch dispute records must never be conflated

---

## 9. Immediate Next Steps

1. Review migration plan with database team
2. Create migration files in correct order
3. Test `alembic upgrade head` applies cleanly
4. Test `alembic downgrade base` works
5. Add migration tests to CI/CD
6. Obtain sign-off on schema design