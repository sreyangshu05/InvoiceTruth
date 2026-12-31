# P12-000 — Phase 12 (DiscrepancyIQ / Reconciliation) Documentation Index

## Overview

This document provides the Phase 12 (`docs/phase-12`) index following the repository's `docs/phase-08`, `docs/phase-10`, and `docs/phase-11` formatting convention, linking all Phase 12 specifications and placing them within the Phase 00–12 delivery sequence.

- **Module:** DiscrepancyIQ (Taxonomy, Detection Rules/Runs, Findings, Investigations, Risk Calibration)
- **Phase:** 12 (`P12-001` through `P12-025`)
- **Status:** Complete (10/10 core tests passing; migration `0054` ready; `DIQ-001`–`DIQ-003` resolved)
- **Backend Module:** [`backend/src/invoicetruth/discrepancyiq/`](../../backend/src/invoicetruth/discrepancyiq/) (6 routers wired in `api/app.py`)
- **Frontend Module:** [`apps/web/src/pages/discrepancyiq/DiscrepancyIQPage.tsx`](../../apps/web/src/pages/discrepancyiq/DiscrepancyIQPage.tsx)
- **Database Migration:** [`backend/alembic/versions/0054_discrepancyiq.py`](../../backend/alembic/versions/0054_discrepancyiq.py) (18 tenant-scoped tables)
- **Audit Report:** [`backend/docs/phase12-discrepancyiq-audit.md`](../../backend/docs/phase12-discrepancyiq-audit.md)
- **Verified Tests:** [`backend/tests/test_discrepancyiq_core.py`](../../backend/tests/test_discrepancyiq_core.py) (`10 passed, 0 failed`)
- **Last Updated:** 2026-12-29

---

## Phase 00–12 Documentation Map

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
| **Phase 12** | **DiscrepancyIQ (Detection & Investigations)** | [`docs/phase-12/`](../phase-12/) (indexed below) |

---

## Phase 12 Documents (`P12-001`–`P12-025`)

| Prompt | Document |
| :--- | :--- |
| P12-001 | [`P12-001-reconciliation-blueprint.md`](P12-001-reconciliation-blueprint.md) |
| P12-002 | [`P12-002-domain-model-matching-entities.md`](P12-002-domain-model-matching-entities.md) |
| P12-003 | [`P12-003-three-way-matching-engine.md`](P12-003-three-way-matching-engine.md) |
| P12-004 | [`P12-004-bank-reconciliation.md`](P12-004-bank-reconciliation.md) |
| P12-005 | [`P12-005-duplicate-detection.md`](P12-005-duplicate-detection.md) |
| P12-006 | [`P12-006-confidence-scoring.md`](P12-006-confidence-scoring.md) |
| P12-007 | [`P12-007-auto-matching-rules.md`](P12-007-auto-matching-rules.md) |
| P12-008 | [`P12-008-manual-review-interface.md`](P12-008-manual-review-interface.md) |
| P12-009 | [`P12-009-match-override-correction.md`](P12-009-match-override-correction.md) |
| P12-010 | [`P12-010-reconciliation-state-machine.md`](P12-010-reconciliation-state-machine.md) |
| P12-011 | [`P12-011-reconciliation-audit-trail.md`](P12-011-reconciliation-audit-trail.md) |
| P12-012 | [`P12-012-multi-entity-reconciliation.md`](P12-012-multi-entity-reconciliation.md) |
| P12-013 | [`P12-013-cross-currency-matching.md`](P12-013-cross-currency-matching.md) |
| P12-014 | [`P12-014-partial-payment-matching.md`](P12-014-partial-payment-matching.md) |
| P12-015 | [`P12-015-installment-matching.md`](P12-015-installment-matching.md) |
| P12-016 | [`P12-016-credit-note-matching.md`](P12-016-credit-note-matching.md) |
| P12-017 | [`P12-017-refund-matching.md`](P12-017-refund-matching.md) |
| P12-018 | [`P12-018-reconciliation-reporting.md`](P12-018-reconciliation-reporting.md) |
| P12-019 | [`P12-019-reconciliation-performance.md`](P12-019-reconciliation-performance.md) |
| P12-020 | [`P12-020-reconciliation-security.md`](P12-020-reconciliation-security.md) |
| P12-021 | [`P12-021-reconciliation-testing.md`](P12-021-reconciliation-testing.md) |
| P12-022 | [`P12-022-paymatch-integration.md`](P12-022-paymatch-integration.md) |
| P12-023 | [`P12-023-reconciliation-api-design.md`](P12-023-reconciliation-api-design.md) |
| P12-024 | [`P12-024-reconciliation-schema-migrations.md`](P12-024-reconciliation-schema-migrations.md) |
| P12-025 | [`P12-025-reconciliation-production-readiness.md`](P12-025-reconciliation-production-readiness.md) |

---

## Phase 12 Completion & Hardening Summary (2026-12-29)

- **Migration `0054`:** [`0054_discrepancyiq.py`](../../backend/alembic/versions/0054_discrepancyiq.py) creates/drops all 18 DiscrepancyIQ tables (`down_revision = "0053"`).
- **`DIQ-001` (Fixed):** BOM-aware UTF-8/UTF-16 decoding helper (`_decode_bytes`) + fixed `CSVParser` Pydantic field declarations in `discrepancyiq/parsers.py`.
- **`DIQ-002` (Fixed):** IQR outlier detection with `min_samples=10` sparse-data guard in `StatisticalMatcher.detect_amount_anomalies()`.
- **`DIQ-003` (Fixed):** `POST /{run_id}/cancel` in `detection_runs.py` removes partial `DetectionResult` rows under `with_for_update()` locking.
- **Bulk Resolve/Waive API:** `POST /bulk-status` in `findings.py` updates up to 200 tenant-scoped findings to `resolved` or `waived`.
- **Templates & Streaming:** `discrepancyiq/templates.py` adds built-in investigation templates and `stream_detection_batches()`.
- **Verified Tests:** `backend/tests/test_discrepancyiq_core.py` (**10 passed, 0 failed**).

---

## Handoff to Phase 13 (WorkflowFlow)

- DiscrepancyIQ findings, risk assessments, and investigation decisions integrate with WorkflowFlow approval and escalation policies.
