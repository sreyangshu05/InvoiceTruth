# P14-017 — Financial API Design

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-017  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current API Design Assessment

InvoiceTruth foundation layer supports:

- Pydantic v2 models for API schemas
- API versioning policy (`/api/v1/`)
- Correlation IDs on all requests
- Standardized error responses
- Decimal-safe monetary fields (Numeric, not float)
- ISO 4217 currency codes (String(3))
- Timezone-aware timestamps

**Gap:** No financial-specific API design exists. Phase 14-017 must define all financial API endpoints, schemas, and conventions.

---

## 2. API Design Principles

| Principle | Description |
|-----------|-------------|
| RESTful | Resource-based URLs, standard HTTP methods |
| Versioned | `/api/v1/financial/` prefix |
| Consistent | Uniform error responses, pagination, filtering |
| Secure | All endpoints require auth + org context + capability |
| Decimal-safe | All monetary amounts use `Decimal`, not float |
| Idempotent | Idempotency keys on mutating endpoints |
| Auditable | All mutations logged with correlation ID |

---

## 3. API Endpoint Inventory

### 3.1 Financial Metrics Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/metrics` | Financial metric CRUD | financial.read / financial.configure |
| GET | `/api/v1/financial/metrics/kpi` | KPI metrics | financial.read |
| GET | `/api/v1/financial/metrics/revenue` | Revenue metrics | financial.read |
| GET | `/api/v1/financial/metrics/cash-flow` | Cash flow metrics | financial.read |

### 3.2 Dashboard Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/dashboards` | Dashboard CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/dashboards/{id}` | Dashboard detail | financial.read / financial.configure |
| POST | `/api/v1/financial/dashboards/{id}/duplicate` | Duplicate dashboard | financial.configure |
| GET/POST | `/api/v1/financial/widgets` | Widget CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/widgets/{id}` | Widget detail | financial.read / financial.configure |
| POST | `/api/v1/financial/widgets/{id}/refresh` | Refresh widget data | financial.read |

### 3.3 Report Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/reports` | Report CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/reports/{id}` | Report detail | financial.read / financial.configure |
| POST | `/api/v1/financial/reports/{id}/run` | Run report | financial.read |
| GET/POST | `/api/v1/financial/reports/schedules` | Report schedule CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/reports/schedules/{id}` | Schedule detail | financial.read / financial.configure |
| POST | `/api/v1/financial/reports/schedules/{id}/run` | Run scheduled report | financial.read |
| GET | `/api/v1/financial/reports/{id}/executions` | Report executions | financial.read |
| GET | `/api/v1/financial/reports/{id}/export` | Export report | financial.read |

### 3.4 Export Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/exports` | Export CRUD | financial.read / financial.export |
| GET/PUT/DELETE | `/api/v1/financial/exports/{id}` | Export detail | financial.read / financial.export |
| POST | `/api/v1/financial/exports/{id}/download` | Download export file | financial.read |
| POST | `/api/v1/financial/exports/{id}/download-url` | Get signed download URL | financial.read |

### 3.5 Tax Reporting Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/tax/reports` | Tax report CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/tax/reports/{id}` | Tax report detail | financial.read / financial.configure |
| POST | `/api/v1/financial/tax/reports/{id}/generate` | Generate tax report | financial.read |
| POST | `/api/v1/financial/tax/reports/{id}/file` | File tax report | financial.configure |
| GET | `/api/v1/financial/tax/liability` | Get tax liability | financial.read |
| GET | `/api/v1/financial/tax/gstin/{gstin}` | Validate GSTIN | financial.read |

### 3.6 Compliance Reporting Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/compliance/reports` | Compliance report CRUD | financial.read / financial.audit |
| GET/PUT/DELETE | `/api/v1/financial/compliance/reports/{id}` | Report detail | financial.read / financial.audit |
| POST | `/api/v1/financial/compliance/reports/{id}/generate` | Generate compliance report | financial.read |
| GET | `/api/v1/financial/compliance/reports/audit-trail` | Get audit trail report | financial.audit |
| GET | `/api/v1/financial/compliance/reports/user-access` | Get user access report | financial.audit |
| GET | `/api/v1/financial/compliance/reports/export` | Export compliance report | financial.read |

### 3.7 Multi-Currency Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/currencies` | Currency CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/currencies/{code}` | Currency detail | financial.read / financial.configure |
| GET/POST | `/api/v1/financial/exchange-rates` | Exchange rate CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/exchange-rates/{id}` | Exchange rate detail | financial.read / financial.configure |
| POST | `/api/v1/financial/exchange-rates/convert` | Convert amount | financial.read |
| GET | `/api/v1/financial/exchange-rates/history` | Rate history | financial.read |

### 3.8 Data Retention Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/retention/policies` | Retention policy CRUD | financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/retention/policies/{id}` | Policy detail | financial.configure |
| POST | `/api/v1/financial/retention/run` | Run retention job | financial.configure |
| GET | `/api/v1/financial/retention/actions` | Retention action log | financial.audit |

### 3.9 Security Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/financial/security/events` | List security events | financial.audit |
| GET | `/api/v1/financial/security/events/{id}` | Event detail | financial.audit |
| GET | `/api/v1/financial/security/permissions` | Get user permissions | financial.read |
| POST | `/api/v1/financial/security/validate` | Validate access | financial.read |
| GET | `/api/v1/financial/security/audit` | Security audit log | financial.audit |

---

## 4. Request/Response Schema Standards

### 4.1 Monetary Fields

All monetary amounts use `Decimal` type, serialized as strings in JSON.

```json
{
  "amount": "1250.00",
  "currency": "INR",
  "tax_amount": "225.00",
  "total_amount": "1475.00"
}
```

### 4.2 Timestamp Fields

All timestamps are ISO 8601 with timezone information.

```json
{
  "created_at": "2026-12-15T14:30:00+05:30",
  "updated_at": "2026-12-15T14:30:00+05:30"
}
```

### 4.3 Error Response Format

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human readable error message",
    "correlation_id": "uuid-v4",
    "details": [
      {
        "field": "amount",
        "issue": "Amount must be greater than 0"
      }
    ]
  }
}
```

### 4.4 Pagination Format

```json
{
  "items": [...],
  "total": 100,
  "page": 1,
  "page_size": 20,
  "total_pages": 5,
  "has_next": true,
  "has_previous": false
}
```

### 4.5 Idempotency Key

All mutating endpoints accept an `Idempotency-Key` header to prevent duplicate processing.

---

## 5. Database Implementation Plan

No database changes needed for API design (schemas defined in domain models).

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P14-001 | Blueprint | Blueprint documented |
| P14-002 | Domain model | Domain models defined |
| P14-003 | Revenue analytics | Revenue analytics implemented |
| P14-004 | Cash flow visibility | Cash flow implemented |
| P14-005 | KPI dashboards | KPI dashboards implemented |
| P14-006 | Custom report builder | Report builder implemented |
| P14-007 | Scheduled reports | Scheduled reports implemented |
| P14-008 | Data export | Export implemented |
| P14-009 | Vendor/customer analytics | Analytics implemented |
| P14-010 | Tax reporting | Tax reports implemented |
| P14-011 | Compliance reporting | Compliance reports implemented |
| P14-012 | Multi-currency reporting | Multi-currency implemented |
| P14-013 | Real-time vs batch | Real-time + batch implemented |
| P14-014 | Data retention | Retention implemented |
| P14-015 | Financial security | Security hardened |
| P14-016 | Financial testing | Full test suite |
| **P14-017** | Financial API design | API design complete; schemas documented |
| P14-018 | Financial schema | Schema migrated |
| P14-019 | Multi-tenant | Tenant isolation verified |
| P14-020 | Performance | Performance optimized |
| P14-021 | Integration | Integration with BusinessPulse verified |
| P14-022 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Decimal` type, serialized as strings
2. All currency codes must be ISO 4217 (String(3))
3. All timestamps must be timezone-aware (ISO 8601)
4. All mutating endpoints must support idempotency keys
5. All error responses must follow standardized format
6. Reconciliation and PayMatch financial data must never be conflated in API responses
7. All endpoints require authenticated session + organization context + capability

---

## 9. Immediate Next Steps

1. Review API design with frontend team
2. Implement Pydantic v2 schemas for all models
3. Add OpenAPI documentation generation
4. Implement idempotency key middleware
5. Create API contract tests
6. Obtain sign-off on API design