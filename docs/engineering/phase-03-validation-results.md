# Phase 03 Foundation Validation Results

> **Current status:** See [Phase 03 validation evidence — 2026-12-28](./phase-03-validation-2026-12-28.md). The results below are historical and do not represent current live-service or dependency-scan evidence.

**Historical execution date:** 2026-12-06
**Host:** Windows PowerShell; Node 24.6.0 and Python 3.14.0 pins are recorded in the repository.
**Decision:** **BLOCKED — live service, dependency scan, and hosted CI gates are unresolved**

**Historical snapshot:** These results are from 2026-12-06. The PostgreSQL, migration, seed, worker, API readiness, and latest test results have changed. Use the [2026-12-07 local validation addendum](./phase-00-07-local-validation-addendum.md) and [updated completion report](./phase-03-completion-report.md) for current status.

“Historical” identifies a result from a prior workspace validation rather than a command repeated today. No live service success is inferred from an offline or SQLite test.

| Command / check | Expected result | Actual result | Status / evidence |
|---|---|---|---|
| `python -m pytest -o addopts= -q` (from `backend`) | All runnable backend tests pass | 243 passed, 64 skipped, 3 warnings, 20.73s | **PASS WITH SKIPS**. Skips include 19 TruthOCR E2E tests and DB cases requiring PostgreSQL. Warnings include dependency deprecations and pytest cache path. |
| `python -m ruff check src tests` (from `backend`) | CI lint is clean | All checks passed | **PASS**. |
| `python -m ruff format --check src tests` (from `backend`) | No formatting changes required | 120 files already formatted | **PASS**. |
| `python -m alembic upgrade head --sql` (from `backend`) | Current migration chain generates | Exit 0, output suppressed; prior Phase 07 validation identifies head as revision 0012 | **PASS, OFFLINE ONLY**. Does not test the database. |
| `python scripts/export-openapi.py` twice with test settings | Export is deterministic | Both exports succeeded; output SHA-256 matched: `3D792BC010580BF079857BC3A26E7126E3F2FBE2C6313FC47DD0A5EC9A4A1CD1` | **PASS, DETERMINISM**. Checkout files are untracked, so Git diff is not a baseline comparison. |
| `tests/test_job_envelope.py` within backend pytest | Job contract required fields are present | Included in passing backend run | **PASS**. |
| Seed script inspection | Seed is idempotent and creates coherent data | Removed random tenant/user document rows with fake ready states; seed now enqueues only `foundation.ping` | **CODE FIX**. Live invocation awaits PostgreSQL. |
| `npm.cmd run lint`, `typecheck`, `format:check`, `test -- --run`, `build` (from `apps/web`) | Web quality, tests and production build pass | Lint exit 0 with 3 Fast Refresh warnings; typecheck and format passed; 3 files/19 tests passed; Vite build passed (68 modules) | **PASS**. |
| `npm.cmd run dev -- --host 127.0.0.1 --port 5178 --strictPort` + `GET /` | Frontend dev server starts and serves page | Vite ready in 1.958s; HTTP 200; server stopped after smoke check | **PASS**. |
| `docker info --format '{{.ServerVersion}}'` | Docker Engine responds | Cannot connect to `npipe:////./pipe/docker_engine`; Docker config access denied under default config | **FAIL / HOST BLOCKER**. Retried with workspace Docker config; engine pipe still absent. |
| Docker runtime discovery | Approved local Docker Engine is installed/running | Docker CLI exists; Docker Desktop executable/service is absent and Docker Engine pipe is unavailable | **BLOCKED**. |
| `docker compose config` | Compose file parses | Exit 0; resolved services include Postgres, MinIO, and MinIO init waiting for MinIO health | **PASS, CONFIG ONLY**. Does not prove image pulls or runtime health. |
| PostgreSQL endpoint probe at `127.0.0.1:5432` with documented local credentials | Approved local/test DB accepts configured credentials | A Windows PostgreSQL 17 service listens on the port; both expected DB names reject the documented user/password | **BLOCKED / VERSION AND CREDENTIAL MISMATCH**. Approved stack pins PostgreSQL 18. No migration, seed, or mutation attempted against this unverified server. |
| MinIO endpoint probe at `127.0.0.1:9000` | Local object store responds | TCP connection timed out | **BLOCKED / SERVICE UNAVAILABLE**. |
| API Uvicorn startup + `GET /healthz`, `GET /readyz` | Process starts; health returns 200; readiness reflects dependencies | Startup completed; `/healthz` returned 200; `/readyz` returned 503 without PostgreSQL | **PASS / EXPECTED NOT READY**. Logs recorded `api_started`, request completion with 200 and 503; server was stopped after the check. |
| Live PostgreSQL migration/connectivity | Migrations apply and API readiness succeeds | Not run; no reachable database/daemon | **BLOCKED**. |
| `python scripts/db-seed.py` against isolated DB | Idempotent seed completes | Not run; no live DB | **BLOCKED**. Script now only seeds the foundation ping. |
| MinIO/object storage health and upload | Local service healthy and accepts a synthetic object | Not run; Docker unavailable | **BLOCKED**. |
| DB-backed worker round trip | Job enqueue, claim, completion succeeds | DB-dependent tests skipped; no live DB | **BLOCKED**. |
| `git remote -v` / hosted GitHub Actions | Authorized remote and workflow result exist | No remote configured; no hosted run | **NOT CONFIGURED / NOT VERIFIED**. |
| `npm.cmd audit --audit-level=high` (web) | Dependency scan completes | Registry audit endpoint failed; npm log location was unwritable | **UNVERIFIED / NETWORK-HOST LIMIT**. |
| `python -m pip_audit -r requirements.lock` (backend) | Python dependency scan completes | `No module named pip_audit` | **NOT RUN / TOOL MISSING**. |
| Runtime startup / `/healthz` / `/readyz` | Frontend/API start and readiness reflects dependencies | Prior report contained a health check, but current run did not start services | **NOT RE-RUN**. |
| Git working tree | Changes are trackable for review | Project files appear untracked in this workspace | **PARTIAL**. No commit/remote was created. |

## Current blockers

1. `ENV-001`: Docker Engine unavailable, blocking PostgreSQL, MinIO, migration/seed, `/readyz` success, and worker round-trip evidence.
2. `CI-001`: no Git remote or hosted CI execution is available from this checkout.
3. `SEC-001`: npm scan needs registry access; Python audit tool is absent from active environment.
4. `CONTRACT-001`: OpenAPI is reproducible, but frontend client/type compatibility is not separately enforced.

The exact approval scope is recorded in [approval reconciliation](./phase-03-approval-reconciliation.md). It does not replace operational verification.
