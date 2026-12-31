# InvoiceTruth Backend Foundation

**Prompt:** P03-009 — Backend Application Scaffolding  
**Assessment date:** 2026-12-01  
**Status:** **BLOCKED — backend application not scaffolded**

## 1. Decision

No backend source, framework, dependencies, health endpoint or startup command was added. The governing Phase 00 and engineering-readiness sources still prohibit coding until the strategic decisions and pilot-validation gates are closed:

- [P00-018](../P00-018-Risk-Feasibility-Assessment.md) is a **CONDITIONAL GO**; it explicitly holds coding and infrastructure provisioning pending `D-01`, `D-02`, `D-04`, `D-05`, `D-07`, `D-16`, the OCR benchmark and customer validation.
- [Foundation Readiness](./foundation-readiness.md) says documentation/decision closure only and lists API/worker scaffolding as work after approval.
- [Technology Stack Decision](./technology-stack.md) records no approved runtime, framework, dependency set or package manager. FastAPI/Python are proposals.
- The Phase 01 backend/API/security documents are proposed designs, not accepted implementation authority. API version `/api/v1` and the error contract are documented targets, not deployed contracts.

The host has Python 3.14.0 and an importable FastAPI package, but these are incidental machine state. They are not project pins, a lockfile, a reproducible installation or permission to create a backend application.

## 2. Repository and implementation inspection

The repository has no backend source, Python project manifest, lockfile, runtime version file, database migration setup, application configuration, test suite, CI workflow or container definition. No API process or worker exists. No backend command can be run reproducibly.

This assessment does not add decorative route handlers or a success-shaped demo health endpoint. Health/readiness results are meaningful only when tied to an approved process role and its actual required dependencies.

## 3. Proposed backend foundation contract

The following captures the current Phase 01 design intent for ratification. It is not implemented or independently approved.

### Application and process layout

- One modular business application with explicit module-owned invariants and public application interfaces.
- Separate API and worker process entry points from the same backend codebase; long-running OCR/file work must not occupy interactive API request capacity.
- Keep transport adapters (HTTP, webhook, queue) thin. They validate and translate inputs, establish trusted context, call an application use case, and map typed outcomes. Business rules do not live in route handlers.
- Do not create microservices or implement reconciliation, OCR extraction, supplier verification, payment matching or delivery verification as part of this foundation task.

### Request and response processing

The proposed API contract uses authenticated REST/JSON under `/api/v1`, with FastAPI-generated OpenAPI and strict typed request/response schemas. The version and public API scope remain subject to `D-16` and product approval.

For each protected request, the eventual API must:

1. Validate representation, content type, size and schema before domain execution.
2. Authenticate the request and derive actor/session context from trusted server-side identity.
3. Resolve active organization membership, capability, entity/branch scope and current record authorization; a path tenant selector is not a grant.
4. Call the owning module through a public application interface.
5. Commit consequential state and required audit append atomically where the domain contract requires it.
6. Return typed response data with exact financial values represented as decimal strings and explicit currency.
7. Return a safe correlation/request identifier and never serialize fields the caller cannot access.

The API schema, middleware ordering, body limits, trusted-proxy settings, CORS and rate limits must be implemented from approved deployment/security policy; they cannot be inferred from this report.

### Validation and error handling

The proposed [API Error Standard](../architecture/api-error-standard.md) uses RFC 9457 `application/problem+json` with stable machine-readable error codes. Once approved, central mapping should:

- Distinguish malformed/schema-invalid input, domain validation, authorization, not-found/concealed resource, conflict, stale version, rate limit, dependency outage and unexpected failure.
- Avoid exposing stack traces, SQL, provider responses, credentials, protected cross-tenant existence, raw document text or submitted sensitive values.
- Return stable safe field pointers/codes for validation failures where appropriate.
- Never return `200` with error content or convert exceptions into empty/zero/success-shaped responses.
- Log sanitized diagnostics with a safe correlation ID; operational logs are not the business audit source.
- Preserve retry semantics: retry only idempotent work under bounded policy, and represent asynchronous processing failure on durable operation/domain state rather than rewriting the original accepted response.

Framework-specific error-handler APIs and exact HTTP mappings require approval and contract tests.

### Configuration and startup

No backend variables are currently approved. The loader must follow [Environment Configuration](./environment-configuration.md) once the stack and providers are selected:

- Validate role-specific required settings, types, URL schemes, bounded values, environment identity, TLS and cross-field constraints before binding an API listener or consuming jobs.
- Reject missing, blank, placeholder, malformed, contradictory or unknown configuration explicitly.
- Fail startup with a sanitized key/format error and non-zero status; never dump the environment or secrets.
- Load secret references through an approved workload identity/secret manager; do not put credentials in tracked files, logs, images, request/queue payloads or browser assets.
- Separate development/test/staging/production data and credentials. Tests must not silently target production.

This remains a requirement: no loader, `.env` template or secret-manager adapter exists.

### Startup, shutdown and dependency injection

The approved framework should own startup/shutdown hooks. After approval, startup should validate configuration and initialize only required resources; shutdown should stop accepting work, drain/stop background consumers as allowed, close pools/clients and flush safe telemetry within bounded time. Do not mark the process ready before its role can safely perform assigned work.

If FastAPI is approved, use its dependency system for request-scoped actor/tenant context and resource interfaces where suitable. Keep dependencies explicit, typed, test-overridable and free of hidden global mutable state. Whether database sessions, settings and service clients are request-scoped or process-scoped must be decided with the actual stack and lifecycle design.

No startup/shutdown lifecycle or dependency-injection behavior is implemented or tested.

### Health and readiness

Health endpoints are operational interfaces, separate from product API resources, and must not expose tenant data or internal dependency details. Exact paths are implementation choices in the observability design.

Proposed semantics:

- **Liveness:** The process can continue operating; it must not fail merely because an optional provider (such as OCR) is unavailable.
- **Readiness:** The process is safe to receive its assigned role's work. API readiness should account for required transactional dependencies; worker readiness should account for its approved queue and ability to persist outcomes.
- **Degraded dependency status:** Report through restricted telemetry/operations, not as false process liveness or successful job completion.
- An OCR/provider outage must not make manual review/upload appear complete. A database outage prevents transactional readiness. Queue backlog represents freshness degradation, not job success.

No health/readiness endpoints were created, and no dependency checks can be validated until real dependencies and service roles are approved.

## 4. Module boundaries

The proposed backend architecture groups business behavior into logical modules, not separate services. The Phase 01 design identifies tenant/authorization, intake/evidence, classification/extraction, entities, reconciliation, discrepancy/approval, audit/export and integration adapters, with further detailed module ownership in [Backend Module Boundaries](../architecture/backend-module-boundaries.md).

For a future scaffold:

- The API and workers call the same backend application interfaces rather than duplicating business logic.
- Each module owns invariants, write paths and data; other modules do not import private repositories/ORM models or update another module's tables directly.
- Cross-module interactions use public queries/commands and stable opaque identifiers.
- Long-running processing is asynchronous with persisted state, idempotency, bounded retries and a monitored DLQ when the relevant providers/queue are approved.
- Tenant context is derived from trusted authenticated/persisted state and enforced in application policy and database controls.
- Audit append for consequential mutation is part of the relevant transaction; operational log output is not a replacement.

Do not create all proposed module packages empty. Build only boundaries that correspond to approved behavior and have real owners/consumers.

## 5. Conditional implementation sequence

After the Phase 00 gate and architecture/toolchain approvals:

1. Ratify backend runtime, framework, package manager, supported OS, dependency pins and lock strategy.
2. Establish the approved repository location and backend package layout from [Repository Architecture](./repository-architecture.md).
3. Implement a typed configuration schema and fail-fast startup tests before adding network listeners.
4. Add the minimum API lifecycle, centralized safe error mapping, request validation, versioned OpenAPI and operational health/readiness interfaces.
5. Add only approved API/worker dependency providers using explicit lifecycle management and test overrides.
6. Add boundary tests for malformed requests, unknown fields, safe errors, tenant-context enforcement, readiness degradation and startup/shutdown cleanup.
7. Add API contract checks and test against disposable approved dependencies. Do not add business endpoints beyond approved health/readiness foundations.
8. Run the server, exercise endpoints and startup failure modes, lint/type checks and package build in a clean environment; record outputs here.

## 6. Requested validation status

| Validation | Result |
|---|---|
| Start backend server | **Not run** — no backend application or approved dependency setup. |
| Health endpoint | **Not run** — no endpoint exists. |
| Readiness behavior | **Not run** — no process dependencies or readiness endpoint exist. |
| Error response behavior | **Not run** — no HTTP handlers or approved application contract implementation. |
| Request validation | **Not run** — no route/schema code exists. |
| Configuration failure behavior | **Not run** — no config loader or approved environment schema. |
| Production build/startup | **Not run** — no project manifest, lockfile, container or build command. |
| Host runtime inspection | Python 3.14.0 found; FastAPI is importable on the host. This is not a project validation or approval. |

No package was installed and no application code was written. The acceptance criterion “a functional backend foundation exists and can start reliably” is **not met**; it remains blocked until approval and implementation.

## 7. Blockers to close

1. Satisfy and record the P00-018 blocking decisions and OCR/customer pilot gates.
2. Approve the modular-monolith/API-worker architecture and the Python/FastAPI stack, runtime, exact versions and package manager.
3. Reconcile `D-16` and approve API versioning and first-party/public API scope.
4. Approve identity, data-residency, deployment and provider boundaries that determine startup requirements.
5. Ratify error schema, readiness dependencies, request limits, configuration variables and lifecycle/shutdown behavior.
6. Establish the approved backend directory/package structure, dependency lock, local/test services and CI.
7. Implement and verify the limited foundation with clean startup, health/readiness, error, validation, security and shutdown tests.

## Related documents

- [Foundation Readiness](./foundation-readiness.md)
- [Decision Gaps](./decision-gaps.md)
- [Technology Stack Decision](./technology-stack.md)
- [Toolchain](./toolchain.md)
- [Environment Configuration](./environment-configuration.md)
- [Backend Architecture](../architecture/backend-architecture.md)
- [API Architecture](../architecture/api-architecture.md)
- [API Versioning Policy](../architecture/api-versioning-policy.md)
- [API Error Standard](../architecture/api-error-standard.md)
- [Backend Module Boundaries](../architecture/backend-module-boundaries.md)
- [Security Architecture](../architecture/security-architecture.md)
- [Observability Architecture](../architecture/observability-architecture.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
