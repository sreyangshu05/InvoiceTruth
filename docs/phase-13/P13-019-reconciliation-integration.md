# P13-019 — Reconciliation Integration

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-019  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Integration Assessment

InvoiceTruth foundation layer supports:

- Phase 12 (Reconciliation Engine) — Complete (docs only)
- Phase 13 (Dispute & Exception Management) — In progress
- IntegrationHub contracts (from Phase 01)
- Shared contracts infrastructure

**Gap:** No integration between Phase 13 dispute management and Phase 12 reconciliation exists. Phase 13-019 must define the integration contract.

---

## 2. Integration Overview

Phase 13 dispute management receives exceptions from Phase 12 reconciliation engine and converts them into dispute cases for resolution.

---

## 3. Integration Flow

```
Reconciliation Match (Phase 12)
         ↓
Exception detected (amount mismatch, duplicate, etc.)
         ↓
Exception record created (Phase 13)
         ↓
Dispute case created (if auto-create threshold met)
         ↓
Investigation workflow (Phase 13)
         ↓
Resolution management (Phase 13)
         ↓
Dispute resolved → Reconciliation match updated (Phase 12)
```

---

## 4. Data Exchange (Reconciliation → Dispute)

| Data Element | Purpose | Direction |
|--------------|---------|-----------|
| Match ID | Reference to reconciliation match | Outbound |
| Exception type | Type of exception detected | Outbound |
| Severity | Exception severity level | Outbound |
| Confidence score | Match confidence score | Outbound |
| Related documents | PO, invoice, delivery references | Outbound |
| Disputed amount | Amount in question | Outbound |

---

## 5. Data Exchange (Dispute → Reconciliation)

| Data Element | Purpose | Direction |
|--------------|---------|-----------|
| Resolution type | Credit, refund, adjustment, etc. | Inbound |
| Resolution amount | Amount resolved | Inbound |
| Resolution status | Dispute resolved/rejected | Inbound |
| Match status update | Match marked as resolved | Inbound |

---

## 6. Webhook Events (Reconciliation → Dispute)

| Event | Payload | Trigger |
|-------|---------|---------|
| `exception.detected` | match_id, exception_type, severity, disputed_amount | Exception detected from reconciliation |
| `match.resolved` | match_id, resolution_type, resolution_amount | Match resolved via dispute |
| `match.rejected` | match_id, rejection_reason | Match rejected via dispute |

---

## 7. Webhook Events (Dispute → Reconciliation)

| Event | Payload | Trigger |
|-------|---------|---------|
| `dispute.resolved` | dispute_case_id, resolution_type, resolution_amount | Dispute case resolved |
| `dispute.rejected` | dispute_case_id, rejection_reason | Dispute case rejected |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_reconciliation_link` | Link between disputes and reconciliation matches |

### 8.2 Link Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `reconciliation_match_id` | UUID | FK to reconciliation_matches.id |
| `link_type` | String(50) | exception, resolution, override |
| `linked_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 8.3 Indexes / Constraints

- Index on `(organization_id, dispute_case_id)` for dispute lookups
- Index on `reconciliation_match_id` for match lookups
- Unique constraint on `(dispute_case_id, reconciliation_match_id)`
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `dispute_case_id` → `dispute_cases.id`
- Foreign key: `reconciliation_match_id` → `reconciliation_matches.id`

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| POST | `/api/v1/disputes/reconciliation/link` | Link dispute to match | dispute.manage |
| GET | `/api/v1/disputes/reconciliation/by-match/{match_id}` | Disputes by match | dispute.read |
| POST | `/api/v1/disputes/reconciliation/sync` | Sync dispute status to match | dispute.manage |
| GET | `/api/v1/disputes/reconciliation/exceptions` | Reconciliation exceptions | dispute.read |

### 10.2 Authorization

All endpoints require authenticated session + organization context + relevant capability (`dispute.read`, `dispute.manage`).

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
| P13-016 | Dispute schema | Schema migrated |
| P13-017 | Multi-tenant | Tenant isolation verified |
| P13-018 | Performance | Performance optimized |
| **P13-019** | Reconciliation integration | Integration contract defined; webhook security |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. Reconciliation and PayMatch dispute records must never be conflated
3. Dispute-to-reconciliation links must be auditable
4. Webhook signature verification mandatory
5. Idempotency keys on all webhook processing
6. All integration actions must be auditable

---

## 9. Immediate Next Steps

1. Review integration contract with stakeholders
2. Implement dispute-to-reconciliation linking
3. Add webhook endpoints (inbound and outbound)
4. Add HMAC-SHA256 signature verification
5. Create sync state tracking
6. Implement idempotency key processing
7. Obtain sign-off on integration design