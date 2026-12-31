# P12-020 — Reconciliation Security

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-020  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal Security Architect  
**Date:** December 2026

---

## 1. Current Reconciliation Security Assessment

InvoiceTruth foundation layer supports:

- Role-based access control (from Phase 01)
- Authorization service with `ORGANIZATION_PERMISSIONS`
- Audit logging infrastructure (from Phase 01)
- Tenant isolation on all data queries
- Security hardening (from P01-009)

**Gap:** No reconciliation-specific security controls exist. Phase 12-020 must define security for the reconciliation engine.

---

## 2. Reconciliation Security Requirements

| ID | Requirement |
|----|-------------|
| RS-01 | Server-side authorization enforcement (never frontend-only) |
| RS-02 | Tenant isolation on all reconciliation queries |
| RS-03 | Role-based permissions for reconciliation actions |
| RS-04 | Audit logging for all reconciliation decisions |
| RS-05 | No sensitive data in match reason explanations |
| RS-06 | Secure document storage and access |
| RS-07 | Override approval workflow enforcement |
| RS-08 | Reconciliation and PayMatch separation |
| RS-09 | Idempotency on reconciliation operations |
| RS-10 | Rate limiting on reconciliation endpoints |

---

## 3. Reconciliation Permissions

| Permission | Description | Roles |
|------------|-------------|-------|
| `reconciliation.read` | View reconciliation matches and reports | Owner, Admin, Member, Viewer, Billing Manager, Auditor |
| `reconciliation.manage` | Create, confirm, reject matches | Owner, Admin, Billing Manager |
| `reconciliation.adjust` | Override matches, adjust amounts | Owner, Admin, Billing Manager |
| `reconciliation.audit` | View audit trail and compliance reports | Owner, Admin, Auditor |
| `reconciliation.configure` | Configure matching rules and thresholds | Owner, Admin |

---

## 4. Entity-Level Access Control

| Scenario | Access Rule |
|----------|-------------|
| User views match | User must have access to both organizations (if cross-entity) |
| User confirms match | User must have `reconciliation.manage` on both entities |
| User overrides match | User must have `reconciliation.adjust` on both entities |
| User views audit | User must have `reconciliation.audit` on organization |
| User configures rules | User must have `reconciliation.configure` on organization |

---

## 5. Data Protection

| Data Type | Protection | Storage |
|-----------|------------|---------|
| Invoice amounts | Encrypted at rest | Database column encryption |
| Bank account numbers | Masked (last 4 only) | Database column encryption |
| Vendor tax IDs | Masked | Database column encryption |
| Match reasons | No PII or sensitive data | Plain text (validated) |
| Document files | Encrypted in object storage | Object storage with encryption |
| Audit logs | Append-only, tamper-evident | Immutable storage |

---

## 6. Override Security Controls

| Control | Description |
|---------|-------------|
| Approval thresholds | Configurable per organization — never hardcoded |
| Dual approval | Required for high-value overrides |
| Override reasons | Must be from predefined categories |
| Override audit | Full audit trail with old/new values |
| Override expiry | Overrides expire if not approved within time limit |

---

## 7. Rate Limiting

| Endpoint | Limit | Window |
|----------|-------|--------|
| Match creation | 100 requests | Per minute per org |
| Match confirmation | 50 requests | Per minute per org |
| Override submission | 20 requests | Per minute per org |
| Rule execution | 10 requests | Per minute per org |
| Report generation | 5 requests | Per minute per org |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_security_events` | Security events for reconciliation |

### 8.2 Security Event Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `event_type` | String(50) | unauthorized_access, override_attempt, etc. |
| `user_id` | UUID | FK to users.id |
| `match_id` | UUID | FK to reconciliation_matches.id |
| `description` | String(500) | Event description |
| `severity` | String(20) | low, medium, high, critical |
| `ip_address` | String(45) | Client IP address |
| `timestamp` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

### 8.3 Indexes / Constraints

- Index on `(organization_id, severity, timestamp)` for security queries
- Index on `event_type` for type-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `user_id` → `users.id`
- Foreign key: `match_id` → `reconciliation_matches.id`

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET /api/v1/reconciliation/security/events` — List security events
- `GET /api/v1/reconciliation/security/events/{id}` — Event detail
- `GET /api/v1/reconciliation/security/permissions` — Get user permissions
- `POST /api/v1/reconciliation/security/validate` — Validate access
- `GET /api/v1/reconciliation/security/audit` — Security audit log

### 10.2 Authorization

All endpoints require authenticated session + organization context + `reconciliation.audit` or `reconciliation.configure` capability.

---

## 13. Production-Readiness Roadmap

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
| **P12-020** | Reconciliation security | Security hardened; authorization enforced |
| P12-021 | Testing | Full test suite |
| P12-022 | PayMatch integration | Integration verified |
| P12-023 | API design | APIs documented |
| P12-024 | Database schema | Schema migrated |
| P12-025 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. All reconciliation authorization enforced server-side
3. Tenant isolation on all reconciliation queries
4. Override approval workflow enforced server-side
5. Reconciliation and PayMatch records must never be conflated
6. All security events must be logged with correlation IDs
7. Sensitive data must be encrypted at rest and in transit

---

## 9. Immediate Next Steps

1. Review reconciliation security model with stakeholders
2. Implement authorization middleware for reconciliation endpoints
3. Add entity-level access control
4. Create security event logging
5. Implement rate limiting on reconciliation endpoints
6. Add document encryption for stored files
7. Obtain sign-off on reconciliation security design