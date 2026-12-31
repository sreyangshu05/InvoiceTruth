# P08-000 — Phase 08 (EntityLink) Documentation Index

## Overview

This document provides the Phase 08 (`docs/phase-08`) index following the repository's `docs/phase-01` and `docs/phase-02` naming convention, linking all EntityLink (Phase 08) specifications and placing them within the Phase 00–08 delivery sequence.

- **Module:** EntityLink (Identity Resolution & Entity Graph)
- **Phase:** 08 (P08-001 through P08-032)
- **Status:** Complete
- **Primary Docs Directory:** [`docs/entitylink/`](../entitylink/)
- **Database Migration:** `backend/alembic/versions/0018_entitylink.py` (14 tables, RLS enforced)
- **Last Updated:** 2026-12-29

---

## Phase 00–08 Documentation Map

| Phase | Domain / Area | Primary Location |
| :--- | :--- | :--- |
| Phase 00 | Repository Architecture, Security & Standards | [`docs/architecture/`](../architecture/), [`docs/security/`](../security/) |
| Phase 01 | Foundation, Billing, Tenants, RBAC, Jobs | [`docs/phase-01/`](../phase-01/) |
| Phase 02 | Design System, Tokens, Accessibility & Shell UI | [`docs/phase-02/`](../phase-02/) |
| Phase 03–04 | Identity, Auth, OIDC & Security Validation | [`docs/identity/`](../identity/), [`docs/security/phase-04-security-validation.md`](../security/phase-04-security-validation.md) |
| Phase 05 | Application Shell & Dashboard | [`docs/application-shell/`](../application-shell/), [`docs/dashboard/`](../dashboard/) |
| Phase 06 | DocumentHub (Ingestion, Storage, Security) | [`docs/documenthub/`](../documenthub/) |
| Phase 07 | TruthOCR (Extraction, Classification, Hardening) | [`docs/truthocr/`](../truthocr/) |
| **Phase 08** | **EntityLink (Normalization, Matching, Review)** | [`docs/entitylink/`](../entitylink/) (indexed below) |
| Phase 09 | PurchaseVerify (Procurement & Matching) | [`docs/purchaseverify/`](../purchaseverify/) |

---

## Phase 08 EntityLink Documents

| Document | Purpose |
| :--- | :--- |
| [`entitylink-architecture.md`](../entitylink/entitylink-architecture.md) | System architecture and service boundaries |
| [`entitylink-data-model.md`](../entitylink/entitylink-data-model.md) | 14-table domain model and relationships |
| [`entitylink-extraction-schemas.md`](../entitylink/entitylink-extraction-schemas.md) | TruthOCR-to-EntityLink extraction contracts |
| [`entitylink-processing-lifecycle.md`](../entitylink/entitylink-processing-lifecycle.md) | Pipeline stages, eligibility, and idempotency |
| [`entitylink-matching-engine.md`](../entitylink/entitylink-matching-engine.md) | 4-signal matching engine and composite scoring |
| [`entitylink-validation-rules.md`](../entitylink/entitylink-validation-rules.md) | Normalization and identifier validation rules |
| [`entitylink-human-review-workflow.md`](../entitylink/entitylink-human-review-workflow.md) | Match review queue, merge/split recovery |
| [`entitylink-api-contracts.md`](../entitylink/entitylink-api-contracts.md) | REST API contracts and tenant scoping |
| [`entitylink-documenthub-integration.md`](../entitylink/entitylink-documenthub-integration.md) | DocumentHub & TruthOCR integration contracts |
| [`entitylink-provider-adapters.md`](../entitylink/entitylink-provider-adapters.md) | Provider adapter abstractions |
| [`entitylink-security-and-privacy.md`](../entitylink/entitylink-security-and-privacy.md) | RLS, input sanitization, prompt injection resistance |
| [`entitylink-testing-and-evaluation.md`](../entitylink/entitylink-testing-and-evaluation.md) | Evaluation metrics and test suite results |
| [`entitylink-deployment-guide.md`](../entitylink/entitylink-deployment-guide.md) | Deployment and operations notes |
| [`entitylink-known-limitations.md`](../entitylink/entitylink-known-limitations.md) | Known limitations and roadmap items |
| [`entitylink-phase-completion-report.md`](../entitylink/entitylink-phase-completion-report.md) | Full Phase 08 completion report |
| [`P08-032-entitylink-completion-gate-phase-handoff.md`](../entitylink/P08-032-entitylink-completion-gate-phase-handoff.md) | P08-001–P08-032 checklist and handoff to Phase 09 |

---

## Handoff to Phase 09 (PurchaseVerify)

- All entity tables carry `organization_id` with PostgreSQL Row-Level Security (`app.tenant_id`).
- `EntityLinkJob` is integrated with the shared `invoicetruth.db.models` foundation.
- Security controls (including `PromptInjectionGuard` and CSP headers) are documented and verified in the backend security test suite.
