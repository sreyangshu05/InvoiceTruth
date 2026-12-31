# P13-000 — Phase 13 (WorkflowFlow / Dispute) Documentation Index

## Overview

This document provides the Phase 13 (`docs/phase-13`) index following the repository's `docs/phase-08`, `docs/phase-10`, `docs/phase-11`, and `docs/phase-12` formatting convention, linking all Phase 13 specifications and accurately reconciling them with the live `workflowflow` implementation.

- **Module:** WorkflowFlow (Definitions, Designer, Executions, Tasks, Approvals, Delegations, Triggers, Dashboard)
- **Phase:** 13 (`P13-001` through `P13-020`)
- **Backend Module:** [`backend/src/invoicetruth/workflowflow/`](../../backend/src/invoicetruth/workflowflow/) (8 routers wired in `api/app.py`)
- **System Templates:** [`backend/src/invoicetruth/workflowflow/templates/__init__.py`](../../backend/src/invoicetruth/workflowflow/templates/__init__.py) (5 built-in templates)
- **Frontend Module:** [`apps/web/src/pages/workflowflow/WorkflowFlowPage.tsx`](../../apps/web/src/pages/workflowflow/WorkflowFlowPage.tsx)
- **Database Migration:** `backend/alembic/versions/0023_workflowflow.py` (shares `0023` prefix with `0023_evidencevault.py`)
- **Audit Report:** [`backend/docs/phase13-workflowflow-audit.md`](../../backend/docs/phase13-workflowflow-audit.md)
- **Verified Tests:** [`backend/tests/test_workflowflow_core.py`](../../backend/tests/test_workflowflow_core.py)
- **Last Updated:** 2026-12-29

---

## Phase 00–13 Documentation Map

| Phase | Domain / Area | Primary Location |
| :--- | :--- | :--- |
| Phase 00 | Repository Architecture, Security & Standards | [`docs/architecture/`](../architecture/), [`docs/security/`](../security/) |
| Phase 01 | Foundation, Billing, Tenants, RBAC, Jobs | [`docs/phase-01/`](../phase-01/) |
| Phase 02 | Design System, Tokens, Accessibility & Shell UI | [`docs/phase-02/`](../phase-02/) |
| Phase 03–04 | Identity, Auth, OIDC & Security Validation | [`docs/identity/`](../identity/), [`docs/security/phase-04-security-validation.md`](../security/phase-04-security-validation.md) |
| Phase 05 | Application Shell & Dashboard | [`docs/application-shell/`](../application-shell/), [`docs/dashboard/`](../dashboard/) |
| Phase 06 | DocumentHub (Ingestion, Storage, Security) | [`docs/documenthub/`](../documenthub/) |
| Phase 07 | TruthOCR (Extraction, Classification, Hardening) | [`docs/truthocr/`](../truthocr/) |
| Phase 08 | EntityLink (Normalization, Matching, Review) | [`docs/phase-08/`](../phase-08/), [`docs/entitylink/`](../entitylink/) |
| Phase 09 | PurchaseVerify (Procurement & Matching) | [`docs/purchaseverify/`](../purchaseverify/) |
| Phase 10 | DeliveryProof (Shipments, GRN, Evidence) | [`docs/phase-10/`](../phase-10/), [`docs/deliveryproof/`](../deliveryproof/) |
| Phase 11 | PayMatch (Payments & Reconciliation) | [`docs/phase-11/`](../phase-11/), [`docs/paymatch/`](../paymatch/) |
| Phase 12 | DiscrepancyIQ (Detection & Investigations) | [`docs/phase-12/`](../phase-12/) |
| **Phase 13** | **WorkflowFlow (Approvals & Orchestration)** | [`docs/phase-13/`](../phase-13/) (indexed below) |

---

## Reconciliation Note

- `P13-001`–`P13-020` in this folder cover **dispute management** specifications, while the implemented backend module in `backend/src/invoicetruth/workflowflow/` is **WorkflowFlow** (generic workflow definitions, designer, executions, tasks, approvals, delegations, triggers, and dashboard).
- `workflowflow/templates/__init__.py` contains 5 complete `SYSTEM_TEMPLATES` (`invoice_approval`, `purchase_order_approval`, `payment_exception_review`, `discrepancy_investigation`, `delivery_acceptance`).
- Fixed `ConditionEvaluator._eval_node()` to evaluate the flat `{"field", "op", "value"}` expression form used by `SYSTEM_TEMPLATES` in addition to the nested `{op: {...}}` form.

---

## Phase 13 Documents (`P13-001`–`P13-020`)

| Prompt | Document |
| :--- | :--- |
| P13-001 | [`P13-001-dispute-blueprint.md`](P13-001-dispute-blueprint.md) |
| P13-002 | [`P13-002-domain-model-disputes.md`](P13-002-domain-model-disputes.md) |
| P13-003 | [`P13-003-exception-detection.md`](P13-003-exception-detection.md) |
| P13-004 | [`P13-004-dispute-creation.md`](P13-004-dispute-creation.md) |
| P13-005 | [`P13-005-investigation-workflow.md`](P13-005-investigation-workflow.md) |
| P13-006 | [`P13-006-resolution-management.md`](P13-006-resolution-management.md) |
| P13-007 | [`P13-007-escalation-management.md`](P13-007-escalation-management.md) |
| P13-008 | [`P13-008-sla-tracking.md`](P13-008-sla-tracking.md) |
| P13-009 | [`P13-009-evidence-management.md`](P13-009-evidence-management.md) |
| P13-010 | [`P13-010-communication-management.md`](P13-010-communication-management.md) |
| P13-011 | [`P13-011-approval-workflow.md`](P13-011-approval-workflow.md) |
| P13-012 | [`P13-012-dispute-reporting.md`](P13-012-dispute-reporting.md) |
| P13-013 | [`P13-013-dispute-security.md`](P13-013-dispute-security.md) |
| P13-014 | [`P13-014-dispute-testing.md`](P13-014-dispute-testing.md) |
| P13-015 | [`P13-015-dispute-api-design.md`](P13-015-dispute-api-design.md) |
| P13-016 | [`P13-016-dispute-schema-migrations.md`](P13-016-dispute-schema-migrations.md) |
| P13-017 | [`P13-017-dispute-multi-tenant.md`](P13-017-dispute-multi-tenant.md) |
| P13-018 | [`P13-018-dispute-performance.md`](P13-018-dispute-performance.md) |
| P13-019 | [`P13-019-reconciliation-integration.md`](P13-019-reconciliation-integration.md) |
| P13-020 | [`P13-020-dispute-production-readiness.md`](P13-020-dispute-production-readiness.md) |

---

## Phase 13 Completion & Hardening Summary (2026-12-29)

- **Backend Module:** 8 routers wired in `api/app.py` (`approvals`, `dashboard`, `definitions`, `delegations`, `designer`, `executions`, `tasks`, `triggers`) with database migration `0023_workflowflow.py`.
- **System Templates:** 5 built-in templates verified in `workflowflow/templates/__init__.py` (`invoice_approval`, `purchase_order_approval`, `payment_exception_review`, `discrepancy_investigation`, `delivery_acceptance`).
- **`ConditionEvaluator` Fix:** Updated `_eval_node()` in `workflowflow/engine/condition_evaluator.py` to support both flat `{"field", "op", "value"}` and nested `{op: {...}}` expression forms.
- **Verified Tests:** `backend/tests/test_workflowflow_core.py` (**3 passed, 0 failed**).

---

## Handoff to Phase 14 (EvidenceVault)

- WorkflowFlow approvals, delegations, and execution audit events integrate with Phase 14 EvidenceVault governance and archival retention policies.
