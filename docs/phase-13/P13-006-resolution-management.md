# P13-006 — Dispute Resolution Management

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-006  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Resolution Assessment

InvoiceTruth foundation layer supports:

- Dispute investigation (from P13-005)
- Dispute case management (from P13-004)
- Audit logging for all changes
- Role-based access control (from Phase 01)

**Gap:** No dispute resolution management system exists. Phase 13-006 must define resolution types, approval workflows, and implementation tracking.

---

## 2. Dispute Resolution Overview

Dispute resolution determines how a dispute is resolved — through credit, refund, adjustment, explanation, or rejection — and tracks the implementation of that resolution.

---

## 3. Resolution Types

| Type | Description | When to Use |
|------|-------------|-------------|
| Credit | Issue credit note to customer | Billing error, overcharge |
| Refund | Refund payment to customer | Duplicate payment, service issue |
| Adjustment | Adjust invoice amount | Price correction, quantity correction |
| Explanation | Provide explanation to customer | Clarification, no financial change |
| Rejection | Reject dispute as invalid | Dispute found to be without merit |

---

## 4. Resolution Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `resolution_type` | String(50) | Not nullable |
| `resolution_amount` | Numeric(19,4) | >= 0 |
| `currency` | String(3) | ISO 4217 |
| `resolution_notes` | Text | Resolution notes |
| `approved_by` | UUID | FK to users.id |
| `approved_at` | DateTime(timezone=True) | Approval timestamp |
| `implemented_at` | DateTime(timezone=True) | Implementation timestamp |
| `implementation_notes` | Text | Implementation notes |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 5. Resolution Approval Workflow

| Resolution Amount | Approval Required | Approver Role |
|-------------------|-------------------|---------------|
| Up to ₹5,000 | No | — |
| ₹5,001–₹50,000 | Yes | Billing Manager |
| ₹50,001–₹5,00,000 | Yes | Admin |
| Above ₹5,00,000 | Yes | Owner |

**Rule:** Approval thresholds are configurable per organization — never hardcoded.

---

## 6. Resolution Implementation

| Resolution Type | Implementation Action | System Impact |
|-----------------|----------------------|---------------|
| Credit | Create credit note | Invoice outstanding reduced |
| Refund | Process refund via payment provider | Customer receives funds |
| Adjustment | Adjust invoice amount | Invoice total updated |
| Explanation | Send explanation to customer | No financial change |
| Rejection | Notify customer of rejection | Dispute closed |

---

## 7. Resolution States

| State | Description | Transition |
|-------|-------------|------------|
| `proposed` | Resolution proposed by investigator | → `approved` or `rejected` |
| `approved` | Resolution approved by authorized user | → `implemented` |
| `rejected` | Resolution rejected | → `proposed` (revise) or `closed` |
| `implemented` | Resolution implemented | Terminal |
| `closed` | Dispute case closed | Terminal |

---

## 8. Resolution Approval Thresholds (Configurable)

| Threshold | Default Value | Configurable |
|-----------|---------------|--------------|
| Auto-approve limit | ₹5,000 | Yes |
| Billing Manager limit | ₹50,000 | Yes |
| Admin limit | ₹5,00,000 | Yes |
| Above Admin limit | Owner required | Yes |

**Rule:** All approval thresholds are configurable per organization — never hardcoded.

---

## 9. Database Implementation Plan

### 9.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_resolutions` | Resolution records |

### 9.2 Indexes / Constraints

- Index on `dispute_case_id` for case lookups
- Index on `resolution_type` for type-based queries
- Index on `approved_by` for approver queries
- Index on `created_at` for time-based queries
- Foreign key: `dispute_case_id` → `dispute_cases.id`
- Foreign key: `approved_by` → `users.id`
- Check constraint on resolution_amount (>= 0)
- Check constraint on currency format (^[A-Z]{3}$)
- Check constraint on resolution_type enum

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET/POST /api/v1/disputes/resolutions` — Resolution CRUD
- `GET/PUT/DELETE /api/v1/disputes/resolutions/{id}` — Resolution detail
- `POST /api/v1/disputes/resolutions/{id}/approve` — Approve resolution
- `POST /api/v1/disputes/resolutions/{id}/reject` — Reject resolution
- `POST /api/v1/disputes/resolutions/{id}/implement` — Implement resolution
- `GET /api/v1/disputes/resolutions/by-case/{case_id}` — Resolutions by case
- `GET /api/v1/disputes/resolutions/by-type/{type}` — Resolutions by type
- `GET /api/v1/disputes/resolutions/pending-approval` — Pending approvals

### 10.2 Authorization

- Create resolution: `dispute.adjust` capability
- Approve/reject resolution: `dispute.approve` capability (plus amount-based approval)
- View resolutions: `dispute.read` capability

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P13-001 | Blueprint | Blueprint documented |
| P13-002 | Domain model | Domain models defined |
| P13-003 | Exception detection | Exception detection implemented |
| P13-004 | Dispute creation | Dispute creation implemented |
| P13-005 | Investigation workflow | Investigation workflow implemented |
| **P13-006** | Resolution management | Resolution implemented; approval workflow working |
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
3. Resolution amounts cannot exceed disputed amounts
4. Resolution approval workflow must be enforced server-side
5. Reconciliation and PayMatch resolution records must never be conflated
6. All resolution actions must be auditable with actor, timestamp, old/new values
7. Tenant isolation on all resolution queries
8. Approval thresholds are configurable per organization — never hardcoded

---

## 9. Immediate Next Steps

1. Review resolution types and approval workflow with stakeholders
2. Implement resolution CRUD
3. Add resolution approval workflow
4. Implement resolution implementation tracking
5. Create resolution amount-based approval rules
6. Add resolution notification system
7. Obtain sign-off on resolution design