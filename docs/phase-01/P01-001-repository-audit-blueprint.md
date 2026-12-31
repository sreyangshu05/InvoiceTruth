# P01-001 — Repository Audit & Foundation Blueprint

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-001  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Foundation Architecture Assessment

### 1.1 What Already Exists

InvoiceTruth already carries substantial identity and authentication scaffolding. This is the foundation layer that Phase 01 must audit, secure, and complete before higher-phase modules (Billing, AdminControl, IntegrationHub, etc.) can depend on it.

#### Database Schema (Alembic migrations `0001` through `0007`)

| Migration | Tables created | Notes |
|-----------|---------------|-------|
| `0001_foundation_jobs.py` | Foundation jobs infrastructure | Core job scheduling infrastructure |
| `0002_users.py` | Users table | User accounts with authentication fields |
| `0003_organizations_memberships_roles.py` | Organizations, Memberships, Roles | Multi-tenancy foundation: organizations, memberships, roles |
| `0004_non_unique_contact_email.py` | Contact email uniqueness fix | Fix for contact email uniqueness constraints |
| `0005_identity_workflows.py` | Identity workflows | Identity workflow state management |
| `0006_browser_sessions_oidc.py` | Browser sessions, OIDC configuration | Session management, OIDC configuration |
| `0007_identity_bootstrap_audit.py` | Identity bootstrap, audit tables | Initial identity data, audit trail foundation |

#### Domain Models (`backend/src/invoicetruth/auth/`, `backend/src/invoicetruth/identity/`, `backend/src/invoicetruth/db/models.py`)

Defines ORM models for:
- **User** — User account with authentication fields (password hash, email, etc.)
- **Organization** — Tenant/organization entity
- **Membership** — User-organization membership with roles
- **Role** — Role definitions with permissions
- **RolePermission** — Role-permission assignments
- **BrowserSession** — Session management with OIDC support
- **IdentityWorkflow** — Identity workflow state management

**Defects identified:**
- Some models may have duplicate class definitions causing SQLAlchemy mapper conflicts
- `metadata` attribute is reserved in SQLAlchemy Declarative API — models using `metadata` as a column name will fail
- Missing domain models for some tables created in migrations (e.g., `TaxRate`, `TaxJurisdiction`, `GSTSupplyType`, `TaxExemption` referenced in billing but not defined in billing models)

#### Service layer (`backend/src/invoicetruth/auth/`, `backend/src/invoicetruth/identity/`)

| Service | Responsibility | State |
|-----------|---------------|-------|
| `auth/session.py` | Session management, CSRF verification, OIDC callback | Implemented |
| `auth/authorization.py` | Authorization service with capability checks | Implemented with `ORGANIZATION_PERMISSIONS` |
| `identity/tenant_context.py` | Tenant context extraction and validation | Implemented |
| `identity/workflows.py` | Identity workflow management | Implemented |

**Defects:**
- Some services may have duplicate imports or references to non-existent modules
- Some imports reference `billing.domain.models` for `Organization` which actually lives in `db.models`

#### API routes (`backend/src/invoicetruth/api/routes/`)

| Route file | Endpoints | Status |
|-----------|-----------|--------|
| `auth.py` | Login, register, OIDC callback, logout, invitation | Implemented |
| `organizations.py` | Organization CRUD, membership management | Implemented |
| `users.py` | User management, profile, settings | Implemented |
| `health.py` | Health check endpoint | Implemented |
| `jobs.py` | Background job management | Implemented |

**Critical gap:** None of these routers may be fully wired in `api/app.py` — need to verify registration.

#### Frontend (`apps/web/src/`)

- `apps/web/src/auth/` — Authentication contexts, login, session management
- `apps/web/src/contexts/AuthContext.tsx` — Authentication context
- `apps/web/src/contexts/OrganizationContext.tsx` — Organization context
- `apps/web/src/pages/auth/` — Login page, invitation accept page
- `apps/web/src/routes/` — LoginPage, InvitationAcceptPage, OrganizationOnboardingPage routes

---

## 2. SaaS Foundation Requirements

| ID | Requirement |
|----|-------------|
| F-01 | Multi-tenant architecture with `organization_id` on all tenant tables |
| F-02 | Authentication with session management (cookie-based, secure, HttpOnly) |
| F-03 | OIDC/OpenID Connect integration support |
| F-04 | Role-Based Access Control (RBAC) with granular permissions |
| F-05 | Organization membership management (invite, accept, leave, remove) |
| F-06 | Background job queue (PostgreSQL-based) |
| F-07 | Audit logging with correlation IDs |
| F-08 | API security (CSRF, CORS, rate limiting, input validation) |
| F-09 | Database tenant isolation (`organization_id` foreign keys on all tenant tables) |
| M-1 | No hardcoded authentication secrets — use environment variables |
| M-2 | No hardcoded subscription prices or usage limits |
| M-3 | Decimal-safe financial calculations (no floats) |
| M-4 | Server-side entitlement enforcement (never frontend-only) |

---

## 3. Authentication & Session Requirements

| Requirement | Description |
|-----------|-------------|
| A-01 | Session management with secure cookies (HttpOnly, SameSite, Secure) |
| A-02 | OIDC/OpenID Connect integration support |
| A-03 | CSRF protection on all mutating endpoints |
| A-04 | Session idle timeout and absolute timeout configuration |
| A-05 | Password hashing with Argon2id/bcrypt |
| A-06 | Password reset flow |
| A-07 | Email verification for new registrations |
| A-08 | Session correlation IDs for request tracing |

---

## 4. Organization & Tenant Management Requirements

| Requirement | Description |
|-----------|-------------|
| T-01 | Multi-tenant architecture with `organization_id` foreign key on all tenant tables |
| T-02 | Organization creation with unique slug/name |
| T-03 | Membership management (invite, accept, reject, revoke) |
| T-04 | Role-based permissions (owner, admin, member, viewer, etc.) |
| T-05 | Seat-based access control (optional, for future plans) |
| T-06 | Cross-tenant isolation (queries must filter by `organization_id`) |

---

## 5. Background Job Requirements

| Requirement | Description |
|-----------|-------------|
| J-01 | PostgreSQL-based job queue with `SKIP LOCKED` for concurrency |
| J-02 | Job states: pending, processing, completed, failed |
| J-03 | Retry with exponential backoff |
| J-04 | Dead letter queue for permanently failed jobs |
| J-05 | Worker concurrency controls |
| J-06 | Job visibility timeout |

---

## 6. Audit Logging Requirements

| Requirement | Description |
|-----------|-------------|
| A-01 | Correlation ID propagation through all requests |
| A-02 | Append-only audit log (no edits/deletes) |
| A-03 | Actor, action, entity type, entity ID, timestamp |
| A-04 | Security-relevant event logging (login, permission change, etc.) |

---

## 7. Security Requirements

| ID | Requirement |
|----|-------------|
| S-1 | No raw passwords stored — bcrypt/Argon2id hashing only |
| S-2 | No secrets in source code — environment variables only |
| S-3 | CSRF protection on all mutating endpoints |
| S-4 | CORS policy with allowed origins |
| S-5 | Rate limiting on authentication endpoints |
| S-6 | Test/live environment separation |
| S-7 | Server-side authorization enforcement (never frontend-only) |
| S-8 | Tenant isolation on all database queries |

---

## 8. Database Implementation Plan

### 8.1 Fix existing migrations (`0001` through `0007`)

1. Remove duplicate class definitions (if any) that cause SQLAlchemy mapper conflicts
2. Remove `metadata` as a column name (reserved in SQLAlchemy Declarative API)
3. Add missing foreign key constraints with RESTRICT/CASCADE
4. Add indexes on `organization_id`, `user_id`, `email`, `email_lower`
5. Add check constraints on monetary/boolean fields

### 8.2 New tables needed (if any)

| Table | Purpose |
|-------|---------|
| `email_verification_tokens` | Email verification tokens with expiry |
| `password_reset_tokens` | Password reset tokens with expiry |
| `invitation_tokens` | Invitation tokens with expiry |
| `password_reset_tokens` | Password reset tokens |

### 8.3 Indexes / constraints

- Tenant-scoped indexes on `organization_id`
- Unique constraints: email, username, invitation token
- Foreign keys with RESTRICT/CASCADE as appropriate
- Check constraints on monetary fields (>= 0)

---

## 9. API Implementation Plan

### 9.1 Register billing routers in `api/app.py`

Import and include all `auth.api.routes` routers under `/api/v1/auth`, `/api/v1/organizations`, `/api/v1/users`.

### 9.2 Endpoint groups

- `POST/GET /api/v1/auth/login` — Authentication
- `POST/GET /api/v1/auth/register` — Registration
- `POST/GET /api/v1/auth/oidc/callback` — OIDC callback
- `POST/GET /api/v1/auth/logout` — Logout
- `GET/POST /api/v1/organizations` — Organization CRUD
- `GET/POST /api/v1/organizations/{id}/memberships` — Membership management
- `GET/POST /api/v1/users` — User management
- `GET/PUT /api/v1/users/me` — Current user profile

### 9.3 Authorization

All endpoints require authenticated session + organization context + relevant capability (`auth.read`, `organization.read`, `membership.read`, `audit.read`).

---

## 10. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| **P01-001 to P01-004** | Blueprint, domain model, auth schema, schema fixes | Schema migrates cleanly; auth APIs registered |
| **P01-005 to P01-010** | Organization management, RBAC, background jobs, audit logging | Deterministic auth; entitlement evaluation |
| **P01-011 to P01-018** | Integration contracts, security hardening, testing | State machine tested; auth exact |
| **P01-019 to P01-026** | Usage metering, aggregation, quota enforcement, alerts, corrections | Usage events flowing; hard limits enforced |
| **P01-019 to P01-030** | Billing accounts, invoices, tax, PDF, delivery, history | Invoices generated; tax configurable; PDFs real |
| **P01-031 to P00-036** | Provider adapters, checkout, renewals, webhooks, refunds, ledger, reconciliation | Verified webhooks; idempotent; refunds consistent |
| **P00-037 to P00-040** | Customer billing UI (dashboard, subscription, usage, history) | Backend-driven UI |
| **P00-041 to P00-044** | Admin workspace, revenue analytics, security/testing, production readiness | Full test suite; security hardening; runbook |

### Non-negotiable constraints (from phase mandate)

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Never downgrade/terminate due to unverified payment failure.
5. Distinguish authorization/capture/settlement/refund/reversal.
6. PayMatch and InvoiceTruth billing records must never be conflated.
7. Webhook processing must be idempotent.
8. Invoice immutability after issuance.
9. Server-side entitlement enforcement.

---

## Immediate Next Steps (P01-002 to P00-004)

1. **P01-002:** Formalize the billing domain model document (distinguishing InvoiceTruth billing from PayMatch and provider records).
2. **P01-003:** Define the configurable pricing architecture (plan/price versions, no hardcoded prices).
3. **P01-004:** Fix the migration defects (duplicate tables), remove duplicate ORM classes, add missing tables, then implement the schema via Alembic.

After the blueprint is reviewed, implementation begins with P01-002 to P00-004.
