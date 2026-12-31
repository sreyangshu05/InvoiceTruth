# P01-033 — Payment Refunds & Adjustments

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-033  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Payment Refund Assessment

InvoiceTruth foundation layer supports payment refunds through:

- Payment collection framework
- Billing ledger foundation
- Audit logging for refund operations
- Auth/authorization for financial adjustments

---

## 2. Refund Requirements

| ID | Requirement |
|----|-------------|
| RF-01 | Full and partial refunds for captured payments |
| RF-02 | Refund reason categorization |
| RF-03 | Approval workflow for refunds |
| RF-04 | Refund status tracking |
| RF-05 | Provider refund API integration |
| RF-06 | Refund audit trail |
| RF-07 | Tenant isolation on all refund data |
| RF-08 | Ledger entry for every refund |

---

## 3. Refund States

| State | Description | Transition |
|-------|-------------|------------|
| `pending` | Refund requested | → `processed` or `failed` |
| `processed` | Refund sent to provider | → `completed` or `failed` |
| `completed` | Refund completed by provider | Terminal |
| `failed` | Refund failed | → `pending` (retry) or terminal |

---

## 4. Refund Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `payment_attempt_id` | UUID | FK to payment_attempts.id |
| `invoice_id` | UUID | FK to invoices.id |
| `amount` | Numeric(19,4) | Refund amount |
| `currency` | String(3) | ISO 4217 |
| `reason` | String(255) | Refund reason |
| `reason_category` | String(50) | duplicate, overcharge, cancellation, etc. |
| `status` | String(20) | pending, processed, completed, failed |
| `provider_refund_id` | String(255) | Provider's refund ID |
| `approved_by` | UUID | User who approved |
| `approved_at` | DateTime(timezone=True) | Approval timestamp |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 5. Refund Approval Workflow

| Refund Amount | Approval Required | Approver Role |
|---------------|-------------------|---------------|
| Up to ₹5,000 | No | — |
| ₹5,001–₹50,000 | Yes | Billing Manager |
| ₹50,001–₹5,00,000 | Yes | Admin |
| Above ₹5,00,000 | Yes | Owner |

**Rule:** Approval thresholds are configurable, never hardcoded.

---

## 6. Billing Ledger Entry

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `transaction_type` | String(50) | payment, refund, adjustment, credit |
| `amount` | Numeric(19,4) | Transaction amount |
| `currency` | String(3) | ISO 4217 |
| `reference_id` | UUID | Reference to payment/refund/adjustment |
| `description` | String(255) | Transaction description |
| `created_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for payment refunds.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `refunds` | Refund records |
| `billing_ledger` | Billing transaction ledger |

### 7.3 Indexes / constraints

- Index on `(organization_id, status)` for refund queries
- Index on `payment_attempt_id` for payment lookups
- Index on `created_at` for refund history
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `payment_attempt_id` → `payment_attempts.id`
- Foreign key: `invoice_id` → `invoices.id`
- Foreign key: `approved_by` → `users.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `POST /api/v1/billing/refunds` — Create refund request
- `GET /api/v1/billing/refunds` — List refunds
- `GET /api/v1/billing/refunds/{id}` — Get refund detail
- `POST /api/v1/billing/refunds/{id}/approve` — Approve refund
- `POST /api/v1/billing/refunds/{id}/reject` — Reject refund
- `GET /api/v1/billing/ledger` — List billing ledger entries
- `GET /api/v1/billing/ledger/{id}` — Get ledger entry detail

### 8.2 Authorization

All endpoints require authenticated session + organization context + `financial.adjust` capability for refunds.

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 to P01-024 | Usage metering complete | Usage events flowing; dashboards working |
| P01-025 to P01-026 | Billing integration contracts | Provider abstraction; webhook processing |
| P01-027 | Billing accounts | Billing account per organization |
| P01-028 | Invoice generation | Invoices generated; PDFs real; tax configurable |
| P01-029 | Invoice tax configuration | GSTIN validation; CGST/SGST/IGST split |
| P01-030 | Invoice PDF generation & delivery | Real PDF generation; email delivery |
| P01-031 | Payment collection & processing | Checkout, authorization, capture, refunds |
| P01-032 | Payment webhook processing | Signature verification; idempotency; replay protection |
| **P01-033** | Payment refunds & adjustments | Full/partial refunds; approval workflow; ledger |
| P01-034 to P01-036 | Billing continued | Renewals, dunning, analytics |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Approval workflow required for refunds above threshold.
5. Billing ledger entry for every refund.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define refund schema and approval workflow
2. Implement refund creation endpoint
3. Add provider refund API integration
4. Create billing ledger entries for all refunds
5. Add approval threshold configuration