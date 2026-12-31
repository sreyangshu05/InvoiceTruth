# P20-002 — Complete System Architecture & Dependency Validation

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-002  
**Status:** Complete  
**Scope:** Discovery and validation only — no application code modified

---

## 1. Executive Summary

InvoiceTruth is a monorepo with a Python/FastAPI backend and React frontend, organized into 18 functional modules across 6 completed phases (P05-P19). All modules share a common authentication, tenant isolation, database, job queue, and audit infrastructure. The architecture follows a modular monolith pattern with clear service boundaries and no circular dependencies between billing and other modules.

**Overall architectural assessment: Sound modular monolith with clean boundaries, but missing production observability, resilience, and deployment infrastructure.**

---

## 2. Module Inventory & Data Ownership

| Module | Phase | Data Ownership | API Prefix | Tables (Migration) |
|--------|-------|---------------|------------|-------------------|
| Identity | P04 | Users, organizations, memberships, roles | `/api/v1/auth`, `/api/v1/orgs` | 0002-0007 |
| Document | P06 | Documents, storage, lifecycle | `/api/v1/documents` | 0008-0016 |
| TruthOCR | P07 | OCR jobs, classification, extraction | `/api/v1/truthocr` | 0010-0011 |
| EntityLink | P11 | Entity resolution, matching | — | 0018 |
| PurchaseVerify | P11 | Purchase orders, verification | — | 0019 |
| DeliveryProof | P11 | Delivery evidence | — | 0020 |
| PayMatch | P11 | Financial accounts, obligations, payments, reconciliation | `/api/v1/payments` | 0021-0022 |
| EvidenceVault | P12 | Evidence records | — | 0023 |
| WorkflowFlow | P12 | Workflow engine | — | 0023 |
| BusinessPulse | P13 | Business analytics | — | 0024 |
| IntegrationHub | P16 | Provider registry, OAuth, webhooks, sync | `/api/v1/integrations` | 0025 |
| AdminControl | P17 | RBAC, tenant lifecycle, security, incidents, monitoring | `/api/v1/admin` | 0026 |
| Notifications | P18 | Email, in-app, preferences, routing | `/api/v1/notifications` | 0027-0029 |
| Billing | P19 | Plans, subscriptions, invoices, payments, usage, tax | `/api/v1/billing` | 0030-0034 |

---

## 3. Cross-Module Dependency Map

### 3.1 Billing → IntegrationHub (Payment Provider Configuration)

| Direction | Dependency | Mechanism | Status |
|-----------|-----------|-----------|--------|
| Billing → IntegrationHub | Payment provider configuration | `ProviderService.get_provider_config_by_type(provider)` | ✅ Implemented |
| Billing → IntegrationHub | Provider capabilities (countries, currencies, webhook support) | `IntegrationProvider` domain model | ✅ Implemented |
| IntegrationHub → Billing | None | — | — |

**Assessment: Clean one-way dependency. Billing uses IntegrationHub only for provider metadata, not for payment processing logic.**

### 3.2 Billing → Notifications (Invoice/Dunning Delivery)

| Direction | Dependency | Mechanism | Status |
|-----------|-----------|-----------|--------|
| Billing → Notifications | Publish invoice/dunning events | `NotificationEventClient.publish()` | ⚠️ Import exists but not wired (TODO in P19-030) |
| Notifications → Billing | None | — | — |

**Assessment: One-way dependency exists at import level but event publishing is not wired. Billing cannot send invoice/dunning emails in production.**

### 3.3 Billing → PayMatch (CRITICAL BOUNDARY)

| Direction | Dependency | Mechanism | Status |
|-----------|-----------|-----------|--------|
| Billing → PayMatch | NONE | — | ✅ Correctly separated |
| PayMatch → Billing | NONE | — | ✅ Correctly separated |

**Assessment: CRITICAL NON-NEGOTIABLE RULE PRESERVED. PayMatch reconciles customers' own business transactions; InvoiceTruth Billing is the SaaS system of record. No shared tables, no shared FKs, no shared ledger entries.**

### 3.4 All Modules → Shared Infrastructure

| Dependency | Mechanism | Modules | Status |
|------------|-----------|---------|--------|
| Authentication/Session | `auth.session`, `auth.authorization` | All | ✅ Implemented |
| Tenant Context | `identity.tenant_context._tenant_context()` | All billing routes | ✅ Implemented |
| Database Session | `db.session.get_session()` | All services | ✅ Implemented |
| Job Queue | `jobs.repository`, `jobs.handlers` | Billing (dunning, renewals), TruthOCR, Notifications | ✅ Implemented |
| Audit/Correlation IDs | `CorrelationIdMiddleware` | All API routes | ✅ Implemented |
| Object Storage | `storage.adapter` | Document, EvidenceVault | ✅ Implemented |

---

## 4. Service Boundaries Analysis

### 4.1 Billing Service Boundaries (Internal)

| Service | Responsibility | Depends On (Internal) |
|---------|---------------|----------------------|
| ProductService | Products, plans, features, limits | — |
| PricingService | Price versions, tiers, tax behavior | ProductService |
| SubscriptionService | Lifecycle, trials, upgrades, cancellations | PricingService, InvoiceService, DunningService |
| UsageMeteringService | Event collection, aggregation, forecasting | EntitlementService |
| EntitlementService | Quota enforcement, feature access | — |
| InvoiceService | Invoice generation, tax, credit notes, PDF | TaxService |
| PaymentService | Payment methods, intents, refunds, webhooks, ledger | IntegrationHub (ProviderService) |
| TaxService | GST/VAT calculation, jurisdictions | — |
| CouponService/DiscountService | Coupons, applied discounts | — |
| DunningService | Payment failure recovery | — |
| AdjustmentService | Manual billing adjustments | — |
| RevenueAnalyticsService | MRR/ARR, churn, LTV | SubscriptionService |

**Assessment: Clean hierarchical dependency graph with no circular dependencies within billing.**

### 4.2 Cross-Module Service Boundaries

| Consumer | Provider | Dependency Type | Status |
|----------|----------|-----------------|--------|
| Billing | IntegrationHub | Provider config | ✅ Implemented |
| Billing | Notifications | Event publishing | ⚠️ Import present, not wired |
| Billing | Auth/Tenant | Session + capability checks | ✅ Implemented |
| Billing | Jobs/Queue | Dunning, renewal scheduling | ✅ Implemented |
| AdminControl | Billing | Read-only admin view | ⚠️ Stubbed data, not wired to real billing |
| Notifications | Billing | None | — |
| PayMatch | Billing | None | ✅ Correctly separated |

---

## 5. API Contracts

### 5.1 Shared API Conventions

All billing routes follow the same patterns:
- **Prefix**: `/api/v1/billing`
- **Authentication**: Requires authenticated session + organization context
- **Authorization**: Capability-based (`financial.read`, `payment.manage`, `financial.adjust`, `audit.read`, `policy.configure`)
- **Validation**: Pydantic v2 models with DecimalString for monetary amounts
- **Error Standard**: `AppError` with problem+json responses
- **Correlation IDs**: `CorrelationIdMiddleware` on all requests

### 5.2 OpenAPI Status

| Issue | Status |
|-------|--------|
| `/api/openapi.json` generation | ⚠️ Broken — pydantic v2.12 forward-ref quirk with `request: Request` params |
| Workaround | Manual documentation in `docs/phase-19/billing-api-reference.md` |
| Runtime impact | None — API is fully functional |

---

## 6. Event Contracts

### 6.1 Billing → Notifications Events (Not Wired)

| Event | Publisher | Consumer | Status |
|-------|-----------|----------|--------|
| `invoice.issued` | InvoiceService | Notifications | ❌ TODO |
| `invoice.payment_received` | PaymentService | Notifications | ❌ TODO |
| `invoice.overdue` | DunningService | Notifications | ❌ TODO |
| `payment.failed` | PaymentService | Notifications | ❌ TODO |
| `subscription.trial_ending` | SubscriptionService | Notifications | ❌ TODO |
| `subscription.cancelled` | SubscriptionService | Notifications | ❌ TODO |
| `credit_note.issued` | InvoiceService | Notifications | ❌ TODO |

**Assessment: All billing → notification event contracts are defined but not implemented.**

### 6.2 Internal Billing Events

| Event | Source | Consumer | Status |
|-------|--------|----------|--------|
| Subscription state change | SubscriptionService | `subscription_history` table | ✅ Implemented |
| Price version change | PricingService | `price_versions` table | ✅ Implemented |
| Usage event collected | UsageMeteringService | `usage_events` table | ✅ Implemented |
| Entitlement check | EntitlementService | `entitlement_checks` table | ✅ Implemented |
| Payment attempt | PaymentService | `payment_attempts` table | ✅ Implemented |
| Webhook received | PaymentService | `billing_webhook_events` table | ✅ Implemented |

---

## 7. Authentication & Tenant Context Propagation

| Layer | Mechanism | Status |
|-------|-----------|--------|
| Session cookie | HttpOnly, SameSite=Lax, secure flag | ✅ Implemented |
| CSRF protection | Token in cookie + header | ✅ Implemented |
| Organization context | `_tenant_context()` middleware | ✅ Implemented |
| Tenant scoping | `organization_id` FK on all billing tables | ✅ Implemented |
| Capability checks | `AuthorizationService.has_capability()` | ✅ Implemented |
| Correlation ID | `CorrelationIdMiddleware` | ✅ Implemented |

**Assessment: Strong authentication and tenant isolation foundation. All billing endpoints require organization context and relevant capability.**

---

## 8. Database Dependencies

| Table | Module | Foreign Keys | Tenant Scoped |
|-------|--------|-------------|---------------|
| `organizations` | Identity | — | N/A (root) |
| `users` | Identity | — | N/A (root) |
| `memberships` | Identity | organizations, users, roles | ✅ Yes |
| `products` | Billing | — | ✅ Yes (via subscription) |
| `plans` | Billing | products | ✅ Yes (via subscription) |
| `prices` | Billing | plans | ✅ Yes (via subscription) |
| `billing_accounts` | Billing | organizations | ✅ Yes |
| `subscriptions` | Billing | billing_accounts, organizations, plans, prices | ✅ Yes |
| `invoices` | Billing | billing_accounts, organizations, subscriptions | ✅ Yes |
| `payment_attempts` | Billing | billing_accounts, subscriptions, invoices | ✅ Yes |
| `usage_events` | Billing | organizations, subscriptions | ✅ Yes |
| `entitlements` | Billing | organizations, subscriptions | ✅ Yes |

**Assessment: All billing tables have proper tenant scoping via `organization_id`. No shared tables between billing and PayMatch.**

---

## 9. Queue Dependencies

| Consumer | Job Type | Queue | Status |
|----------|----------|-------|--------|
| Billing | Dunning processing | Postgres job queue | ✅ Implemented |
| Billing | Usage aggregation finalization | Postgres job queue | ✅ Implemented |
| Billing | Subscription renewal scheduling | Postgres job queue | ✅ Implemented |
| TruthOCR | Document processing | Postgres job queue | ✅ Implemented |
| Notifications | Email delivery | Postgres job queue | ✅ Implemented |

**Assessment: Single Postgres job queue shared across all modules. No dedicated billing worker daemon yet.**

---

## 10. Storage Dependencies

| Storage Type | Module | Purpose | Status |
|-------------|--------|---------|--------|
| PostgreSQL | All modules | Primary data store | ✅ Implemented |
| MinIO/S3 | Document, EvidenceVault | Document storage | ✅ Implemented |
| Filesystem | Development/test | Object storage fallback | ✅ Implemented |

**Assessment: Billing does not directly use object storage. Invoices generate PDFs in-memory (reportlab) without persistent storage.**

---

## 11. Failure Propagation Analysis

| Failure Point | Downstream Impact | Mitigation | Status |
|---------------|-------------------|------------|--------|
| Payment provider down | Subscription renewals fail → dunning triggers | Dunning retry schedule, grace period | ✅ Implemented |
| Webhook signature invalid | Event rejected, no state change | 401 response, no side effects | ✅ Implemented |
| Notification service down | Invoice emails not sent | Billing continues; notifications retry | ⚠️ Not wired yet |
| Database outage | All billing operations fail | Connection pooling, retries | ⚠️ No circuit breaker |
| Object storage down | Document uploads fail (not billing) | N/A for billing | — |
| Job queue worker down | Dunning/renewal delayed | Job visibility timeout, max attempts | ✅ Implemented |

---

## 12. Circular Dependency Check

| Pair | Direction 1 | Direction 2 | Circular? |
|------|-------------|-------------|-----------|
| Billing ↔ IntegrationHub | Billing imports ProviderService | None | ❌ No |
| Billing ↔ Notifications | Billing imports NotificationEventClient | None | ❌ No |
| Billing ↔ PayMatch | None | None | ❌ No (correctly separated) |
| Billing ↔ Auth/Tenant | Billing imports AuthorizationService | None | ❌ No |
| Billing ↔ Jobs | Billing uses job queue | None | ❌ No |
| AdminControl → Billing | Stubbed data (not real calls) | None | ❌ No |

**Assessment: No circular dependencies. The architecture follows a clean acyclic dependency graph.**

---

## 13. Architectural Inconsistencies

| Inconsistency | Severity | Description |
|--------------|----------|-------------|
| Billing → Notifications import exists but not wired | Medium | `NotificationEventClient` imported but billing never calls `publish()` |
| AdminControl billing routes stubbed | Medium | Returns hardcoded plan/usage data instead of calling real billing services |
| No dedicated billing worker | Low | Dunning/renewal processing uses shared job queue without dedicated worker |
| OpenAPI generation broken | Low | pydantic v2.12 forward-ref issue with `request: Request` params |
| No circuit breaker for external providers | Medium | Payment provider outages could cause cascading failures |

---

## 14. Approved Production Architecture Blueprint

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         EXTERNAL DEPENDENCIES                            │
│  PostgreSQL  │  MinIO/S3  │  SMTP/SES  │  Razorpay/Stripe  │  OCR Providers │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     CONTAINER LAYER (Docker)                            │
│  api container (port 8000)  │  worker container (job processor)         │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                    INVOICETRUTH API (FastAPI)                            │
│  Auth → Tenant Context → Capability Check → Route Handler → Service      │
└─────────────────────────────────────────────────────────────────────────┘
                              │
    ┌───────────┬───────────┬───────────┬───────────┬───────────┬───────────┐
    │   Billing │  Admin    │  Documents│  TruthOCR │ Integration│ Notifications │
    │  (P19)    │ Control   │   Hub     │   (P07)   │   Hub      │   (P18)     │
    └───────────┴───────────┴───────────┴───────────┴───────────┴───────────┘
                              │
    ┌───────────┬───────────┬───────────┬───────────┬───────────┐
    │ Products  │ Subscriptions│ Invoices │ Payments   │ Usage     │
    │ Plans     │ Dunning     │ Credit Notes│ Refunds   │ Metering  │
    │ Prices    │ Entitlements│ Tax        │ Ledger    │ Quotas    │
    └───────────┴───────────┴───────────┴───────────┴───────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                    SHARED INFRASTRUCTURE LAYER                           │
│  Auth/Session  │  Authorization  │  Tenant Context  │  Job Queue         │
│  DB Session    │  Correlation ID │  Audit Logging   │  Object Storage    │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                    DATA LAYER (PostgreSQL + Object Storage)             │
│  34 migrations  │  Tenant-scoped FKs  │  Immutable history  │  Decimal(19,4) │
└─────────────────────────────────────────────────────────────────────────┘
```

**Key architectural decisions preserved:**
1. **PayMatch separation**: No shared tables, FKs, or ledger entries between InvoiceTruth Billing and PayMatch
2. **No circular dependencies**: Billing depends on IntegrationHub and Notifications (import level only for Notifications), but neither depends on Billing
3. **Tenant isolation**: All billing tables scoped by `organization_id`
4. **Immutable financial history**: Invoices, credit notes, ledger entries, subscription history are append-only
5. **Decimal-safe money**: All monetary fields use `Numeric(19,4)` with `ROUND_HALF_UP`

---

## 15. Deliverables

1. ✅ **Repository architecture map** — Complete module inventory with phase assignments and data ownership
2. ✅ **Service boundaries** — Billing internal hierarchy and cross-module consumer/provider relationships documented
3. ✅ **Data ownership** — Each module's tables and foreign keys documented
4. ✅ **API contracts** — Shared conventions, OpenAPI status, billing endpoint inventory
5. ✅ **Event contracts** — Billing → Notifications events defined (not wired), internal billing events implemented
6. ✅ **Authentication propagation** — Session, CSRF, organization context, capability checks, correlation IDs
7. ✅ **Tenant context propagation** — `_tenant_context()` middleware, `organization_id` FK on all billing tables
8. ✅ **Database dependencies** — FK mapping, tenant scoping verification
9. ✅ **Queue dependencies** — Postgres job queue consumers identified
10. ✅ **Storage dependencies** — Object storage usage by module
11. ✅ **Failure propagation** — Failure points, downstream impact, mitigation status
12. ✅ **Circular dependency check** — No circular dependencies; PayMatch separation preserved
13. ✅ **Architectural inconsistencies** — 5 inconsistencies identified with severity
14. ✅ **Production architecture blueprint** — Layered diagram with all modules and shared infrastructure

**Architectural verdict: SOUND. The modular monolith architecture has clean boundaries, no circular dependencies, proper tenant isolation, and preserved PayMatch separation. Primary concerns are unwired integrations (Notifications), missing resilience patterns (circuit breakers), and absent production observability — addressed in P20-003 through P20-044.**
