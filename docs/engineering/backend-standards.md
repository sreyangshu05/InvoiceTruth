# InvoiceTruth Backend Engineering Standards

**Prompt:** P03-010 — Backend Engineering Standards & API Conventions  
**Assessment date:** 2026-12-01  
**Status:** **Proposed standards — not enforced by an application or tooling**

## 1. Scope and approval

The backend stack and architecture are still proposals. [P00-018](../P00-018-Risk-Feasibility-Assessment.md) continues to block coding/provisioning pending its strategic decisions and pilot gates. There is no backend source, manifest, lockfile, test runner or CI.

This document converts existing Phase 01 backend/API design intent into a concise engineering standard for review. It does not independently approve FastAPI/Python, database/provider choices, public API scope or implementation. The API-specific normative candidate details are in [API Conventions](../api/api-conventions.md); the detailed source specifications remain authoritative if this document is condensed.

No reusable backend configuration files were created. Adding framework-, lint-, test- or formatter-specific config before approving the runtime and package manager would imply an unapproved toolchain and could not be validated against an actual application.

## 2. Module and dependency organization

If ADR-P01-002 is accepted, keep the backend as one modular business application with separately deployable API and worker processes. Modules are logical ownership boundaries, not one service or repository per module.

Candidate layering:

1. **Transport adapters:** HTTP controllers/routes, webhook adapters and queue consumers. Parse/validate transport input, establish trusted context, call an application use case and map its result.
2. **Application use cases/services:** Orchestrate commands/queries, authorization context, transaction boundaries, idempotency and interactions with public module interfaces.
3. **Domain module:** Own domain invariants, state transitions and module-specific business meaning.
4. **Repository/port interfaces and adapters:** Persistence and provider access behind explicit module-owned interfaces.
5. **Contracts:** Typed API DTOs, error contracts, versioned job envelopes and other stable cross-module contracts; do not make a generic shared package a dumping ground.

Dependency rules:

- Each module owns its invariants, write paths and data. Other modules use published commands/queries, not private repositories, ORM entities, internal tables or direct row updates.
- API and worker adapters call the same application interfaces. Do not copy business logic into transport handlers or separate deployment entry points.
- Keep synchronous, tightly coupled financial state changes and required audit append in the same transaction where specified.
- Send long-running processing through durable asynchronous boundaries only after queue/provider choices and contracts are approved.
- Do not create empty packages for every proposed module. Add code boundaries alongside approved behavior, an actual owner and a real consumer.

The exact directory/package layout remains open; see [Repository Architecture](./repository-architecture.md).

## 3. Controller and service conventions

### Controllers/routes

- One route/controller operation handles one transport operation and delegates to an application use case.
- Controllers perform no financial calculations, database query composition, provider orchestration, implicit state transitions or authorization solely by hidden UI state.
- Validate media type, request shape and allowed fields before invoking the use case.
- Resolve authentication and tenant/entity context from trusted server-side identity and persisted membership; URL identifiers are selectors, never grants.
- Translate known domain outcomes into the documented HTTP status and stable API error contract.
- Return only authorized response DTOs. Apply field masking before serialization, including list/search/report/export paths.
- Do not return stack traces, SQL, provider errors, internal object paths, secrets or cross-tenant existence details.

### Application services/use cases

- Use explicit typed inputs/outputs and dependencies; express a use case in terms of user intent and named domain commands.
- Recheck relevant principal, tenant, capability, entity scope, resource state and policy at the authoritative server boundary.
- Own transaction and idempotency orchestration, but delegate invariants to the module that owns them.
- Emit the audit append in the same transaction as consequential business mutation where required.
- Do not hold database transactions open during file transfer, OCR, provider calls, webhook delivery, exports or other long-running work.
- Treat provider outcomes, client confidence scores and queue messages as untrusted input; they do not prove financial correctness.
- Fail explicitly. Do not catch and ignore errors or convert them into empty/zero/success-shaped responses.

## 4. Repository and persistence conventions

- Repositories belong to their owning module and expose the smallest query/write surface needed by its application use cases.
- Require trusted tenant context for tenant-owned data access. Use application authorization plus approved database tenant controls; do not add ordinary unscoped `getById(id)` paths for tenant records.
- Parameterize queries, allowlist user-controlled filters/sorts and bound pagination. Never pass arbitrary query syntax from clients into persistence.
- Apply authorization and field-visibility constraints before sorting, counting, aggregating, building cursors or returning result metadata.
- Store money and exact quantities using approved decimal types and database numeric precision; API values are decimal strings with explicit currency where monetary.
- Use migrations owned with the module/data boundary. Add no schema or repository code until database/ORM/driver/tenant-RLS decisions are approved.

## 5. Request validation, DTOs and schema conventions

- Use strict typed request/response schemas at the transport boundary; reject unknown command fields and unsupported query parameters/operators rather than silently ignoring them or broadening results.
- Treat JSON, files, headers, cursor values, IDs, webhook payloads, queue messages and provider responses as untrusted.
- Separate syntax/schema validation from domain-invariant validation and stale-version conflicts. Do not silently coerce, round or reinterpret exact money, timestamps, identifiers or status values.
- Use camelCase JSON fields, stable opaque IDs, UTC RFC 3339 instants, ISO business dates, decimal strings for exact amounts/quantities, and explicit ISO currency codes, consistent with the proposed API contract.
- Keep transport DTOs separate from database ORM models and private domain objects. Never serialize persistence entities directly.
- Unknown enum values and optional fields must follow a documented compatibility policy. Clients should not assume unknown enum values are impossible if the contract permits additive values.
- Define validation errors with safe field pointers/codes; never echo passwords, tokens, private financial/document fields or other sensitive submitted data.

## 6. Response, error and asynchronous conventions

- Successful responses return typed resource DTOs; do not introduce a different success envelope for every domain.
- Collections use the common page shape `items`, `nextCursor`, and optional `hasMore`.
- A durably accepted asynchronous operation returns `202 Accepted` and a durable resource/operation reference plus status link where appropriate. Acceptance is not completion.
- Use conditional version/ETag semantics for mutable resources where concurrency matters; stale writes return the approved `412` or `409` error outcome.
- Errors use `application/problem+json`, based on RFC 9457, with stable machine-readable `code`; optional field errors contain only safe information.
- Centralize framework-to-contract error mapping. Keep status/body semantics consistent across endpoints and adapters.
- Never return an HTTP success code with an error-shaped body. Never mask a dependency failure as completed or an empty result.
- Retry only explicitly retryable, idempotent operations under bounded policy. Resolve unknown mutation outcomes by idempotency key/status rather than issuing a new financial command.

See [API Conventions](../api/api-conventions.md) for the status/code mapping, pagination and contract details. The mapping remains proposed until an accepted API decision and contract tests exist.

## 7. Filtering, sorting and pagination

- Use opaque cursor pagination for large or changing collections; bind cursor validity to stable ordering, normalized filters and authorized tenant/entity scope. A cursor is not authorization.
- Require deterministic ordering with a unique tie-breaker.
- Allowlist filters, operators, sortable fields and directions per collection; reject unknown values with the approved safe client error.
- Apply authorization and field visibility before any sort, count, aggregate or cursor generation to avoid leaking restricted data.
- Bound page size. The API proposal suggests a default and a maximum of 100; this numeric limit is **proposed**, not approved, and must be validated against product and performance requirements.
- Document date semantics and distinguish business dates from instants. Do not infer time zones or normalize source dates without an explicit contract.

## 8. Correlation, logging and security

- Generate or validate a request/correlation identifier at a trusted boundary, propagate it through API, application, database/queue/worker and provider calls where supported, and return a correlation handle in responses/errors.
- The exact response header name and validation policy must be frozen in the API contract; do not trust a client-supplied correlation value as an identity or authorization token.
- Use the proposed structured logging allowlist. Never log environment dumps, credentials, auth headers/cookies, signed URLs, SQL parameter values, raw request bodies, document bytes/text, bank narratives, financial amounts or raw provider payloads.
- Sanitize exceptions and dependency responses before logging. Keep business audit records separate from operational logs.
- Apply authorization on every read/write and again before asynchronous work or download. A path, object key, queue payload, route, cache entry or signed link does not replace authorization.
- Document approved scope in OpenAPI. Internal operational health/metrics interfaces must not expose tenant data and remain separate from product resources.

## 9. API versioning and documentation

The Phase 01 proposal uses `/api/v1` as the major URL-path version, but `D-16` and external API readiness remain open. Until ratified, do not claim a public API or publish a production contract.

When approved:

- Generate OpenAPI 3.x from reviewed request/response schemas and operation metadata. Treat the reviewed schema as the source for generated client types, not as permission to expose the API publicly.
- Provide stable operation IDs, resource/command semantics, request/response schemas, auth/capability requirements, status/error codes, pagination/filter/sort allowlists, idempotency, examples and deprecation information.
- Keep internal endpoints out of the product API schema.
- Review schema diffs for unintended breaking changes; changes to field meaning/type/requiredness, authorization behavior, state transitions, money precision, cursor ordering or error semantics require a new major version or explicit migration decision.
- Keep versioned schema artifacts reproducible for releases and test actual response bodies against the contract.

See [API Conventions](../api/api-conventions.md) and [API Versioning Policy](../architecture/api-versioning-policy.md).

## 10. Review and enforcement plan

Until implementation is authorized, these standards are **documented only**. After approval, enforce them using the selected language/toolchain and CI:

- Static checks for type safety, formatting, import/dependency boundaries and prohibited logging patterns.
- Architecture tests or dependency rules that prevent private module imports.
- OpenAPI linting, API compatibility checks and generated-client drift checks.
- Tests for validation, error shape/status, unknown fields/filters, tenant isolation, masking before serialization, cursor scope, idempotency and correlation propagation.
- Review by owning module/API, Security and Data/Finance owners for the applicable changes.
- Clean build/install from committed lockfiles; dependency, license and secret scanning.

No linter, formatter, test configuration or CI file was added because Python/framework/package-manager choices remain unapproved and no backend exists. The acceptance criterion “documented and enforced where technically possible” is **partially met**: the conventions are documented; technical enforcement is blocked until an approved application and toolchain exist.

## Related documents

- [API Conventions](../api/api-conventions.md)
- [Backend Foundation](./backend-foundation.md)
- [Repository Architecture](./repository-architecture.md)
- [Technology Stack Decision](./technology-stack.md)
- [Environment Configuration](./environment-configuration.md)
- [API Architecture](../architecture/api-architecture.md)
- [API Error Standard](../architecture/api-error-standard.md)
- [API Versioning Policy](../architecture/api-versioning-policy.md)
- [Backend Architecture](../architecture/backend-architecture.md)
- [Backend Module Boundaries](../architecture/backend-module-boundaries.md)
- [Logging Policy](../architecture/logging-policy.md)
- [Security Architecture](../architecture/security-architecture.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
