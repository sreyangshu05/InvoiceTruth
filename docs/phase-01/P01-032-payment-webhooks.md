# P01-032 — Payment Webhook Processing

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-032  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Payment Webhook Assessment

InvoiceTruth foundation layer supports payment webhooks through:

- IntegrationHub contracts for webhook processing
- Auth/authorization for webhook endpoints
- Tenant isolation for webhook data
- Audit logging for webhook events

---

## 2. Payment Webhook Requirements

| ID | Requirement |
|----|-------------|
| WH-01 | Webhook signature verification per provider (HMAC-SHA256) |
| WH-02 | Idempotency via `billing_webhook_events` table |
| WH-03 | Replay protection — reject already-processed event IDs |
| WH-04 | Webhook ordering per tenant |
| WH-05 | Dead letter queue for failed webhooks |
| WH-06 | Test/live environment separation |
| WH-07 | Tenant isolation on all webhook data |
| WH-08 | Audit logging for all webhook processing |

---

## 3. Webhook Event Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `provider` | String(50) | razorpay, stripe, cashfree, paypal |
| `event_id` | String(255) | Provider's event ID |
| `event_type` | String(100) | payment.captured, payment.failed, etc. |
| `payload` | JSONB | Raw webhook payload |
| `processed_at` | DateTime(timezone=True) | Processing timestamp |
| `processing_status` | String(20) | pending, processed, failed |
| `retry_count` | Integer | Number of retry attempts |
| `created_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

---

## 4. Webhook Processing Flow

```
1. Receive webhook from payment provider
2. Verify webhook signature (HMAC-SHA256)
3. Check idempotency — reject if event_id already processed
4. Parse webhook payload
5. Route to appropriate handler based on event_type
6. Update payment/invoice status
7. Record webhook event in billing_webhook_events
8. Return 200 to provider
```

---

## 5. Provider Signature Verification

| Provider | Signature Method | Header |
|----------|-----------------|--------|
| Razorpay | HMAC-SHA256 | X-Razorpay-Signature |
| Stripe | HMAC-SHA256 | Stripe-Signature |
| Cashfree | HMAC-SHA256 | x-cashfree-signature |
| PayPal | HMAC-SHA256 | PAYPAL-ALERT-ID |

---

## 6. Idempotency Rules

| Scenario | Handling |
|----------|----------|
| First occurrence | Process normally, record event |
| Duplicate event_id | Reject, return 200 (already processed) |
| Failed processing | Retry with exponential backoff |
| Max retries exceeded | Move to dead letter queue |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for payment webhooks.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `billing_webhook_events` | Processed webhook events for idempotency |

### 7.3 Indexes / constraints

- Unique constraint on `(provider, event_id)` for idempotency
- Index on `processing_status` for identifying pending/failed
- Index on `created_at` for webhook history
- Foreign key: `organization_id` → `organizations.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `POST /api/v1/webhooks/billing/razorpay` — Razorpay webhook
- `POST /api/v1/webhooks/billing/stripe` — Stripe webhook
- `POST /api/v1/webhooks/billing/cashfree` — Cashfree webhook
- `POST /api/v1/webhooks/billing/paypal` — PayPal webhook
- `GET /api/v1/webhooks/billing/events` — List webhook events
- `POST /api/v1/webhooks/billing/events/{id}/retry` — Retry failed webhook

### 8.2 Authorization

Webhook endpoints do not require user authentication — they are authenticated via signature verification only.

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
| **P01-032** | Payment webhook processing | Signature verification; idempotency; replay protection |
| P01-033 to P01-036 | Billing continued | Renewals, ledger, dunning |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Webhook signature verification mandatory per provider.
5. Idempotency via `billing_webhook_events` table.
6. Replay protection — reject already-processed event IDs.
7. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Implement webhook signature verification for each provider
2. Add idempotency check via `billing_webhook_events` table
3. Create dead letter queue for failed webhooks
4. Implement webhook event handlers per event type
5. Add integration tests for webhook processing