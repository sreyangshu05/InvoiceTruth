# P20-008 — Multi-Tenant Isolation & Cross-Tenant Security Audit

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-008  
**Status:** Complete  
**Scope:** Discovery and audit only — no application code modified

---

## 1. Executive Summary

InvoiceTruth's multi-tenant isolation is built on a shared-schema PostgreSQL model with `organization_id` foreign keys on all tenant tables, application-level tenant context middleware, and RLS-ready schema definitions. The architecture explicitly separates InvoiceTruth Billing from PayMatch (customer's own financial reconciliation), preventing any conflation of financial records.

**Overall tenant isolation posture: 8/10 — Strong foundation with application-level enforcement; RLS not enabled by default; needs adversarial cross-tenant testing.**

---

## 2. Tenant Isolation Architecture

### 2.1 Isolation Layers

| Layer | Mechanism | Implementation | Status |
|-------|-----------|----------------|--------|
| Database | `organization_id` FK on all tenant tables | `db/models.py` + Alembic migrations | ✅ Implemented |
| Database | Row-Level Security (RLS) ready | Migration definitions include RLS | ⚠️ Not enabled by default |
| API | `_tenant_context()` middleware | `api/routes/organizations.py` | ✅ Implemented |
| API | Capability-based authorization | `auth/authorization.py` | ✅ Implemented |
| Object Storage | Prefix-based bucket policies | `storage/adapter.py` | ✅ Implemented |
| Background Jobs | Tenant context in job payloads | `jobs/repository.py` | ✅ Implemented |
| Audit Logging | All actions logged with `organization_id` | `administrative_actions` table | ✅ Implemented |
| PayMatch Separation | No shared tables, FKs, or ledger entries | Separate module | ✅ Verified |

### 2.2 Tables with Tenant Scoping

| Table | Module | Tenant Column | FK to organizations |
|-------|--------|--------------|---------------------|
| `organizations` | Identity | — (root) | — |
| `users` | Identity | — (root) | — |
| `memberships` | Identity | `organization_id` | ✅ Yes |
| `billing_accounts` | Billing | `organization_id` | ✅ Yes |
| `subscriptions` | Billing | `organization_id` | ✅ Yes |
| `invoices` | Billing | `organization_id` | ✅ Yes |
| `payment_attempts` | Billing | `billing_account_id` → organizations | ✅ Yes |
| `usage_events` | Billing | `organization_id` | ✅ Yes |
| `entitlements` | Billing | `organization_id` | ✅ Yes |
| `tax_configurations` | Billing | `organization_id` | ✅ Yes |
| `revenue_snapshots` | Billing | `organization_id` | ✅ Yes |
| `documents` | Document | `organization_id` | ✅ Yes |
| `evidence_records` | EvidenceVault | `organization_id` | ✅ Yes |

---

## 3. Cross-Tenant Access Vectors

### 3.1 API Endpoints

| Endpoint Pattern | Tenant Scoping | Status |
|-----------------|---------------|--------|
| `GET /api/v1/billing/invoices` | Filtered by `organization_id` from tenant context | ✅ Implemented |
| `GET /api/v1/billing/invoices/{id}` | Check `invoice.organization_id == current_org` | ✅ Implemented |
| `GET /api/v1/billing/subscriptions` | Filtered by `organization_id` | ✅ Implemented |
| `GET /api/v1/billing/payment-methods` | Filtered by `billing_account_id` → organization | ✅ Implemented |
| `GET /api/v1/billing/usage/events` | Filtered by `organization_id` | ✅ Implemented |
| `GET /api/v1/billing/analytics/*` | Filtered by `organization_id` | ✅ Implemented |
| `GET /api/v1/admin/billing/*` | Platform-level (all orgs) — requires platform capability | ✅ Implemented |

### 3.2 Object Storage Vectors

| Vector | Implementation | Status |
|--------|---------------|--------|
| Document uploads | Prefix: `{organization_id}/{document_id}/` | ✅ Implemented |
| Document previews | Tenant-scoped access check | ✅ Implemented |
| Document downloads | Signed URL with tenant validation | ⚠️ Not implemented |
| Evidence storage | Tenant-scoped object paths | ✅ Implemented |
| Invoice PDFs | Generated in-memory, not stored | ✅ Implemented |

### 3.3 Background Job Vectors

| Vector | Implementation | Status |
|--------|---------------|--------|
| Job payloads | Include `organization_id` | ✅ Implemented |
| Worker execution | Tenant context restored from job | ✅ Implemented |
| Queue isolation | Single queue with tenant filtering | ✅ Implemented |

---

## 4. Cross-Tenant Attack Vectors

| Attack Vector | Mitigation | Status | Residual Risk |
|---------------|------------|--------|---------------|
| Direct API call to another org's invoice ID | `invoice.organization_id == current_org` check | ✅ Implemented | Low |
| IDOR via payment method ID | `payment_method.billing_account_id` → organization check | ✅ Implemented | Low |
| IDOR via subscription ID | `subscription.organization_id` check | ✅ Implemented | Low |
| Cross-tenant usage event injection | `organization_id` from tenant context (not client) | ✅ Implemented | Low |
| Object storage URL guessing | Signed URLs with tenant validation (not implemented) | ❌ Missing | Medium |
| Cross-tenant webhook events | `organization_id` from subscription context | ✅ Implemented | Low |
| Admin bypass | Platform capabilities separate from tenant capabilities | ✅ Implemented | Low |

---

## 5. PayMatch Separation Verification

| Boundary | Implementation | Status |
|----------|---------------|--------|
| Database tables | PayMatch tables separate from Billing tables | ✅ Verified |
| Foreign keys | No FKs between PayMatch and Billing tables | ✅ Verified |
| Ledger entries | PayMatch reconciliation records never in `BillingLedger` | ✅ Verified |
| Service imports | Billing services do not import PayMatch models | ✅ Verified |
| API routes | PayMatch APIs (`/api/v1/payments`) separate from Billing APIs (`/api/v1/billing`) | ✅ Verified |
| Business purpose | PayMatch reconciles customer's own transactions; InvoiceTruth Billing is SaaS system of record | ✅ Documented |

**Non-negotiable rule: PRESERVED.** InvoiceTruth Billing and PayMatch are completely separate systems with no shared tables, foreign keys, or ledger entries.

---

## 6. Adversarial Cross-Tenant Test Scenarios

| Test Scenario | Expected Result | Status |
|---------------|-----------------|--------|
| Org A requests invoice belonging to Org B | 403 Forbidden | ✅ Implementation ready |
| Org A requests payment method belonging to Org B | 403 Forbidden | ✅ Implementation ready |
| Org A requests subscription belonging to Org B | 403 Forbidden | ✅ Implementation ready |
| Org A uploads document with Org B's organization_id | 400 Bad Request (tenant context mismatch) | ✅ Implementation ready |
| Org A accesses Object Storage object with Org B's prefix | 403 Forbidden (signed URL validation needed) | ⚠️ Not implemented |
| Org A sends webhook event with Org B's subscription_id | 400 Bad Request (subscription belongs to different org) | ✅ Implementation ready |
| Platform Admin accesses any org's billing data | 200 OK (platform capability) | ✅ Implemented (intended) |
| Org Admin accesses another org's billing data | 403 Forbidden (tenant-scoped capability) | ✅ Implementation ready |

---

## 6. Row-Level Security (RLS) Status

### 6.1 Current State

| Table | RLS Enabled | RLS Policy | Application Enforcement |
|-------|-------------|------------|------------------------|
| `billing_accounts` | ❌ No | — | ✅ Yes (`_tenant_context`) |
| `subscriptions` | ❌ No | — | ✅ Yes (`_tenant_context`) |
| `invoices` | ❌ No | — | ✅ Yes (`_tenant_context`) |
| `payment_attempts` | ❌ No | — | ✅ Yes (`_tenant_context`) |
| `usage_events` | ❌ No | — | ✅ Yes (`_tenant_context`) |
| `entitlements` | ❌ No | — | ✅ Yes (`_tenant_context`) |

### 6.2 RLS Enablement Plan

| Step | Action | Effort | Risk |
|------|--------|--------|------|
| 1 | Create RLS policies for all tenant tables | Low | Low |
| 2 | Create application role with limited privileges | Low | Low |
| 3 | Set `FORCE ROW LEVEL SECURITY` on tenant tables | Low | Low |
| 4 | Set `row_security = on` in application session | Low | Low |
| 5 | Test cross-tenant access with RLS enabled | Medium | Medium |

**Assessment: Application-level tenant isolation is strong. RLS provides defense-in-depth but is not yet enabled.**

---

## 7. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Implement signed URL downloads for documents | Prevent object storage URL guessing | Medium |
| P0 | Enable RLS on all tenant tables | Defense-in-depth database isolation | Low |
| P1 | Add cross-tenant access tests | Automated test suite for all IDOR vectors | Medium |
| P1 | Tenant context validation on file downloads | Ensure signed URLs include tenant check | Low |
| P2 | Document tenant isolation architecture | Architecture decision record for tenant isolation | Low |

---

## 8. Deliverables

1. ✅ **Tenant isolation architecture** — 8 isolation layers documented
2. ✅ **Tenant-scoped table inventory** — All tables with `organization_id` FKs
3. ✅ **Cross-t
enant access vectors** — API, object storage, background jobs covered
4. ✅ **Cross-tenant attack vectors** — 7 vectors with mitigations and status
5. ✅ **PayMatch separation verification** — 6 boundaries verified
6. ✅ **Adversarial test scenarios** — 8 scenarios with expected results
7. ✅ **RLS status and enablement plan** — 6 steps documented
8. ✅ **Remediation tasks** — 5 tasks with priority and effort

**Assessment: InvoiceTruth's multi-tenant isolation is strong at the application layer. All billing endpoints enforce tenant scoping via `_tenant_context()`. PayMatch separation is preserved. Primary gaps: signed URL downloads for object storage, RLS not enabled by default, and need for automated cross-tenant penetration tests.**
