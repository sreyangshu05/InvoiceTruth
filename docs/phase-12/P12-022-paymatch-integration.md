# P12-022 — PayMatch Integration

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-022  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current PayMatch Integration Assessment

InvoiceTruth foundation layer supports:

- Phase 11 (PayMatch) — Customer's own business transaction reconciliation
- Phase 12 (Reconciliation Engine) — SaaS platform reconciliation
- IntegrationHub contracts (from Phase 01)
- Shared contracts infrastructure

**Gap:** No integration between Phase 12 reconciliation and Phase 11 PayMatch exists. Phase 12-022 must define the integration contract.

---

## 2. PayMatch Separation Boundary

| Aspect | InvoiceTruth Reconciliation (Phase 12) | PayMatch (Phase 11) |
|--------|--------------------------------------|---------------------|
| Purpose | Reconcile InvoiceTruth↔customer SaaS relationship | Reconcile customer's own business transactions |
| Records | POs, invoices, payments for InvoiceTruth service | Customer's business POs, invoices, payments |
| System of record | InvoiceTruth billing & reconciliation | Customer's business financial records |
| Data flow | Read-only info exchange | No write access to InvoiceTruth billing |
| Conflation | **Never** — must remain separate | **Never** — must remain separate |

---

## 3. Integration Contract

### 3.1 Information Exchange (InvoiceTruth → PayMatch)

| Data Element | Purpose | Direction | Frequency |
|--------------|---------|-----------|-----------|
| Invoice status | Invoice paid/overdue status | Outbound | Real-time webhook |
| Payment received | Payment confirmation | Outbound | Real-time webhook |
| Credit note issued | Credit note availability | Outbound | Real-time webhook |
| Subscription status | Active/suspended/cancelled | Outbound | Real-time webhook |

### 3.2 Information Exchange (PayMatch → InvoiceTruth)

| Data Element | Purpose | Direction | Frequency |
|--------------|---------|-----------|-----------|
| Customer payment status | Customer's payment to supplier | Inbound (read-only) | Periodic sync |
| Customer invoice status | Customer's invoice to supplier | Inbound (read-only) | Periodic sync |
| Customer reconciliation status | Customer's reconciliation status | Inbound (read-only) | Periodic sync |

**Rule:** PayMatch never writes to InvoiceTruth billing records. InvoiceTruth never writes to PayMatch records.

---

## 4. Integration Architecture

```
InvoiceTruth Billing ←→ InvoiceTruth Reconciliation (Phase 12)
       │                              │
       │ (read-only info exchange)    │ (no direct connection)
       ▼                              ▼
Customer's PayMatch (Phase 11) ←→ Customer's Business Records
```

---

## 5. Webhook Events (InvoiceTruth → PayMatch)

| Event | Payload | Trigger |
|-------|---------|---------|
| `invoice.paid` | invoice_id, amount, paid_at | Invoice marked paid |
| `invoice.overdue` | invoice_id, amount, due_date | Invoice past due |
| `payment.received` | payment_id, amount, paid_at | Payment captured |
| `credit_note.issued` | credit_note_id, amount, reason | Credit note issued |
| `subscription.suspended` | subscription_id, reason | Subscription suspended |
| `subscription.reactivated` | subscription_id | Subscription reactivated |

---

## 6. Webhook Security

| Control | Description |
|---------|-------------|
| HMAC-SHA256 signature | Verify webhook authenticity |
| Idempotency keys | Prevent duplicate processing |
| Replay protection | Reject already-processed events |
| Ordering | Process events in sequence |
| Dead letter queue | Failed webhooks retried |

---

## 7. Database Implementation Plan

### 7.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_paymatch_sync` | PayMatch sync state |
| `reconciliation_paymatch_events` | PayMatch event log |

### 7.2 Sync State Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `entity_type` | String(50) | invoice, payment, credit_note, subscription |
| `entity_id` | UUID | Entity ID |
| `last_synced_at` | DateTime(timezone=True) | Last sync timestamp |
| `sync_status` | String(20) | pending, synced, failed |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 7.3 Indexes / Constraints

- Index on `(organization_id, sync_status)` for sync queries
- Index on `entity_type`, `entity_id` for entity lookups
- Foreign key: `organization_id` → `organizations.id`
- Unique constraint on `(organization_id, entity_type, entity_id)`

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET /api/v1/reconciliation/paymatch/sync-status` — Get sync status
- `POST /api/v1/reconciliation/paymatch/sync` — Trigger sync
- `GET /api/v1/reconciliation/paymatch/events` — List events
- `POST /api/v1/webhooks/paymatch` — PayMatch webhook endpoint (inbound)
- `POST /api/v1/webhooks/invoice-truth` — InvoiceTruth webhook endpoint (outbound)

### 10.2 Authorization

- Outbound webhooks: Server-to-server, signature verification
- Inbound webhooks: HMAC-SHA256 signature verification
- Sync status: `reconciliation.read` capability

---

## 13. Production-Readiness Roadmap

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
| P12-010 | State machine | State machine tested |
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
| **P12-022** | PayMatch integration | Integration contract defined; webhook security |
| P12-023 | API design | APIs documented |
| P12-024 | Database schema | Schema migrated |
| P12-025 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. PayMatch and InvoiceTruth billing records must never be conflated
3. PayMatch never writes to InvoiceTruth billing records
4. InvoiceTruth never writes to PayMatch records
5. Webhook signature verification mandatory
6. Idempotency keys on all webhook processing
7. All integration actions must be auditable

---

## 9. Immediate Next Steps

1. Review PayMatch integration contract with stakeholders
2. Implement webhook endpoints (inbound and outbound)
3. Add HMAC-SHA256 signature verification
4. Create sync state tracking
5. Implement idempotency key processing
6. Add dead letter queue for failed webhooks
7. Obtain sign-off on PayMatch integration design