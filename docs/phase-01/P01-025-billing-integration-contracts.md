# P01-025 — Billing Integration Contracts

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-025  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Billing Integration Assessment

InvoiceTruth foundation layer supports billing integration through:

- IntegrationHub contracts for external payment providers
- Auth/authorization for billing capability checks
- Tenant isolation for billing data
- Audit logging for billing operations

---

## 2. Billing Integration Contract Requirements

| ID | Requirement |
|----|-------------|
| BC-01 | Provider abstraction for payment gateways (Razorpay, Stripe, Cashfree, PayPal) |
| BC-02 | Webhook signature verification per provider |
| BC-03 | Idempotency keys on payment attempts |
| BC-04 | Test/live environment separation per provider |
| BC-05 | No raw card/CVV storage — tokenized payment methods only |
| BC-06 | Server-side entitlement enforcement for paid features |
| BC-07 | Invoice immutability after issuance |
| BC-08 | PayMatch separation — never conflate billing with PayMatch records |

---

## 3. Payment Provider Interface

```
class PaymentProviderAdapter:
    async def initialize(config): Initialize provider connection
    async def health_check(): Verify provider connectivity
    async def create_checkout(session): Create checkout session
    async def authorize_payment(payment_method, amount): Authorize payment
    async def capture_payment(auth_id, amount): Capture authorized payment
    async def refund_payment(payment_id, amount): Refund payment
    async def verify_webhook_signature(payload, signature): Verify webhook
    async def handle_webhook(payload): Process incoming webhook
    async def get_payment_status(payment_id): Get payment status
```

---

## 4. Checkout Flow

```
1. Customer selects plan and billing interval
2. System creates checkout session with provider
3. Customer redirected to provider checkout page
4. Customer authorizes payment
5. Provider sends webhook with payment result
6. System verifies webhook signature
7. System activates subscription on successful payment
8. System sends invoice via notifications
```

---

## 5. Webhook Processing

| Requirement | Description |
|-------------|-------------|
| Signature verification | HMAC-SHA256 per provider specification |
| Idempotency | `billing_webhook_events` table for processed events |
| Replay protection | Reject already-processed event IDs |
| Ordering | Process webhooks in sequence per tenant |
| Error handling | Dead letter queue for failed webhooks |

---

## 6. Billing Security Requirements

| ID | Requirement |
|----|-------------|
| BS-1 | Server-side entitlement enforcement (never frontend-only) |
| BS-2 | Decimal-safe monetary calculations; no floats for financial math |
| BS-3 | Webhook signature verification per provider |
| BS-4 | Idempotency keys on payment attempts |
| BS-5 | Replay protection for webhooks |
| BS-6 | Test/live environment separation |
| BS-7 | No raw card/CVV storage |
| BS-8 | Role-based permissions (`financial.read`, `payment.manage`, `financial.adjust`, `audit.read`) |
| BS-9 | Privileged action auditing |
| BS-10 | Invoice immutability after issuance |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for billing integration contracts.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `payment_providers` | Provider configuration per organization |
| `billing_webhook_events` | Processed webhook events for idempotency |
| `payment_methods` | Tokenized payment methods |

### 7.3 Indexes / constraints

- Index on `(organization_id, provider)` for provider lookups
- Index on `event_id` for webhook deduplication
- Unique constraint on idempotency key per payment attempt
- Foreign key: `organization_id` → `organizations.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/billing/providers` — List configured payment providers
- `POST /api/v1/billing/providers` — Configure payment provider
- `POST /api/v1/billing/checkout` — Create checkout session
- `POST /api/v1/billing/payment-intents` — Create payment intent
- `POST /api/v1/webhooks/billing/{provider}` — Verified webhook endpoint
- `GET /api/v1/billing/payment-methods` — List tokenized payment methods

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 to P01-024 | Usage metering complete | Usage events flowing; dashboards working |
| **P01-025** | Billing integration contracts | Provider abstraction; webhook processing |
| P01-026 | Billing integration final | All billing contracts verified |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Webhook signature verification mandatory per provider.
5. No raw card/CVV storage — tokenized payment methods only.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define payment provider adapter interfaces
2. Implement configuration-driven provider selection
3. Add webhook signature verification for each provider
4. Create billing webhook event idempotency table
5. Add integration tests for payment flows