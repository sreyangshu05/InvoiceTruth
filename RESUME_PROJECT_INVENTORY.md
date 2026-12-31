# InvoiceTruth — Engineering Resume Inventory

**Audit date:** 2026-12-29  
**Purpose:** Resume-ready project description plus reproducible repository, test, build, and local benchmark evidence.

> Metrics are separated by source and scope. Repository counts describe this checkout. Timings are local measurements from the stated machine/workload. Historical report claims and design targets are labeled as such. Do not turn synthetic/local measurements into production or customer-impact claims.

## 1. Resume-ready summary

**InvoiceTruth** is a multi-tenant financial evidence and operations platform. It brings together document management and OCR, supplier/entity resolution, purchase and delivery verification, payment reconciliation, evidence governance, workflow, discrepancy investigation, analytics, external integrations, notifications, platform administration, and SaaS billing.

**Stack:** React 19, TypeScript, Vite, Python 3.14, FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL, pytest, Vitest, Docker, OpenAPI.

### Project entry

> **InvoiceTruth — Multi-Tenant Financial Operations SaaS** | React, TypeScript, Python, FastAPI, PostgreSQL  
> Built a modular financial operations platform covering document/OCR workflows, entity resolution, procurement and delivery verification, payment reconciliation, analytics, integrations, notifications, administration, and subscription billing. Implemented tenant-aware APIs and persistence, evidence provenance and audit flows, deterministic local document processing, durable background jobs, and full-stack validation tooling.

### Resume bullets — choose only the work you personally did

- Built a modular platform spanning **14 business and platform domains**, from document intake and OCR through procurement, delivery, payments, analytics, integrations, notifications, administration, and billing.
- Implemented full-stack features using **React 19/TypeScript** and **Python/FastAPI**, backed by **PostgreSQL**, SQLAlchemy models, Alembic migrations, OpenAPI contracts, and versioned background-job envelopes.
- Developed document workflows for bounded uploads, MIME/signature validation, malware-scanner adapters, private storage, PDF text extraction, Tesseract OCR, deterministic classification/extraction, human correction, version history, provenance, and audit events.
- Implemented explainable procurement and payment reconciliation across purchase orders, invoices, receipts, bank statements, payment records, and supporting evidence, with deterministic match signals and review paths for uncertain cases.
- Added tenant-aware access using organization-scoped queries, capability checks, PostgreSQL row-level security patterns, audit trails, idempotency, and migration-managed schema changes.
- Built provider-independent integration and communication capabilities including OAuth/PKCE flows, encrypted credentials, incremental sync checkpoints, webhook replay/idempotency controls, email adapters, templates, preferences, and notification delivery tracking.
- Implemented billing domain services for plans, subscriptions, usage, entitlements, invoices, payments, refunds, dunning, tax configuration, and revenue analytics; identified live-provider and compliance gates before production use.
- Measured the deterministic PDF-text/rule-based extraction path at **5.37 ms median** over five synthetic one-page PDFs, with **23/23 expected fields** and **5/5 document classes** matching on that generated corpus.
- Built the frontend production bundle in **5.64 s** (Vite phase; **16.49 s** for the full `npm run build` command including TypeScript build), producing a **992.28 kB JS** bundle (**240.60 kB gzip**) and **48.15 kB CSS** (**9.18 kB gzip**).

## 2. Fresh measured performance

### TruthOCR synthetic corpus run

Ran the repository harness `backend/scripts/benchmark_truthocr_corpus.py` on 2026-12-29. Its synthetic mode initially hit a Python `tests` package-name collision; the run was then invoked with a temporary runner that mapped the repository test directory to the expected package name. **No project source was edited for this run.**

| Measurement | Result | Scope |
|---|---:|---|
| Documents | 5 | Five generated, one-page synthetic PDFs: purchase invoice, sales invoice, credit note, purchase order, receipt. |
| Provider path | `pdf_text` + `rule_based` classification + `rule_based` extraction | Local deterministic text path; no Tesseract image recognition, cloud provider, network, database, or real customer corpus. |
| Classification | 5/5 = **100%** | Accuracy only on these five generated samples. |
| Exact field match | 23/23 = **100%** | Exact field-string comparisons on the synthetic expected values. |
| Per-document pipeline latency p50 | **5.37 ms** | Harness timing wraps embedded-PDF text extraction, classification, schema selection, and extraction. |
| Per-document pipeline latency mean | **20.68 ms** | Five observations; first/slowest observation is much higher than the other four. |
| Per-document pipeline latency p95 | **83.97 ms** | With five observations, the harness percentile is the maximum observation, not a stable tail estimate. |
| Estimated provider cost | **$0.0000** | Harness reports zero for these local providers; excludes machine, development, and engineering costs. |

**Resume-safe phrasing:** “Benchmarked the deterministic local PDF text/classification/extraction pipeline at 5.37 ms median across five generated one-page PDFs; matched all 23 labeled fields in that synthetic fixture.” Keep the synthetic scope in the same sentence or nearby context. Do not claim 100% production OCR accuracy.

### Frontend build and tests

Measured in the current Windows checkout on 2026-12-29:

| Check | Result | Timing / output |
|---|---|---|
| Vitest | **32 passed**, 0 failed; 6 test files passed | **6.03 s** tests; **9.18 s** Vitest reported duration; **11.98 s** outer command elapsed. |
| TypeScript build/typecheck | Pass | `npm run typecheck`: **9.60 s**; production build includes `tsc -b`. |
| ESLint | Exit 0; 0 errors, 1 warning | **19.19 s**. Warning: Fast Refresh export pattern in `src/components/layout/index.tsx`. |
| Prettier check | **Failed** | **4.23 s**; 3 files flagged: `DashboardSharingPanel.tsx`, `MultiCurrencySummaryWidget.tsx`, `TeamMembersPage.tsx`. |
| Vite production build | Pass, with chunk-size warning | Vite build phase **5.64 s**; full build command **16.49 s**. Transformed **2,407 modules**. |
| JS bundle | 992.28 kB raw / 240.60 kB gzip | Vite output; chunk exceeds the configured 500 kB minified advisory threshold. |
| CSS bundle | 48.15 kB raw / 9.18 kB gzip | Vite output. |
| HTML entry | 0.40 kB raw / 0.27 kB gzip | Vite output. |

## 3. Fresh backend and repository validation

Commands were run locally on 2026-12-29. They did **not** produce a clean full-suite result.

| Check | Result | Detail |
|---|---|---|
| Backend pytest, `backend/tests` | **Failed** | **636 passed, 57 skipped, 16 errors**; pytest reported 47.50 s, outer command 53.47 s. Errors include missing `client` fixtures and SQLite DDL incompatibility with PostgreSQL regex check syntax. PostgreSQL-only RLS/concurrency/database cases and local Tesseract cases were skipped by explicit guards. |
| Root `tests` suite | **Failed** | **1 passed, 1 failed** in 6.29 s (9.70 s outer). `foundation.ping` integration expected HTTP 202 but got 401 authentication-required. |
| Combined root collection | **Failed during collection** | Backend and root tests have duplicate module basenames (`test_job_envelope.py`, `test_foundation_job.py`), triggering pytest import-file mismatch. Separate directory runs were used to identify each result above. |
| Ruff lint | **Failed** | One I001 import-order finding at `backend/tests/test_authenticated_tenant_api.py:86`. |
| Ruff format check | **Failed** | 11 files would be reformatted; 486 files already formatted. |
| OpenAPI generation | Generated with warnings | Current app schema contains **734 unique path keys / 898 method operations**. FastAPI emitted duplicate operation-ID warnings for admin, billing, and integration routes. Treat these as schema inventory counts, not a clean audited endpoint count. |
| API live endpoint latency | **Not benchmarked in this pass** | Previous local validation recorded `/healthz` and `/readyz` HTTP 200, but no timed request distribution or load test was run here. |

**Important:** There is no measured production API p50/p95/p99, requests/second, queue throughput, database query latency, concurrency capacity, availability, or OCR accuracy on representative real-world data. Performance targets found in architecture documents are proposed budgets, not results. There are no nanosecond-resolution performance results to report; request/document workflows are measured in milliseconds or seconds. The benchmark harness stores latency to 0.01 ms precision, so presenting nanoseconds would imply unsupported precision.

## 4. Current repository inventory

Reproducible source-derived counts from this checkout on 2026-12-29:

| Inventory metric | Count | Counting rule |
|---|---:|---|
| All files returned by `rg --files` | 1,456 | Repository files visible to ripgrep under current ignore rules. |
| Backend Python source files | 437 | `backend/src/invoicetruth/**/*.py`. |
| Backend Python source lines | 204,215 | Raw physical lines across those 437 files; not logical LOC, authored LOC, or net contribution. |
| Alembic migration files | 58 | `backend/alembic/versions/*.py`. |
| Backend and root Python test files | 60 | `backend/tests` plus root `tests`, file name starts `test_`. |
| Python test function declarations | 665 | AST count of sync/async functions whose names start `test_`. |
| Python test class declarations | 94 | AST count of classes whose names start `Test`; test methods are included in function count. |
| Frontend source files | 114 | All files recursively under `apps/web/src`. |
| Frontend test files | 6 | `.test.ts` / `.test.tsx` under `apps/web/src`. |
| Frontend test declarations | 32 | `it(...)` / `test(...)` occurrences; actual fresh run also passed 32. |
| Markdown files under `docs` | 660 | Recursive `*.md` count. |
| All documentation files under `docs` | 675 | All file types recursively under `docs`. |
| Business/platform domains | 14 | TruthOCR, DocumentHub, EntityLink, PurchaseVerify, DeliveryProof, PayMatch, EvidenceVault, WorkflowFlow, DiscrepancyIQ, BusinessPulse, IntegrationHub, AdminControl, Notifications, Billing. |

The Python source count includes all `.py` files under the package path, including package initializer files. Raw line counts are convenient inventory data but weak resume metrics; use feature scope, defensible test outcomes, and the clearly scoped synthetic benchmark instead.

## 5. Full engineering scope

| Area | Implemented scope visible in code and docs |
|---|---|
| Identity and tenancy | OIDC/session foundations, organization onboarding, memberships, invitations, roles and permissions, email verification, tenant-scoped APIs. |
| DocumentHub | Upload validation, lifecycle/versioning, private storage adapter, document access control, integrity/checksums, audit events, retention, bulk operations, preview/security. |
| TruthOCR | PDF embedded-text and Tesseract providers, deterministic classification/extraction, field schemas/validation, confidence/provenance, processing stages, retries/idempotency, human review, revisions, queue status, cost/rate controls and observability. |
| EntityLink | Supplier/customer identity candidates, entity resolution/matching, provenance, review and organization scoping. |
| PurchaseVerify | Requisitions, purchase orders, supplier quotations, invoice/receipt domain, matching and procurement verification. |
| DeliveryProof | Shipment/dispatch, goods receipt, inspections/acceptance, service work, evidence mapping, event timelines, quantity fulfilment reconciliation and discrepancies. |
| PayMatch | Payment obligations and records, CSV/OFX/QIF/CAMT/JSON parsing, transaction normalization, matching, allocation, settlement, fees, refunds/reversals and investigation. |
| EvidenceVault | Evidence records and versions, provenance, governance, permissions, linkage and audit. |
| WorkflowFlow | Workflow state/lifecycle, approval tasks, evidence links, transitions and audit. |
| DiscrepancyIQ | Discrepancy detection/classification, investigation cases, resolution state and evidence references. |
| BusinessPulse | Financial/procurement/delivery/payment analytics, dashboards/widgets, forecasting readiness, reports, exports and guarded insight/query features. |
| IntegrationHub | Provider registry, OAuth/PKCE, encrypted credentials, mappings, incremental/full sync, checkpoints, retry/rate controls, webhooks and audit. |
| AdminControl | Platform RBAC, tenant/user lifecycle, consented support access, config/feature flags, incidents, monitoring, billing administration and audit exploration. |
| Notifications | Event-driven in-app/email delivery, templates/versioning, provider adapters/failover, suppression, preferences/policies, quiet hours, digests and delivery logs. |
| Billing | Plans/prices, subscription lifecycle, trials/proration, usage/entitlements, invoicing/PDF, payment/refund abstractions, dunning, tax configuration, webhooks and revenue analytics. |

### Cross-cutting engineering

- Decimal-safe money and explicit currency handling for financial records.
- Tenant-aware persistence with organization IDs, capability authorization, RLS patterns and scoped API/service lookups.
- Durable PostgreSQL job/outbox approach, idempotency keys, retry state, webhook replay controls and audit/correlation identifiers.
- Versioned Alembic schema, Pydantic request/response models, OpenAPI export and TypeScript/job JSON contracts.
- Provider abstraction boundaries for OCR, identity, email, payments, storage and accounting/banking integrations.
- Operational assets include API and worker Dockerfiles, Compose deployment config, Kubernetes HPA, PostgreSQL maintenance SQL, health/readiness routes, Prometheus client, database scripts, local Keycloak/mailbox helpers.

## 6. Technology detail

- **Web:** React 19.2, TypeScript 5.9, Vite 7, React Router 7, Tailwind CSS 4, Axios, Vitest 4, Testing Library, ESLint 9 and Prettier 3.
- **Backend:** Python 3.14, FastAPI 0.165, Pydantic 2.12, SQLAlchemy 2.0, Alembic 1.17, Uvicorn, Authlib, HTTPX, pytest 9, Ruff 0.14.
- **Persistence/runtime:** PostgreSQL, JSON/JSONB, explicit decimal fields, PostgreSQL durable jobs/outbox, private object-storage adapter, Tesseract local OCR option.
- **Contracts:** OpenAPI JSON, shared TypeScript money/problem/TruthOCR definitions, JSON job-envelope v1 schema.
- **Deployment/config:** Docker Compose, API/worker container definitions, Kubernetes HPA manifest, environment-backed configuration, local OIDC and SMTP/mailbox tooling.

## 7. Historical report figures — do not blend with fresh runs

Completion reports contain useful module history but disagree with each other and with this checkout’s fresh test evidence. Use only when you can point to the original dated run.

| Report claim | What it says | Resume treatment |
|---|---|---|
| Historical broad backend result | 301 passed / 30 skipped | Superseded for this checkout; do not present as current. |
| PayMatch completion report | 394 combined tests passed | Historical module result; not rerun as a module total in this pass. |
| DeliveryProof completion report | 599 tests, 100% pass, 90.2% coverage | Report claim only; not independently reproduced here. Omit unless you retain run artifacts. |
| AdminControl completion report | 59/59 tests | Historical report; its listed suite totals do not reconcile cleanly. |
| IntegrationHub completion report | 59/59 tests | Historical report; not rerun as module-specific total. |
| Billing readiness report | 63/63 unit tests; no DB-backed integration tests | Conflicts with an earlier phase status report; not rerun here. |
| Design/performance plans | Targets such as p95, throughput, bundle budgets | Requirements/proposals, not benchmarks. Never phrase as achieved results. |

## 8. What is not established

The repository does not establish customer usage, real document/payment volume, revenue, savings, production uptime, deployment frequency, error-rate reduction, production throughput, or latency. It also does not establish production OCR precision/recall, representative-data field accuracy, or a single current overall test pass rate.

Phase reports identify open operational gates, including production object storage/scanner configuration, provider credentials, database-backed/security-role validation, hosted CI, and billing provider/tax review. The 2026-12-29 checks in this document show current frontend success alongside backend test/format/lint issues. Describe this as a substantial implemented project in the current checkout; do not call it production-ready or claim live integrations without separate evidence.

No Git HEAD commit or remote was present during this audit, so there is no commit history from which to estimate personal authorship or contribution volume. Resume ownership claims must match your actual work.

## 9. Interview-ready engineering stories

1. **Financial integrity:** explain decimal arithmetic, currency representation, idempotent allocation, auditability and how the project separates billing of the SaaS from customer payment reconciliation.
2. **Tenant boundaries:** describe organization-scoped lookups, capability checks, RLS policies, tenant IDs in data relationships, and which non-owner PostgreSQL checks are still open.
3. **Document trust:** walk through validation/scanning, private storage, OCR provider boundaries, confidence/provenance and human correction; explain why deterministic synthetic correctness is not production OCR accuracy.
4. **Async reliability:** explain durable job envelopes, retries, checkpoints, deduplication, webhook replay protection and how users see processing state.
5. **Measurement discipline:** distinguish target budgets from measured results, explain the tiny five-document OCR benchmark and why p95 is not stable at n=5, and discuss frontend build size and backend test failures transparently.

## 10. Evidence files

- Current Phase 03 local validation and gates: [`docs/engineering/phase-03-validation-2026-12-28.md`](docs/engineering/phase-03-validation-2026-12-28.md)
- OCR architecture/status and local provider notes: [`docs/truthocr/truthocr-phase-completion-report.md`](docs/truthocr/truthocr-phase-completion-report.md)
- DocumentHub status and performance limitations: [`docs/documenthub/phase-06-completion-report.md`](docs/documenthub/phase-06-completion-report.md), [`docs/documenthub/documenthub-performance-report.md`](docs/documenthub/documenthub-performance-report.md)
- TruthOCR benchmark harness: [`backend/scripts/benchmark_truthocr_corpus.py`](backend/scripts/benchmark_truthocr_corpus.py)
- Billing readiness/gaps: [`docs/phase-19/production-readiness-report.md`](docs/phase-19/production-readiness-report.md)
- PayMatch historical completion report: [`paymatch-phase-completion-report.md`](paymatch-phase-completion-report.md)
- Project architecture: [`docs/engineering/repository-architecture.md`](docs/engineering/repository-architecture.md)
