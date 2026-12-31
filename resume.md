# Resume — InvoiceTruth Engineering Project

> Replace the contact placeholders and keep only work that reflects your own contribution. The evidence appendix is included to help tailor this project entry; it is not all intended for the one-page resume.

## Software Engineer | InvoiceTruth

**Multi-tenant financial operations platform** · React · TypeScript · Python · FastAPI · PostgreSQL

Designed and implemented a modular SaaS platform for financial documents, evidence, procurement, delivery verification, payments, analytics, integrations, notifications, administration, and billing.

- Built a **14-domain platform** with React/TypeScript workflows and Python/FastAPI services backed by PostgreSQL, SQLAlchemy, Alembic, shared OpenAPI contracts, and a versioned job envelope.
- Implemented document intake and review flows with bounded upload validation, scanner adapters, private storage abstractions, PDF text extraction, local Tesseract, deterministic classification/extraction, field provenance, corrections, and revision history.
- Developed explainable procurement, delivery, and payment reconciliation workflows across purchase orders, supplier invoices, receipts, bank statements, payments, and evidence, with deterministic matching and human-review states.
- Implemented domain-specific evidence and matching breadth: **13 documented delivery evidence types**, **70+ documented delivery discrepancy codes across 4 severities**, and **5 bank-statement formats / 5 payment-match strategies** in the PayMatch design and completion inventory.
- Added tenant-scoped data access, capability-based authorization, PostgreSQL RLS patterns, audit events, idempotency, webhook replay controls, durable job/outbox processing, and migration-managed schema evolution.
- Built provider-independent integrations with **5 external provider adapters plus a local demo provider**, and notification infrastructure documented with **8 API routers, 13 services, and 5 email-provider adapters**; included OAuth/PKCE, encrypted credentials, incremental sync checkpoints, retries, templates, preferences, suppression, and delivery tracking.
- Implemented SaaS billing domains for plans, subscriptions, usage, entitlements, invoices, payments, refunds, dunning, tax configuration, and revenue analytics.
- Benchmarked the deterministic local PDF-text/classification/extraction path at **5.37 ms median** across **5 generated one-page PDFs**; **23/23 expected fields** and **5/5 document classes** matched in that synthetic fixture.
- Validated the frontend with **32/32 Vitest tests passing** across 6 files; production build transformed **2,407 modules** and completed its Vite phase in **5.64 s**.

## Technology

- **Frontend:** React 19, TypeScript 5.9, Vite 7, React Router, Tailwind CSS, Axios, Vitest, Testing Library, ESLint, Prettier.
- **Backend:** Python 3.14, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, Uvicorn, pytest, Ruff.
- **Data and reliability:** PostgreSQL, decimal-safe money, tenant-scoped records/RLS, durable PostgreSQL job/outbox processing, idempotency, retries, audit/correlation IDs.
- **Contracts and operations:** OpenAPI, TypeScript and JSON contracts, Docker/Compose, Kubernetes HPA manifest, Prometheus client, local Keycloak/mailbox tools, PDF text and Tesseract providers.

## Quantified project scope

Counts from this checkout on **2026-12-29**. These describe repository size and test declarations, not user impact, coverage, or production scale.

| Metric | Measured count |
|---|---:|
| Files visible to `rg --files` under repository ignore rules | 1,456 |
| Backend Python files under `backend/src/invoicetruth` | 437 |
| Physical Python source lines in those files | 204,215 |
| Alembic migration files | 58 |
| Python test files (backend + root) | 60 |
| Python test function declarations | 665 |
| Python test class declarations | 94 |
| Frontend files under `apps/web/src` | 114 |
| Frontend test files / test declarations | 6 / 32 |
| Markdown files under `docs` | 660 |
| All documentation files under `docs` | 675 |
| Business/platform domains | 14 |

Additional module inventory counts (from phase docs; these count designed/implemented capabilities, not live provider usage):

| Scope | Documented count |
|---|---:|
| Delivery evidence categories | 13 |
| Delivery discrepancy codes / severity levels | 70+ / 4 |
| Bank statement formats / payment matching strategies | 5 / 5 |
| Integration providers | 5 external + local demo |
| Notification API routers / services / email providers | 8 / 13 / 5 |
| Billing API routers / services | 13 / 14 |

## Current local performance and build metrics

### Synthetic document pipeline — measured 2026-12-29

Repository harness: [`backend/scripts/benchmark_truthocr_corpus.py`](backend/scripts/benchmark_truthocr_corpus.py). Provider path was embedded PDF text + rule-based classification + rule-based extraction. It did not use Tesseract image OCR, a cloud provider, PostgreSQL, network calls, or real/customer documents.

| Result | Value |
|---|---:|
| Generated documents | 5 one-page PDFs |
| Classification matches | 5/5 (100% of this synthetic set) |
| Exact field matches | 23/23 (100% of expected fields in this synthetic set) |
| Pipeline latency p50 | 5.37 ms |
| Pipeline latency mean | 20.68 ms |
| Pipeline latency p95 | 83.97 ms |
| Estimated provider cost | $0.0000 for local providers, excluding machine/engineering cost |

The benchmark has **five latency samples**; its p95 is the maximum observation, not a stable production tail estimate. Safe wording: “5.37 ms median across five generated one-page PDFs; 23/23 labeled fields matched in that synthetic fixture.” Do not claim 100% production OCR accuracy.

### Frontend — measured 2026-12-29

| Check or artifact | Result |
|---|---|
| Vitest | 32 passed, 0 failed, 6 test files; 9.18 s reported duration, 11.98 s outer command time |
| TypeScript | Typecheck passed in 9.60 s; build also ran `tsc -b` |
| ESLint | Exit 0, 0 errors, 1 Fast Refresh warning; 19.19 s |
| Prettier check | Failed: 3 files flagged; 4.23 s |
| Vite build | Passed with chunk-size warning; 2,407 modules transformed; Vite phase 5.64 s; full `npm run build` 16.49 s |
| JavaScript bundle | 992.28 kB raw / 240.60 kB gzip |
| CSS bundle | 48.15 kB raw / 9.18 kB gzip |
| HTML entry | 0.40 kB raw / 0.27 kB gzip |

The design document proposes an initial JavaScript budget below 200 kB gzip. The current JS output is **40.60 kB (20.3%) above that proposal**. This is a bundle-size comparison, not a measured page-load/Core Web Vitals result.

### Backend and API — measured 2026-12-29

| Check | Result |
|---|---|
| Backend pytest (`backend/tests`) | **636 passed, 57 skipped, 16 errors**; 47.50 s pytest duration / 53.47 s outer command. Errors included missing `client` fixtures and SQLite incompatibility with PostgreSQL regex-check DDL. |
| Root tests | **1 passed, 1 failed**; foundation job test received HTTP 401 where it expected 202; 6.29 s test duration / 9.70 s outer command. |
| Combined collection | Failed on duplicate basenames in root and backend test directories (`test_job_envelope.py`, `test_foundation_job.py`). Separate root/backend runs above expose the results. |
| Ruff lint | Failed with one I001 import-order finding in `backend/tests/test_authenticated_tenant_api.py`. |
| Ruff format | Failed: 11 files would be reformatted; 486 already formatted. |
| Generated OpenAPI | 734 unique path keys / 898 method operations, but FastAPI emitted duplicate operation-ID warnings. Do not use as a clean audited endpoint count. |
| Timed API latency / load | Not measured in this pass. No production p50/p95/p99, requests/second, queue throughput, or capacity result is available. |

The current backend test run is a validation result, not a resume achievement. Do not report the suite as green. No nanosecond performance figures are measured: the document harness records milliseconds to 0.01 ms, and nanosecond claims would overstate precision.

## Phase 00–20 evidence review

The phase docs contain three different kinds of numbers: current local measurements, historical completion-report claims, and proposed design/acceptance targets. Only the first category is presented as measured in the sections above.

| Phase range | Engineering content and metric interpretation |
|---|---|
| **00–01: product, NFRs, architecture/foundation** | P00 NFRs propose API read p95 ≤300 ms / p99 ≤800 ms, document search p95 ≤1 s at 50,000 docs/tenant, async single-page extraction p95 ≤15 s, 500 active users, 200 uploads/min, 120 docs/min and 2,000 bank rows/s. Proposed availability is 99.9% web/API and 99.95% database; proposed recovery is RPO ≤15 min / RTO ≤4 h. These are draft targets, not achieved measurements. |
| **02: design system and UX** | UI budgets propose FCP <1.8 s, LCP <2.5 s, CLS <0.1, FID <100 ms, TTI <3.5 s, TBT <300 ms, and initial JS <200 kB gzip. No Lighthouse/Core Web Vitals audit was found; the current build is 240.60 kB gzip JS. Design-system adoption/accessibility/satisfaction figures in P02-045 are targets, not measured outcomes. |
| **03–05: foundation, identity, shell/dashboard** | Local reports contain historical frontend/backend counts and a 2026-12-28 local validation; the fresh 2026-12-29 test/build results above supersede older suite totals for this checkout. Phase 04 has additional local OIDC/PostgreSQL role and A/B tenant-isolation evidence, but production identity/deployment gates remain open. |
| **06–08: DocumentHub, TruthOCR, EntityLink** | Reports document uploads/storage, local deterministic OCR and entity resolution. Historical `301 passed / 30 skipped`, eight OCR E2E tests, and EntityLink precision/recall numbers appear in phase docs; they are dated or conflicting. The EntityLink evaluation doc reports 99.2% precision / 96.1% recall / 97.7% F1, while the current TruthOCR evaluation doc says no approved labeled corpus and production evaluation has not been performed. Do not use those ML/evaluation rates as project results. |
| **09–11: PurchaseVerify, DeliveryProof, PayMatch** | Completion reports claim, respectively, 373 tests / 89.7% coverage and latency-throughput figures; 599 tests / 90.2% coverage and latency-throughput figures; and 394 passing tests. These claims conflict with Phase 20’s explicit finding that no production performance baseline or load/stress run exists. They were not reproduced in this audit and should not be used as resume metrics. |
| **12–14: reconciliation/discrepancy, dispute/workflow, finance/evidence** | Reconciliation/dispute/financial performance docs mostly mark timings as targets or “Pending.” An older DiscrepancyIQ audit says 87 passed and gives ~85/320/150 ms examples, but explicitly later notes its 87-test list referenced files absent from the repo; current phase index lists 10 core tests. Treat older counts/timings as invalid until independently rerun. |
| **15–17: BusinessPulse, IntegrationHub, AdminControl** | Reports describe analytics, forecasts, exports and provider/admin controls. IntegrationHub lists five external providers plus local demo. Historical reports claim 59/59 tests for IntegrationHub and AdminControl; AdminControl also lists ~150 ms p95/~200 ms dashboard/~1,200 records/min, without a reproducible benchmark setup. Do not state those as measured. |
| **18–19: notifications and billing** | Notification reports conflict: a report claims 245 tests / 79% coverage, while a 2026-12-29 index identifies a 24-test module file; runbook latency/delivery thresholds are alert targets. Billing docs conflict between 63/63 historical tests and later status gaps, while 2026-12-29 index records 16 added billing tests and fixes to webhook verification/PDF/entitlement enforcement. Fresh whole-backend results above are authoritative for current validation, not individual module totals. Live payment credentials and formal tax review remain external gates. |
| **20: production readiness** | Phase 20 explicitly says no reproducible load/stress/endurance baseline exists and final decision is **NOT READY FOR PRODUCTION**. Its load profiles include 50–100 normal users, 500–1,000 peak users, and 2,000+ spike users, but its throughput figures conflict with P00 and with one another. Treat all capacity numbers as planning scenarios, not achieved capacity. |

## Proposed targets — not achieved results

These numbers can describe requirements you designed, but do not put them in achievement bullets as if measured.

| Metric from project docs | Draft target | Status |
|---|---:|---|
| Core API read latency | p95 ≤300 ms; p99 ≤800 ms | Proposed NFR; not load-tested |
| API write latency | p95 ≤500 ms | Proposed NFR; not load-tested; conflicts with other p95 targets |
| Document search | p95 ≤1,000 ms over 50,000 documents/tenant | Proposed; no seeded benchmark |
| Single-page document pipeline | p95 ≤15 s | Proposed/provider-dependent; not measured on a representative corpus |
| Worker throughput | ≥120 documents/min; ≥2,000 bank CSV rows/s | Proposed; no queue-drain benchmark |
| Concurrency | 500 active users, 200 uploads/min; other phase-20 scenarios specify 500–1,000 peak users | Conflicting plans; not load-tested |
| Web/API availability / database availability | 99.9% / 99.95% | Proposed; no production uptime record |
| API server error rate | <0.1% | Proposed; no production telemetry |
| Recovery | RPO ≤15 min; RTO ≤4 h | Proposed; no restore drill evidence |
| Upload boundary | P00 proposes 25 MB/file and 100 files/250 MB batch; DocumentHub docs describe a 10 MiB hard cap | Requirements conflict; actual approved limit must be reconciled |
| Email/notification | Runbook targets p95 API <200 ms, email delivery >95%, bounce <2%, complaint <0.1% | Operational thresholds/examples; no provider-delivery measurements |
| Notification creation / email throughput / in-app delivery | <50 ms / >1,000 per minute / <10 ms | Phase 18 completion-report targets; no production measurement |
| Accessibility / contrast / mobile width | WCAG AA; ≥4.5:1 text contrast; ≥360 px viewport | Design requirements; no complete WCAG or device-matrix audit |

## Phase report metrics that need revalidation

Do not put these into the experience bullets as measured achievements until the original workload, commit, environment, and raw run output are available.

| Report | Numbers reported | Why excluded from verified metrics |
|---|---|---|
| [PurchaseVerify completion report](purchaseverify-phase-completion-report.md) | 373 tests, 100% pass, 89.7% coverage; see detailed timing table below | No benchmark harness or run setup cited; Phase 20 says performance baselines/load tests were not performed; current code/test status differs. |
| [DeliveryProof completion report](deliveryproof-phase-completion-report.md) | 599 tests, 100% pass, 90.2% coverage; see detailed timing table below | Contradicts Phase 20 no-baseline/load-test finding; not reproduced. |
| EntityLink evaluation report | Precision 99.2%, recall 96.1%, F1 97.7% | No evidence corpus/run artifact and current OCR evaluation policy says no approved labeled corpus. |
| [AdminControl report](ADMINCONTROL_PHASE17_COMPLETION_REPORT.md) | 59/59; API p95 ~150 ms, dashboard ~200 ms, sync ~1,200 records/min, webhook ~50 ms, 10k-event audit query ~200 ms | No workload or benchmark setup; Phase 20 says no production baseline. |
| [IntegrationHub report](INTEGRATIONHUB_PHASE16_COMPLETION_REPORT.md) | 59/59 tests | Historical report claim, not rerun as an isolated current module result. |
| [Notifications reports](NOTIFICATIONS_PHASE18_COMPLETION_REPORT.md) and [`backend/docs/phase-18/testing-report.md`](backend/docs/phase-18/testing-report.md) | 245 tests and 79% coverage in one report; other docs show 24 or different per-suite totals | Contradicts other phase-18 reports and current source/index counts; current full backend suite has errors. |
| Billing report | 63/63 tests | Historical unit-only report; current end-to-end/backend run is not green and lacks DB-backed billing integration evidence. |
| Historical suite reports | 301 passed / 30 skipped; PayMatch 394 passed; various frontend 28/29 passed | Different dates/checkouts; fresh results above supersede for this workspace. |

### Full timing tables copied from module completion reports (unverified)

The following are the precise values that made the phase reports look like performance evidence. They are retained here so they are visible and auditable, **not as resume claims**. Phase 20 says there are no reproducible production performance baselines or load tests; no run command, dataset size, hardware, concurrency, warm-up, or raw samples accompany these tables.

**PurchaseVerify report:**

| Operation | p50 | p95 | p99 | Reported throughput |
|---|---:|---:|---:|---:|
| PO create | 45 ms | 120 ms | 280 ms | 200 req/s |
| Invoice upload | 120 ms | 350 ms | 800 ms | 150 req/s |
| Invoice matching | 85 ms | 250 ms | 600 ms | 100 req/s |
| Verification run | 200 ms | 500 ms | 1.2 s | 50 req/s |
| Dashboard KPIs | 30 ms | 80 ms | 150 ms | 300 req/s |

**DeliveryProof report:**

| Operation | p50 | p95 | p99 | Reported throughput |
|---|---:|---:|---:|---:|
| Shipment create | 45 ms | 120 ms | 280 ms | 200 req/s |
| GRN create | 80 ms | 200 ms | 450 ms | 150 req/s |
| GRN accept | 60 ms | 150 ms | 350 ms | 100 req/s |
| Service work submit | 120 ms | 300 ms | 700 ms | 80 req/s |
| Verification run | 200 ms | 500 ms | 1.2 s | 50 req/s |
| Evidence classification | 100 ms | 250 ms | 600 ms | 200 req/s |
| Timeline reconstruction | 150 ms | 400 ms | 900 ms | 80 req/s |
| Dashboard KPIs | 30 ms | 80 ms | 150 ms | 300 req/s |

**Other reported values:** BusinessPulse completion report lists expected/typical dashboard 200–500 ms, aggregation widget 50–150 ms, snapshot widget 100–300 ms, small report 200–800 ms, large report 500 ms–2 s, and natural-language query 300–1,000 ms. AdminControl reports p95 ~150 ms, dashboard ~200 ms, sync ~1,200 records/min, webhook ~50 ms and a 10,000-event audit query ~200 ms. These lack reproducible measurement evidence and are excluded from resume achievements.

## Phase coverage map

| Phase | Project area |
|---:|---|
| 00 | Product discovery, requirements, market/business model, NFRs |
| 01 | Architecture, foundation, tenancy, authorization, jobs, billing foundation |
| 02 | Design system, interaction/accessibility specifications, screen and performance budgets |
| 03 | Development foundation and local runtime validation |
| 04 | Identity, OIDC, sessions, organization membership, authorization and tenant isolation |
| 05 | Application shell, dashboards, navigation, notifications and user preferences |
| 06 | DocumentHub upload, storage, lifecycle, access and security |
| 07 | TruthOCR providers, processing, extraction, review and provenance |
| 08 | EntityLink resolution and review |
| 09 | PurchaseVerify procurement documents and matching |
| 10 | DeliveryProof receipt, shipment and service evidence |
| 11 | PayMatch payments, bank statement parsing and reconciliation |
| 12 | Reconciliation/discrepancy workflows |
| 13 | Dispute, exception and WorkflowFlow capabilities |
| 14 | EvidenceVault and financial reporting/intelligence |
| 15 | BusinessPulse analytics, forecasting, dashboards and exports |
| 16 | IntegrationHub provider adapters, synchronization and webhooks |
| 17 | AdminControl platform administration and governance |
| 18 | Notifications and communication infrastructure |
| 19 | Billing/subscriptions/usage/payments |
| 20 | Security, operations, capacity and production-readiness review |

## Documentation fixes and resume recommendations

1. **Keep actuals separate from targets.** P00–P02 and P12–P20 include design budgets; they are not latency or capacity results.
2. **Reconcile project SLOs before future claims.** API p95 targets vary from 200 to 500 ms; concurrency and throughput scenarios differ by orders of magnitude; upload limits conflict (25 MB vs 10 MiB).
3. **Reproduce phase benchmarks or mark them historical/unverified.** PurchaseVerify, DeliveryProof and AdminControl list precise latency/throughput figures despite Phase 20 saying no load baseline exists.
4. **Correct test-report contradictions.** EntityLink accuracy claims conflict with the no-approved-corpus evaluation status; DiscrepancyIQ’s earlier 87-test result is explicitly superseded; Notifications/Billing counts differ among reports.
5. **Do not claim production readiness.** The Phase 20 final gate says not ready, and the fresh current test/lint/format checks found failures.
6. **Use only the short project bullets above on a resume.** Keep the long phase/metrics audit as a supporting portfolio note. No revenue, customers, savings, uptime, throughput, API p95, or representative OCR accuracy is established by current evidence.

## Source documents

- Draft requirements and target SLOs: [`docs/P00-013-Non-Functional-Requirements-Specification.md`](docs/P00-013-Non-Functional-Requirements-Specification.md)
- UI and design budgets: [`docs/phase-02/P02-040-ui-performance-budget.md`](docs/phase-02/P02-040-ui-performance-budget.md), [`docs/phase-02/P02-045-design-system-metrics.md`](docs/phase-02/P02-045-design-system-metrics.md)
- Current local Phase 03 evidence: [`docs/engineering/phase-03-validation-2026-12-28.md`](docs/engineering/phase-03-validation-2026-12-28.md)
- Current phase 15–19 indices: [`docs/phase-15/P15-000-phase-15-documentation-index.md`](docs/phase-15/P15-000-phase-15-documentation-index.md), [`docs/phase-16/P16-000-phase-16-documentation-index.md`](docs/phase-16/P16-000-phase-16-documentation-index.md), [`docs/phase-17/P17-000-phase-17-documentation-index.md`](docs/phase-17/P17-000-phase-17-documentation-index.md), [`docs/phase-18/P18-000-phase-18-documentation-index.md`](docs/phase-18/P18-000-phase-18-documentation-index.md), [`docs/phase-19/P19-000-phase-19-documentation-index.md`](docs/phase-19/P19-000-phase-19-documentation-index.md)
- Phase 20 final production gate: [`docs/phase-20/P20-050-final-production-readiness.md`](docs/phase-20/P20-050-final-production-readiness.md)
- Phase 20 performance audit/load plan: [`docs/phase-20/P20-016-application-performance-audit.md`](docs/phase-20/P20-016-application-performance-audit.md), [`docs/phase-20/P20-022-load-stress-spike-endurance-testing.md`](docs/phase-20/P20-022-load-stress-spike-endurance-testing.md)
- TruthOCR benchmark and evaluation limits: [`backend/scripts/benchmark_truthocr_corpus.py`](backend/scripts/benchmark_truthocr_corpus.py), [`docs/truthocr/truthocr-testing-and-evaluation.md`](docs/truthocr/truthocr-testing-and-evaluation.md)
