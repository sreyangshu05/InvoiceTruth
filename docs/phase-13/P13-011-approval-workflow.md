# P13-011 — Dispute Approval Workflow

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-011  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Approval Workflow Assessment

InvoiceTruth foundation layer supports:

- Dispute resolution management (from P13-006)
- Auth/authorization for dispute capabilities
- Role-based permissions (from Phase 01)
- Notification infrastructure (from Phase 18)

**Gap:** No dispute approval workflow system exists. Phase 13-011 must define approval rules, routing, and tracking.

---

## 2. Dispute Approval Workflow Overview

Dispute approval workflow controls who can approve dispute resolutions based on dispute amount, type, and organizational policies.

---

## 3. Approval Levels

| Level | Title | Authority | Max Amount |
|-------|-------|-----------|------------|
| Level 0 | Auto-approve | System (no human) | Up to ₹5,000 |
| Level 1 | Billing Manager | Billing Manager | Up to ₹50,000 |
| Level 2 | Admin | Admin | Up to ₹5,00,000 |
| Level 3 | Owner | Owner | Above ₹5,00,000 |

**Rule:** All approval thresholds are configurable per organization — never hardcoded.

---

## 4. Approval Routing Rules

| Condition | Route To |
|---------|----------|
| Amount ≤ ₹5,000 | Auto-approve (no human) |
| Amount ₹5,001–₹50,000 | Billing Manager |
| Amount ₹50,001–₹5,00,000 | Admin |
| Amount > ₹5,00,000 | Owner |
| Dispute type = fraud | Owner (regardless of amount) |
| Dispute type = legal | Owner (regardless of amount) |
| Customer is VIP | Admin or above |
| Repeat dispute (3+) | Admin or above |

---

## 5. Approval States

| State | Description | Transition |
|-------|-------------|------------|
| `pending` | Approval requested, awaiting reviewer | → `approved` or `rejected` |
| `approved` | Approval granted | → `implemented` |
| `rejected` | Approval rejected | → `revision_needed` |
| `revision_needed` | Resolution needs revision | → `pending` (resubmit) |
| `escalated` | Approval escalated to higher authority | → `approved` or `rejected` |

---

## 6. Approval Workflow Flow

```
1. Investigator submits resolution for approval
2. System evaluates dispute amount against approval thresholds
3. System identifies appropriate approver based on rules
4. System creates approval request
5. System notifies approver
6. Approver reviews resolution
7. Approver approves, rejects, or requests revision
8. System updates dispute case status
9. If approved, implementation proceeds
10. If rejected, investigator revises and resubmits
11. If revision needed, investigator updates and resubmits
```

---

## 7. Approval Delegation

| Scenario | Delegation Rule |
|----------|-----------------|
| Approver unavailable | Auto-delegate to backup |
| Approver conflict of interest | Auto-delegate to next level |
| Approver overload | Auto-delegate to alternate |
| Approver on leave | Auto-delegate to delegate |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_approvals` | Approval records |
| `dispute_approval_rules` | Approval rule configuration |

### 8.2 Approval Schema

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

### 8.3 Indexes / Constraints

- Index on `dispute_case_id` for case lookups
- Index on `resolution_id` for resolution lookups
- Index on `approver_id` for approver queries
- Index on `status` for status-based queries
- Index on `requested_at` for time-based queries
- Foreign key: `dispute_case_id` → `dispute_cases.id`
- Foreign key: `resolution_id` → `dispute_resolutions.id`
- Foreign key: `approver_id` → `users.id`
- Check constraint on status enum
- Check constraint on approval_level (> 0)

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET/POST /api/v1/disputes/approvals` — Approval CRUD
- `GET/PUT/DELETE /api/v1/disputes/approvals/{id}` — Approval detail
- `POST /api/v1/disputes/approvals/{id}/approve` — Approve resolution
- `POST /api/v1/disputes/approvals/{id}/reject` — Reject resolution
- `POST /api/v1/disputes/approvals/{id}/request-revision` — Request revision
- `POST /api/v1/disputes/approvals/{id}/escalate` — Escalate approval
- `GET /api/v1/disputes/approvals/pending` — Pending approvals
- `GET /api/v1/disputes/approvals/by-approver/{approver_id}` — Approvals by approver
- `GET/POST /api/v1/disputes/approval-rules` — Approval rule CRUD
- `GET/PUT/DELETE /api/v1/disputes/approval-rules/{id}` — Approval rule detail

### 10.2 Authorization

- Create approval: `dispute.adjust` capability
- Approve/reject: `dispute.approve` capability (plus amount-based authority)
- View approvals: `dispute.read` capability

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
| **P13-011** | Approval workflow | Approval workflow implemented; routing working |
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
2. Approval thresholds are configurable per organization — never hardcoded
3. Approval workflow is server-side enforced
4. Reconciliation and PayMatch approval records must never be conflated
5. All approval actions must be auditable with actor, timestamp, decision
6. Tenant isolation on all approval queries
7. Approval delegation must maintain audit trail

---

## 9. Immediate Next Steps

1. Review approval routing rules with stakeholders
2. Implement approval CRUD
3. Add approval routing engine
4. Create approval notification system
5. Implement approval delegation logic
6. Create approval dashboard for managers
7. Obtain sign-off on approval workflow design