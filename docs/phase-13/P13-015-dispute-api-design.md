# P13-015 — Dispute & Exception API Design

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-015  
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

**Gap:** No dispute-specific API design exists. Phase 13-015 must define all dispute API endpoints, schemas, and conventions.

---

## 2. API Design Principles

| Principle | Description |
|-----------|-------------|
| RESTful | Resource-based URLs, standard HTTP methods |
| Versioned | `/api/v1/` prefix |
| Consistent | Uniform error responses, pagination, filtering |
| Secure | All endpoints require auth + org context + capability |
| Decimal-safe | All monetary amounts use `Decimal`, not float |
| Idempotent | Idempotency keys on mutating endpoints |
| Auditable | All mutations logged with correlation ID |

---

## 3. API Endpoint Inventory

### 3.1 Dispute Case Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/disputes/cases` | Dispute case CRUD | dispute.read / dispute.manage |
| GET/PUT/DELETE | `/api/v1/disputes/cases/{id}` | Dispute case detail | dispute.read / dispute.manage |
| POST | `/api/v1/disputes/cases/{id}/assign` | Assign dispute | dispute.manage |
| POST | `/api/v1/disputes/cases/{id}/investigate` | Start investigation | dispute.manage |
| POST | `/api/v1/disputes/cases/{id}/resolve` | Resolve dispute | dispute.adjust |
| POST | `/api/v1/disputes/cases/{id}/reject` | Reject dispute | dispute.manage |
| POST | `/api/v1/disputes/cases/{id}/close` | Close dispute | dispute.manage |
| GET | `/api/v1/disputes/cases/by-status/{status}` | Cases by status | dispute.read |
| GET | `/api/v1/disputes/cases/by-priority/{priority}` | Cases by priority | dispute.read |
| GET | `/api/v1/disputes/cases/overdue` | Overdue disputes | dispute.read |

### 3.2 Exception Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/disputes/exceptions` | Exception CRUD | dispute.read / dispute.manage |
| GET/PUT/DELETE | `/api/v1/disputes/exceptions/{id}` | Exception detail | dispute.read / dispute.manage |
| POST | `/api/v1/disputes/exceptions/{id}/investigate` | Start investigation | dispute.manage |
| POST | `/api/v1/disputes/exceptions/{id}/resolve` | Resolve exception | dispute.manage |
| POST | `/api/v1/disputes/exceptions/{id}/dismiss` | Dismiss exception | dispute.manage |
| GET | `/api/v1/disputes/exceptions/by-severity/{severity}` | Exceptions by severity | dispute.read |
| GET | `/api/v1/disputes/exceptions/by-type/{type}` | Exceptions by type | dispute.read |
| GET | `/api/v1/disputes/exceptions/overdue` | Overdue exceptions | dispute.read |

### 3.3 Investigation Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/disputes/investigations` | Investigation CRUD | dispute.read / dispute.manage |
| GET/PUT/DELETE | `/api/v1/disputes/investigations/{id}` | Investigation detail | dispute.read / dispute.manage |
| POST | `/api/v1/disputes/investigations/{id}/start` | Start investigation | dispute.manage |
| POST | `/api/v1/disputes/investigations/{id}/complete` | Complete investigation | dispute.manage |
| POST | `/api/v1/disputes/investigations/{id}/block` | Block investigation | dispute.manage |
| POST | `/api/v1/disputes/investigations/{id}/escalate` | Escalate investigation | dispute.manage |
| GET | `/api/v1/disputes/investigations/by-investigator/{id}` | By investigator | dispute.read |
| GET | `/api/v1/disputes/investigations/by-status/{status}` | By status | dispute.read |

### 3.4 Resolution Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/disputes/resolutions` | Resolution CRUD | dispute.adjust |
| GET/PUT/DELETE | `/api/v1/disputes/resolutions/{id}` | Resolution detail | dispute.adjust |
| POST | `/api/v1/disputes/resolutions/{id}/approve` | Approve resolution | dispute.approve |
| POST | `/api/v1/disputes/resolutions/{id}/reject` | Reject resolution | dispute.approve |
| POST | `/api/v1/disputes/resolutions/{id}/implement` | Implement resolution | dispute.adjust |
| GET | `/api/v1/disputes/resolutions/by-case/{case_id}` | By case | dispute.read |
| GET | `/api/v1/disputes/resolutions/by-type/{type}` | By type | dispute.read |
| GET | `/api/v1/disputes/resolutions/pending-approval` | Pending approvals | dispute.approve |

### 3.5 Escalation Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/disputes/escalations` | Escalation CRUD | dispute.read / dispute.manage |
| GET/PUT/DELETE | `/api/v1/disputes/escalations/{id}` | Escalation detail | dispute.read / dispute.manage |
| POST | `/api/v1/disputes/escalations/{id}/resolve` | Resolve escalation | dispute.manage |
| GET | `/api/v1/disputes/escalations/by-case/{case_id}` | By case | dispute.read |
| GET | `/api/v1/disputes/escalations/by-level/{level}` | By level | dispute.read |
| GET | `/api/v1/disputes/escalations/pending` | Pending escalations | dispute.read |
| POST | `/api/v1/disputes/cases/{id}/escalate` | Escalate dispute | dispute.manage |

### 3.6 SLA Configuration Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/disputes/sla-configs` | SLA config CRUD | dispute.configure |
| GET/PUT/DELETE | `/api/v1/disputes/sla-configs/{id}` | SLA config detail | dispute.configure |
| GET | `/api/v1/disputes/sla-status/{case_id}` | Get SLA status | dispute.read |
| GET | `/api/v1/disputes/sla/breached` | List breached SLAs | dispute.read |
| GET | `/api/v1/disputes/sla/at-risk` | List at-risk SLAs | dispute.read |
| GET | `/api/v1/disputes/sla/report` — SLA compliance report | dispute.read |
| POST | `/api/v1/disputes/sla/pause/{case_id}` | Pause SLA clock | dispute.manage |
| POST | `/api/v1/disputes/sla/resume/{case_id}` | Resume SLA clock | dispute.manage |

### 3.7 Evidence Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/disputes/evidence` | Evidence CRUD | dispute.read / dispute.manage |
| GET/PUT/DELETE | `/api/v1/disputes/evidence/{id}` | Evidence detail | dispute.read / dispute.manage |
| POST | `/api/v1/disputes/evidence/{id}/verify` | Verify evidence | dispute.manage |
| POST | `/api/v1/disputes/evidence/{id}/reject` | Reject evidence | dispute.manage |
| GET | `/api/v1/disputes/evidence/by-case/{case_id}` | Evidence by case | dispute.read |
| GET | `/api/v1/disputes/evidence/by-type/{type}` | Evidence by type | dispute.read |
| GET | `/api/v1/disputes/evidence/{id}/download` | Download evidence | dispute.read |
| POST | `/api/v1/disputes/evidence/{id}/download-url` | Signed download URL | dispute.read |

### 3.8 Communication Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/disputes/communications` | Communication CRUD | dispute.read / dispute.manage |
| GET/PUT/DELETE | `/api/v1/disputes/communications/{id}` | Communication detail | dispute.read / dispute.manage |
| POST | `/api/v1/disputes/communications/{id}/send` | Send communication | dispute.manage |
| GET | `/api/v1/disputes/communications/by-case/{case_id}` | By case | dispute.read |
| GET | `/api/v1/disputes/communications/by-type/{type}` | By type | dispute.read |
| GET/POST | `/api/v1/disputes/communication-templates` | Template CRUD | dispute.configure |
| GET/PUT/DELETE | `/api/v1/disputes/communication-templates/{id}` | Template detail | dispute.configure |
| POST | `/api/v1/disputes/communication-templates/{id}/render` | Render template | dispute.configure |

### 3.9 Approval Workflow Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/disputes/approvals` | Approval CRUD | dispute.adjust / dispute.approve |
| GET/PUT/DELETE | `/api/v1/disputes/approvals/{id}` | Approval detail | dispute.read / dispute.approve |
| POST | `/api/v1/disputes/approvals/{id}/approve` | Approve resolution | dispute.approve |
| POST | `/api/v1/disputes/approvals/{id}/reject` | Reject resolution | dispute.approve |
| POST | `/api/v1/disputes/approvals/{id}/request-revision` | Request revision | dispute.approve |
| POST | `/api/v1/disputes/approvals/{id}/escalate` | Escalate approval | dispute.approve |
| GET | `/api/v1/disputes/approvals/pending` | Pending approvals | dispute.approve |
| GET | `/api/v1/disputes/approvals/by-approver/{id}` | By approver | dispute.approve |
| GET/POST | `/api/v1/disputes/approval-rules` | Approval rule CRUD | dispute.configure |
| GET/PUT/DELETE | `/api/v1/disputes/approval-rules/{id}` | Approval rule detail | dispute.configure |

### 3.10 Reporting Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/disputes/reports/kpi` | Get KPI metrics | dispute.read |
| GET | `/api/v1/disputes/reports/trend` | Get dispute trend | dispute.read |
| GET | `/api/v1/disputes/reports/resolution-types` | Get resolution type breakdown | dispute.read |
| GET | `/api/v1/disputes/reports/vendor-performance` | Get vendor performance | dispute.read |
| GET | `/api/v1/disputes/reports/sla-compliance` | Get SLA compliance | dispute.read |
| GET | `/api/v1/disputes/reports/export` | Export report (CSV/PDF) | dispute.read |
| GET/POST | `/api/v1/disputes/reports/schedules` | Report schedule CRUD | dispute.read |
| POST | `/api/v1/disputes/reports/schedules/{id}/run` | Run scheduled report | dispute.read |

### 3.11 Security Endpoints

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/disputes/security/events` | List security events | dispute.audit |
| GET | `/api/v1/disputes/security/events/{id}` | Event detail | dispute.audit |
| GET | `/api/v1/disputes/security/permissions` | Get user permissions | dispute.read |
| POST | `/api/v1/disputes/security/validate` | Validate access | dispute.read |
| GET | `/api/v1/disputes/security/audit` | Security audit log | dispute.audit |

---

## 4. Request/Response Schema Standards

### 4.1 Monetary Fields

All monetary amounts use `Decimal` type, serialized as strings in JSON.

```json
{
  "disputed_amount": "2500.00",
  "currency": "INR",
  "resolved_amount": "1800.00"
}
```

### 4.2 Timestamp Fields

All timestamps are ISO 8601 with timezone information.

```json
{
  "created_at": "2026-12-15T14:30:00+05:30",
  "due_date": "2026-12-20T14:30:00+05:30"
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
        "field": "disputed_amount",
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
| P13-001 | Blueprint | Blueprint documented |
| P13-002 | Domain model | Domain models defined |
| P13-003 | Exception detection | Exception detection implemented |
| P13-004 | Dispute creation | Dispute creation implemented |
| P13-005 | Investigation workflow | Investigation workflow implemented |
| P13-006 | Resolution management | Resolution implemented |
| P13-007 | Escalation management | Escalation implemented |
| P13-008 | SLA tracking | SLA tracking implemented |
| P13-009 | Evidence management | Evidence management implemented |
| P13-010 | Communication management | Communication implemented |
| P13-011 | Approval workflow | Approval workflow implemented |
| P13-012 | Dispute reporting | Reports generated |
| P13-013 | Dispute security | Security hardened |
| P13-014 | Dispute testing | Full test suite |
| **P13-015** | Dispute API design | API design complete; schemas documented |
| P13-016 | Dispute schema | Schema migrated |
| P13-017 | Multi-tenant | Tenant isolation verified |
| P13-018 | Performance | Performance optimized |
| P13-019 | Integration | Integration with reconciliation verified |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Decimal` type, serialized as strings
2. All currency codes must be ISO 4217 (String(3))
3. All timestamps must be timezone-aware (ISO 8601)
4. All mutating endpoints must support idempotency keys
5. All error responses must follow standardized format
6. Reconciliation and PayMatch dispute records must never be conflated in API responses
7. All endpoints require authenticated session + organization context + capability

---

## 9. Immediate Next Steps

1. Review API design with frontend team
2. Implement Pydantic v2 schemas for all models
3. Add OpenAPI documentation generation
4. Implement idempotency key middleware
5. Create API contract tests
6. Obtain sign-off on API design