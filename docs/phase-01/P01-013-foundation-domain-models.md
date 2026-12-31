# P01-013 — Foundation Domain Models

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-013  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Domain Model Assessment

InvoiceTruth already carries domain models:

#### Domain Models (`backend/src/invoicetruth/db/models.py`)
Defines ORM models for:
- **User** — User account with authentication fields
- **Organization** — Tenant/organization entity
- **Membership** — User-organization membership with roles
- **Role** — Role definitions with permissions
- **RolePermission** — Role-permission assignments
- **BrowserSession** — Session management with OIDC support
- **IdentityWorkflow** — Identity workflow state management

---

## 2. Domain Model Requirements

| ID | Requirement |
|----|-------------|
| DM-01 | `metadata` renamed to `meta_data` (SQLAlchemy reserve) |
| DM-02 | Timezone-aware timestamps (`DateTime(timezone=True)`) |
| DM-03 | `organization_id` FK on all tenant tables |
| DM-04 | UUID primary keys |
| DM-05 | Decimal-safe monetary fields (`Numeric(19,4)`) |
| DM-06 | ISO 4217 currency codes (`String(3)`) |
| DM-07 | No duplicate class definitions |
| DM-08 | Proper cascade rules on foreign keys |

---

## 3. Domain Model Definitions

### User Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `email` | String(255) | Unique, indexed, lowercase |
| `email_verified` | Boolean | Default false |
| `password_hash` | String(255) | Not nullable |
| `full_name` | String(255) | Optional |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### Organization Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `name` | String(255) | Not nullable |
| `slug` | String(100) | Unique, indexed |
| `billing_email` | String(255) | Optional |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### Membership Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `user_id` | UUID | FK to users.id, not nullable |
| `organization_id` | UUID | FK to organizations.id, not nullable |
| `role_id` | UUID | FK to roles.id, not nullable |
| `created_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

---

## 4. Model Relationships

| Relationship | Type | Cascade |
|--------------|------|---------|
| User → Memberships | One-to-many | Cascade delete |
| Organization → Memberships | One-to-many | Cascade delete |
| Role → RolePermissions | One-to-many | Cascade delete |
| Membership → Role | Many-to-one | No cascade |

---

## 5. Database Implementation Plan

### 5.1 Fix existing migrations (`0001` through `0007`)

1. Remove duplicate class definitions causing SQLAlchemy mapper conflicts
2. Remove `metadata` as a column name (reserved in SQLAlchemy Declarative API)
3. Add missing foreign key constraints with RESTRICT/CASCADE
4. Add indexes on `organization_id`, `user_id`, `email`, `email_lower`
5. Add check constraints on boolean/enum fields

### 5.2 New tables needed

| Table | Purpose |
|-------|---------|
| `email_verification_tokens` | Email verification tokens with expiry |
| `password_reset_tokens` | Password reset tokens with expiry |
| `invitation_tokens` | Invitation tokens with expiry |

### 5.3 Indexes / constraints

- Tenant-scoped indexes on `organization_id`
- Unique constraints: email, username, invitation token
- Foreign keys with RESTRICT/CASCADE as appropriate
- Check constraints on boolean/enum fields

---

## 6. Production-Readiness Roadmap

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
| **P01-013** | Foundation domain models | Domain models complete and verified |
| P01-014 to P01-018 | Integration contracts continued | All contracts defined; tests passing |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. `metadata` renamed to `meta_data` in all models.
5. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Review all domain model definitions
2. Verify no duplicate class definitions
3. Add `meta_data` column to all extensible models
4. Add proper foreign key constraints and cascades
5. Add indexes on frequently queried fields