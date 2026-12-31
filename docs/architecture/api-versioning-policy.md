# InvoiceTruth API Versioning Policy

**Phase:** 01 - System Architecture  
**Prompt:** P01-017 - API Architecture & Contract Design  
**Status:** Proposed policy for review  
**Date:** 2026-11-30

## 1. Versioning strategy

Use a major version in the URL path: `/api/v1`. The version denotes the public contract and behavior, not an internal module release. This is explicit, cache/proxy friendly, simple for generated clients, and aligned with the selected REST/OpenAPI approach.

No deployed client is implied by this proposal. `D-16` (API-first vs. UI-first and V2 public API readiness) remains open; V1 must be treated as an authenticated first-party API until product approves external developer access.

## 2. Compatibility rules

Changes permitted within `/v1` when existing clients continue to behave correctly:

- Add an optional response field, endpoint or enum value only if clients are specified to tolerate unknown values.
- Add an optional request field with a safe default that preserves existing semantics.
- Add optional query filters or response metadata.
- Fix implementation defects without changing documented behavior or error/status contracts.
- Add new error codes without changing existing status and stable-code semantics; clients must handle unknown codes using the HTTP status.

Changes requiring a new major path version:

- Remove or rename a field, resource, endpoint, operation ID or enum value.
- Change a field type, requiredness, meaning, default, precision, nullability or ownership.
- Change a response shape, status code, authorization behavior, state transition or idempotency semantics incompatibly.
- Change money representation, timestamp semantics, pagination order/cursor rules, or error-code meaning.
- Tighten request requirements so an otherwise valid existing request fails.

Do not use a query parameter or content-negotiation header to select a different major contract. Internal module/API schema versions do not automatically require a new public path version.

## 3. Deprecation and retirement

Before removing a contract:

1. Publish a migration guide with old/new operation and DTO mapping.
2. Add deprecation metadata to OpenAPI and response headers (`Deprecation`, `Sunset`, and a documentation link) where supported.
3. Notify affected first-party/integration clients and provide usage telemetry without collecting document/financial content.
4. Keep the prior version operational for at least 180 days after the announced sunset, or one full supported release cycle if longer. This is a proposed minimum subject to operational and product approval.
5. Retire only after usage review and an announced end date; return the documented problem response for a retired version rather than silently routing it to a different contract.

Security or legal emergencies may require accelerated retirement, but must be explicitly communicated and audited.

## 4. OpenAPI contract governance

- Maintain one versioned OpenAPI 3.x document generated from the FastAPI request/response models and reviewed API annotations.
- Publish a distinct schema artifact for every supported major path version. Keep schemas immutable/reproducible for release tags.
- Lint operation IDs, paths, security declarations, status codes, examples, pagination, idempotency and standard errors.
- CI compares schema changes with the prior released version and blocks unintended breaking changes. Intentional breaking changes require a new version and migration plan.
- Generate TypeScript client types from the reviewed schema; do not hand-maintain a divergent duplicate client contract.
- Contract tests cover success/error responses, authorization outcomes, field masking, tenant/entity scope, stale versions, retries and asynchronous acceptance.

## 5. Version lifecycle and ownership

API/domain owners propose changes with consumers and compatibility impact. Security review is required for authentication, authorization, data exposure, uploads, webhooks, exports and tenant-scope changes. Financial domain owners review money/state changes. The API contract is not approved solely because generated code compiles.

The first release is `/api/v1`; do not create speculative `/v2` routes in advance. Internal health/metrics endpoints are separate operational interfaces and must not expose customer data or be versioned as product resources.

## 6. Related documents

- [API Architecture](./api-architecture.md)
- [API Endpoint Catalogue](./api-endpoint-catalogue.md)
- [API Error Standard](./api-error-standard.md)
- [Final Technology Stack](./final-technology-stack.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
