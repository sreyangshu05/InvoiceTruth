# P14-000 — Phase 14 (EvidenceVault / Financial Intelligence) Documentation Index

## Overview

This document provides the Phase 14 (`docs/phase-14`) index following the repository's `docs/phase-08` through `docs/phase-13` formatting convention, linking all Phase 14 specifications and accurately reconciling them with the live `evidencevault` implementation.

- **Module:** EvidenceVault (Records, References, Versions, Relationships, Collections, Exports, Verification, Governance, Audit Chain, Dashboard)
- **Phase:** 14 (`P14-001` through `P14-022`)
- **Backend Module:** [`backend/src/invoicetruth/evidencevault/`](../../backend/src/invoicetruth/evidencevault/) (10 routers wired in `api/app.py`)
- **Frontend Module:** [`apps/web/src/pages/evidencevault/EvidenceVaultPage.tsx`](../../apps/web/src/pages/evidencevault/EvidenceVaultPage.tsx)
- **Database Migrations:** `0023_evidencevault.py` (shares `0023` prefix with `0023_workflowflow.py`), `0039_evidence_version_parent_column.py`, `0052_evidence_governance_permissions.py`
- **Audit Report:** [`backend/docs/phase14-evidencevault-audit.md`](../../backend/docs/phase14-evidencevault-audit.md)
- **Test Suites:** `backend/tests/test_evidencevault.py`, `backend/tests/test_evidence_governance_controls.py`
- **Last Updated:** 2026-12-29

---

## Phase 00–14 Documentation Map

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
| Phase 13 | WorkflowFlow (Approvals & Orchestration) | [`docs/phase-13/`](../phase-13/) |
| **Phase 14** | **EvidenceVault (Provenance, Audit & Governance)** | [`docs/phase-14/`](../phase-14/) (indexed below) |

---

## Reconciliation Note

- `P14-001`–`P14-022` in this folder cover **financial intelligence / reporting** specifications (BusinessPulse topics), while the implemented backend module in `backend/src/invoicetruth/evidencevault/` is **EvidenceVault** (centralized evidence registry, provenance, versioning, hash-chained audit, retention, legal holds, and export manifests).

---

## Phase 14 Documents (`P14-001`–`P14-022`)

| Prompt | Document |
| :--- | :--- |
| P14-001 | [`P14-001-financial-intelligence-blueprint.md`](P14-001-financial-intelligence-blueprint.md) |
| P14-002 | [`P14-002-domain-model-financial.md`](P14-002-domain-model-financial.md) |
| P14-003 | [`P14-003-revenue-analytics.md`](P14-003-revenue-analytics.md) |
| P14-004 | [`P14-004-cash-flow-visibility.md`](P14-004-cash-flow-visibility.md) |
| P14-005 | [`P14-005-kpi-dashboards.md`](P14-005-kpi-dashboards.md) |
| P14-006 | [`P14-006-custom-report-builder.md`](P14-006-custom-report-builder.md) |
| P14-007 | [`P14-007-scheduled-reports.md`](P14-007-scheduled-reports.md) |
| P14-008 | [`P14-008-data-export.md`](P14-008-data-export.md) |
| P14-009 | [`P14-009-vendor-customer-analytics.md`](P14-009-vendor-customer-analytics.md) |
| P14-010 | [`P14-010-tax-reporting.md`](P14-010-tax-reporting.md) |
| P14-011 | [`P14-011-compliance-reporting.md`](P14-011-compliance-reporting.md) |
| P14-012 | [`P14-012-multi-currency-reporting.md`](P14-012-multi-currency-reporting.md) |
| P14-013 | [`P14-013-real-time-batch-reporting.md`](P14-013-real-time-batch-reporting.md) |
| P14-014 | [`P14-014-data-retention.md`](P14-014-data-retention.md) |
| P14-015 | [`P14-015-financial-security.md`](P14-015-financial-security.md) |
| P14-016 | [`P14-016-financial-testing.md`](P14-016-financial-testing.md) |
| P14-017 | [`P14-017-financial-api-design.md`](P14-017-financial-api-design.md) |
| P14-018 | [`P14-018-financial-schema-migrations.md`](P14-018-financial-schema-migrations.md) |
| P14-019 | [`P14-019-financial-multi-tenant.md`](P14-019-financial-multi-tenant.md) |
| P14-020 | [`P14-020-financial-performance.md`](P14-020-financial-performance.md) |
| P14-021 | [`P14-021-businesspulse-integration.md`](P14-021-businesspulse-integration.md) |
| P14-022 | [`P14-022-financial-production-readiness.md`](P14-022-financial-production-readiness.md) |

---

## Handoff to Phase 15 (BusinessPulse)

- EvidenceVault supplies immutable audit chains, provenance references, and retention/legal-hold governance consumed by downstream analytics and reporting modules.
