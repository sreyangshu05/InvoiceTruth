# P01-008 — Audit Logging & Compliance Trail

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-008  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Audit Logging Assessment

InvoiceTruth already carries audit infrastructure scaffolding:

#### Database Schema (`0007_identity_bootstrap_audit.py`)
Defines audit trail foundation tables.

---

## 2. Audit Logging Requirements

| ID | Requirement |
|----|-------------|
| A-01 | Correlation ID propagation through all requests |
| A-02 | Append-only audit log (no edits/deletes) |
| A-03 | Actor, action, entity type, entity ID, timestamp |
| A-04 | Security-relevant event logging (login, permission change, etc.) |
| A-05 | Tenant-scoped audit logs |
| A-06 | Immutable audit records (append-only) |
| A-07 | Audit log retention policy |
| A-08 | Audit log export for compliance |

---

## 3. Audit Event Schema

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant organization |
| `actor_id` | UUID | User who performed the action |
| `action` | String | Action performed (create, update, delete, etc.) |
| `entity_type` | String | Type of entity affected |
| `entity_id` | UUID | ID of affected entity |
| `old_values` | JSONB | Previous values (for updates) |
| `new_values` | JSONB | New values (for creates/updates) |
| `correlation_id` | UUID | Request correlation ID |
| `timestamp` | DateTime(timezone=True) | Event timestamp |
| `ip_address` | String | Client IP address |
| `user_agent` | String | Client user agent |

---

## 4. Audit Event Categories

| Category | Events | Retention |
|----------|--------|-----------|
| Authentication | Login, logout, password reset, session creation | 2 years |
| Authorization | Role change, permission change, membership change | 2 years |
| Financial | Invoice created, payment processed, refund issued | 7 years |
| Organization | Org created, settings changed, deactivated | 7 years |
| Security | Failed login, suspicious activity, policy violation | 2 years |
| Billing | Subscription created, cancelled, upgraded | 7 years |

---

## 5. Correlation ID Requirements

| Aspect | Requirement |
|--------|-------------|
| Generation | UUID v4 generated at request entry |
| Propagation | Passed through all service calls and database queries |
| Logging | Included in all log entries |
| Response | Returned in response headers |
| Traceability | Enables end-to-end request tracing |

---

## 6. Database Implementation Plan

### 6.1 Fix existing migrations (`0001` through `0007`)

1. Add indexes on `organization_id`, `actor_id`, `timestamp`, `correlation_id`
2. Add check constraints on action enum
3. Add foreign key constraints with RESTRICT

### 6.2 New tables needed

| Table | Purpose |
|-------|---------|
| `audit_events` | Core audit event records |

### 6.3 Indexes / constraints

- Index on `(organization_id, timestamp)` for tenant-scoped queries
- Index on `correlation_id` for request tracing
- Index on `entity_type` + `entity_id` for entity history
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `actor_id` → `users.id`

---

## 7. API Implementation Plan

### 7.1 Endpoint groups

- `GET /api/v1/audit/events` — List audit events (admin/auditor only)
- `GET /api/v1/audit/events/{id}` — Audit event detail
- `GET /api/v1/audit/events/export` — Export audit logs (CSV/JSON)
- `GET /api/v1/audit/stats` — Audit statistics

### 7.2 Middleware pattern

```
1. Generate correlation ID at request entry
2. Log request start with actor, action, entity info
3. Execute request logic
4. Log request completion with result status
5. On error, log exception details with correlation ID
```

---

## 8. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-004 | Blueprint, domain model, auth schema | Schema migrates cleanly; auth APIs registered |
| P01-005 | Organization & tenant management | Multi-tenant isolation verified |
| P01-006 | RBAC & authorization | All endpoints protected; default deny verified |
| P01-007 | Background job infrastructure | Job queue operational; retry working |
| **P01-008** | Audit logging & compliance trail | Audit events captured; immutable log verified |
| P01-009 to P01-010 | Security hardening, testing | Security and testing complete |
| P01-011 to P01-018 | Integration contracts, testing | Contracts defined; tests passing |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Audit log is append-only — no edits or deletes allowed.
5. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Review audit event schema and retention policy
2. Implement correlation ID middleware
3. Add audit event logging to all mutating endpoints
4. Create audit log export functionality
5. Add integration tests for audit event capture