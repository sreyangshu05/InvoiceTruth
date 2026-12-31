# P01-006 — Role-Based Access Control & Authorization

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-006  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Authorization Assessment

InvoiceTruth already carries substantial authorization scaffolding:

#### Authorization Service (`backend/src/invoicetruth/auth/authorization.py`)
Defines `ORGANIZATION_PERMISSIONS` including:
- `financial.read`, `payment.manage`, `financial.adjust`, `audit.read`, `policy.configure`
- Organization-scoped capability checks

#### Domain Models (`backend/src/invoicetruth/db/models.py`)
Defines ORM models for:
- **Role** — Role definitions with permissions
- **RolePermission** — Role-permission assignments
- **Membership** — User-organization membership with roles

---

## 2. RBAC Requirements

| ID | Requirement |
|----|-------------|
| R-01 | Role-based access control with hierarchical roles |
| R-02 | Fine-grained permissions per feature/module |
| R-03 | Role assignment per organization (multi-tenant RBAC) |
| R-04 | Permission inheritance (Owner > Admin > Member > Viewer) |
| R-05 | Custom role creation for enterprise customers |
| R-06 | Permission checks enforced server-side (never frontend-only) |
| R-07 | Audit logging for all permission changes |
| R-08 | Default deny — no implicit permissions |

---

## 3. Role Definitions

| Role | Scope | Key Capabilities |
|------|-------|------------------|
| Owner | Organization | All permissions including billing deletion, role management |
| Admin | Organization | All except billing deletion and role deletion |
| Member | Organization | Read + limited write (create invoices, upload documents) |
| Viewer | Organization | Read-only access to dashboard and reports |
| Billing Manager | Organization | `financial.read`, `payment.manage` — billing and invoices |
| Auditor | Organization | `audit.read` — audit logs and compliance reports |

---

## 4. Permission Model

| Permission | Description | Roles |
|------------|-------------|-------|
| `organization.read` | View organization details | All |
| `organization.write` | Edit organization settings | Owner, Admin |
| `organization.delete` | Delete organization | Owner |
| `membership.read` | View members | All |
| `membership.write` | Invite, remove members | Owner, Admin |
| `membership.role_change` | Change member roles | Owner, Admin |
| `financial.read` | View billing/invoices | Billing Manager, Owner, Admin |
| `financial.adjust` | Adjust invoices, refunds | Billing Manager, Owner |
| `payment.manage` | Manage payment methods | Billing Manager, Owner, Admin |
| `audit.read` | View audit logs | Auditor, Owner |
| `policy.configure` | Configure security policies | Owner |

---

## 5. Authorization Enforcement

| Layer | Enforcement Method |
|-------|-------------------|
| API Middleware | Verify authenticated session + organization context |
| Route Handler | Check capability against `ORGANIZATION_PERMISSIONS` |
| Database Query | Filter by `organization_id` (tenant isolation) |
| Frontend | UI hides unauthorized features (defense in depth only) |

**Rule:** Authorization is always enforced server-side. Frontend UI hiding is convenience only, not security.

---

## 6. Database Implementation Plan

### 6.1 Fix existing migrations (`0001` through `0007`)

1. Add missing foreign key constraints with RESTRICT/CASCADE
2. Add indexes on `organization_id`, `user_id`, `role_id`
3. Add check constraints on role/permission fields

### 6.2 New tables needed

| Table | Purpose |
|-------|---------|
| `custom_roles` | Custom roles for enterprise customers |
| `role_permission_overrides` | Permission overrides per role |

---

## 7. API Implementation Plan

### 7.1 Authorization middleware

- `GET /api/v1/auth/permissions` — List user permissions for current org
- `GET /api/v1/organizations/{id}/roles` — List roles in organization
- `POST /api/v1/organizations/{id}/roles` — Create custom role
- `GET/PUT/DELETE /api/v1/organizations/{id}/roles/{role_id}` — Role CRUD

### 7.2 Authorization check pattern

```
1. Extract organization_id from session/context
2. Retrieve user's role(s) for that organization
3. Check if role has required permission
4. Return 403 if unauthorized
5. Log authorization decision with correlation ID
```

---

## 8. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-004 | Blueprint, domain model, auth schema | Schema migrates cleanly; auth APIs registered |
| P01-005 | Organization & tenant management | Multi-tenant isolation verified |
| **P01-006** | RBAC & authorization | All endpoints protected; default deny verified |
| P01-007 to P01-010 | Background jobs, audit, security, testing | Infrastructure complete |
| P01-011 to P01-018 | Integration contracts, testing | Contracts defined; tests passing |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Default deny — no implicit permissions.
5. Server-side authorization enforcement (never frontend-only).
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Review RBAC role and permission matrix
2. Implement authorization middleware for all API routes
3. Add integration tests for permission enforcement
4. Verify default deny behavior on all endpoints
5. Add audit logging for permission changes