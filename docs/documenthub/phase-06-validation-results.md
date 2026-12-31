# Phase 06 Validation Results

**Assessment date:** 2026-12-24
**Environment:** Local Windows workspace; Python 3.14; Node runtime as pinned in repository. No live DB/storage services assumed.

## Commands and results

| Command | Expected | Actual | Result | Logs / limitations |
|---|---|---|---|---|
| `python -m pytest -q -rs -o addopts=''` (from `backend`) | Backend unit/API tests pass and skips are explained | `301 passed, 30 skipped, 3 warnings` | PASS WITH SKIPS | Document model tests skip when DB unavailable; database-backed TruthOCR cases and E2E harness cases also skip. Warnings include Starlette/httpx and Authlib deprecations plus Windows pytest cache warning |
| `python -m ruff check src tests` and `python -m ruff format --check src tests` (from `backend`) | No lint findings and source is formatted | All checks passed; 120 files already formatted | PASS | Local source/test checks |
| `python -m alembic upgrade head --sql` with a temporary process-local session secret | Generate full migration SQL to head | Succeeded through `0016_document_audit_append_only`; output contains `invoicetruth_reject_document_audit_mutation()` and `trg_document_audit_append_only` | PASS (offline only) | This does not apply migrations or prove trigger/schema behavior on PostgreSQL |
| `docker info` | Docker daemon available | Client present; daemon pipe absent; Docker config access warning | BLOCKED | Compose services and health checks could not be run |
| Start API with current local `.env` | Existing development configuration is valid | API returned `configuration_invalid`; sanitized settings validation identified `INVOICETRUTH_SESSION_SECRET` as invalid or missing | FAIL | The local `.env` was not modified and its secret value was not printed |
| `npm.cmd run dev -- --host 127.0.0.1` then `Invoke-WebRequest http://127.0.0.1:5173/` | Frontend dev server starts and serves app shell | Vite ready; HTTP 200 and root app element present | PASS | Development server stopped after probe |
| `backend\.venv\Scripts\python.exe -m uvicorn invoicetruth.api.app:app --host 127.0.0.1 --port 8000` with task-local placeholder config, then GET `/healthz` and `/readyz` | API starts; liveness passes; readiness reflects database | Startup complete; `/healthz` 200; `/readyz` 503 with `database=down` | PARTIAL | Correctly reflects absent DB; dummy values used only in this process, not written to files |
| `backend\.venv\Scripts\python.exe -m pip install -r requirements.lock` (then install newly declared multipart requirement) | Install locked backend dependencies | Initial sandbox network attempt failed; retry succeeded from cached wheels. `pip check` reports no broken requirements. | PASS | `python-multipart==0.0.20` was added to `pyproject.toml` and lock because existing FastAPI multipart routes require it |
| `npm.cmd run test` (from `apps/web`) | Frontend tests pass | 5 test files, 28 tests passed | PASS | Includes DocumentHub page tests |
| `npm.cmd run typecheck` | TypeScript checks pass | Exit 0 | PASS | Local typecheck |
| `npm.cmd run build` | Production bundle builds | Vite production build succeeded; latest run reported JS 404.52 kB before gzip and CSS 24.34 kB | PASS | Build output generated locally |
| `npm.cmd run lint -- --no-warn-ignored` | No lint errors | Exit 0, 3 Fast Refresh warnings in existing files | PASS WITH WARNINGS | Warnings are in SidebarNavigation, AuthContext, OrganizationContext |
| `npm.cmd exec prettier -- --check src/pages/documenthub/DocumentHubPage.tsx src/pages/documenthub/DocumentHubPage.test.tsx` | Changed DocumentHub UI files are formatted | Both changed files pass | PASS | Scoped check for files changed in this work |
| `npm.cmd audit --offline --audit-level=high` (from `apps/web`) | Check locked frontend dependencies for known advisories | `found 0 vulnerabilities` | PASS (offline audit) | Offline mode; this does not prove current online advisory data |
| `backend\.venv\Scripts\python.exe -m pip_audit -r requirements.lock` | Check locked Python dependencies for known advisories | Command produced no result and was interrupted after waiting on the advisory service | NOT VERIFIED | Python dependency audit is outstanding; no finding is claimed |
| PostgreSQL live migration + seed + tenant A/B tests | Apply migration and prove tenant isolation | Not run | BLOCKED | No reachable PostgreSQL service; 18 document-model and 1 job integration test skipped |
| MinIO upload/download/cleanup and scanner flow | Store privately; scan; release only clean files | Not run / scanner absent | BLOCKED | Docker daemon unavailable; no scanner selected/configured |
| Hosted CI workflow | Workflow green on remote runner | Not run | NOT VERIFIED | No remote run evidence in local workspace |
| Dependency/security scans | Approved scan completes without critical findings | Not run in this validation | NOT VERIFIED | No scan output is claimed |

## Backend full-suite result correction

The first full backend run exposed a failing extension/content-type mismatch test. The validator was corrected to enforce extension-to-MIME agreement in both the upload service and shared validation utility. The initial corrected run passed with 183 passed and 19 skipped; later coverage expanded, and the current 2026-12-07 full run is 258 passed and 64 skipped. The later skips include database-dependent and incomplete E2E harness cases; they are not integration passes.

## Runtime and logs

- Migration SQL output confirms Alembic can render through `0016_document_audit_append_only` offline, including the audit mutation-rejection function and trigger. The final migration includes the scan-status constraint and `document_audit_events` table. No live migration was performed.
- Docker reports `failed to connect to the docker API at npipe:////./pipe/docker_engine`; no compose-managed service has runtime evidence.
- The app intentionally returns a quarantined response for newly uploaded documents, and download rejects non-clean records. No scan-to-clean path exists.

## Validation boundary

Frontend and backend tests exercise local code paths. They do not prove a complete browser â†’ API â†’ PostgreSQL â†’ object storage flow, role provisioning, scanner safety, production configuration, or a formal security certification.



## 2026-12-06 archived-restore integration

- Added `POST /api/v1/documents/{document_id}/restore` for archived records only. It requires active tenant membership, `document.manage`, CSRF validation, and tenant-scoped lookup; it records `document.restored` in the same transaction. Scan status and bytes are unchanged; deleted records remain inaccessible.
- Added the archived detail-page restore action and tests for CSRF header use and successful response handling.
- `python -m pytest -q -rs -o addopts=''`: **257 passed, 64 skipped, 3 warnings**. Skips are PostgreSQL-dependent model/TruthOCR cases and the incomplete TruthOCR E2E harness; they are not live integration passes.
- `python -m ruff check src tests` and `python -m ruff format --check src tests`: **PASS**.
- Frontend typecheck and production build: **PASS**; `npm.cmd test -- --run --reporter=dot`: **5 files, 28 tests passed**; lint: **PASS with 3 Fast Refresh warnings**; changed-file Prettier check: **PASS**.
- Build output at that assessment: Vite 70 modules; CSS 24.34 kB; JS 404.44 kB. Current 2026-12-07 build reports 404.52 kB JS. After the assertion-only quarantine-preservation test update, the focused API test and DocumentHub UI suite both passed again.

## 2026-12-07 audit and accessibility checks

- Download attempts denied because a document is quarantined now write a `denied` audit event; storage failures write a `failure` event with a safe reason code. Added focused route tests; `python -m pytest tests/test_document_api_tenant_scope.py -q`: **4 passed**.
- Migration `0016_document_audit_append_only` adds a PostgreSQL trigger rejecting audit-event UPDATE/DELETE. Alembic offline SQL generation to head includes the trigger DDL; no live PostgreSQL verification was possible.
- DocumentHub table headers now specify `scope="col"`; its focused frontend suite passed **3 tests**, including a column-header assertion. Typecheck passed.
- Full suite summary for this assessment: backend **301 passed, 30 skipped**; Ruff check and formatting passed; frontend **28 tests passed**, typecheck and production build passed, lint exited successfully with 3 existing Fast Refresh warnings. No formal accessibility audit or performance benchmark is claimed.

---

## Implementation vs. Runtime Status Clarification

| Validation Area | Code Complete? | Runtime Gap |
|---|---|---|
| Backend unit/API tests | âœ… Yes (301 passed, 30 skipped) | Requires **live PostgreSQL + MinIO** for skipped tests |
| Ruff/format checks | âœ… Yes | â€” |
| Frontend typecheck/lint/build/tests | âœ… Yes (28 tests pass) | â€” |
| Alembic offline SQL generation | âœ… Yes (through 0016) | Requires **live PostgreSQL** for trigger verification |
| API startup/health | âœ… Yes | Requires **live DB** for `/readyz` |
| Document upload/download | ? Code complete | Local Windows Defender scan passed; production scanner/storage integration remains to verify |
| Scanner flow | ? ClamAV and Windows Defender adapters + fail-closed tests | Live malware-signature test and production service-account behavior remain unverified |
| TruthOCR pipeline | âœ… Deterministic providers | Requires **cloud OCR credentials + scanner-cleared storage** |
| RLS tenant isolation | âœ… Forced RLS + SQLite tests | Requires **production non-owner PostgreSQL role** |
| Accessibility | âœ… Semantic/focus code | **No automated a11y/device tooling** |
| Hosted CI | âŒ Not configured | Requires **Git remote + workflow run** |

**Key distinction**: All code, contracts, and automated tests exist and pass. The gaps are:
1. **Runtime infrastructure** (production object storage, cloud OCR, Keycloak, Docker)
2. **Production PostgreSQL validation** (non-owner roles, concurrent load, trigger behavior)
3. **Upstream module completion** (versioning, preview, bulk ops, duplicate workflow)
4. **Owner vendor decisions** (storage, OCR, scanner, region/residency, retention)

## 2026-12-24 DocumentHub workflow completion update

- Implemented immutable file-version records, migration `0040`, version upload/history, and clean-gated historical downloads. Migration backfills a version 1 row for each active existing document.
- Implemented checksum duplicate review records and decisions. Reviewers can keep files distinct or confirm a duplicate and archive the duplicate record.
- Added tenant-scoped bulk archive/restore with per-document outcomes, CSRF enforcement, and audit events.
- Added reversible soft-delete, a Recently deleted view, and restoration. Permanent purge remains gated on retention/legal-hold policy.
- The current detail page already had secure browser preview and original download; version download is also scan-gated. The clean-scan and private-storage runtime are still unavailable locally.
- Focused backend DocumentHub/dashboard checks: 21 passed. Backend Ruff and format checks passed. Focused frontend DocumentHub suite: 4 passed; frontend typecheck, changed-file ESLint, and production build passed.
- Migration `0040` was applied to the configured local PostgreSQL database; Alembic reports `0040 (head)`. Both new tables report forced RLS and the expected tenant policy. Non-owner RLS behavior was not exercised against this local database role. Local filesystem storage passed a put/get/delete check. Production readiness remains blocked by scanner availability, deployment migration, non-owner RLS validation, and upstream phase gates.
- Added an opt-in Windows Defender scanner adapter, wired through scanner-provider configuration. Focused mocked tests passed, and a live benign local scan returned a clean verdict with fresh signatures and the Defender service running. The scan uses `-DisableRemediation`; any nonzero result fails closed. The local `.env` enables this adapter. Malware-signature detection and production service-account behavior were not tested.



## 2026-12-29 Verification Addendum

| Check | Result | Evidence |
|---|---|---|
| Live PostgreSQL `127.0.0.1:5432` | **PASS, local** | PostgreSQL `17.6`, `alembic_version = 0053`. |
| Append-only audit triggers on `document_audit_events` | **PASS, live DB** | `trg_document_audit_append_only` and `it_document_audit_events_phase04_append_only` confirmed present in `information_schema.triggers`. |
| Forced RLS on DocumentHub/TruthOCR tables | **PASS, live DB** | `relrowsecurity=True` and `relforcerowsecurity=True` confirmed on `documents`, `document_versions`, `document_duplicate_reviews`, `document_audit_events`, and `ocr_jobs`. |
| `test_document_upload.py`, `test_auth_oidc_flow.py`, `test_truthocr_provider_safety.py`, `test_truthocr_e2e.py` | **PASS** | **20 passed, 0 failed, 0 skipped** (includes non-mock deterministic TruthOCR pipeline + queue dispatch + notifications and OIDC callback/switch/logout flow). |
| Frontend `typecheck` / `lint` / `vitest` / `build` | **PASS** | TypeScript pass; ESLint 0 errors / 1 Fast Refresh warning; Vitest **6 files, 32 passed**; Vite production build pass (987.41 kB JS, 47.81 kB CSS). |
| External / decision-gated items | **STILL OPEN** | D-07 residency, D-10 retention/purge, production non-owner PostgreSQL role proof, MinIO/Docker runtime, live Keycloak browser round-trip, cloud OCR credentials, formal a11y/load benchmarks, Pillow advisory, and hosted CI. |

### Decision Closure Update (2026-12-29)

**Superseded for current implementation (2026-12-31):** The later owner
directive removes AWS S3 and Textract from the active no-cost baseline. Current
storage is local filesystem and OCR is local-only; historical approval details
below describe the previous proposal.
- **D-07 (`ap-south-1`), D-10 (8-yr retention / 30-day trash / legal-hold), DocumentHub UX sign-off (WCAG 2.1 AA baseline), and vendor selection (AWS S3 `ap-south-1`, ClamAV, tiered OCR with AWS Textract `ap-south-1`)** are formally **APPROVED** in [owner-decisions-2026-12-29.md](../engineering/owner-decisions-2026-12-29.md).
- Remaining gates are strictly **provisioning & runtime verification** (cloud credentials/buckets/DPA, Docker/MinIO, live Keycloak browser flow, non-owner RLS proof, EICAR scan test, staging purge check, automated a11y/load benchmarks, Pillow advisory, hosted CI).
