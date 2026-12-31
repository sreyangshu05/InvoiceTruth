# P12-023 — Reconciliation API Design

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-023  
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

**Gap:** No reconciliation-specific API design exists. Phase 12-023 must define all reconciliation API endpoints, schemas, and conventions.

---

## 2. API Design Principles

| Principle | Description |
|-----------|-------------|
| RESTful | Resource-based URLs, standard HTTP methods |
| Versioned | `/api/v1/reconciliation/` prefix |
| Consistent | Uniform error responses, pagination, filtering |
| Secure | All endpoints require auth + org context + capability |
| Decimal-safe | All monetary amounts use `Decimal`, not float |
| Idempotent | Idempotency keys on mutating endpoints |
| Auditable | All mutations logged with correlation ID |

---

## 3. API Endpoint Inventory

### 3.1 Matching Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| POST | `/api/v1/reconciliation/matches/run` | Run matching engine | reconciliation.manage |
| GET | `/api/v1/reconciliation/matches` | List matches | reconciliation.read |
| GET | `/api/v1/reconciliation/matches/{id}` | Match detail | reconciliation.read |
| POST | `/api/v1/reconciliation/matches/{id}/confirm` | Confirm match | reconciliation.manage |
| POST | `/api/v1/reconciliation/matches/{id}/reject` | Reject match | reconciliation.manage |
| POST | `/api/v1/reconciliation/matches/{id}/override` | Override match | reconciliation.adjust |
| GET | `/api/v1/reconciliation/matches/{id}/confidence` | Get confidence score | reconciliation.read |
| GET | `/api/v1/reconciliation/matches/{id}/transitions` | Get transition history | reconciliation.read |
| POST | `/api/v1/reconciliation/matches/{id}/transition` | Trigger state transition | reconciliation.manage |
| POST | `/api/v1/reconciliation/matches/{id}/suspend` | Suspend match | reconciliation.manage |
| POST | `/api/v1/reconciliation/matches/{id}/reactivate` | Reactivate match | reconciliation.manage |
| POST | `/api/v1/reconciliation/matches/{id}/archive` | Archive match | reconciliation.manage |

### 3.2 Rule Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/reconciliation/rules` | Rule CRUD | reconciliation.configure |
| GET/PUT/DELETE | `/api/v1/reconciliation/rules/{id}` | Rule detail | reconciliation.configure |
| POST | `/api/v1/reconciliation/rules/{id}/execute` | Execute rule manually | reconciliation.configure |
| POST | `/api/v1/reconciliation/rules/{id}/toggle` | Enable/disable rule | reconciliation.configure |
| POST | `/api/v1/reconciliation/rules/reorder` | Change rule priorities | reconciliation.configure |
| GET | `/api/v1/reconciliation/rules/executions` — List executions | reconciliation.read |
| GET | `/api/v1/reconciliation/rules/executions/{id}` | Execution detail | reconciliation.read |

### 3.3 Review Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/reconciliation/review/queue` — Get review queue | reconciliation.read |
| GET | `/api/v1/reconciliation/review/match/{id}` — Get match for review | reconciliation.read |
| POST | `/api/v1/reconciliation/review/match/{id}/approve` | Approve match | reconciliation.manage |
| POST | `/api/v1/reconciliation/review/match/{id}/reject` | Reject match | reconciliation.manage |
| POST | `/api/v1/reconciliation/review/match/{id}/override` | Override match | reconciliation.adjust |
| POST | `/api/v1/reconciliation/review/match/{id}/flag` | Flag for review | reconciliation.manage |
| POST | `/api/v1/reconciliation/review/session/start` | Start review session | reconciliation.manage |
| POST | `/api/v1/reconciliation/review/session/end` | End review session | reconciliation.manage |
| POST | `/api/v1/reconciliation/review/bulk-action` | Bulk review action | reconciliation.manage |

### 3.4 Bank Reconciliation Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| POST | `/api/v1/reconciliation/bank-statements/upload` | Upload statement | reconciliation.manage |
| GET | `/api/v1/reconciliation/bank-statements` | List statements | reconciliation.read |
| GET | `/api/v1/reconciliation/bank-statements/{id}` | Statement detail | reconciliation.read |
| POST | `/api/v1/reconciliation/bank-statements/{id}/reconcile` | Run reconciliation | reconciliation.manage |
| GET | `/api/v1/reconciliation/bank-transactions` | List bank transactions | reconciliation.read |
| GET | `/api/v1/reconciliation/bank-transactions/{id}` | Bank transaction detail | reconciliation.read |
| POST | `/api/v1/reconciliation/bank-transactions/{id}/match` | Manual match | reconciliation.manage |
| GET | `/api/v1/reconciliation/bank-rules` | List auto-rules | reconciliation.read |
| POST | `/api/v1/reconciliation/bank-rules` | Create auto-rule | reconciliation.manage |

### 3.5 Entity Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/reconciliation/entities` | Entity CRUD | entity.manage |
| GET/PUT/DELETE | `/api/v1/reconciliation/entities/{id}` | Entity detail | entity.manage |
| GET/POST | `/api/v1/reconciliation/entities/{id}/memberships` | Membership management | entity.manage |
| GET | `/api/v1/reconciliation/entities/hierarchy` | Entity hierarchy | reconciliation.read |
| GET | `/api/v1/reconciliation/entities/{id}/matches` | Matches for entity | reconciliation.read |
| POST | `/api/v1/reconciliation/entities/cross-entity-match` | Cross-entity matching | reconciliation.manage |
| GET | `/api/v1/reconciliation/entities/consolidated-report` | Consolidated report | reconciliation.read |

### 3.6 Currency Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/reconciliation/currencies` | Currency CRUD | reconciliation.configure |
| GET/PUT/DELETE | `/api/v1/reconciliation/currencies/{code}` | Currency detail | reconciliation.configure |
| GET/POST | `/api/v1/reconciliation/exchange-rates` | Exchange rate CRUD | reconciliation.configure |
| GET/PUT/DELETE | `/api/v1/reconciliation/exchange-rates/{id}` | Exchange rate detail | reconciliation.configure |
| POST | `/api/v1/reconciliation/exchange-rates/convert` | Convert amount | reconciliation.read |
| GET | `/api/v1/reconciliation/exchange-rates/history` | Rate history | reconciliation.read |

### 3.7 Credit Note Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/reconciliation/credit-notes` | Credit note CRUD | reconciliation.manage |
| GET/PUT/DELETE | `/api/v1/reconciliation/credit-notes/{id}` | Credit note detail | reconciliation.manage |
| POST | `/api/v1/reconciliation/credit-notes/{id}/issue` | Issue credit note | reconciliation.manage |
| POST | `/api/v1/reconciliation/credit-notes/{id}/apply` | Apply credit to invoice | reconciliation.adjust |
| POST | `/api/v1/reconciliation/credit-notes/{id}/void` | Void credit note | reconciliation.manage |
| GET | `/api/v1/reconciliation/credit-notes/{id}/applications` | List applications | reconciliation.read |
| POST | `/api/v1/reconciliation/credit-applications/{id}/adjust` | Adjust application | reconciliation.adjust |
| GET | `/api/v1/reconciliation/credit-notes/by-vendor/{vendor_id}` | Credit notes by vendor | reconciliation.read |
| GET | `/api/v1/reconciliation/credit-notes/expiring` | Expiring credits | reconciliation.read |

### 3.8 Refund Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/reconciliation/refunds` | Refund CRUD | financial.adjust |
| GET/PUT/DELETE | `/api/v1/reconciliation/refunds/{id}` | Refund detail | financial.adjust |
| POST | `/api/v1/reconciliation/refunds/{id}/approve` | Approve refund | financial.adjust |
| POST | `/api/v1/reconciliation/refunds/{id}/reject` | Reject refund | financial.adjust |
| POST | `/api/v1/reconciliation/refunds/{id}/process` | Process refund | payment.manage |
| POST | `/api/v1/reconciliation/refunds/{id}/match` | Match refund to payment | reconciliation.manage |
| GET | `/api/v1/reconciliation/refunds/by-payment/{payment_id}` | Refunds by payment | financial.read |
| GET | `/api/v1/reconciliation/refunds/pending` | Pending refunds | financial.adjust |

### 3.9 Reporting Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/reconciliation/reports/kpi` | Get KPI metrics | reconciliation.read |
| GET | `/api/v1/reconciliation/reports/match-trend` | Get match trend | reconciliation.read |
| GET | `/api/v1/reconciliation/reports/exceptions` | Get exception breakdown | reconciliation.read |
| GET | `/api/v1/reconciliation/reports/vendor-performance` | Get vendor performance | reconciliation.read |
| GET | `/api/v1/reconciliation/reports/unmatched` | Get unmatched documents | reconciliation.read |
| GET/POST | `/api/v1/reconciliation/reports/schedules` | Report schedule CRUD | reconciliation.read |
| POST | `/api/v1/reconciliation/reports/schedules/{id}/run` | Run scheduled report | reconciliation.read |
| GET | `/api/v1/reconciliation/reports/export` | Export report (CSV/PDF) | reconciliation.read |

### 3.10 Performance & Security Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/reconciliation/performance/metrics` | Get performance metrics | reconciliation.read |
| GET | `/api/v1/reconciliation/performance/match-times` | Get match timing | reconciliation.read |
| GET | `/api/v1/reconciliation/performance/batch-stats` | Get batch statistics | reconciliation.read |
| GET | `/api/v1/reconciliation/performance/slow-matches` | Get slow matches | reconciliation.read |
| POST | `/api/v1/reconciliation/performance/benchmark` | Run benchmark | reconciliation.read |
| GET | `/api/v1/reconciliation/performance/health` | Performance health | reconciliation.read |
| GET | `/api/v1/reconciliation/security/events` | List security events | reconciliation.audit |
| GET | `/api/v1/reconciliation/security/events/{id}` | Event detail | reconciliation.audit |
| GET | `/api/v1/reconciliation/security/permissions` | Get user permissions | reconciliation.read |
| POST | `/api/v1/reconciliation/security/validate` | Validate access | reconciliation.read |
| GET | `/api/v1/reconciliation/security/audit` | Security audit log | reconciliation.audit |

### 3.11 Webhook Endpoints

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| POST | `/api/v1/webhooks/paymatch` | PayMatch webhook (inbound) | HMAC-SHA256 |
| POST | `/api/v1/webhooks/invoice-truth` | InvoiceTruth webhook (outbound) | HMAC-SHA256 |

---

## 4. Request/Response Schema Standards

### 4.1 Monetary Fields

All monetary amounts use `Decimal` type, serialized as strings in JSON to preserve precision.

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

## 6. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| P12-003 | 3-way matching | Matching logic implemented |
| P12-004 | Bank reconciliation | Bank matching implemented |
| P12-005 | Duplicate detection | Duplicate detection working |
| P12-006 | Confidence scoring | Confidence scores calculated |
| P12-007 | Auto-matching rules | Rules engine implemented |
| P12-008 | Manual review | Review UI implemented |
| P12-009 | Match override | Override functionality |
| P12-010 | State machine | State machine tested |
| P12-011 | Audit trail | Audit logging |
| P12-012 | Multi-entity | Cross-org support |
| P12-013 | Cross-currency | Multi-currency support |
| P12-014 | Partial payments | Partial payments |
| P12-015 | Installments | Installment support |
| P12-016 | Credit notes | Credit notes |
| P12-017 | Refunds | Refunds |
| P12-018 | Reporting | Reports generated |
| P12-019 | Performance | Performance optimized |
| P12-020 | Security | Security hardened |
| P12-021 | Testing | Full test suite |
| P12-022 | PayMatch integration | Integration verified |
| **P12-023** | Reconciliation API design | API design complete; schemas documented |
| P12-024 | Database schema | Schema migrated |
| P12-025 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Decimal` type, serialized as strings
2. All currency codes must be ISO 4217 (String(3))
3. All timestamps must be timezone-aware (ISO 8601)
4. All mutating endpoints must support idempotency keys
5. All error responses must follow standardized format
6. Reconciliation and PayMatch records must never be conflated in API responses
7. All endpoints require authenticated session + organization context + capability

---

## 9. Immediate Next Steps

1. Review API design with frontend team
2. Implement Pydantic v2 schemas for all models
3. Add OpenAPI documentation generation
4. Implement idempotency key middleware
5. Create API contract tests
6. Obtain sign-off on API design