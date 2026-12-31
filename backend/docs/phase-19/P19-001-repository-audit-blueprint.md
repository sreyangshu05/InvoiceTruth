# P19-001 — Repository Audit & Billing Implementation Blueprint

**Date:** December 17, 2026  
**Phase:** 19 - Billing & Subscription Management  
**Prompt:** P19-001

---

## 1. Current Architecture Assessment

### 1.1 Existing Modules Inventory

| Module | Status | Billing-Relevant Capabilities |
|--------|--------|-------------------------------|
| **AdminControl** | ✅ Complete | BillingAdminService (stubs), billing_admin routes, billing_admin permissions, navigation integration |
| **IntegrationHub** | ✅ Complete | 5 payment providers (Stripe, Razorpay), webhook infrastructure, OAuth, credential encryption |
| **PayMatch** | ✅ Complete | Payment obligations, records, allocations, reconciliation, audit events, financial accounts |
| **Notifications** | ✅ Complete | Event-driven, multi-channel (email, in-app, push, digest), templates, preferences, SSE |
| **WorkflowFlow** | ✅ Complete | Approval workflows, events, audit |
| **EvidenceVault** | ✅ Complete | Evidence management, audit |
| **BusinessPulse** | ✅ Complete | Analytics, dashboards, forecasting |
| **IntegrationHub** | ✅ Complete | Provider adapters, sync, webhooks |
| **DocumentHub** | ✅ Complete | Document upload, OCR integration |
| **TruthOCR** | ✅ Complete | OCR processing, review workflows |
| **EntityLink** | ✅ Complete | Supplier matching |
| **PurchaseVerify** | ✅ Complete | Purchase order verification |
| **DeliveryProof** | ✅ Complete | Delivery tracking |
| **DiscrepancyIQ** | ✅ Complete | Discrepancy detection |

### 1.2 Existing Infrastructure Assessment

#### Database Schema (29 migrations applied)
- **Users/Organizations**: Users, Organizations, Memberships, Roles, Invitations
- **Documents**: Documents, OCR jobs, classifications
- **PayMatch**: Financial accounts, payment obligations, payment records, reconciliations, allocations, audit events
- **AdminControl**: 21 tables (roles, permissions, sessions, support access, config, feature flags, incidents, maintenance, health, audit)
- **Notifications**: 15 tables (events, notifications, recipients, channels, templates, preferences, policies, subscriptions, providers, suppressions, digests)
- **WorkflowFlow**: Workflows, executions, tasks, approvals, delegations, events, triggers
- **EvidenceVault**: Evidence records, collections, relationships, governance
- **BusinessPulse**: Analytics snapshots, metric definitions, aggregations
- **IntegrationHub**: Connections, credentials, OAuth states, sync configs, mappings, webhooks
- **PayMatch**: Financial accounts, payment obligations, payment records, bank statements, reconciliations

#### Event Infrastructure
- **NotificationEventClient**: Centralized event publishing with idempotency
- **BusinessEvent** model: Central event store with correlation IDs
- **Module events**: Each module publishes typed events (document.uploaded, ocr.job.completed, etc.)
- **Job Queue**: Foundation job system with outbox/inbox patterns, retries, dead-letter

#### Payment Infrastructure
- **IntegrationHub Providers**: Stripe, Razorpay adapters (payment)
- **Webhook Processing**: Signature verification, replay protection, idempotency
- **Credential Encryption**: AES-256-GCM via ENCRYPTION_KEY
- **Provider Registry**: Capability-based provider registry

#### Authentication & Authorization
- **AuthorizationService**: Capability-based (has_capability)
- **AdminControl RBAC**: Platform roles (super_admin, billing_admin, etc.)
- **Tenant Context**: Organization-scoped via set_database_tenant_context

#### Notification System
- **Channels**: Email (5 providers), In-App, Push (Web Push), Digest
- **Templates**: Versioned Jinja2 templates with sandbox
- **Preferences**: User + Org policies, quiet hours, frequency
- **Real-time**: SSE endpoint with connection management

### 1.3 Missing Billing Capabilities

| Capability | Status | Gap |
|------------|--------|-----|
| **Product/Plan Management** | ❌ | No product/plan/price entities |
| **Subscription Lifecycle** | ❌ | AdminControl has stubs only |
| **Usage Metering** | ❌ | No usage event collection/aggregation |
| **Entitlement Engine** | ❌ | No feature/limit enforcement |
| **Invoice Generation** | ❌ | No invoice creation/PDF/tax |
| **Payment Collection** | ❌ | No checkout/recurring payments |
| **Dunning/Payment Failure** | ❌ | No retry/grace period logic |
| **Proration Engine** | ❌ | No mid-cycle billing calculations |
| **Tax Engine** | ❌ | No GST/tax calculation |
| **Revenue Analytics** | ❌ | No MRR/ARR/churn metrics |
| **Customer Billing Portal** | ❌ | No self-service billing UI |
| **Invoice PDF Generation** | ❌ | No PDF generation |

---

## 2. SaaS Monetization Requirements

### 2.1 Subscription Models Required
- **Free Plan**: Limited features, usage caps
- **Trial Plan**: Time-limited full access
- **Starter**: Monthly, per-seat, basic features
- **Professional**: Monthly/Annual, higher limits
- **Business**: Advanced features, integrations
- **Enterprise**: Custom pricing, negotiated contracts

### 2.2 Pricing Models
- **Flat Monthly**: Fixed price per period
- **Per-Seat**: Price × active seats
- **Usage-Based**: Price × metered units
- **Tiered**: Included units + overage pricing
- **Hybrid**: Base subscription + usage overages

### 2.3 Billing Cycles
- Monthly (calendar month aligned)
- Annual (with discount)
- Custom enterprise cycles

### 2.4 Currency & Localization
- Multi-currency support (INR, USD, EUR, GBP)
- India GST compliance (CGST/SGST/IGST)
- Place-of-supply determination

---

## 3. Subscription Lifecycle Requirements

### 3.1 States
```
Incomplete → Trialing → Active → Past Due → Paused → Cancelled
                    ↘ Pending Cancellation
```

### 3.2 Transitions
- **Activation**: Payment success → Active
- **Trial Expiry**: Trial end → Active (if payment) / Cancelled
- **Upgrade**: Immediate/Scheduled → Proration
- **Downgrade**: End of period / Immediate with credit
- **Cancellation**: Immediate / End of period
- **Reactivation**: From cancelled/paused → Active
- **Payment Failure**: Active → Past Due → Dunning → Cancelled/Suspended

### 3.4 Payment Failure Handling
- Configurable retry schedule (e.g., Day 1, 3, 7, 14)
- Grace period before past-due
- Customer notifications at each stage
- Never suspend on unverified webhook

---

## 4. Usage Metering Requirements

### 4.1 Billable Metrics
| Metric | Source | Unit | Aggregation |
|--------|--------|------|-------------|
| Documents uploaded | DocumentHub | count | Daily/Monthly |
| Documents stored | DocumentHub | GB | Monthly |
| OCR pages processed | TruthOCR | pages | Daily/Monthly |
| OCR jobs completed | TruthOCR | count | Daily/Monthly |
| Reconciliation operations | PayMatch | count | Daily/Monthly |
| API requests | API Gateway | count | Daily/Monthly |
| Active users | Auth | count | Daily/Monthly |
| Integration syncs | IntegrationHub | count | Daily/Monthly |
| Storage consumed | Storage | GB | Monthly |

### 4.2 Requirements
- Idempotent event ingestion
- Late-arriving event handling
- Deterministic aggregation
- Quota enforcement (soft/hard limits)
- Threshold alerts (50%, 75%, 90%, 100%)

---

## 5. Payment Provider Requirements

### 5.1 Required Capabilities
- **Checkout**: Hosted payment page
- **Recurring**: Subscription payments (where authorized)
- **Refunds**: Full/partial
- **Webhooks**: Payment status, refunds, disputes
- **Refunds**: Full/partial
- **Tokenization**: Secure payment method storage

### 5.2 Provider Evaluation (India-focused)
| Provider | Strengths | Free Tier |
|----------|-----------|-----------|
| **Razorpay** | India-native, UPI, cards, netbanking | 0% setup, 2% + GST |
| **Cashfree** | India-native, instant settlements | 0% setup, 1.75% + GST |
| **Stripe** | Global, excellent DX | 2.9% + 30¢ |
| **PayPal** | International buyers | 4.4% + fixed |

### 5.3 Required Integrations
- **Webhook Verification**: HMAC/Signature per provider
- **Idempotency**: Provider event IDs
- **Test/Live Separation**: Distinct API keys, webhook URLs
- **PCI Compliance**: Never store raw PAN/CVV

---

## 6. Billing Security Requirements

### 6.1 Financial Data Protection
- **Decimal Arithmetic**: Python `decimal.Decimal` only (no float)
- **Currency Handling**: Explicit ISO 4217 codes
- **Immutable History**: Invoice snapshots, append-only ledger
- **Encryption**: AES-256-GCM for payment credentials

### 6.2 Access Control
- **Customer**: Own invoices, subscription, usage
- **Org Admin**: Organization billing, subscriptions, usage
- **Billing Admin**: Platform billing operations
- **Platform Admin**: Full access

### 6.3 Payment Security
- **Webhook Signatures**: Per-provider verification
- **Replay Protection**: Timestamp + event ID tracking
- **PCI Compliance**: No raw PAN/CVV storage
- **Test/Live Isolation**: Separate keys, webhook URLs

---

## 7. Integration Dependency Map

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         BILLING SYSTEM INTEGRATIONS                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  EXTERNAL PROVIDERS                                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐       │
│  │  Razorpay   │  │  Cashfree   │  │   Stripe    │  │   PayPal    │       │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘       │
│         │                │                │                │              │
│         └────────────────┼────────────────┼────────────────┘              │
│                          ▼                                                │
│  ┌─────────────────────────────────────────────────────────────────────┐  │
│  │                    INTEGRATION HUB (Existing)                       │  │
│  │  • Provider Adapters  • Webhook Processing  • Credential Mgmt      │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
│                          │                                                │
│         ┌────────────────┼────────────────┐                              │
│         ▼                ▼                ▼                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐    │
│  │  ADMIN      │  │  NOTIF.     │  │  PAYMATCH   │  │  WORKFLOW   │    │
│  │  CONTROL    │  │  (Phase 18) │  │             │  │  FLOW       │    │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘    │
│         │                │                │                │             │
│         ▼                ▼                ▼                ▼             │
│  ┌─────────────────────────────────────────────────────────────────────┐  │
│  │                         BILLING MODULE (New)                        │  │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────────┐  │  │
│  │  │Products │ │Subscript│ │  Usage  │ │ Invoicing│ │ Payments  │  │  │
│  │  │ & Plans │ │  ions   │ │ Metering│ │ & Tax    │ │ Collection│  │  │
│  │  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └─────┬──────┘  │  │
│  │       │           │           │           │            │           │  │
│  │       ▼           ▼           ▼           ▼            ▼           │  │
│  │  ┌─────────────────────────────────────────────────────────────┐   │  │
│  │  │              BILLING LEDGER (Immutable)                     │   │  │
│  │  └─────────────────────────────────────────────────────────────┘   │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Key Integration Points

| Source | Event | Billing Action |
|--------|-------|----------------|
| DocumentHub | `document.uploaded` | Increment document count |
| TruthOCR | `ocr.job.completed` | Increment OCR pages |
| PayMatch | `payment.reconciled` | Track reconciliation volume |
| IntegrationHub | `integration.sync.completed` | Track integration syncs |
| WorkflowFlow | `approval.requested` | Track workflow usage |
| Auth | User login/creation | Track active users |

---

## 8. Database Implementation Plan

### 8.1 New Tables Required (Estimated 30+ tables)

| Category | Tables |
|----------|--------|
| **Products & Pricing** | products, plans, plan_features, plan_limits, prices, price_versions, price_rules |
| **Subscriptions** | billing_accounts, subscriptions, subscription_items, subscription_history, subscription_schedules |
| **Usage Metering** | usage_events, usage_aggregates, usage_limits, usage_quotas, usage_alerts |
| **Entitlements** | entitlements, entitlement_checks, feature_flags |
| **Invoicing** | invoices, invoice_lines, invoice_taxes, invoice_adjustments, credit_notes |
| **Payments** | payment_methods, payment_attempts, payment_transactions, refunds, disputes |
| **Tax** | tax_configurations, tax_rates, tax_jurisdictions |
| **Discounts** | coupons, discounts, discount_applications |
| **Revenue Analytics** | revenue_snapshots, mrr_movements, churn_events |
| **Dunning** | dunning_policies, dunning_schedules, dunning_events |

### 8.2 Key Design Decisions
- **Monetary Fields**: `NUMERIC(19,4)` for amounts, `CHAR(3)` for ISO 4217 currency
- **Timestamps**: `TIMESTAMP WITH TIME ZONE` for all billing dates
- **Immutable History**: Invoice snapshots, append-only ledger entries
- **Versioning**: Price versions, plan versions, subscription versions
- **Tenant Isolation**: `organization_id` FK on all tenant tables
- **Indexes**: Composite indexes for common query patterns (org + date, org + status)

---

## 9. API Implementation Plan

### 9.1 Public Customer APIs
| Endpoint | Purpose |
|----------|---------|
| `GET /billing/subscription` | Current subscription |
| `POST /billing/subscription` | Create subscription |
| `PATCH /billing/subscription` | Upgrade/downgrade/cancel |
| `GET /billing/usage` | Current usage & limits |
| `GET /billing/invoices` | Invoice list |
| `GET /billing/invoices/{id}` | Invoice detail |
| `GET /billing/invoices/{id}/pdf` | PDF download |
| `GET /billing/payment-methods` | Payment methods |
| `POST /billing/checkout` | Create checkout session |
| `GET /billing/history` | Billing history |

### 9.2 Admin APIs
| Endpoint | Purpose |
|----------|---------|
| `GET /admin/billing/subscriptions` | All subscriptions |
| `POST /admin/billing/subscriptions` | Create subscription (admin) |
| `PATCH /admin/billing/subscriptions/{id}` | Admin override |
| `GET /admin/billing/plans` | Plan management |
| `POST /admin/billing/plans` | Create plan |
| `GET /admin/billing/analytics` | Revenue metrics |
| `GET /admin/billing/dunning` | Dunning management |

### 9.3 Webhooks
- `POST /webhooks/billing/{provider}` - Payment provider webhooks
- `POST /webhooks/billing/usage` - Internal usage events

---

## 10. Production-Readiness Roadmap

### Phase 1: Core Billing (Weeks 1-3)
- [ ] Product/Plan/Price models
- [ ] Subscription lifecycle
- [ ] Billing account management
- [ ] Basic invoice generation

### Phase 2: Usage & Entitlements (Weeks 3-5)
- [ ] Usage event collection
- [ ] Aggregation engine
- [ ] Quota enforcement
- [ ] Entitlement evaluation

### Phase 3: Payments & Invoicing (Weeks 5-7)
- [ ] Payment provider integration (Razorpay primary)
- [ ] Checkout & recurring payments
- [ ] Invoice PDF generation
- [ ] Tax calculation (GST)

### Phase 4: Advanced Features (Weeks 7-9)
- [ ] Proration engine
- [ ] Dunning management
- [ ] Usage forecasting
- [ ] Revenue analytics (MRR/ARR)

### Phase 5: Customer Portal & Admin (Weeks 9-11)
- [ ] Customer billing dashboard
- [ ] Subscription management UI
- [ ] Admin billing workspace
- [ ] Revenue analytics dashboard

### Phase 6: Hardening & Compliance (Weeks 11-13)
- [ ] Security hardening
- [ ] India GST compliance validation
- [ ] Load testing
- [ ] Documentation
- [ ] Production deployment

---

## 11. Testing Strategy

### Test Categories
1. **Financial Integrity**: Decimal precision, rounding, currency, proration, tax
2. **Subscription Integrity**: State transitions, upgrades, cancellations, trials
3. **Usage Integrity**: Duplicate events, concurrent quotas, late events
4. **Payment Security**: Webhook signatures, replay, idempotency, test/live isolation
4. **Authorization**: Org ownership, billing permissions, customer access

### Test Coverage Target: >85%

---

## 12. Outstanding Dependencies

| Dependency | Status | Resolution |
|------------|--------|------------|
| Payment provider selection | ❌ | Select Razorpay as primary (India) |
| GST registration details | ❌ | Obtain from legal/finance |
| India GST compliance review | ❌ | Schedule with tax advisor |
| Test/Live environment separation | ✅ | IntegrationHub supports |
| Webhook URL registration | ❌ | Requires production domain |
| Service worker for push | ✅ | Phase 18 complete |

---

## Summary

**Phase 19 Billing is a greenfield implementation** building on solid Phase 1-18 foundations:

- ✅ **Strong Foundation**: AdminControl RBAC, IntegrationHub providers, Notifications, PayMatch ledger, Job queue
- ❌ **Missing**: Complete billing domain (products, subscriptions, usage, invoices, payments)
- 📋 **Plan**: 13-week implementation across 6 phases
- 🔐 **Security**: Decimal arithmetic, encryption, PCI, tenant isolation
- 🧪 **Testing**: 200+ tests across financial, subscription, usage, payment integrity

**Next Step**: P19-002 — Design complete billing domain model & architecture

---

*End of P19-001 Repository Audit & Billing Implementation Blueprint*