# P13-013 — Dispute Security & Access Control

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-013  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal Security Architect  
**Date:** December 2026

---

## 1. Current Dispute Security Assessment

InvoiceTruth foundation layer supports:

- Role-based access control (from Phase 01)
- Authorization service with `ORGANIZATION_PERMISSIONS`
- Audit logging infrastructure (from Phase 01)
- Tenant isolation on all data queries
- Security hardening (from P01-009)

**Gap:** No dispute-specific security controls exist. Phase 13-013 must define security for the dispute management system.

---

## 2. Dispute Security Requirements

| ID | Requirement |
|----|-------------|
| DS-01 | Server-side authorization enforcement (never frontend-only) |
| DS-02 | Tenant isolation on all dispute queries |
| DS-03 | Role-based permissions for dispute actions |
| DS-04 | Audit logging for all dispute decisions |
| DS-05 | No sensitive data in dispute descriptions |
| DS-06 | Secure evidence storage and access |
| DS-07 | Dispute approval workflow enforcement |
| DS-08 | Reconciliation and PayMatch dispute separation |
| DS-09 | Idempotency on dispute operations |
| DS-10 | Rate limiting on dispute endpoints |

---

## 3. Dispute Permissions

| Permission | Description | Roles |
|------------|-------------|-------|
| `dispute.read` | View dispute cases and reports | Owner, Admin, Member, Viewer, Billing Manager, Auditor |
| `dispute.manage` | Create, investigate, resolve disputes | Owner, Admin, Billing Manager |
| `dispute.adjust` | Adjust dispute amounts, override resolutions | Owner, Admin, Billing Manager |
| `dispute.approve` | Approve dispute resolutions | Owner, Admin |
| `dispute.configure` | Configure dispute rules and thresholds | Owner, Admin |
| `dispute.audit` | View dispute audit trail and compliance reports | Owner, Admin, Auditor |

---

## 4. Entity-Level Access Control

| Scenario | Access Rule |
|----------|-------------|
| User views dispute | User must have access to organization |
| User creates dispute | User must have `dispute.manage` |
| User resolves dispute | User must have `dispute.adjust` |
| User approves resolution | User must have `dispute.approve` (plus amount authority) |
| User views audit | User must have `dispute.audit` |
| User configures rules | User must have `dispute.configure` |

---

## 5. Data Protection

| Data Type | Protection | Storage |
|-----------|------------|---------|
| Dispute amounts | Encrypted at rest | Database column encryption |
| Customer PII | Masked | Database column encryption |
| Vendor tax IDs | Masked | Database column encryption |
| Dispute reasons | No PII or sensitive data | Plain text (validated) |
| Evidence files | Encrypted in object storage | Object storage with encryption |
| Audit logs | Append-only, tamper-evident | Immutable storage |

---

## 6. Rate Limiting

| Endpoint | Limit | Window |
|----------|-------|--------|
| Dispute creation | 50 requests | Per minute per org |
| Resolution submission | 30 requests | Per minute per org |
| Approval action | 20 requests | Per minute per org |
| Evidence upload | 10 requests | Per minute per org |
| Report generation | 5 requests | Per minute per org |

---

## 7. Database Implementation Plan

### 7.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_security_events` | Security events for dispute management |

### 7.2 Security Event Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `event_type` | String(50) | unauthorized_access, override_attempt, etc. |
| `user_id` | UUID | FK to users.id |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `description` | String(500) | Event description |
| `severity` | String(20) | low, medium, high, critical |
| `ip_address` | String(45) | Client IP address |
| `timestamp` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

### 7.3 Indexes / Constraints

- Index on `(organization_id, severity, timestamp)` for security queries
- Index on `event_type` for type-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `user_id` → `users.id`
- Foreign key: `dispute_case_id` → `dispute_cases.id`
- Check constraint on severity enum

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET /api/v1/disputes/security/events` — List security events
- `GET /api/v1/disputes/security/events/{id}` — Event detail
- `GET /api/v1/disputes/security/permissions` — Get user permissions
- `POST /api/v1/disputes/security/validate` — Validate access
- `GET /api/v1/disputes/security/audit` — Security audit log

### 10.2 Authorization

All endpoints require authenticated session + organization context + `dispute.audit` or `dispute.configure` capability.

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
| **P13-013** | Dispute security | Security hardened; authorization enforced |
| P13-014 | Dispute testing | Full test suite |
| P13-015 | Dispute API | APIs documented |
| P13-016 | Dispute schema | Schema migrated |
| P13-017 | Multi-tenant | Tenant isolation verified |
| P13-018 | Performance | Performance optimized |
| P13-019 | Integration | Integration with reconciliation verified |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. All dispute authorization enforced server-side
3. Tenant isolation on all dispute queries
4. Dispute approval workflow enforced server-side
5. Reconciliation and PayMatch dispute records must never be conflated
6. All security events must be logged with correlation IDs
7. Sensitive data must be encrypted at rest and in transit

---

## 9. Immediate Next Steps

1. Review dispute security model with stakeholders
2. Implement authorization middleware for dispute endpoints
3. Add entity-level access control
4. Create security event logging
5. Implement rate limiting on dispute endpoints
6. Add document encryption for stored evidence
7. Obtain sign-off on dispute security design