# P01-035 — Dunning Policies & Failed Payment Recovery

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-035  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Dunning Assessment

InvoiceTruth foundation layer supports dunning through:

- Payment collection framework
- Background job infrastructure for dunning workers
- Notification foundation (Phase 18)
- Audit logging for dunning events

---

## 2. Dunning Requirements

| ID | Requirement |
|----|-------------|
| DN-01 | Configurable dunning policies per organization |
| DN-02 | Retry scheduling with exponential backoff |
| DN-03 | Escalation levels (email → phone → suspension) |
| DN-04 | Grace period before service suspension |
| DN-05 | Automatic retry of failed payments |
| DN-06 | Dunning event logging |
| DN-07 | Tenant isolation on all dunning data |
| DN-08 | Payment recovery rate tracking |

---

## 3. Dunning Policy Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `name` | String(100) | Policy name |
| `max_retries` | Integer | Maximum retry attempts |
| `retry_interval_hours` | Integer | Hours between retries |
| `grace_period_days` | Integer | Days before suspension |
| `escalation_levels` | JSONB | Escalation configuration |
| `is_active` | Boolean | Whether policy is active |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 4. Escalation Levels

| Level | Trigger | Action | Notification |
|-------|---------|--------|--------------|
| 1 | Payment failed | Retry payment | Email to billing contact |
| 2 | 1st retry failed | Retry payment | Email + in-app notification |
| 3 | 2nd retry failed | Retry payment | Email + SMS |
| 4 | Max retries exceeded | Suspend service | Email + phone call |
| 5 | Grace period expired | Terminate service | Final notice email |

---

## 5. Dunning Event Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `subscription_id` | UUID | FK to subscriptions.id |
| `event_type` | String(50) | payment_failed, retry_scheduled, service_suspended, etc. |
| `retry_count` | Integer | Current retry attempt |
| `next_retry_at` | DateTime(timezone=True) | Next retry timestamp |
| `resolved_at` | DateTime(timezone=True) | Resolution timestamp |
| `created_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

---

## 6. Dunning Workflow

```
1. Payment fails (webhook or scheduled check)
2. Create dunning event with retry_count = 1
3. Schedule retry after retry_interval_hours
4. On retry failure: increment retry_count, reschedule
5. On max retries: suspend service, notify customer
6. On successful payment: resolve dunning event, reactivate service
7. Log all steps in audit trail
```

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for dunning policies.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `dunning_policies` | Dunning policy per organization |
| `dunning_events` | Dunning event records |

### 7.3 Indexes / constraints

- Index on `(organization_id, is_active)` for policy lookups
- Index on `next_retry_at` for identifying due retries
- Index on `event_type` for event-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `subscription_id` → `subscriptions.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/billing/dunning/policies` — List dunning policies
- `POST /api/v1/billing/dunning/policies` — Create dunning policy
- `PUT /api/v1/billing/dunning/policies/{id}` — Update dunning policy
- `GET /api/v1/billing/dunning/events` — List dunning events
- `POST /api/v1/billing/dunning/events/{id}/retry` — Manual retry
- `POST /api/v1/billing/dunning/events/{id}/resolve` — Mark as resolved

### 8.2 Authorization

All endpoints require authenticated session + organization context + `financial.adjust` capability.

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
| P01-033 | Payment refunds & adjustments | Full/partial refunds; approval workflow; ledger |
| P01-034 | Billing ledger & reconciliation | Append-only ledger; reconciliation; export |
| **P01-035** | Dunning policies & failed payment recovery | Retry scheduling; escalation; suspension |
| P01-036 | Dunning & analytics completion | Revenue analytics; churn tracking |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Grace period before service suspension.
5. Dunning events logged for audit trail.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define dunning policy schema and default policies
2. Implement dunning event creation on payment failure
3. Add retry scheduling with exponential backoff
4. Create escalation workflow (email → SMS → suspension)
5. Add integration tests for dunning flows