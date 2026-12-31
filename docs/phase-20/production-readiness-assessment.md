# InvoiceTruth production-readiness assessment

**Assessment date:** 2026-12-28  
**Scope:** Repository, local development environment, CI configuration, and checks run from this workspace  
**Decision:** **NOT READY**  
**Deployment performed:** No

This assessment supersedes stale or internally contradictory “Complete” labels in earlier Phase 20 notes. It separates observed evidence from proposed controls. No production account, cloud project, customer data, or external provider was accessed.

## Executive finding

InvoiceTruth has a broad modular-monolith implementation: React/Vite frontend, FastAPI API, PostgreSQL/Alembic persistence, PostgreSQL-backed jobs, tenant-aware domain modules, object-storage adapters, OIDC integration, and CI. Source presence does not establish launch readiness.

The release gate fails on current evidence: frontend lint and tests fail; backend lint and the safe local test subset fail; local dependency audit could not run; Docker’s engine is unavailable; no frontend, API, object-storage, or identity-provider process is reachable on the checked loopback ports; backup restoration, staging rehearsal, and adversarial tenant testing have not been evidenced. Static review also found a malformed worker-container command. No deployment was performed.

## Repository architecture map

```mermaid
flowchart LR
  Browser[React + Vite web app] --> API[FastAPI modular monolith]
  API --> PG[(PostgreSQL + Alembic)]
  API --> Jobs[(PostgreSQL job queue)]
  Jobs --> Worker[Document worker process]
  API --> Obj[Object storage adapter]
  Worker --> Obj
  API --> OIDC[OIDC identity provider]
  API --> Ext[Accounting, bank, email, payment providers]
  API --> Domains[DocumentHub, TruthOCR, EntityLink, PurchaseVerify, DeliveryProof, PayMatch, DiscrepancyIQ, WorkflowFlow, EvidenceVault, BusinessPulse, IntegrationHub, AdminControl, Notifications, Billing]
```

This is a source-level map, not a verified running topology. Separate module directories do not establish separate deployable services. Provider configuration and operational ownership are environment-specific.

## Production-readiness inventory

| Component | Classification | Evidence and limits |
|---|---|---|
| Web application | Implemented, locally buildable; validation incomplete | Vite build passed; TypeScript check passed. ESLint reported 12 errors and 12 warnings. Vitest had 26 passed and 3 failed. Bundle output was about 970 KB minified and triggers the 500 KB warning. |
| API and domain modules | Implemented, operationally unverified | Source and routes exist. No API was listening on `127.0.0.1:8000`. |
| Database and migrations | Implemented, deployed state unverified | 48 Alembic files; `alembic heads` reports `0047`. Configured local DB is `invoicetruth` in development mode. No migration was applied in this audit. |
| Tenant authorization | Implemented in code, adversarially unverified | Capability checks and tests exist; backend checks failed and no two-tenant staging exercise was completed. |
| Authentication | Implemented with external OIDC dependency, locally unavailable | No identity provider was reachable on port 8081. Recovery, MFA, and email delivery depend on configured provider/mail flows. |
| Document processing | Partially implemented; runtime dependencies unavailable | Upload/OCR source and tests exist. No API or object storage on ports 8000/9000; scan/OCR paths were not exercised end-to-end. |
| Workers | Implemented in source; container command is suspect | `worker.Dockerfile` uses `python -m invoicetruth.workers.document.__main__:main`, which is not a valid `python -m` target. Docker engine unavailable, so image build/start was not verified. |
| Storage | Adapter implemented; durability unverified | Filesystem/MinIO/S3 code exists. No local MinIO endpoint was reachable. Bucket policy, encryption, versioning, lifecycle, and restore were not tested. |
| IntegrationHub | Partially implemented; provider-dependent | Provider source exists. Credentials, callbacks, worker execution, and sandbox syncs are not verified in the current environment. |
| Notifications | Partially implemented; delivery-dependent | In-app/preferences source exists. Email and push delivery depend on configured providers and worker validation. |
| Billing/payments | Partially implemented; sensitive flows unverified | Subscription, usage, invoice, payment APIs and UI exist. Sandbox charges, signed webhooks, refunds, recurring payments, and tax review lack end-to-end evidence. |
| CI/release | CI exists; current gates fail | `.github/workflows/ci.yml` defines web/API checks and a main-branch image push. No staging or production deployment job appears in that workflow. |
| Infrastructure | Partially described, provisioning unproven | Compose, Render, and Vercel manifests exist. No IaC project was found in the inspected root; Docker engine unavailable; no remote deployed service was verified. |
| Observability | Partially implemented, operation unverified | Logging/metrics/tracing source exists; no live collector, dashboards, alert rules, or exercised incident signal was verified. |
| Backups/DR | Missing as operating controls | Existing notes describe plans while also stating backup/restore are not configured or tested. No restore evidence exists. |
| Governance | Unverified / approval-dependent | Draft documentation exists; legal/privacy, vendor, tax, and release approvals are not evidenced. No certification is claimed. |

### Local availability check

Checked 2026-12-28 using loopback TCP probes: `5173` false, `8000` false, `5432` true, `9000` false, `8081` false. The PostgreSQL port accepting TCP does not establish schema health, backup status, or test isolation. Docker CLI exists, but `docker info` reports the engine unavailable.

## Validation performed

| Check | Result |
|---|---|
| Frontend `npm run lint` | Failed: 12 errors and 12 warnings, including service-worker parsing, purity, unused variables, `any` types, and a billing overview effect finding. |
| Frontend `npm run typecheck` | Passed. |
| Frontend `npm test` | Failed: 26 passed, 3 failed across 5 files. Failures include outdated login expectations and missing provider context in a page test. |
| Frontend `npm run build` | Passed; Vite emitted a large-chunk warning (about 970 KB minified JS). |
| Frontend `npm audit --audit-level=high` | Inconclusive: npm advisory endpoint request failed. |
| Backend `ruff check src tests` | Failed: 4,877 findings reported. |
| Backend `ruff format --check src tests` | Ruff crashed while rendering a diff (`Annotation range ... beyond the end of buffer`); conformance not established. |
| Backend safe test subset | Failed with multiple test errors and 2 assertion failures. Direct PostgreSQL tests were excluded because the configured DB is development-mode and the local role could not create a separate test DB. SQLite fixtures also hit PostgreSQL-specific schema syntax. |
| Backend `alembic heads` | Passed: one reported head, `0047`. No migration applied. |
| Backend dependency audit | Not completed: `pip_audit` is absent from the current Python environment. |
| Container/staging/restore/production checks | Not run: Docker engine unavailable; no authorized staging or production target supplied. |

The backend test run emitted a warning that a dependency using Pydantic V1 compatibility is unsupported on Python 3.14. The repository pins Python 3.14, so this is a compatibility risk requiring resolution or explicit evidence of support.

## Production-readiness scorecard

Scores reflect evidence available in this workspace, not a product-quality judgment.

| Domain | Score | Status |
|---|---:|---|
| Product surface implementation | 5/10 | Broad module coverage; provider and end-to-end paths remain unverified. |
| Security and tenant isolation | 3/10 | Controls exist; failed checks and no adversarial staging evidence block a pass. |
| Deployment and infrastructure | 2/10 | Manifests exist; no validated image or provisioned topology evidenced. |
| CI and release engineering | 3/10 | CI exists but local required checks fail; staging and rollback rehearsal are unverified. |
| Performance and capacity | 1/10 | No reproducible load baseline or stress result supplied. |
| Observability and incident operations | 2/10 | Instrumentation source exists; operational dashboards, alerts, and rehearsal are unverified. |
| Backup and disaster recovery | 1/10 | Design notes exist; no configured backup or restore evidence. |
| Privacy, governance, and vendors | 2/10 | Draft documentation exists; approvals and vendor reviews are not evidenced. |

## Technical debt and launch risk register

| ID | Severity | Finding | Required evidence/remediation |
|---|---|---|---|
| R-01 | Critical | Frontend lint fails; 3 frontend tests fail. | Repair and rerun the full web CI job on a clean install. |
| R-02 | Critical | Backend Ruff reports thousands of findings; backend tests fail. | Establish a clean lint/format baseline; fix failures; run full PostgreSQL tests on isolated DB. |
| R-03 | Critical | Tenant isolation has not passed controlled adversarial testing. | Synthetic tenants across API, files, jobs, notifications, exports, search, integrations, and billing. |
| R-04 | Critical | No verified backups/restoration exercise. | Configure encrypted backups; restore to isolation; verify integrity and record RPO/RTO. |
| R-05 | Critical | No authorized staging rehearsal or end-to-end financial flow evidence. | Isolated staging, synthetic data, provider sandbox, complete workflow report. |
| R-06 | High | Worker Docker command is malformed; image build not run. | Correct entrypoint/import layout; build and start API/worker images; verify health and shutdown. |
| R-07 | High | No demonstrated production secrets manager/rotation process. | Environment-specific least-privilege secret references; test rotation and revocation without logging values. |
| R-08 | High | Payment provider credentials, signed callbacks, recurring charges, and refunds unverified. | Provider sandbox configuration and reconciliation evidence. |
| R-09 | High | npm audit inconclusive; Python audit tool absent locally. | Run both audits in a network-enabled CI and retain results. |
| R-10 | High | Python 3.14/Pydantic V1 compatibility warning. | Resolve dependency incompatibility or establish supported version evidence. |
| R-11 | High | CI pushes mutable `latest` images on main without shown image scanning, SBOM/provenance, or staging approval. | Immutable digests, scanning, SBOM/provenance, and deployment approval separation. |
| R-12 | High | No measured load/endurance baseline; frontend chunk warning remains. | Synthetic workload benchmarks, SLO thresholds, measured optimization. |
| R-13 | Medium | Phase 20 notes label design-only work “Complete” and contradict current files/checks. | Use dated evidence links and separate implementation, validation, and approval states. |
| R-14 | Medium | Migration inventory is stale (current count 48; head `0047`, older note says 34). | Synchronize inventory; verify clean upgrade and compatibility on disposable PostgreSQL. |

## Deployment dependency map

```text
Browser -> frontend hosting -> API public URL
API -> OIDC issuer/client/redirect -> identity and membership authorization
API -> PostgreSQL (migrations, pool, backup and restore policy)
API/worker -> private object storage + malware scanning
API -> PostgreSQL job queue -> worker, retry and dead-letter handling
API/worker -> email, payments, accounting and bank providers + credentials/webhooks
API/worker -> centralized logs, metrics, traces, alerts and incident owners
Release pipeline -> immutable artifact -> staging -> checks -> approval -> production
Database + object storage + secrets/config -> encrypted backup -> isolated restore -> DR
```

Compose or hosting manifests do not prove these dependencies are provisioned or healthy. Provider credentials, network boundaries, retention, owners, and recovery targets remain environment-specific.

## Objective launch roadmap

1. Restore green frontend and backend quality gates, including dependency audits.
2. Provision a disposable PostgreSQL test service, migrate from empty state, and run integration/security tests without development data.
3. Correct and validate API/worker images and health behavior.
4. Complete controlled authentication, tenant isolation, file, API abuse, and webhook tests with synthetic tenants.
5. Provision isolated staging with OIDC, private storage/scanning, provider sandboxes, and observability.
6. Establish SLOs and run representative load, outage, and queue-backlog tests.
7. Configure backups and perform database/object restore exercises with measured RPO/RTO.
8. Complete legal/privacy, vendor, tax, commercial, and security approvals.
9. Run P20-049 synthetic staging rehearsal, then P20-050 release review. Keep production blocked until critical gates pass and owners approve.

## Final decision

**NOT READY.** The frontend build passes, but quality checks fail, backend tests do not pass, the container runtime is unavailable, and production operations, payment sandbox, backup restoration, staging rehearsal, and formal approvals lack evidence. No deployment was performed. Reclassification requires remediation and review of evidence for every critical blocker above.
