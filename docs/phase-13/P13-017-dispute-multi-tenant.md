# P13-017 — Dispute Multi-Tenancy & Isolation

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-017  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Multi-Tenancy Assessment

InvoiceTruth foundation layer supports:

- Multi-tenant architecture (organization_id on all tables)
- Organization model with memberships and roles
- Role-based access control (from Phase 01)
- Tenant isolation on all data queries

**Gap:** No dispute-specific multi-tenancy controls exist. Phase 13-017 must define tenant isolation for dispute management.

---

## 2. Multi-Tenant Dispute Overview

Multi-tenant dispute management allows multiple organizations to use the dispute system with complete data isolation between them.

---

## 3. Tenant Isolation Rules

| Rule | Description |
|------|-------------|
| Organization isolation | Users can only access disputes within their organization |
| Cross-org access prohibited | No access to disputes from other organizations |
| Data filtering | All queries filtered by organization_id |
| Audit isolation | Audit logs isolated per organization |
| Reporting isolation | Reports generated per organization |

---

## 4. Entity-Level Access Control

| Scenario | Access Rule |
|----------|-------------|
| User views dispute | User must be member of dispute's organization |
| User creates dispute | User must be member of organization with `dispute.manage` |
| User resolves dispute | User must be member of organization with `dispute.adjust` |
| User approves resolution | User must be member of organization with `dispute.approve` |
| User views audit | User must be member of organization with `dispute.audit` |

---

## 5. Database Implementation Plan

### 5.1 Indexes / Constraints

All dispute tables include `organization_id` foreign key to `organizations.id`:

```sql
CREATE INDEX idx_dispute_cases_org ON dispute_cases(organization_id);
CREATE INDEX idx_dispute_exceptions_org ON dispute_exceptions(organization_id);
CREATE INDEX idx_dispute_investigations_org ON dispute_investigations(organization_id);
CREATE INDEX idx_dispute_resolutions_org ON dispute_resolutions(organization_id);
CREATE INDEX idx_dispute_escalations_org ON dispute_escalations(organization_id);
CREATE INDEX idx_dispute_evidence_org ON dispute_evidence(organization_id);
CREATE INDEX idx_dispute_communications_org ON dispute_communications(organization_id);
CREATE INDEX idx_dispute_sla_configs_org ON dispute_sla_configs(organization_id);
CREATE INDEX idx_dispute_approvals_org ON dispute_approvals(organization_id);
```

---

## 10. API Implementation Plan

### 10.1 Tenant Isolation Middleware

```
1. Extract organization_id from session/context
2. Add organization_id filter to all dispute queries
3. Validate user is member of organization
4. Reject cross-organization access with 403
5. Log access attempt in audit trail
```

### 10.2 Authorization

All endpoints require authenticated session + organization context + relevant capability (`dispute.read`, `dispute.manage`, `dispute.adjust`, `dispute.approve`).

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
| P13-015 | Dispute API | APIs documented |
| P13-016 | Dispute schema | Schema migrated |
| **P13-017** | Multi-tenant | Tenant isolation verified; cross-org access rejected |
| P13-018 | Performance | Performance optimized |
| P13-019 | Integration | Integration with reconciliation verified |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. All dispute queries filtered by organization_id
3. Cross-organization access rejected with 403
4. Reconciliation and PayMatch dispute records must never be conflated
5. All multi-tenant actions must be auditable
6. Tenant isolation enforced server-side (not frontend-only)

---

## 9. Immediate Next Steps

1. Review multi-tenant model with stakeholders
2. Implement tenant isolation middleware for dispute endpoints
3. Add organization_id filter to all dispute queries
4. Create cross-tenant access tests
5. Add organization membership validation
6. Obtain sign-off on multi-tenancy design