# P01-009 — Security Hardening

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-009  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Security Assessment

InvoiceTruth already carries security scaffolding:

#### Authorization (`backend/src/invoicetruth/auth/authorization.py`)
- `ORGANIZATION_PERMISSIONS` with `financial.read`, `payment.manage`, `financial.adjust`, `audit.read`, `policy.configure`
- Organization-scoped capability checks

#### Session Management (`backend/src/invoicetruth/auth/session.py`)
- Session management with CSRF verification
- OIDC callback support

---

## 2. Security Requirements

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
| S-9 | Secure cookies (HttpOnly, SameSite, Secure) |
| S-10 | Security headers (HSTS, CSP, X-Frame-Options) |

---

## 3. Authentication Security

| Control | Implementation |
|---------|---------------|
| Password hashing | Argon2id or bcrypt with cost factor ≥ 12 |
| Session cookies | HttpOnly, Secure, SameSite=Strict |
| Session timeout | Idle timeout 30 min, absolute timeout 24 hours |
| Password policy | Min 12 characters, complexity requirements |
| Rate limiting | 5 failed attempts per 15 minutes per IP |
| OIDC support | OpenID Connect integration for enterprise SSO |

---

## 4. API Security

| Control | Implementation |
|---------|---------------|
| CSRF protection | Double-submit cookie pattern on mutating endpoints |
| CORS | Allowed origins configured per environment |
| Input validation | Pydantic v2 models with strict validation |
| Rate limiting | Per-IP and per-organization rate limits |
| Request size limits | Maximum request body size enforced |
| Security headers | HSTS, CSP, X-Content-Type-Options, X-Frame-Options |

---

## 5. Data Security

| Control | Implementation |
|---------|---------------|
| Encryption at rest | PostgreSQL column-level encryption for sensitive fields |
| Encryption in transit | TLS 1.2+ for all API traffic |
| Secrets management | Environment variables, no hardcoded secrets |
| Tenant isolation | `organization_id` FK on all tenant tables |
| No PII in logs | Mask or exclude PII from application logs |
| No raw card/CVV | Tokenized payment methods only |

---

## 6. Environment Separation

| Environment | Configuration |
|-------------|---------------|
| Development | Debug enabled, test credentials, mock providers |
| Staging | Debug disabled, test credentials, mock providers |
| Production | Debug disabled, live credentials, real providers |

**Rule:** All payment providers disabled by default in non-production environments.

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

1. Add encryption for sensitive columns (email, phone, etc.)
2. Add indexes on security-relevant fields
3. Add check constraints on security fields

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `security_events` | Security-relevant events (failed logins, etc.) |
| `rate_limits` | Rate limit tracking per IP/organization |

---

## 8. API Implementation Plan

### 8.1 Security middleware

- CSRF token validation on POST/PUT/DELETE endpoints
- CORS preflight handling
- Rate limiting middleware
- Security headers middleware

### 8.2 Security event logging

```
1. Log all authentication events (success/failure)
2. Log all authorization failures (403 responses)
3. Log all security policy violations
4. Include correlation ID in all security events
5. Retain security events for compliance period
```

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-004 | Blueprint, domain model, auth schema | Schema migrates cleanly; auth APIs registered |
| P01-005 | Organization & tenant management | Multi-tenant isolation verified |
| P01-006 | RBAC & authorization | All endpoints protected; default deny verified |
| P01-007 | Background job infrastructure | Job queue operational; retry working |
| P01-008 | Audit logging & compliance trail | Audit events captured; immutable log verified |
| **P01-009** | Security hardening | Security controls implemented and tested |
| P01-010 | Testing strategy | Test coverage meets threshold |
| P01-011 to P01-018 | Integration contracts, testing | Contracts defined; tests passing |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. No raw card/CVV storage — tokenized payment methods only.
5. PayMatch and InvoiceTruth billing records must never be conflated.
6. All payment providers disabled by default in non-production.

---

## Immediate Next Steps

1. Review security controls and enforcement points
2. Implement CSRF protection on all mutating endpoints
3. Add rate limiting for authentication endpoints
4. Configure security headers middleware
5. Add security event logging for failed auth attempts