# P01-018 — Foundation Integration Contracts Final

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-018  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Integration Status

InvoiceTruth foundation layer integration status:

| Component | Status | Notes |
|-----------|--------|-------|
| Authentication | Implemented | Session, OIDC, CSRF |
| Organization/Tenant | Implemented | Multi-tenant foundation |
| RBAC/Authorization | Implemented | `ORGANIZATION_PERMISSIONS` |
| Background Jobs | Scaffolded | Job queue infrastructure |
| Audit Logging | Scaffolded | Audit trail foundation |
| Security | Scaffolded | Authorization, CSRF, OIDC |
| API Routes | Implemented | Auth, orgs, users, health, jobs |
| IntegrationHub | Scaffolded | External system integrations |

---

## 2. Integration Contract Finalization

| Contract | Definition | Status |
|----------|------------|--------|
| Auth → Session | Session validation middleware | Defined |
| Auth → Organization | Tenant context extraction | Defined |
| Auth → RBAC | Capability-based authorization | Defined |
| Jobs → Queue | PostgreSQL job queue with SKIP LOCKED | Defined |
| Audit → Events | Append-only audit log | Defined |
| IntegrationHub → Providers | Provider adapter interface | Defined |
| All → Correlation IDs | UUID v4 propagation | Defined |

---

## 3. Cross-Cutting Concerns

| Concern | Implementation |
|---------|---------------|
| Correlation ID | UUID v4 at request entry, propagated through all calls |
| Tenant isolation | `organization_id` FK on all tenant tables, filtered in all queries |
| Authorization | Capability checks against `ORGANIZATION_PERMISSIONS` |
| Audit logging | All mutating operations logged with actor, action, entity |
| Error handling | Standardized error responses with correlation ID |
| Security headers | HSTS, CSP, X-Frame-Options on all responses |

---

## 4. Interface Definitions

### Auth Service Interface

```
class AuthService:
    async def authenticate(credentials): Verify user credentials
    async def create_session(user): Create authenticated session
    async def validate_session(session_id): Validate session token
    async def logout(session_id): Terminate session
    async def get_user_context(session_id): Get user + org context
```

### Authorization Service Interface

```
class AuthorizationService:
    async def has_capability(user_id, org_id, capability): Check permission
    async def get_user_roles(user_id, org_id): Get user roles
    async def get_role_permissions(role_id): Get role permissions
```

### Tenant Context Interface

```
class TenantContext:
    def get_organization_id(): Get current organization ID
    def set_organization_id(org_id): Set organization context
    def validate_access(entity): Verify tenant access to entity
```

---

## 5. Production-Readiness Roadmap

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
| P01-016 | IntegrationHub contracts | Integration contracts defined; providers abstracted |
| P01-017 | Foundation testing | Test coverage meets threshold; CI gates pass |
| **P01-018** | Foundation integration contracts final | All contracts defined and verified |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. All integration contracts must support multi-tenant isolation.
5. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Review all integration contracts for completeness
2. Verify all interface definitions are implemented
3. Add integration tests for cross-component workflows
4. Document all API contracts in OpenAPI
5. Sign off on Phase 01 completion