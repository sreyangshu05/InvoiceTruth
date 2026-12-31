# P01-015 — Foundation API Routes

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-015  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current API Route Assessment

InvoiceTruth already carries API route scaffolding:

| Route file | Endpoints | Status |
|-----------|-----------|--------|
| `auth.py` | Login, register, OIDC callback, logout, invitation | Implemented |
| `organizations.py` | Organization CRUD, membership management | Implemented |
| `users.py` | User management, profile, settings | Implemented |
| `health.py` | Health check endpoint | Implemented |
| `jobs.py` | Background job management | Implemented |

**Critical gap:** Routers may not be fully registered in `api/app.py` — need to verify.

---

## 2. API Route Requirements

| ID | Requirement |
|----|-------------|
| AR-01 | All routers registered in `api/app.py` |
| AR-02 | URL prefix `/api/v1/` for all API routes |
| AR-03 | Authentication dependency on all mutating endpoints |
| AR-04 | Organization context on all tenant-scoped endpoints |
| AR-05 | Capability-based authorization on sensitive endpoints |
| AR-06 | Correlation ID middleware on all requests |
| AR-07 | Standardized error responses |
| AR-08 | Pydantic v2 models for all request/response |

---

## 3. Endpoint Groups

### Authentication (`/api/v1/auth`)

| Method | Path | Description | Auth Required |
|--------|------|-------------|---------------|
| POST | `/login` | User login | No |
| POST | `/register` | User registration | No |
| POST | `/logout` | User logout | Yes |
| GET | `/oidc/callback` | OIDC callback | No |
| POST | `/invite` | Invite user to organization | Yes (membership.write) |
| POST | `/invitations/{token}/accept` | Accept invitation | No |

### Organizations (`/api/v1/organizations`)

| Method | Path | Description | Auth Required |
|--------|------|-------------|---------------|
| GET | `/` | List organizations | Yes |
| POST | `/` | Create organization | Yes |
| GET | `/{id}` | Get organization | Yes |
| PUT | `/{id}` | Update organization | Yes (organization.write) |
| DELETE | `/{id}` | Delete organization | Yes (organization.delete) |

### Memberships (`/api/v1/organizations/{id}/memberships`)

| Method | Path | Description | Auth Required |
|--------|------|-------------|---------------|
| GET | `/` | List members | Yes |
| POST | `/` | Add member | Yes (membership.write) |
| GET | `/{user_id}` | Get member | Yes |
| PUT | `/{user_id}` | Update member role | Yes (membership.role_change) |
| DELETE | `/{user_id}` | Remove member | Yes (membership.write) |

### Users (`/api/v1/users`)

| Method | Path | Description | Auth Required |
|--------|------|-------------|---------------|
| GET | `/me` | Get current user | Yes |
| PUT | `/me` | Update current user | Yes |
| GET | `/{id}` | Get user | Yes |
| PUT | `/{id}` | Update user | Yes |

### Health (`/api/v1/health`)

| Method | Path | Description | Auth Required |
|--------|------|-------------|---------------|
| GET | `/` | Health check | No |

---

## 4. Authorization Pattern

```
1. Extract organization_id from session/context
2. Retrieve user's role(s) for that organization
3. Check if role has required capability
4. Return 403 if unauthorized
5. Log authorization decision with correlation ID
```

---

## 5. Database Implementation Plan

### 5.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for API routes — schema is defined in domain models.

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
| P01-013 | Foundation domain models | Domain models complete and verified |
| P01-014 | Foundation schema & migrations | All migrations parse cleanly; apply without errors |
| **P01-015** | Foundation API routes | All routers registered; endpoints reachable |
| P01-016 to P01-018 | Integration contracts continued | All contracts defined; tests passing |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. All endpoints require authenticated session + organization context.
5. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Verify all routers are registered in `api/app.py`
2. Test all endpoints are reachable
3. Verify authentication middleware on all mutating endpoints
4. Add integration tests for all API routes
5. Verify OpenAPI documentation generation