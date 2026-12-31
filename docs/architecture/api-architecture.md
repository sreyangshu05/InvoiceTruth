# InvoiceTruth API Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-017 - API Architecture & Contract Design  
**Status:** Proposed target contract for review; no application endpoints are implemented  
**Date:** 2026-11-30

## 1. Decision summary

Adopt a versioned REST/JSON API documented from FastAPI with OpenAPI 3.x. The API is a transport boundary over the logical modules in the modular monolith; OCR, reconciliation batches, exports and other long-running work are accepted durably and completed asynchronously by workers. Do not introduce GraphQL or a separate API gateway in V1 without a measured requirement.

The API is a first-party authenticated product interface. `D-16` (API-first versus UI-first and V2 public API readiness) remains open; this design does not itself approve a public third-party API or public integration entitlement.

## 2. REST and GraphQL evaluation

### REST recommendation

REST resource and command endpoints fit the existing domain model: organizations and memberships; documents and immutable versions; purchase invoices and allocations; reconciliation sessions, candidates and decisions; discrepancies, approvals and audit events. It supports explicit status codes, conditional writes, retries, file flows and generated OpenAPI/TypeScript contracts. It also makes tenant/resource authorization and endpoint-specific rate limits easier to review.

### GraphQL assessment

GraphQL could help highly variable dashboard screens aggregate related data and reduce over-fetching. It also adds query complexity and depth/cost controls, field-level authorization concerns (especially Receiver masking and read-only Auditor scope), caching complexity and a second contract surface. The current UI and PRD do not justify those costs.

**Decision:** no GraphQL in V1. Revisit only if measured client needs remain unmet after REST read models and report endpoints; any adoption must enforce authorization at every resolved field and limit query depth, complexity and execution time.

## 3. API boundary and resource conventions

- Base path: `/api/v1`.
- Use lowercase plural kebab-case resource names; stable opaque UUID identifiers; avoid verbs in collection names.
- Tenant-owned resources use one explicit scope segment, `/organizations/{organizationId}/...`. This path value selects a candidate organization only; the server must resolve active membership and resource scope before any operation.
- Keep nesting shallow. Use nested paths when the parent is required to establish authorization or ownership; use typed subresources for commands (e.g. `/approval-requests/{id}/decisions`) rather than arbitrary status mutation.
- `UserAccount` is global; `Membership` and `Role` are organization scoped. Supplier/customer API views map to the canonical `Party` plus `BusinessPartnerRole`; do not create duplicate canonical entities.
- `/invoices` is a procurement-facing API resource over `PurchaseInvoice`; bank statement rows are exposed as `/bank-transactions`, distinct from normalized `Payment`. A `GoodsReceipt` remains separate from a `DeliveryRecord`.
- Do not expose internal database table names, provider-specific OCR objects or arbitrary polymorphic target IDs as public contracts.
- Commands must use owning module operations. Generic `PATCH` may update explicitly editable descriptive metadata only; it cannot set reconciliation, verification, approval, delivery, payment or settlement states.

## 4. Request and response contracts

- JSON request/response media type: `application/json`, UTF-8. Use camelCase field names and strict typed schemas. Unknown or invalid command fields return a documented client error; never silently accept client-calculated authoritative state.
- Success responses return typed resource DTOs. Collections use a stable page shape (`items`, `nextCursor`, optional `hasMore`); do not add a different envelope for every domain.
- Money and exact decimal quantities are serialized as decimal **strings**, with explicit currency code alongside monetary values. Never encode authoritative money as a JSON floating-point number.
- Timestamps are ISO 8601/RFC 3339 UTC instants; business dates are ISO `YYYY-MM-DD`. Preserve source timezone/date semantics in the owning domain contract.
- Return stable IDs and version/ETag metadata where optimistic concurrency matters. Use `ETag` and `If-Match` for mutable resources; stale writes return `412 Precondition Failed` or `409 Conflict` as specified.
- Asynchronous commands return `202 Accepted`, an operation/resource ID, a status link (`Location` where appropriate), and an initial status. Use existing domain objects such as `Document`, `ExtractionResult`, `ReconciliationSession` or `WorkflowExecution` for status; do not imply that a generic HTTP job is a business entity.
- Include a request/correlation ID in response headers and errors. Do not expose stack traces, SQL, provider secrets, cross-tenant existence, or sensitive financial/document fields to unauthorized roles.

## 5. Pagination, filtering, and sorting

- Use opaque cursor pagination for potentially large or changing datasets. Cursor binds the last stable sort key, tenant/entity scope and normalized filter set; clients cannot edit its contents.
- Require deterministic ordering with a unique tie-breaker (for example `createdAt,id`). Set a default page size and a bounded maximum (proposed maximum: 100); return `nextCursor` when more results are available.
- Allowlist filters per collection and document supported operators in OpenAPI. Reject unknown filter names/operators with `400`; do not pass arbitrary query syntax to persistence/search.
- Allowlist sortable fields and direction (`asc`/`desc`). Reject unsupported sort values; apply the same authorization/field-visibility filters before sorting, counting or aggregating.
- Use explicit query parameters such as `status`, `createdAfter`, `createdBefore`, `supplierId`, `businessEntityId`, and `cursor`; validate tenant/entity IDs as selectors, then authorize them server-side.

## 6. Authentication, authorization, and rate limits

Use the P01-016 managed OIDC/session pattern: secure server-managed browser session; Authorization Code + PKCE; approved scoped bearer tokens only for clients that require them. Recheck active membership, effective capability, target tenant/entity/branch, field visibility, business state, approval policy and SoD on each operation.

Apply authorization to direct reads/writes, nested records, search, aggregates, exports, signed links, webhook management and asynchronous operation retrieval. Enforce tenant scope again in domain modules and data-access policies. Receiver masking is applied before serialization; Auditor access remains read-only, scoped, revocable and time-bound.

Rate-limit by a combination of IP, actor, tenant and endpoint cost class. Apply stricter limits to login/OTP/recovery, invitations, upload initiation, expensive reconciliation, OCR reprocessing, exports, integration sync and webhook attempts. Return `429` with `Retry-After` and the standard problem body. Values are deployment/policy configuration informed by load tests; do not hard-code unvalidated global quotas in API behavior.

## 7. Idempotency, concurrency, and transaction boundaries

- Require `Idempotency-Key` on retryable create/command operations (upload-session creation, imports, processing/reprocessing requests, reconciliation start, allocation, approval action and export creation). Scope a key to principal, tenant and operation; bind it to a request hash. A repeated key with the same request returns the original outcome; reuse with a different request returns `409`.
- Proposed key-retention baseline is at least 24 hours and no shorter than the supported client retry window; retain longer for consequential financial commands where necessary. This is a tunable policy, not a financial-record retention rule.
- Use ETags/`If-Match` or explicit expected-version fields for concurrent updates. Keep decision/approval/financial commands atomic with their domain state and audit append where in the same PostgreSQL transaction.
- Do not hold an HTTP/database transaction open during OCR, malware scanning, object upload/download, webhook delivery, export generation or large reconciliation. Persist acceptance state and outbox/job intent, commit, then process asynchronously with at-least-once delivery and idempotent handlers.
- A `202` means the request was durably accepted, not that extraction, reconciliation, approval, delivery or settlement succeeded. Return visible progress/failure states on the appropriate domain resource.

## 8. File upload and document-processing API

Use a bounded two-phase upload flow:

1. Authenticated client requests an upload session with organization, intended document context and metadata.
2. API checks membership, quota, declared size/type and target permissions, creates an upload reservation (not an immutable document version), then returns a short-lived, object-scoped upload URL and required headers.
3. Client uploads bytes directly to private object storage. Browser never receives list, overwrite or unrestricted storage credentials.
4. Client finalizes the session. API verifies object ownership, actual size, signature/checksum and completeness, creates an immutable `DocumentVersion` in quarantine, and durably enqueues required malware/file checks.
5. Return `202` with the document's pending-scan status. Only a clean scan permits the owning module to mark the document safe for OCR/classification; unsafe files remain quarantined and are not sent to OCR.
6. OCR/classification is asynchronous and retryable. Each new processing attempt creates a new `ExtractionResult`; prior source versions/results are never overwritten.

A client-triggered reprocess operation is a command with permission, idempotency and audit checks. It creates a new extraction attempt/version and never overwrites the original document or prior extraction. Evidence retrieval returns a fresh short-lived URL only after resource authorization.

## 9. Reconciliation and workflow APIs

Reconciliation APIs start a versioned `ReconciliationSession`, retrieve its status/candidates, and submit explicit decisions against a candidate and expected version. The engine returns an explainable decision/outcome with referenced evidence; client scores or status fields cannot force a match. Exact/partial/probable/unmatched/conflicting/review outcomes remain distinct.

A decision request cannot create payment allocation, physical delivery, approval or settlement implicitly. Allocation, waiver, invoice adjustment and payment-readiness actions use separate authorized commands, approval gates and domain transactions. Workflow APIs create/assign/complete tasks and request approvals; `WorkflowExecution` completion does not mean business facts are reconciled or settled.

## 10. Webhook contracts

No generic unauthenticated webhook endpoint is exposed. Provider callbacks use provider-specific routes and signature/issuer verification, timestamp and replay checks, tenant/connection binding, payload limits and durable enqueue before returning success.

If outbound tenant webhooks are enabled, expose subscription create/list/revoke operations scoped to an organization and allowlisted event types. Sign each delivery with a per-subscription secret, include event ID/timestamp, require HTTPS, support secret rotation, retry with bounded exponential backoff, deduplicate consumer-visible event IDs, and provide delivery history/replay controls. Webhook receipt or delivery never bypasses domain authorization or idempotency. Outbound webhook scope and launch timing require product approval; they are not assumed as a P00 V1 requirement.

## 11. API documentation and communication flow

FastAPI-generated OpenAPI 3.x is the single source of truth for request/response schemas and operation security. Publish reviewed, versioned schemas with operation IDs, auth requirements, status codes, pagination, idempotency, examples and standard problem responses. Generate the TypeScript client/types from that schema. CI should lint the schema, reject unintended breaking changes, and run API contract and authorization tests. Keep internal-only operational endpoints off the public product schema.

<!-- mermaid-checked: every participant uses `participant Id as "Label"`, no \n in aliases/messages/notes, every alt/opt/loop closed by end, no `:` inside any alias -->
```mermaid
sequenceDiagram
    participant Client as "Browser Client"
    participant API as "FastAPI Application"
    participant Auth as "Identity and Access"
    participant Docs as "Document Module"
    participant DB as "PostgreSQL"
    participant Relay as "Outbox Relay"
    participant Store as "Private Object Storage"
    participant Queue as "Durable Job Queue"
    participant Worker as "Document Worker"
    participant Scanner as "File Safety Scanner"
    participant OCR as "OCR Provider"

    Client->>API: POST upload session with organization selector
    API->>Auth: Validate session membership and capability
    Auth-->>API: Authorized tenant context
    API->>Docs: Create upload reservation
    Docs->>DB: Persist reservation and audit
    DB-->>Docs: Committed reservation reference
    Docs-->>API: UploadSession response
    API-->>Client: 201 Created with scoped upload URL
    Client->>Store: PUT original document bytes
    Store-->>Client: Upload accepted
    Client->>API: POST upload completion
    API->>Docs: Verify object and finalize intake
    Docs->>DB: Commit quarantined version and scan outbox event
    DB-->>Docs: Commit confirmed
    Docs-->>API: Accepted processing request
    API-->>Client: 202 Accepted with document status link
    Relay->>DB: Read committed outbox event
    DB-->>Relay: Pending document event
    Relay-)Queue: Publish file validation event
    Queue-)Worker: Deliver processing job
    Worker->>Store: Read quarantined object
    Store-->>Worker: Original bytes and checksum
    Worker->>Scanner: Validate signature and scan for malware
    alt File is unsafe
        Scanner-->>Worker: Reject with safe failure class
        Worker->>DB: Persist quarantined failure status
        DB-->>Worker: Quarantine status committed
    else File is safe
        Scanner-->>Worker: File accepted for processing
        Worker->>OCR: Extract document fields
        alt Provider succeeds
            OCR-->>Worker: Extraction result with provenance
            Worker->>DB: Persist extraction attempt and status
            DB-->>Worker: Extraction committed
        else Provider unavailable
            OCR-->>Worker: Retryable provider failure
            Worker->>DB: Persist visible retry state
            DB-->>Worker: Retry state committed
        end
    end
```

## 12. Related documents

- [API Endpoint Catalogue](./api-endpoint-catalogue.md)
- [API Error Standard](./api-error-standard.md)
- [API Versioning Policy](./api-versioning-policy.md)
- [Authentication Architecture](./authentication-architecture.md)
- [Authorization Matrix](./authorization-matrix.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Entity Catalogue](./entity-catalogue.md)
- [Document Ingestion Workflow](./document-ingestion-workflow.md)
- [Reconciliation Engine Architecture](./reconciliation-engine-architecture.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
