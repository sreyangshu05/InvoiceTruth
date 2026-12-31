# InvoiceTruth API Conventions

**Prompt:** P03-010 — Backend Engineering Standards & API Conventions  
**Assessment date:** 2026-12-01  
**Status:** **Proposed contract conventions — not implemented or externally approved**

## 1. Scope and authority

This document condenses the proposed [API Architecture](../architecture/api-architecture.md), [API Error Standard](../architecture/api-error-standard.md) and [API Versioning Policy](../architecture/api-versioning-policy.md). Those sources are not accepted implementation contracts: P00-018's coding gate remains open, `D-16` is unresolved, and there is no backend application or published API.

Use the conventions below only after the product, architecture and security owners ratify the API scope and status. This document does not approve third-party access or claim a public API.

## 2. Transport and naming

- Proposed transport: authenticated REST over HTTPS with JSON UTF-8 request/response bodies.
- Proposed product base path: `/api/v1`. Internal health/metrics endpoints are operational interfaces, not versioned product resources.
- Use lowercase plural kebab-case resource names and stable opaque IDs. Do not expose database table names, provider-specific OCR objects or arbitrary internal polymorphic IDs.
- Keep resource nesting shallow. Nest only where the parent is needed to establish scope/ownership; use typed subresources for explicit commands rather than arbitrary status mutation.
- Use camelCase JSON field names.
- Tenant-scoped paths may contain `/organizations/{organizationId}` as a selector. The server must independently establish active membership, effective capability, entity/branch scope and resource ownership before each operation.
- Generic metadata updates must not set reconciliation, verification, approval, delivery, payment or settlement state. Consequential actions use explicit commands owned by the relevant domain.

## 3. Success response structure

- Return typed resource DTOs; do not introduce inconsistent success envelopes by endpoint/domain.
- Use the resource contract for single-item reads and successful commands. Define its status and body explicitly in OpenAPI.
- Collection responses use:

```json
{
  "items": [],
  "nextCursor": null,
  "hasMore": false
}
```

The example is illustrative and contains no live data. `items` contain only authorized, field-masked DTOs. `nextCursor` is opaque; clients must treat it as an uninterpreted token. `hasMore` is optional per the API design.

- Exact monetary and quantity values use decimal strings, not JSON floating-point numbers; monetary values include explicit currency code.
- Use ISO 8601/RFC 3339 UTC instants for timestamps and ISO `YYYY-MM-DD` for business dates. Preserve source-specific date/time semantics in the owning DTO.
- Use stable IDs and version/ETag metadata where optimistic concurrency is required.
- Durable asynchronous acceptance returns `202 Accepted`, a resource/operation reference, and a status link (for example `Location`) where appropriate. A `202` means durably accepted, not OCR/reconciliation/approval/delivery/settlement completed.
- Do not return restricted values and expect the client to hide them. Apply authorization and field masking before serialization.

## 4. Error response structure

Use `application/problem+json` based on RFC 9457 with a stable machine-readable `code`. A standard problem body contains:

| Field | Requirement |
|---|---|
| `type` | Stable problem-type URI or identifier. |
| `title` | Short safe summary. |
| `status` | HTTP status, consistent with the actual response. |
| `detail` | Concise client-safe explanation; no secret or protected resource detail. |
| `instance` | Request/resource URI appropriate to the contract; do not include secret query values. |
| `code` | Stable machine-readable application error code. |
| `traceId` | Safe correlation handle, not a credential. |
| `errors` | Optional safe field-level list with JSON Pointer, stable code and corrective message. Never echo sensitive submitted values. |

Expected status categories (exact mapping must match the approved central error catalog):

| Status | Typical meaning |
|---|---|
| `400` | Malformed request, invalid filter/cursor or unsupported query field. |
| `401` | Missing, invalid, expired or revoked authentication. |
| `403` | Authenticated principal lacks capability or policy permission. |
| `404` | Missing resource or intentionally concealed cross-tenant resource; same safe shape. |
| `409` | State, duplicate, idempotency or approval conflict. |
| `412` | ETag/expected-version mismatch. |
| `413` | Request/file exceeds an approved size limit. |
| `415` | Unsupported content type or detected file signature. |
| `422` | Well-formed input violates schema/domain validation or transition rules. |
| `429` | Rate/quota limit; include `Retry-After` when known. |
| `500` | Unexpected defect with safe public detail and correlation handle. |
| `503` | Temporary dependency/service unavailability; advertise retry only when safe. |

Do not return `200` with error content. Never expose stack traces, SQL, environment/config values, provider response text, secrets, document content, sensitive financial data or protected cross-tenant existence. Do not silently convert errors into empty/zero/success-shaped values.

## 5. Request validation and DTOs

- Strictly validate media type, body schema, allowed properties, query parameters, headers, and path identifiers before use.
- Reject unknown command fields, invalid filters/operators and unsupported sort values; do not silently ignore them or widen query scope.
- Distinguish request syntax/schema failure from domain invariant failure and stale version/conflict.
- Use safe field-level errors that identify the field and correction without returning secrets, customer data or unmasked financial values.
- Keep API DTOs separate from ORM entities and private domain objects. Do not serialize database models directly.
- Treat client-calculated totals, confidence scores, status values, organization IDs, cursors, queue fields and object IDs as untrusted input.
- Do not round or coerce exact monetary/quantity strings silently; reject unsupported precision/currency explicitly.
- Schema evolution must follow the compatibility policy in the [API Versioning Policy](../architecture/api-versioning-policy.md).

## 6. Pagination

- Use opaque cursor pagination for large/changing collections; avoid offset pagination as the default for mutable financial records.
- Return `items`, `nextCursor`, and optionally `hasMore`.
- The server-generated cursor binds the stable sort key, normalized filter set and authorized tenant/entity scope. It must be tamper-resistant; it is not authorization, and scope is revalidated on every request.
- Use deterministic order with a unique tie-breaker (for example `createdAt,id`).
- Define an approved default page size and hard maximum per endpoint. The architecture proposal suggests a maximum of 100, but that value remains unapproved until performance/product validation.
- Reject malformed, expired or filter/scope-mismatched cursors using a stable safe client error.

## 7. Filtering, sorting and authorization

- Document allowlisted filters, operators, sort fields and directions per collection.
- Use explicit parameters such as `status`, `createdAfter`, `createdBefore`, `supplierId`, `businessEntityId` and `cursor` only where that endpoint's contract allows them.
- Reject unknown filter/sort names and operators; never interpolate arbitrary client input into SQL/search syntax.
- Normalize filters before cursor binding and make returned sort order stable.
- Resolve tenant/entity selectors as candidates, then authorize them against current membership and capability. Never trust a client ID, cursor or filter as permission.
- Apply authorization and field visibility before filtering/sorting/counting/aggregating where necessary to prevent existence and metadata leaks.
- Bound query cost, page size, date range and expensive search according to approved operational policy.

## 8. Sorting

- Accept only documented sort fields and explicit `asc`/`desc` direction.
- Define a stable default sort and append a unique tie-breaker.
- Define null ordering and locale/date/decimal semantics where they affect stable pagination.
- Reject unsupported sort values rather than using a silent default that could surprise callers.
- Do not allow sorting/counting on fields the caller cannot access if that would reveal protected information.

## 9. Correlation identifiers and safe diagnostics

- Establish a server-side request/correlation identifier at the trusted API boundary, propagate it across application, worker, queue and provider calls where supported, and include a safe correlation handle in response/error metadata.
- Validate or replace externally supplied correlation values according to a future implementation policy. Never use correlation IDs as identity, tenant authorization or bearer secrets.
- The exact header name and client-supplied ID handling remain to be ratified in the implementation contract.
- Log a safe request ID, error code, route template, status and sanitized dependency classification where allowed.
- Never log Authorization/Cookie headers, tokens, raw request bodies, SQL parameter values, documents/OCR text, bank narration, sensitive amounts, signed URLs or raw provider payloads.

## 10. Versioning and compatibility

The Phase 01 proposal uses major versioning in the URL path (`/api/v1`), not query parameters or content-negotiation headers. The first release is proposed as an authenticated first-party API; external developer access requires explicit product approval because `D-16` remains open.

Within a major version, additive optional fields/endpoints may be compatible only if clients tolerate unknown fields/enums and semantics remain unchanged. A new major version or approved migration plan is required for incompatible changes to field type/meaning/requiredness, response shape, authorization, state transitions, idempotency, money precision, timestamps, pagination order/cursor rules or error semantics.

Do not create speculative `/api/v2` routes. Deprecation/sunset windows, notification and support duration must be approved before release; the 180-day minimum in the versioning proposal is not yet a binding policy.

## 11. OpenAPI documentation and generated clients

After FastAPI/OpenAPI is approved:

- Generate OpenAPI 3.x from reviewed request/response models and operation metadata. The reviewed schema is the contract source, not a substitute for approval.
- Each operation documents purpose, operation ID, authentication, authorization/capabilities, request schema, response schemas, status/error codes, pagination/filter/sort allowlists, idempotency, concurrency and async status behavior.
- Include safe synthetic examples only. Never include a real tenant, document, token, amount or provider payload.
- Keep operational health/metrics interfaces out of the product schema.
- Lint schema changes and compare against the previous released version; block unintended breaking changes.
- Generate frontend types/client from the reviewed schema rather than maintaining duplicate handwritten copies.
- Test actual response status, headers and bodies against the schema, including authorization denials, field masking, conflicts, validation and async acceptance.

## 12. Enforcement and status

These conventions are **not technically enforced** because no backend code, OpenAPI document, linter, contract test runner, package manager or CI exists. Once implementation is authorized, enforce them through:

- Typed schemas and centralized exception-to-problem mapping.
- OpenAPI linting and breaking-change checks.
- Unit/API contract tests for pagination, filters, sorting, correlation, errors and validation.
- Authorization/tenant-isolation and field-masking tests.
- Static checks and reproducible dependency locks.

No reusable backend configuration files were added: Python/FastAPI and the backend toolchain remain unapproved. The documentation criterion is met; the acceptance criterion requiring enforcement is **blocked pending application and toolchain approval**.

## Related documents

- [Backend Engineering Standards](../engineering/backend-standards.md)
- [Backend Foundation](../engineering/backend-foundation.md)
- [API Architecture](../architecture/api-architecture.md)
- [API Error Standard](../architecture/api-error-standard.md)
- [API Versioning Policy](../architecture/api-versioning-policy.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Logging Policy](../architecture/logging-policy.md)
