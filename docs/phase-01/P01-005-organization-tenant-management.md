# P01-005 — Organization & Tenant Management

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-005  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Organization & Tenant Management Assessment

### 1.1 What Already Exists

InvoiceTruth already carries substantial multi-tenancy scaffolding:

#### Database Schema
| Migration | Tables created | Notes |
|-----------|---------------|-------|
| `0003_organizations_memberships_roles.py` | organizations, memberships, roles | Multi-tenancy foundation: organizations, memberships, roles |

All tenant-scoped tables carry `organization_id` foreign keys to `organizations.id`. Timestamps are `DateTime(timezone=True)`.

#### Domain Models (`backend/src/invoicetruth/db/models.py`)
Defines ORM models for:
- **Organization** — Tenant/organization entity
- **Membership** — User-organization membership with roles
- **Role** — Role definitions with permissions
- **RolePermission** — Role-permission assignments

#### Service layer (`backend/src/invoicetruth/identity/`, `backend/src/invoicetruth/auth/`)
| Service | Responsibility | State |
|-----------|---------------|-------|
| `identity/tenant_context.py` | Tenant context extraction and validation | Implemented |
| `auth/authorization.py` | Authorization service with capability checks | Implemented with `ORGANIZATION_PERMISSIONS` |

---

## 2. Organization & Tenant Management Requirements

| ID | Requirement |
|----|-------------|
| T-01 | Multi-tenant architecture with `organization_id` foreign key on all tenant tables |
| T-02 | Organization creation with unique slug/name |
| T-03 | Membership management (invite, accept, reject, revoke) |
| T-04 | Role-based permissions (owner, admin, member, viewer, etc.) |
| T-05 | Seat-based access control (optional, for future plans) |
| T-06 | Cross-tenant isolation (queries must filter by `organization_id`) |
| T-07 | Organization settings and billing contact |
| T-08 | Default organization for new users |

---

## 3. Organization Lifecycle

| Operation | Description |
|-----------|-------------|
| Create | New organization with owner user and default roles |
| Read | Organization details with membership count |
| Update | Organization name, slug, settings, billing contact |
| Deactivate | Soft-disable organization (no data deletion) |
| Reactivate | Restore deactivated organization |

---

## 4. Membership Lifecycle

| Operation | Description |
|-----------|-------------|
| Invite | Send invitation to user with role assignment |
| Accept | User accepts invitation and joins organization |
| Reject | User declines invitation |
| Revoke | Admin removes member from organization |
| Leave | Member voluntarily leaves organization |
| Role Change | Admin updates member role |

---

## 5. Role & Permission Model

| Role | Permissions | Description |
|------|-------------|-------------|
| Owner | All permissions | Organization creator, full control |
| Admin | All except billing deletion | Manage org, users, settings |
| Member | Read + limited write | Day-to-day operations |
| Viewer | Read-only | Dashboard and reports only |
| Billing Manager | `financial.read`, `payment.manage` | Billing and invoices |
| Auditor | `audit.read` | Audit logs and compliance reports |

---

## 6. Tenant Isolation Requirements

| ID | Requirement |
|----|-------------|
| TI-1 | All tenant tables must have `organization_id` column with FK to `organizations.id` |
| TI-2 | All SELECT queries must include `WHERE organization_id = ?` |
| TI-3 | Row-level locking (`SELECT ... FOR UPDATE`) for concurrent updates |
| TI-4 | Cross-tenant data access must be rejected with 403 |
| TI-5 | No tenant data leakage in API responses |
| TI-6 | Shared/reference data (currencies, tax codes) exempt from tenant isolation |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

1. Remove duplicate class definitions causing SQLAlchemy mapper conflicts
2. Remove `metadata` as a column name (reserved in SQLAlchemy Declarative API)
3. Add missing foreign key constraints with RESTRICT/CASCADE
4. Add indexes on `organization_id`, `user_id`, `email`, `email_lower`
5. Add check constraints on boolean/enum fields

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `email_verification_tokens` | Email verification tokens with expiry |
| `password_reset_tokens` | Password reset tokens with expiry |
| `invitation_tokens` | Invitation tokens with expiry |

### 7.3 Indexes / constraints

- Tenant-scoped indexes on `organization_id`
- Unique constraints: email, username, invitation token
- Foreign keys with RESTRICT/CASCADE as appropriate
- Check constraints on boolean/enum fields

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET/POST /api/v1/organizations` — Organization CRUD
- `GET/PUT/DELETE /api/v1/organizations/{id}` — Organization detail
- `GET/POST /api/v1/organizations/{id}/memberships` — Membership management
- `GET/PUT/DELETE /api/v1/organizations/{id}/memberships/{user_id}` — Membership detail
- `POST /api/v1/organizations/{id}/invitations` — Invite member
- `POST /api/v1/invitations/{token}/accept` — Accept invitation
- `GET /api/v1/organizations/{id}/settings` — Organization settings
- `PUT /api/v1/organizations/{id}/settings` — Update settings

### 8.2 Authorization

All endpoints require authenticated session + organization context + relevant capability (`organization.read`, `membership.read`, `membership.write`).

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-004 | Blueprint, domain model, auth schema | Schema migrates cleanly; auth APIs registered |
| **P01-005** | Organization & tenant management | Multi-tenant isolation verified |
| P01-006 to P01-010 | RBAC, background jobs, audit, security | Authorization and security hardened |
| P01-011 to P01-018 | Integration contracts, testing | Contracts defined; tests passing |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Cross-tenant data access must be rejected.
5. Server-side authorization enforcement.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Review organization & tenant management design
2. Verify all tenant tables have `organization_id` FK
3. Implement membership invite/accept flow
4. Add role-based permission checks to all API endpoints
5. Add integration tests for cross-tenant isolation