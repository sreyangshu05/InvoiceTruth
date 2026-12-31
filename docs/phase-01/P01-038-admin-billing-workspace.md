# P01-038 — Admin Billing Workspace Integration

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-038  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Admin Billing Workspace Assessment

InvoiceTruth already carries AdminControl scaffolding:

- `backend/src/invoicetruth/admincontrol/` — AdminControl module
- `ADMINCONTROL_PHASE17_COMPLETION_REPORT.md` — Phase 17 completion report
- Role-based permissions including `financial.read`, `payment.manage`, `financial.adjust`, `audit.read`

---

## 2. Admin Billing Workspace Requirements

| ID | Requirement |
|----|-------------|
| AW-01 | Admin dashboard showing all organizations' billing status |
| AW-02 | Cross-organization invoice management |
| AW-03 | Subscription management across all orgs |
| AW-04 | Revenue analytics across all organizations |
| AW-05 | Dunning management for all failed payments |
| AW-06 | Refund approval workflow |
| AW-07 | Tax configuration management |
| AW-08 | Audit log access for compliance |
| AW-09 | Role-based access (`financial.adjust`, `audit.read`) |

---

## 3. Admin Workspace Pages

| Page | Path | Description | Required Capability |
|------|------|-------------|-------------------|
| Admin Dashboard | `/admin/billing` | Overview of all org billing | `financial.read` |
| Organization Billing | `/admin/billing/orgs/{id}` | Per-org billing details | `financial.read` |
| Invoice Management | `/admin/billing/invoices` | Cross-org invoice CRUD | `financial.adjust` |
| Subscription Management | `/admin/billing/subscriptions` | Cross-org subscription CRUD | `financial.adjust` |
| Refund Approvals | `/admin/billing/refunds` | Refund approval queue | `financial.adjust` |
| Dunning Management | `/admin/billing/dunning` | Failed payment recovery | `financial.adjust` |
| Revenue Analytics | `/admin/billing/analytics` | MRR, ARR, churn | `audit.read` |
| Audit Logs | `/admin/billing/audit` | Billing audit trail | `audit.read` |

---

## 4. Admin Capabilities

| Capability | Description | Roles |
|------------|-------------|-------|
| `financial.read` | View billing data | Billing Manager, Owner, Admin, Auditor |
| `financial.adjust` | Modify billing data | Billing Manager, Owner, Admin |
| `payment.manage` | Manage payments | Billing Manager, Owner, Admin |
| `audit.read` | View audit logs | Auditor, Owner |
| `policy.configure` | Configure policies | Owner |

---

## 5. Cross-Organization Operations

| Operation | Description | Authorization |
|-----------|-------------|---------------|
| View all orgs | List organizations with billing status | `financial.read` |
| Manage any subscription | Create/upgrade/cancel any org subscription | `financial.adjust` |
| Approve any refund | Approve refunds for any org | `financial.adjust` |
| View any invoice | View invoices for any org | `financial.read` |
| Export any data | Export billing data for any org | `audit.read` |

---

## 6. Database Implementation Plan

### 6.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for admin billing workspace.

### 6.2 New tables needed

| Table | Purpose |
|-------|---------|
| `admin_actions` | Admin action audit log |

### 6.3 Indexes / constraints

- Index on `(organization_id, created_at)` for admin action queries
- Index on `actor_id` for admin accountability
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `actor_id` → `users.id`

---

## 7. API Implementation Plan

### 7.1 Endpoint groups

- `GET /api/v1/admin/billing/organizations` — List all orgs with billing status
- `GET /api/v1/admin/billing/organizations/{id}` — Get org billing detail
- `GET /api/v1/admin/billing/invoices` — List all invoices across orgs
- `GET /api/v1/admin/billing/subscriptions` — List all subscriptions across orgs
- `GET /api/v1/admin/billing/refunds` — List pending refund approvals
- `POST /api/v1/admin/billing/refunds/{id}/approve` — Approve refund
- `GET /api/v1/admin/billing/analytics` — Get cross-org revenue analytics
- `GET /api/v1/admin/billing/audit` — Get billing audit log

### 7.2 Authorization

All endpoints require authenticated session + relevant capability (`financial.read`, `financial.adjust`, `audit.read`, `policy.configure`).

---

## 8. Production-Readiness Roadmap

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
| P01-035 | Dunning policies & failed payment recovery | Retry scheduling; escalation; suspension |
| P01-036 | Revenue analytics | MRR/ARR tracking; churn calculation; snapshots |
| P01-037 | Customer billing dashboard UI | Backend-driven UI for customers |
| **P01-038** | Admin billing workspace integration | Cross-org billing management for admins |
| P01-039 to P01-044 | Final completion | Production readiness, runbooks, final audit |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Admin actions require `financial.adjust` or `audit.read` capability.
5. All admin actions logged in audit trail.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define admin billing workspace pages and routes
2. Implement cross-organization billing management endpoints
3. Add refund approval workflow for admins
4. Create admin audit action logging
5. Add role-based access control for admin workspace