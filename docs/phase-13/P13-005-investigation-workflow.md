# P13-005 — Dispute Investigation Workflow

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-005  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Current Investigation Assessment

InvoiceTruth foundation layer supports:

- Dispute case creation (from P13-004)
- Exception detection (from P13-003)
- Evidence management infrastructure
- Audit logging for all changes

**Gap:** No dispute investigation workflow exists. Phase 13-005 must define the investigation process.

---

## 2. Investigation Workflow Overview

The investigation workflow guides investigators through reviewing dispute evidence, gathering additional information, and making findings.

---

## 3. Investigation States

| State | Description | Transition |
|-------|-------------|------------|
| `assigned` | Investigation assigned to investigator | → `in_progress` |
| `in_progress` | Investigator actively investigating | → `completed` or `blocked` |
| `blocked` | Investigation blocked (missing info) | → `in_progress` or `escalated` |
| `completed` | Investigation finished | → `resolution_pending` |
| `escalated` | Investigation escalated to higher authority | → `completed` or `resolved` |

---

## 4. Investigation Steps

| Step | Description | Required |
|------|-------------|----------|
| 1. Review dispute case | Review case details, amount, parties | Yes |
| 2. Review related documents | PO, invoice, delivery, bank records | Yes |
| 3. Review exception details | Exception type, severity, detection reason | Yes |
| 4. Collect evidence | Gather supporting documents | Yes |
| 5. Interview parties | Contact customer, vendor, internal staff | If needed |
| 6. Document findings | Record investigation findings | Yes |
| 7. Recommend resolution | Recommend resolution type and amount | Yes |
| 8. Submit for review | Submit investigation for approval | Yes |

---

## 5. Investigation Record Model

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
| `completed_at` | DateTime(timezone=True) | Completion timestamp |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 6. Evidence Collection

| Evidence Type | Description | Source |
|--------------|-------------|--------|
| Invoice copy | Original invoice document | DocumentHub |
| Delivery proof | Delivery challan/proof | DocumentHub |
| Bank statement | Bank transaction record | Bank integration |
| Payment record | Payment transaction record | Payment service |
| Email correspondence | Email thread with customer/vendor | Communication log |
| Screenshot | Screen capture of issue | User upload |
| Other | Any other supporting evidence | User upload |

---

## 7. Investigation Timeline

| Milestone | Target Time | Description |
|-----------|-------------|-------------|
| Investigation started | Within 4 hours of assignment | Investigator begins review |
| Evidence collected | Within 24 hours | All relevant evidence gathered |
| Findings documented | Within 48 hours | Findings recorded |
| Recommendation submitted | Within 72 hours | Recommendation submitted |
| Investigation completed | Within 5 business days | Investigation closed |

**Rule:** All timeline targets are configurable per organization — never hardcoded.

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_investigations` | Investigation records |

### 8.2 Indexes / Constraints

- Index on `dispute_case_id` for case lookups
- Index on `investigator_id` for investigator queries
- Index on `started_at` for time-based queries
- Foreign key: `dispute_case_id` → `dispute_cases.id`
- Foreign key: `investigator_id` → `users.id`

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET/POST /api/v1/disputes/investigations` — Investigation CRUD
- `GET/PUT/DELETE /api/v1/disputes/investigations/{id}` — Investigation detail
- `POST /api/v1/disputes/investigations/{id}/start` — Start investigation
- `POST /api/v1/disputes/investigations/{id}/complete` — Complete investigation
- `POST /api/v1/disputes/investigations/{id}/block` — Block investigation
- `POST /api/v1/disputes/investigations/{id}/escalate` — Escalate investigation
- `GET /api/v1/disputes/investigations/by-investigator/{investigator_id}` — Investigations by investigator
- `GET /api/v1/disputes/investigations/by-status/{status}` — Investigations by status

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
| **P13-005** | Investigation workflow | Investigation workflow implemented |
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

1. Never use floating-point for authoritative financial calculations
2. Investigation workflow is server-side enforced
3. Reconciliation and PayMatch investigation records must never be conflated
4. All investigation actions must be auditable
5. Tenant isolation on all investigation queries
6. Investigation timelines are configurable per organization

---

## 9. Immediate Next Steps

1. Review investigation workflow with stakeholders
2. Implement investigation CRUD
3. Add investigation state machine
4. Create evidence collection workflow
5. Implement investigation timeline tracking
6. Create investigation dashboard
7. Obtain sign-off on investigation design