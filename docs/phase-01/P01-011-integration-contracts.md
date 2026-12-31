# P01-011 — Integration Contracts & API Standards

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-011  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Integration Contract Assessment

InvoiceTruth already carries API scaffolding:

#### API Routes (`backend/src/invoicetruth/api/routes/`)
| Route file | Endpoints |
|-----------|-----------|
| `auth.py` | Login, register, OIDC callback, logout, invitation |
| `organizations.py` | Organization CRUD, membership management |
| `users.py` | User management, profile, settings |
| `health.py` | Health check endpoint |
| `jobs.py` | Background job management |

---

## 2. API Standards Requirements

| ID | Requirement |
|----|-------------|
| API-01 | Pydantic v2 models for all request/response schemas |
| API-02 | API versioning policy (`/api/v1/`) |
| API-03 | Correlation IDs on all requests |
| API-04 | Standardized error responses |
| API-05 | Consistent status codes (200, 201, 204, 400, 401, 403, 404, 409, 422, 500) |
| API-06 | Decimal-safe monetary fields (Numeric, not float) |
| API-07 | ISO 4217 currency codes (String(3)) |
| API-08 | Timezone-aware timestamps |
| API-09 | Idempotency keys on mutating endpoints |
| API-10 | OpenAPI/Swagger documentation |

---

## 3. Error Response Standard

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human readable error message",
    "correlation_id": "uuid-v4",
    "details": [
      {
        "field": "email",
        "issue": "Invalid email format"
      }
    ]
  }
}
```

---

## 4. Request/Response Model Standard

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant organization |
| `created_at` | DateTime(timezone=True) | Creation timestamp |
| `updated_at` | DateTime(timezone=True) | Last update timestamp |
| `meta_data` | JSONB | Extensible metadata (renamed from `metadata` due to SQLAlchemy reserve) |

**Note:** `metadata` renamed to `meta_data` in all models (SQLAlchemy reserves `metadata`).

---

## 5. Correlation ID Requirements

| Aspect | Requirement |
|--------|-------------|
| Generation | UUID v4 at request entry |
| Propagation | Passed through all service calls |
| Logging | Included in all log entries |
| Response | Returned in `X-Correlation-ID` header |

---

## 6. API Versioning Policy

| Version | Status | Description |
|---------|--------|-------------|
| v1 | Current | Stable API for production use |
| v2 | Planned | Future version with breaking changes |

**Rule:** No breaking changes within v1. Breaking changes require new version.

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

1. Ensure all models use Pydantic v2 compatible schemas
2. Add `meta_data` column (not `metadata`) to all extensible models
3. Add indexes on commonly filtered fields

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `api_contracts` | API contract definitions and versions |
| `webhook_subscriptions` | Webhook endpoint subscriptions |

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/health` — Health check
- `GET /api/v1/openapi.json` — OpenAPI schema
- `GET /api/v1/docs` — Swagger UI documentation

### 8.2 Error handling middleware

```
1. Catch all exceptions and return standardized error response
2. Log error with correlation ID
3. Return appropriate HTTP status code
4. Never expose internal stack traces to client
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
| P01-009 | Security hardening | Security controls implemented and tested |
| P01-010 | Testing strategy | Test coverage meets threshold; CI gates pass |
| **P01-011** | Integration contracts & API standards | API standards documented; OpenAPI generated |
| P01-012 to P01-018 | Integration contracts continued | All contracts defined; tests passing |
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

1. Define Pydantic v2 schemas for all API models
2. Implement standardized error response middleware
3. Add correlation ID middleware to all requests
4. Generate OpenAPI documentation
5. Add API versioning tests