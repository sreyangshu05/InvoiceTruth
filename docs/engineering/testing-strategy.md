# InvoiceTruth Testing Strategy

**Prompt:** P03-017 — Application Testing Infrastructure  
**Assessment date:** 2026-12-01  
**Status:** **Proposed strategy — test infrastructure not configured**

## 1. Decision and approval status

Phase 01 recommends a mixed application: React/TypeScript SPA, Python/FastAPI API and separately deployed worker processes; it also recommends `pytest`/HTTPX/Hypothesis, Vitest/Testing Library, Playwright, and PostgreSQL-backed integration tests. These are recommendations, not approved project dependencies or runnable test suites. `D-16` remains open, the stack/runtime is unapproved, and [P00-018](../P00-018-Risk-Feasibility-Assessment.md) still prohibits coding and provisioning pending its six strategic decisions and two pilot validation gates.

No source application, test configuration, dependency manifest/lockfile, CI command, test environment schema, database, or test data fixture exists. No test configuration or example test is created in this prompt because doing so would require choosing unapproved tools and establishing code under the current hold.

This document provides the required test strategy for future implementation. It does not claim that any test framework or acceptance test is operational.

## 2. Application type and test inventory

- **Target app type (proposed):** Mixed application — React SPA + REST API + asynchronous worker processes.
- **Product/user-flow approval:** Not final. The PRD and Phase 01 architecture remain proposed/pending; the journeys below are foundation-level acceptance examples, not approved product behavior.
- **Critical foundation journeys (candidate):**
  1. Start the frontend/API with approved test configuration; the SPA renders its entry route and the API exposes safe liveness/readiness results.
  2. Invalid/missing required configuration causes a clear non-zero startup failure without printing secret values; valid test configuration allows startup.
  3. An invalid API request returns the approved problem response/status and safe correlation ID; a valid request follows the approved typed response contract.
  4. A database-backed test initializes the isolated test database, applies migrations, persists a synthetic record through an application boundary and reads it back under the test role/tenant context.
  5. A frontend flow uses a generated API client/approved contract, renders a representative authorized state and a not-found/error state, while server authorization remains authoritative.
- **Business-module flows:** Out of scope. Do not invent reconciliation, OCR, approval, payment or document-processing behavior as a foundation test.
- **Legacy test assets:** None found in the repository test-file search; no test files or test code were supplied by the user. Migration decision: **N/A**.

## 3. Proposed primary validation stack

The following tools match the Phase 01 technology recommendation. All remain subject to approval, exact version pins, and a committed package lock:

| Tier | Proposed tool | Intended coverage |
|---|---|---|
| Frontend unit/component | Vitest + Testing Library; browser-level checks with Playwright | Pure UI behavior, accessible component states, routing and interactions without pretending component tests are browser E2E. |
| Backend unit | pytest; Hypothesis for decimal and invariant property cases where approved | Domain-independent pure logic, configuration parsing, schema mapping and edge cases. |
| API handler/integration | FastAPI TestClient (HTTPX-based) | Route, validation, error mapping, auth dependency and middleware behavior in-process. |
| Database integration | Real approved PostgreSQL at the pinned version, started by an approved Compose/test-database mechanism | Migrations, exact `NUMERIC`, constraints, transactions, RLS/runtime-role behavior and tenant isolation. |
| Async/worker integration | Selected managed-queue sandbox or provider-compatible approved local test service; otherwise unit-level adapter doubles only | Durable accept/outbox, at-least-once delivery, duplicate handling, retry/DLQ, worker restart and correlation. |
| Browser E2E | Playwright against the running SPA/API using synthetic test identities/data | Rendered HTML, routing, browser behavior, API integration, accessibility checks and user-visible failures. |
| Load/performance | k6 is a Phase 01 candidate | Load and queue/database capacity only after target SLOs and environment are approved. Not a routine local unit-test dependency. |
| Coverage | Python and JavaScript/TypeScript coverage reporters supported by the approved test runners | Publish line/branch summaries and artifacts; set thresholds only after baseline and ownership are approved. |

No tool versions, coverage percentage, CI provider, test command, project layout or install step is frozen here. Do not install host-global test commands as substitutes for locked project dependencies.

## 4. External dependency strategy

| Dependency/boundary | Primary strategy after approval | Limitation / decision |
|---|---|---|
| PostgreSQL | Real pinned PostgreSQL for integration tests, preferably isolated per CI job/test run. | Docker daemon is currently unavailable. SQLite/in-memory substitution is not accepted for PostgreSQL integration because it cannot validate RLS, PostgreSQL types/extensions, locking and database semantics. Unit tests may mock repository ports, but do not label them database integration. |
| Queue/DLQ | Provider sandbox or approved local emulator that matches selected provider semantics for integration; unit tests use an adapter double. | Provider is unselected. An in-memory queue is not evidence for durability, ack/visibility, DLQ or provider IAM. |
| Object storage | Approved isolated emulator if fidelity/security is demonstrated; otherwise a contract-tested fake for unit tests and provider sandbox tests for integration. | Provider, region and emulator are unselected. Never use production buckets/credentials or real customer files. |
| OCR/VLM/document AI | Mock/stub provider HTTP adapter with synthetic responses for deterministic tests; use approved provider sandbox and explicitly approved synthetic corpus only for provider contract tests. | OCR provider and data terms remain gated by `D-05`/`D-07` and benchmark. Never send real/production documents from ordinary CI. |
| Identity provider | Test-only issuer/identity fixture or approved local test IdP; preserve real authorization policy tests in the application. | Do not bypass authorization with a mock that grants arbitrary access or use production accounts. |
| Filesystem/parser inputs | Temporary isolated directories and synthetic fixtures; bounded, approved sample files with no private data. | Never check in customer documents, extracted text, production dumps or secrets. |
| Frontend/backend HTTP contract | Generate client/types from a reviewed OpenAPI artifact; schema/compatibility checks and API contract tests; mock server only for independently tested frontend states. | No OpenAPI artifact or application consumer exists. Mocked UI tests do not replace API integration/browser tests. |
| Telemetry/logging | Capture test logs locally; assert synthetic secret/document sentinels are redacted. | No telemetry provider required in unit tests; do not send test payloads to a production collector. |

Every test module should run without manual setup once approved, either through explicit local scripts or a CI-managed isolated service. Mock/stub tests must be named and reported as such, never counted as proof of external-service integration.

## 5. Independent capability axes and current availability

Docker infrastructure and browser E2E are independent capabilities. Losing Docker does not justify skipping Playwright; missing Node/browser tooling does not justify skipping database/container tests.

| Capability | Primary | Fallback/known gap |
|---|---|---|
| Infrastructure integration | Real PostgreSQL and approved queue/object-storage service via Docker/Compose or an approved disposable test environment. | Unit-level mocks remain useful, but PostgreSQL/RLS/queue integration is **UNVERIFIED**. No generic SQLite fallback is accepted for database fidelity. A documented, approved remote disposable test database could be used if isolated and policy-compliant. |
| Browser E2E | Playwright for the SPA against a running application. | Framework-native HTTP tests do not verify rendered browser behavior, routing/assets/accessibility. Do not fall back merely because Docker is unavailable. |
| Node/browser prerequisite | Node.js plus the project-pinned Playwright package and browser binaries. | If Node/browser installation specifically fails, framework-native HTTP tests may cover API flows only; rendered UI, static assets, routing and accessibility remain **UNVERIFIED**. A Docker failure does not justify this fallback. |

**Read-only host capability check (2026-12-01):**

- Docker CLI is present (`29.8.0`, `desktop-linux` context), but `docker info` exited `1`. Exact server error: `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running: open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.` Docker-based integration infrastructure is therefore unavailable.
- Node.js is available: `v24.6.0`; npm/npx reports `11.6.2`.
- Playwright CLI is available: `1.63.0`; `playwright install --list` reports Chromium and headless-shell browser assets installed under the user profile. This is host-global state, not a project dependency or proof an InvoiceTruth E2E test works.
- Python is available: `3.14.0`; pytest CLI is available: `8.4.2`. These are host-global, not approved project/runtime versions or locked project dependencies.

Because there is no application, no tier could be executed. The Docker-dependent integration tier is additionally blocked by the non-responsive daemon. Browser capability prerequisites exist, so the browser tier remains a required future tier; no app is available to run it against. Do not silently downgrade either axis.

## 6. Test environments and data safety

After approval:

- Use separate `test` configuration and credentials; never inherit production settings or silently fall back to development.
- Validate the resolved DB/queue/object-store identity before any write or cleanup. Tests must fail closed if a target is missing, shared, remote without explicit approval, or marked production.
- Use a unique UUID/test-run prefix for tenant, actor, resource, job, object and idempotency fixtures to avoid parallel-test collisions.
- Create required fixtures in explicit setup; do not depend on state left by a previous test.
- Clean up only the exact disposable test database/queue/bucket prefix allocated to that run. Use transaction rollback only when it accurately represents the behavior under test; do not hide transaction/commit bugs by wrapping every integration test in a rollback.
- Use generated synthetic tenants, names, invoices and amounts. Ensure decimal/date edge fixtures are fictional and bounded.
- Keep secrets in test-only environment/secret injection, never committed `.env.test`, screenshots, logs or test reports. A template may include variable names and placeholders only after the application configuration contract is approved.
- Ensure CI artifacts redact identity, URLs, request bodies, financial data, uploaded files and credentials.

## 7. Naming, organization and execution conventions

Exact directories depend on the approved monorepo layout. Candidate naming:

- Python unit/integration files: `test_<behavior>.py`; test names: `test_<expected_behavior>_when_<condition>`.
- TypeScript unit/component files: `<ComponentOrModule>.test.ts(x)`; browser specs: `<journey>.spec.ts`.
- Name cases by observable behavior and boundary, not by private method implementation.
- Mark true unit, API, database integration, worker integration and browser E2E suites distinctly; provide selectors to run a narrow suite and the full suite.
- Keep test helpers scoped to their consumer. Shared fixtures should provide test DB/queue lifecycle, synthetic seeding, auth helpers, unique IDs and cleanup, without hiding which external services are mocked.
- Prefer pytest fixtures and TypeScript test utilities over inheritance-heavy test base classes. If repeated lifecycle setup justifies a base/helper, it must expose which services are real versus mocked and must not hide cleanup or environment guards.
- Provide startup-verification skeletons for each actual deployable package after it exists: SPA smoke/render test, API configuration/start/readiness test, and worker configuration/start/readiness test. Do not create skeletons for unimplemented services or make a fake health endpoint pass.
- Wire all approved suites into one documented top-level CI/test command. Do not add a side test runner omitted from the canonical command.
- Publish machine-readable test results and coverage artifacts. Report passed, failed, skipped and exit code separately by tier.
- Any implementation change runs its relevant unit/integration tests before completion; a failure is not masked by a green result from another tier.

The canonical command (for example a root package-manager `test` script plus Python test selection) cannot be set until package managers, workspace layout and CI are approved.

## 8. Test skeletons and foundational examples to add after authorization

No tests are created now. Once the P00 gate and application stack are approved, the first test package should contain genuine tests for:

- Frontend: application entry renders, a configured route works, not-found behavior is visible, accessible names/keyboard behavior are checked with the real rendered UI.
- Backend: valid startup; missing/malformed configuration fails non-zero and does not print secret sentinel values.
- API: liveness/readiness semantics, strict request validation, stable RFC 9457 error body/status, and correlation behavior.
- Database: real PostgreSQL connection, clean migration to head, exact decimal round trip, transaction rollback, tenant RLS denial for missing/wrong context, using production-like runtime role.
- Shared contracts: generated client/backend schemas agree; invalid decimal/date/currency/unknown command field is rejected without float conversion.
- Worker: non-business diagnostic job submitted, persisted, processed, completed and observed; duplicate delivery produces one effect; transient retry and terminal failure are visible; logs remain redacted.

These are foundation checks only and do not implement business functionality. Create them only alongside real application behavior and its approved test seams, not as passing placeholder tests.

## 9. Coverage and quality gates

Track line and branch coverage by package/tier and report uncovered critical boundary code. Do not set or claim a numeric coverage threshold without an approved baseline, criticality policy and exclusion rules. Coverage does not replace tests for tenant isolation, financial precision, safe errors, redaction, idempotency, or migrations.

Future CI should require:

- Locked dependency installation and runtime guard.
- Formatting/lint/type checks and static security/dependency/license/secret scans.
- Unit suites for frontend/backend.
- API contract and database migration/isolation integration suites.
- Browser E2E for the SPA when the application is runnable.
- Worker/queue fault/retry/idempotency checks when queue infrastructure is available.
- Coverage and test-result artifacts with explicit per-tier exit codes.

No CI, coverage reporter or quality threshold is configured.

## 10. Current inventory and validation results

| Check | Actual result |
|---|---|
| Existing app/test source | **None found** — no frontend/backend/worker source, manifests or test configs. |
| Existing test files | **None found** in checked `*.test.ts`, `*.test.tsx`, `test_*.py` and `*_test.py` patterns. |
| Framework approval | **Not approved** — stack/frameworks and versions remain candidates. |
| Docker infrastructure | **Unavailable** — CLI exists; daemon check failed. |
| Node/browser capability | Node and Playwright CLIs/browser assets are present on host; no project-local installation or app test. |
| Backend test capability | Python/pytest are present globally; no project dependencies or backend tests. |
| Test suites run | **0 tests; 0 passed; 0 failed; 0 skipped.** No test command exists. |
| Startup/API/database/shared-contract/worker validation | **Not run** — no application or infrastructure exists. |

The user-requested working automated test foundation and acceptance criterion are **not met**. Host tool availability is not project validation.

## 11. Approval and implementation prerequisites

1. Close the P00-018 strategic and pilot-validation gates.
2. Approve frontend/backend/worker stack, exact runtimes, package managers, lockfiles, directory structure and CI.
3. Ratify API/shared-contract and database/queue/identity/local-service decisions.
4. Restore Docker daemon or approve an isolated disposable real-service test environment; preserve PostgreSQL fidelity for RLS/NUMERIC validation.
5. Add application and test configurations with synthetic fixtures and guarded test settings.
6. Implement the foundation checks above and run every independent test tier; report exact commands, counts and exit codes.

## Related documents

- [Technology Stack Analysis](../architecture/technology-stack-analysis.md)
- [Technology Stack Decision](./technology-stack.md)
- [Toolchain](./toolchain.md)
- [Frontend Foundation](./frontend-foundation.md)
- [Backend Foundation](./backend-foundation.md)
- [Database Development Setup](../database/development-setup.md)
- [Database Lifecycle](../database/database-lifecycle.md)
- [Shared Contracts](./shared-contracts.md)
- [Background Processing Foundation](./background-processing.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
