# P01-031 — Payment Collection & Processing

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-031  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Payment Collection Assessment

InvoiceTruth foundation layer supports payment collection through:

- IntegrationHub contracts for payment providers
- Billing accounts per organization
- Invoice generation framework
- Auth/authorization for payment capabilities

---

## 2. Payment Collection Requirements

| ID | Requirement |
|----|-------------|
| PC-01 | Provider abstraction (Razorpay, Stripe, Cashfree, PayPal) |
| PC-02 | Checkout session creation |
| PC-03 | Payment authorization and capture |
| PC-04 | Recurring payments (where authorized + regulated) |
| PC-05 | Refunds and reversals |
| PC-06 | Payment status tracking |
| PC-07 | Test/live environment separation |
| PC-08 | No raw card/CVV storage — tokenized only |
| PC-09 | Webhook signature verification |
| PC-10 | Idempotency keys on payment attempts |

---

## 3. Payment States

| State | Description | Transition |
|-------|-------------|------------|
| `pending` | Payment initiated | → `authorized` or `failed` |
| `authorized` | Payment authorized | → `captured` or `voided` |
| `captured` | Payment captured/settled | → `refunded` |
| `failed` | Payment failed | → `pending` (retry) or terminal |
| `refunded` | Payment refunded | Terminal |
| `voided` | Authorization voided | Terminal |

---

## 4. Payment Attempt Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `invoice_id` | UUID | FK to invoices.id |
| `provider` | String(50) | razorpay, stripe, cashfree, paypal |
| `provider_payment_id` | String(255) | Provider's payment ID |
| `amount` | Numeric(19,4) | Payment amount |
| `currency` | String(3) | ISO 4217 |
| `status` | String(20) | pending, authorized, captured, failed, refunded, voided |
| `idempotency_key` | String(255) | Idempotency key |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 5. Tokenized Payment Method Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `provider` | String(50) | Payment provider |
| `provider_token` | String(255) | Provider's payment method token |
| `card_last4` | String(4) | Last 4 digits only |
| `card_type` | String(50) | Visa, Mastercard, etc. |
| `is_default` | Boolean | Default payment method |
| `created_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

**Rule:** Never store raw card numbers or CVV.

---

## 6. Checkout Flow

```
1. Customer selects invoice to pay
2. System creates checkout session with provider
3. Customer redirected to provider checkout page
4. Customer authorizes payment
5. Provider sends webhook with payment result
6. System verifies webhook signature
7. System marks invoice as paid on successful payment
8. System sends payment confirmation via notifications
```

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for payment collection.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `payment_attempts` | Payment attempt records |
| `payment_methods` | Tokenized payment methods |

### 7.3 Indexes / constraints

- Index on `(organization_id, status)` for payment queries
- Index on `provider_payment_id` for provider lookups
- Unique constraint on idempotency key per payment attempt
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `invoice_id` → `invoices.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `POST /api/v1/billing/payment-intents` — Create payment intent
- `POST /api/v1/billing/payment-methods` — Add tokenized payment method
- `GET /api/v1/billing/payment-methods` — List payment methods
- `DELETE /api/v1/billing/payment-methods/{id}` — Remove payment method
- `GET /api/v1/billing/payment-attempts` — List payment attempts
- `POST /api/v1/webhooks/billing/{provider}` — Verified webhook endpoint

### 8.2 Authorization

All endpoints require authenticated session + organization context + `payment.manage` capability.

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
| **P01-031** | Payment collection & processing | Checkout, authorization, capture, refunds |
| P01-032 to P01-036 | Billing continued | Renewals, webhooks, ledger, dunning |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. No raw card/CVV storage — tokenized payment methods only.
5. Webhook signature verification mandatory per provider.
6. Idempotency keys on payment attempts.
7. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Implement payment provider adapter interfaces
2. Add checkout session creation endpoint
3. Implement webhook signature verification for each provider
4. Create tokenized payment method storage
5. Add idempotency key enforcement on payment attempts