# P12-010 — Reconciliation State Machine

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-010  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current State Machine Assessment

InvoiceTruth foundation layer supports:

- Reconciliation matching engine (from P12-003)
- Manual review interface (from P12-008)
- Match override system (from P12-009)
- Audit logging for all state transitions

**Gap:** No formal reconciliation state machine exists. Phase 12-010 must define state definitions, transitions, and guards.

---

## 2. Reconciliation State Machine Overview

The reconciliation state machine defines the lifecycle of a reconciliation match from creation to final resolution.

---

## 3. Match States

| State | Description | Terminal? | Allowed Transitions |
|-------|-------------|-----------|---------------------|
| `pending` | Match created, awaiting processing | No | matched, partial, exception, duplicate |
| `matched` | All documents matched successfully | Yes | — (can be reopened via override) |
| `partial` | Partial match within tolerance | No | matched, exception, duplicate |
| `exception` | Match failed, requires investigation | No | matched, rejected, duplicate |
| `duplicate` | Duplicate document detected | Yes | — |
| `rejected` | Match rejected permanently | Yes | — |
| `suspended` | Match temporarily suspended | No | matched, exception, rejected |
| `archived` | Match archived for compliance | Yes | — |

---

## 4. State Transition Diagram

```
pending ──→ matched ──┐
      │               │
      ├──→ partial ───┼→ matched (via override)
      │               │
      ├──→ exception ─┼→ matched (via resolution)
      │               ├→ rejected
      │               ├→ duplicate
      │
      ├──→ duplicate ──┘
      │
      ├──→ rejected ──┘
      │
      └──→ suspended ──→ matched (via resolution)
                          ├→ exception
                          ├→ rejected
      
matched ──→ archived (via compliance)
exception ──→ archived (via compliance)
rejected ──→ archived (via compliance)
duplicate ──→ archived (via compliance)
```

---

## 5. Transition Guards & Rules

| Transition | Guard Condition | Required Capability |
|------------|-----------------|---------------------|
| pending → matched | Confidence ≥ auto-approve threshold OR manual approval | reconciliation.manage |
| pending → partial | Confidence ≥ review threshold | reconciliation.manage |
| pending → exception | Confidence < review threshold OR validation failure | reconciliation.manage |
| pending → duplicate | Duplicate detection confirmed | reconciliation.manage |
| partial → matched | Manual confirmation with override if needed | reconciliation.adjust |
| partial → exception | Cannot resolve within tolerance | reconciliation.manage |
| exception → matched | Issue resolved, documents match | reconciliation.adjust |
| exception → rejected | Issue cannot be resolved | reconciliation.manage |
| matched → archived | Compliance retention period reached | audit.read |
| any → suspended | System error or manual hold | reconciliation.manage |
| suspended → matched | Issue resolved | reconciliation.adjust |
| suspended → rejected | Issue cannot be resolved | reconciliation.manage |

---

## 6. State Transition Actions

| Transition | Action | Audit Entry |
|------------|--------|-------------|
| pending → matched | Create match record, update document status | Actor, timestamp, reason, confidence |
| pending → partial | Flag for manual review | Actor, timestamp, confidence, tolerance used |
| pending → exception | Create exception record, notify stakeholders | Actor, timestamp, exception type |
| partial → matched | Apply override values, update match | Actor, timestamp, old/new values |
| exception → matched | Resolve exception, update match | Actor, timestamp, resolution notes |
| exception → rejected | Reject match, notify parties | Actor, timestamp, rejection reason |
| any → archived | Move to archive, update retention | Actor, timestamp, compliance reason |

---

## 7. State Persistence

| Aspect | Implementation |
|--------|---------------|
| State storage | `match_status` column in `reconciliation_matches` table |
| Transition history | `reconciliation_audit_log` table with `from_status`, `to_status` |
| State guards | Server-side enforcement in reconciliation service |
| Concurrency | Row-level locking (`SELECT ... FOR UPDATE`) on state changes |
| Idempotency | Idempotency keys on state transition requests |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_state_transitions` | State transition history |

### 8.2 State Transition Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `match_id` | UUID | FK to reconciliation_matches.id |
| `from_status` | String(20) | Previous status |
| `to_status` | String(20) | New status |
| `triggered_by` | UUID | FK to users.id |
| `trigger_reason` | String(500) | Reason for transition |
| `confidence_score` | Numeric(5,2) | Confidence at transition time |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |

### 8.3 Indexes / Constraints

- Index on `(organization_id, match_id)` for match history
- Index on `to_status` for status-based queries
- Index on `created_at` for time-based queries
- Foreign keys with RESTRICT/CASCADE
- Check constraint on valid status values

---

## 9. API Implementation Plan

### 9.1 Endpoint Groups

- `GET /api/v1/reconciliation/matches/{id}/transitions` — Get transition history
- `POST /api/v1/reconciliation/matches/{id}/transition` — Trigger state transition
- `GET /api/v1/reconciliation/matches/{id}/state` — Get current state
- `POST /api/v1/reconciliation/matches/{id}/suspend` — Suspend match
- `POST /api/v1/reconciliation/matches/{id}/reactivate` — Reactivate suspended match
- `POST /api/v1/reconciliation/matches/{id}/archive` — Archive match

### 9.2 Authorization

All endpoints require authenticated session + organization context + `reconciliation.read` or `reconciliation.manage` capability.

---

## 10. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| P12-003 | 3-way matching | Matching logic implemented |
| P12-004 | Bank reconciliation | Bank matching implemented |
| P12-005 | Duplicate detection | Duplicate detection working |
| P12-006 | Confidence scoring | Confidence scores calculated |
| P12-007 | Auto-matching rules | Rules engine implemented |
| P12-008 | Manual review | Review UI implemented |
| P12-009 | Match override | Override functionality |
| **P12-010** | Reconciliation state machine | State machine defined; transitions enforced |
| P12-011 | Audit trail | Audit logging |
| P12-012 | Multi-entity | Cross-org support |
| P12-013 | Cross-currency | Multi-currency support |
| P12-014 | Partial payments | Partial payments |
| P12-015 | Installments | Installment support |
| P12-016 | Credit notes | Credit notes |
| P12-017 | Refunds | Refunds |
| P12-018 | Reporting | Reports generated |
| P12-019 | Performance | Performance optimized |
| P12-020 | Security | Security hardened |
| P12-021 | Testing | Full test suite |
| P12-022 | PayMatch integration | Integration verified |
| P12-023 | API design | APIs documented |
| P12-024 | Database schema | Schema migrated |
| P12-025 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. All state transitions must be auditable with actor, timestamp, from/to status
3. State transitions are server-side enforced — frontend cannot bypass guards
4. Reconciliation and PayMatch records must never be conflated
5. Tenant isolation on all state transition queries
6. Row-level locking on state changes to prevent race conditions
7. Idempotency keys on state transition requests

---

## 9. Immediate Next Steps

1. Review state machine definition with stakeholders
2. Implement state transition service
3. Add transition guard validation
4. Create state transition audit logging
5. Implement row-level locking on state changes
6. Add idempotency key support for transitions
7. Obtain sign-off on state machine design