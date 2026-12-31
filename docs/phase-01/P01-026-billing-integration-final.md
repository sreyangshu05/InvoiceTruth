# P01-026 — Billing Integration Contracts Final

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-026  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Billing Integration Status

InvoiceTruth foundation layer billing integration status:

| Component | Status | Notes |
|-----------|--------|-------|
| Provider abstraction | Defined | Payment provider adapter interface |
| Webhook processing | Defined | Signature verification, idempotency |
| Checkout flow | Defined | Redirect to provider, webhook callback |
| Payment methods | Defined | Tokenized storage only |
| Test/live separation | Defined | All providers disabled by default |
| Entitlement enforcement | Defined | Server-side capability checks |
| Invoice immutability | Defined | No edits after issuance |
| PayMatch separation | Defined | Never conflate billing with PayMatch |

---

## 2. Integration Contract Summary

| Contract | Definition | Status |
|----------|------------|--------|
| Payment → Provider | Adapter interface for Razorpay, Stripe, Cashfree, PayPal | Defined |
| Webhook → System | Signature verification, idempotency, replay protection | Defined |
| Checkout → Customer | Redirect to provider, return on completion | Defined |
| Auth → Billing | Capability checks for financial operations | Defined |
| Audit → Billing | All billing operations logged | Defined |
| Tenant → Billing | `organization_id` on all billing tables | Defined |

---

## 3. Cross-Cutting Concerns for Billing

| Concern | Implementation |
|---------|---------------|
| Correlation ID | UUID v4 at request entry, propagated through billing calls |
| Tenant isolation | `organization_id` FK on all billing tables |
| Authorization | `financial.read`, `payment.manage`, `financial.adjust` capabilities |
| Audit logging | All billing operations logged with actor, action, entity |
| Error handling | Standardized error responses with correlation ID |
| Security | No raw card/CVV, test/live separation, webhook signature verification |

---

## 4. PayMatch Separation Boundary

| Aspect | InvoiceTruth Billing | PayMatch |
|--------|---------------------|----------|
| Purpose | SaaS subscription billing (InvoiceTruth ↔ customer) | Customer business transaction reconciliation |
| Records | Subscriptions, invoices, payments for InvoiceTruth service | Customer's own PO/invoice/payment matching |
| System of record | Yes, for InvoiceTruth↔customer relationship | Yes, for customer's business transactions |
| Conflation | **Never** — must remain separate | **Never** — must remain separate |

---

## 5. Database Implementation Plan

### 5.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for billing integration final.

### 5.2 New tables needed

| Table | Purpose |
|-------|---------|
| `payment_providers` | Provider configuration per organization |
| `billing_webhook_events` | Processed webhook events for idempotency |
| `payment_methods` | Tokenized payment methods |

### 5.3 Indexes / constraints

- Index on `(organization_id, provider)` for provider lookups
- Index on `event_id` for webhook deduplication
- Unique constraint on idempotency key per payment attempt
- Foreign key: `organization_id` → `organizations.id`

---

## 6. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 to P01-024 | Usage metering complete | Usage events flowing; dashboards working |
| P01-025 | Billing integration contracts | Provider abstraction; webhook processing |
| **P01-026** | Billing integration contracts final | All billing contracts verified and signed off |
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
7. All payment providers disabled by default in non-production.

---

## Immediate Next Steps

1. Review all billing integration contracts for completeness
2. Verify all interface definitions are implemented
3. Add integration tests for payment flows
4. Document all billing API contracts in OpenAPI
5. Sign off on Phase 01 billing integration completion