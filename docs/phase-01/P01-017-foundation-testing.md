# P01-017 — Foundation Testing

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-017  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Testing Assessment

InvoiceTruth already carries test scaffolding:

- `backend/tests/` — Backend test suite with pre-existing TruthOCR provider-registry collection errors unrelated to billing
- 66 billing tests pass (test_billing_financial_integrity, _subscription_integrity, _usage_integrity, _payment_security, _authorization, test_money)
- 34 billing migrations parse cleanly

**Gap:** No database-backed integration tests for foundation layer.

---

## 2. Foundation Testing Requirements

| ID | Requirement |
|----|-------------|
| FT-01 | Unit tests for all domain models |
| FT-02 | Integration tests for authentication flows |
| FT-03 | Integration tests for authorization/RBAC |
| FT-04 | Integration tests for organization/membership |
| FT-05 | Integration tests for tenant isolation |
| FT-06 | Integration tests for background jobs |
| FT-07 | Integration tests for audit logging |
| FT-08 | Security tests for auth and authorization |
| FT-09 | Database migration tests |
| FT-10 | API contract tests |

---

## 3. Test Categories

| Category | Description | Examples |
|----------|-------------|----------|
| Authentication | Login, logout, session, OIDC | Successful login, invalid credentials, session expiry |
| Authorization | RBAC, permission checks, tenant isolation | Owner can delete, Viewer cannot write, cross-tenant rejected |
| Organization | CRUD, membership, invitations | Create org, invite member, accept invitation |
| Background jobs | Job queue, retry, dead letter | Job processing, retry on failure, dead letter |
| Audit logging | Event capture, immutability, export | Audit event created, log cannot be edited |
| Security | CSRF, CORS, rate limiting, headers | CSRF token validated, rate limit enforced |

---

## 4. Test Data Requirements

| Requirement | Description |
|-------------|-------------|
| Isolated databases | Each test uses separate database or transaction rollback |
| Fixture data | Standard users, organizations, roles for testing |
| No production data | Tests never use real customer data |
| Deterministic | Tests produce consistent results |

---

## 5. Database Testing Plan

### 5.1 Fix existing migrations (`0001` through `0007`)

1. Add test fixtures for all domain models
2. Add migration test scripts to verify schema integrity
3. Add test data cleanup procedures

### 5.2 New test files needed

| File | Purpose |
|------|---------|
| `test_authentication.py` | Authentication flow tests |
| `test_authorization.py` | RBAC and permission tests |
| `test_organizations.py` | Organization CRUD tests |
| `test_memberships.py` | Membership lifecycle tests |
| `test_tenant_isolation.py` | Cross-tenant isolation tests |
| `test_audit_logging.py` | Audit event capture tests |
| `test_security.py` | Security control tests |
| `test_jobs.py` | Background job processing tests |

---

## 6. CI/CD Test Gates

| Gate | Criteria |
|------|----------|
| Unit tests | All unit tests pass before merge |
| Integration tests | Critical path integration tests pass |
| Security tests | No critical/high security findings |
| Performance tests | Response time within SLA |
| Coverage | Minimum 80% code coverage |

---

## 7. Production-Readiness Roadmap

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
| **P01-017** | Foundation testing | Test coverage meets threshold; CI gates pass |
| P01-018 | Foundation integration contracts final | All contracts defined; tests passing |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations in tests.
2. Never hardcode subscription prices or usage limits in test fixtures.
3. Never auto-charge without valid authorization in test scenarios.
4. PayMatch and InvoiceTruth billing records must never be conflated in tests.
5. Tests must not use production data.

---

## Immediate Next Steps

1. Review existing test suite and identify gaps
2. Create test fixtures for users, organizations, roles
3. Implement database-backed integration tests
4. Add security test suite for auth and authorization
5. Configure CI/CD test gates