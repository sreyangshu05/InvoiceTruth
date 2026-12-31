# P13-001 — Dispute & Exception Management Blueprint

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-001  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Phase 13 Overview

Phase 13 defines the dispute and exception management layer for InvoiceTruth — the system for handling reconciliation exceptions, customer disputes, payment disputes, and exception resolution workflows. This sits between Phase 12 (Reconciliation Engine) and Phase 14 (Financial Intelligence).

Phase 13 focuses on exception detection, dispute creation, investigation workflows, resolution management, and escalation procedures.

---

## 2. Current State Assessment

Based on repository audit:

| Component | Status | Notes |
|-----------|--------|-------|
| Phase 11 (PayMatch) | Complete | Customer transaction reconciliation |
| Phase 12 (Reconciliation Engine) | Complete (docs only) | Matching engine, duplicate detection |
| Phase 13 | **Missing** | No docs, no code, no references |
| Phase 14 | Missing | Financial intelligence |
| Phase 15 (BusinessPulse) | Complete | Business intelligence |

**Gap:** No dispute or exception management documentation or implementation exists.

---

## 3. Dispute & Exception Scope

| Area | Description |
|------|-------------|
| Exception detection | Auto-detect exceptions from reconciliation results |
| Dispute creation | Create disputes from exceptions or customer complaints |
| Dispute investigation | Investigate disputed transactions |
| Dispute resolution | Resolve disputes with adjustments, credits, or explanations |
| Escalation management | Escalate unresolved disputes to higher authority |
| SLA tracking | Track dispute resolution SLAs |
| Communication | Send dispute notifications to customers and vendors |
| Evidence management | Collect and store dispute evidence |
| Approval workflow | Approve dispute resolutions above thresholds |
| Audit trail | Complete history of all dispute actions |
| Multi-tenant | Tenant isolation on all dispute data |
| Reporting | Dispute metrics and analytics |

---

## 4. PayMatch Separation Boundary

| Aspect | InvoiceTruth Dispute Mgmt (Phase 13) | PayMatch (Phase 11) |
|--------|--------------------------------------|---------------------|
| Purpose | Disputes about InvoiceTruth↔customer service | Customer's own business transaction disputes |
| Records | InvoiceTruth billing disputes | Customer's business transaction disputes |
| System of record | InvoiceTruth billing & dispute records | Customer's business dispute records |
| Conflation | **Never** — must remain separate | **Never** — must remain separate |

---

## 5. Database Implementation Plan

### 5.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_cases` | Dispute case records |
| `dispute_exceptions` | Exception records from reconciliation |
| `dispute_investigations` | Investigation records |
| `dispute_resolutions` | Resolution records |
| `dispute_escalations` | Escalation records |
| `dispute_evidence` | Evidence documents |
| `dispute_communications` | Communication logs |
| `dispute_sla_configs` | SLA configuration per organization |
| `dispute_templates` | Communication templates |

### 5.2 Indexes / Constraints

- Tenant-scoped indexes on `organization_id`
- Unique constraints on dispute case numbers
- Foreign keys with RESTRICT/CASCADE
- Check constraints on dispute status, priority, severity
- Indexes on dispute status, priority, due date

---

## 6. API Implementation Plan

### 6.1 Endpoint Groups

- `GET/POST /api/v1/disputes/cases` — Dispute case CRUD
- `GET/PUT/DELETE /api/v1/disputes/cases/{id}` — Dispute case detail
- `POST /api/v1/disputes/cases/{id}/investigate` — Start investigation
- `POST /api/v1/disputes/cases/{id}/resolve` — Resolve dispute
- `POST /api/v1/disputes/cases/{id}/escalate` — Escalate dispute
- `GET/POST /api/v1/disputes/exceptions` — Exception management
- `GET/POST /api/v1/disputes/evidence` — Evidence management
- `GET/POST /api/v1/disputes/communications` — Communication logs
- `GET/POST /api/v1/disputes/sla-configs` — SLA configuration
- `GET /api/v1/disputes/reports` — Dispute reports

### 6.2 Authorization

All endpoints require authenticated session + organization context + relevant capability (`dispute.read`, `dispute.manage`, `dispute.adjust`, `dispute.approve`).

---

## 7. Production-Readiness Roadmap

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
| P13-017 | Multi-tenant | Tenant isolation verified |
| P13-018 | Performance | Performance optimized |
| P13-019 | Integration | Integration with reconciliation verified |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)`
2. All dispute amounts must be configurable — never hardcoded
3. Dispute resolution requires server-side authorization
4. Reconciliation and PayMatch dispute records must never be conflated
5. All dispute actions must be auditable
6. Tenant isolation on all dispute queries
7. Dispute SLAs must be configurable per organization

---

## 9. Immediate Next Steps

1. Review dispute & exception management blueprint with stakeholders
2. Define dispute case types and categories
3. Implement exception detection from reconciliation results
4. Add dispute creation workflow
5. Create investigation and resolution workflows
6. Obtain sign-off on dispute blueprint