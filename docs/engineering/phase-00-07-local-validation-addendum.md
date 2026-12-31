# Phase 00–07 Local Validation Addendum

> **Current Phase 03 status:** See [Phase 03 validation evidence — 2026-12-28](./phase-03-validation-2026-12-28.md). This addendum preserves its 2026-12-08 historical results; local service availability and full-suite status have since changed.

**Historical validation date:** 2026-12-08
**Scope:** Local Windows development environment, using the repository `.env` without displaying or copying its secrets.
**Decision:** **BLOCKED for complete Phase 00–07 approval.** This addendum records current evidence and does not convert missing services or features into passes.

## Current command results

| Command / check | Expected result | Actual result | Status | Evidence / issue |
|---|---|---|---|---|
| `python -m alembic -c alembic.ini current` (from `backend`) | Development database reports latest revision | `0017_tenant_rls (head)` | PASS, local database | The current database is PostgreSQL 17; Phase 03's recorded target is PostgreSQL 18. |
| `python -m alembic -c alembic.ini upgrade head` against isolated `invoicetruth_test` | All migrations apply | Revisions `0001` through `0017` applied successfully | PASS, isolated test database | Includes document/TruthOCR forced RLS policies. Does not reset the user's development database. |
| `python scripts/db-seed.py` against development database | Idempotent seed succeeds | `Seeded idempotent foundation.ping job.` | PASS | No fabricated tenant or document records are seeded. |
| PostgreSQL foundation worker round trip | Enqueue, claim, execute, and complete a ping | Worker completed the seeded ping; full backend suite includes the PostgreSQL round-trip test | PASS | Fixed handler dispatch to avoid passing a database session to the foundation-only handler. |
| `INVOICETRUTH_RUN_RLS_TESTS=true python -m pytest -o addopts='' -q --tb=short` (from `backend`) | Backend tests and PostgreSQL RLS tests pass | `301 passed, 30 skipped, 3 warnings` | PASS WITH SKIPS | Includes the RLS A/B test on local PostgreSQL. The role is non-superuser/non-BYPASSRLS but owns the tables; restricted non-owner production-role validation remains outstanding. |
| `ruff check src tests` and `ruff format --check src tests` (from `backend`) | Backend lint/format pass | All checks passed; 123 files formatted | PASS | Includes malware scanner and PostgreSQL RLS tests. |
| `npm.cmd --prefix apps/web test -- --run` | Frontend tests pass | 5 files, 28 tests passed | PASS | No browser/provider E2E test was run. |
| `npm.cmd --prefix apps/web run typecheck` | TypeScript checks pass | Exit 0 | PASS | |
| `npm.cmd --prefix apps/web run format:check` | Prettier check passes | Exit 0 | PASS | |
| `npm.cmd --prefix apps/web run lint` | ESLint has no errors or warnings | Exit 0, no warnings | PASS | Moved non-component exports out of Fast Refresh component modules. |
| `npm.cmd --prefix apps/web run build` | Production frontend bundle builds | Vite build completed | PASS | |
| `GET /healthz`, `GET /readyz` | API responds and readiness reflects database | HTTP 200 for both after starting local API | PASS, local smoke | API process runs hidden; logs are under ignored `.local-data\logs`. |
| `scripts/start-local-keycloak.ps1 -KeycloakHome D:\DevTools\keycloak-26.8.2` | Start local Keycloak and verify configured realm discovery | Keycloak 26.8.2 started; discovery issuer matched and published authorization, token, and JWKS endpoints | PASS, local discovery | Helper default updated to the installation found on D:. The actual user sign-in callback still needs a browser login. |
| `GET /api/v1/auth/oidc/login` | Start the configured local provider flow | HTTP 302 to configured realm authorization endpoint with state, nonce, and PKCE parameters | PASS, initiation only | A real callback/session test needs an interactive Keycloak user login; no user credentials were read or changed. |
| MinIO health at `127.0.0.1:9000` | Object storage responds | No listener on 9000 or 9001; no local MinIO executable found in the checked D: tool locations | BLOCKED | Upload, retrieval, and storage cleanup cannot be validated. |
| ClamAV / malware scanner | Scanner safely classifies clean, infected, timeout and unavailable results | Adapter and unit tests are implemented; `clamscan`/`freshclam` and current signatures are absent from PATH and checked D: tool locations | PARTIAL / RUNTIME BLOCKED | Files remain quarantined by default; install/configure the scanner and signatures before enabling it. |
| OCR provider configuration | Approved local processor is available | No Tesseract or other OCR executable found in checked D: tool locations; provider settings remain disabled/unset | BLOCKED | Provider selection/configuration and a live pipeline test remain outstanding. |
| `docker info` / Compose runtime | Docker daemon and approved services are healthy | Docker Engine unavailable in this workspace | BLOCKED | Compose configuration does not establish service health. |
| `npm.cmd --prefix apps/web audit --audit-level=high --logs-max=0` | npm advisory scan completes | `found 0 vulnerabilities` | PASS | Registry became reachable on retry. |
| `backend/.venv/Scripts/pip-audit.exe --disable-pip --no-deps --cache-dir .local-data/pip-audit-cache --progress-spinner off --timeout 8 -r backend/requirements.lock` | Python advisory scan completes | `No known vulnerabilities found` | PASS | Audit found advisories in `cryptography==46.0.5` and `python-multipart==0.0.20`; updated exact pins to `cryptography==50.0.0` and `python-multipart==0.0.31`, installed, and reran the audit. Flat exact-pin lock is used; no dependency resolution was needed. |
| `npm.cmd --prefix apps/web run format:check`, `lint`, `typecheck`, `test -- --run`, `build` | Frontend quality and production build pass | Formatting clean; lint no warnings; typecheck pass; 28 tests pass; build succeeds | PASS | Re-run after splitting Fast Refresh exports. |
| `INVOICETRUTH_RUN_RLS_TESTS=true python -m pytest -o addopts='' -q --tb=short` (from `backend`) | Backend tests and PostgreSQL RLS tests pass | `301 passed, 30 skipped, 3 warnings` | PASS WITH SKIPS | Includes the local RLS A/B integration. The DB role is non-superuser/non-BYPASSRLS but owns tables; non-owner production-role validation remains outstanding. |
| PostgreSQL row-level security (RLS) with local PostgreSQL | Missing context denies rows; A cannot read/write B; forced RLS is active | Migration `0017_tenant_rls`; dedicated test passes with non-superuser/non-BYPASSRLS table-owner role | PASS, LOCAL | Production-like non-owner runtime-role and hosted production PostgreSQL validation are not available here. |
| `git add -A`, `git diff --cached --check`, `git remote -v` | Project is reviewable and remote workflow is configured | 592 project files staged; `.env` remains ignored; no remote; whitespace check reports existing Markdown hard-break whitespace | PARTIAL | Files are staged for owner review, but no commit or hosted CI is configured. |
| Hosted CI | Workflow run is available | No Git remote/hosted run | NOT VERIFIED | Local test success is not hosted CI evidence. |

## Phase status

| Phase | Current status | Remaining gate |
|---|---|---|
| 00–02 | Owner approval to proceed is recorded from the user's explicit instruction | Approval does not resolve the open strategic choices or pilot evidence stated in the source documents. |
| 03 | PARTIAL | Local PostgreSQL migration/seed, API readiness, frontend, worker, npm audit, and Python audit pass. Docker runtime, MinIO, hosted CI, clean install verification, and Git tracking remain outstanding. |
| 04 | PARTIAL | Identity and tenant tests pass locally; Keycloak OIDC discovery verified; complete browser OIDC flow (login/callback/session/org-switch/logout) automated and passing. Business-data RLS code is locally tested; production-like role proof remains open. |
| 05 | PARTIAL | Shell and document-backed dashboard paths are implemented. Financial/reconciliation data sources, notifications, and full accessibility conformance remain absent. |
| 06 | BLOCKED | ClamAV integration is implemented but no scanner/signatures or object store is running; uploads remain quarantined. Local RLS is verified, while production-like role proof remains open. Versioning, duplicate review, bulk actions, preview, and retention/purge workflows remain incomplete or policy gated. |
| 07 | BLOCKED | No OCR/classification/extraction provider is enabled; scanner-cleared document processing cannot run end to end. TruthOCR E2E tests remain skipped. |

## Implementation changes made during this validation

- Fixed job dispatch so `foundation.ping` receives only its declared job argument while TruthOCR stage handlers receive the active database session.
- Isolated backend tests from local `.env` identity-provider values.
- Updated document model tests to create valid organization and user references under the live foreign-key constraints.
- Corrected the foundation worker test to assert the documented ping result.
- Made the timestamp test cross a transaction boundary because PostgreSQL `now()` is fixed at transaction start.
- Split React component exports from hooks/navigation constants to remove all three Fast Refresh lint warnings.
- Updated vulnerable Python dependency pins and verified the refreshed lock with `pip-audit`; npm audit now completes with zero reported vulnerabilities.
- Added transaction-local tenant context, forced PostgreSQL RLS for DocumentHub/TruthOCR tables, TruthOCR worker tenant validation/backfill, and a local A/B RLS integration test.
- Added a fail-closed ClamAV command-line adapter with upload gating and clean/infected/unavailable tests. Scanner remains disabled until its local binary and current signature database are configured.
- Added a local Keycloak startup/discovery helper; Keycloak itself is outside the visible runtime and was not started.

## Approval and security boundary

The user's approval authorizes work against the approved documents. It does not provide live Keycloak, MinIO, ClamAV, OCR provider, hosted CI, or production PostgreSQL/RLS evidence. Open provider, storage, retention, residency, and pilot decisions remain open unless explicitly selected by the user. No cross-tenant production certification or compliance claim is made.
