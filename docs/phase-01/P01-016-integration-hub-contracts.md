# P01-016 — IntegrationHub Contracts

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-016  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current IntegrationHub Assessment

InvoiceTruth already carries IntegrationHub scaffolding:

#### Backend (`backend/src/invoicetruth/integrationhub/`)
IntegrationHub module for external system integrations.

---

## 2. Integration Contract Requirements

| ID | Requirement |
|----|-------------|
| IC-01 | Provider abstraction pattern for external services |
| IC-02 | Adapter interface for each integration type |
| IC-03 | Configuration-driven provider selection |
| IC-04 | Test/live environment separation per provider |
| IC-05 | Webhook signature verification per provider |
| IC-06 | Idempotency keys on integration calls |
| IC-07 | Error handling and retry logic per provider |
| IC-08 | Audit logging for all integration calls |
| IC-09 | Circuit breaker for external service failures |
| IC-10 | Timeout configuration per provider |

---

## 3. Integration Types

| Type | Providers | Purpose |
|------|-----------|---------|
| Payment | Razorpay, Stripe, Cashfree, PayPal | Payment collection |
| OCR | TruthOCR (internal) | Document OCR processing |
| Storage | Object storage (S3-compatible) | File storage |
| Notification | Email, SMS, WhatsApp | Customer notifications |
| Accounting | TallyPrime, Zoho Books, QuickBooks | Accounting sync |
| Identity | OIDC providers | SSO authentication |

---

## 4. Provider Adapter Interface

```
class ProviderAdapter:
    async def initialize(config): Initialize provider connection
    async def health_check(): Verify provider connectivity
    async def execute(action, payload): Execute provider action
    async def verify_webhook_signature(payload, signature): Verify webhook
    async def handle_webhook(payload): Process incoming webhook
```

---

## 5. Configuration-Driven Provider Selection

| Setting | Description | Environment |
|---------|-------------|-------------|
| `PAYMENT_PROVIDER` | Active payment provider | Per environment |
| `PAYMENT_TEST_MODE` | Test vs live mode | Per environment |
| `OCR_PROVIDER` | Active OCR provider | Per environment |
| `STORAGE_PROVIDER` | Active storage provider | Per environment |
| `NOTIFICATION_PROVIDER` | Active notification provider | Per environment |

**Rule:** All providers disabled by default; require explicit configuration.

---

## 6. Webhook Processing

| Requirement | Description |
|-------------|-------------|
| Signature verification | HMAC-SHA256 per provider specification |
| Idempotency | `billing_webhook_events` table for processed events |
| Replay protection | Reject already-processed event IDs |
| Ordering | Process webhooks in sequence per tenant |
| Error handling | Dead letter queue for failed webhooks |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for IntegrationHub contracts.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `provider_configs` | Provider configuration per organization |
| `integration_calls` | Audit log of integration calls |
| `webhook_events` | Processed webhook events for idempotency |

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/integrations/providers` — List configured providers
- `POST /api/v1/integrations/providers` — Configure provider
- `GET /api/v1/integrations/health` — Provider health checks
- `GET /api/v1/integrations/calls` — Integration call audit log

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-004 | Blueprint, domain model, auth schema | Schema migrates cleanly; auth APIs registered |
| P01-005 | Organization & tenant management | Multi-tenant isolation verified |
| P01-006 | RBAC & authorization | All endpoints protected; default deny verified |
| P01-007 | Background job infrastructure | Job queue operational; retry working |
| P01-008 | Audit logging & compliance trail | Audit events captured; immutable log verified |
| P01-009 | Security hardening | Security controls implemented and tested |
| P01-010 | Testing strategy | Test coverage meets threshold; CI gates pass |
| P01-011 | Integration contracts & API standards | API standards documented; OpenAPI generated |
| P01-012 | Foundation production readiness | All production readiness criteria met |
| P01-013 | Foundation domain models | Domain models complete and verified |
| P01-014 | Foundation schema & migrations | All migrations parse cleanly; apply without errors |
| P01-015 | Foundation API routes | All routers registered; endpoints reachable |
| **P01-016** | IntegrationHub contracts | Integration contracts defined; providers abstracted |
| P01-017 to P01-018 | Integration contracts continued | All contracts defined; tests passing |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. All payment providers disabled by default.
5. Webhook signature verification mandatory per provider.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define provider adapter interfaces
2. Implement configuration-driven provider selection
3. Add webhook signature verification for each provider
4. Create integration call audit logging
5. Add circuit breaker for external service failures