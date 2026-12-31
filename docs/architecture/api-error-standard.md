# InvoiceTruth API Error Standard

**Phase:** 01 - System Architecture  
**Prompt:** P01-017 - API Architecture & Contract Design  
**Status:** Proposed standard for review  
**Date:** 2026-11-30

## 1. Contract

Return errors as `application/problem+json`, based on RFC 9457 Problem Details. Use a stable machine-readable `code` in addition to the RFC fields. Do not expose stack traces, SQL, internal provider messages, secrets, document content, or whether a protected resource exists in another tenant.

```json
{
  "type": "https://api.invoicetruth.example/problems/validation-failed",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more request values are invalid.",
  "instance": "/api/v1/organizations/...",
  "code": "validation_failed",
  "traceId": "01J...",
  "errors": [
    {
      "pointer": "/amount",
      "code": "invalid_decimal",
      "message": "Provide an exact decimal string."
    }
  ]
}
```

`type`, `title`, `status`, `instance` and `code` are stable contract fields. `detail` is safe, concise and appropriate for the client. `traceId` is a correlation handle, not a bearer credential. `errors` is optional and contains only safe field-level data. The example is illustrative; do not expose a real organization ID, token or financial record in static examples.

## 2. Status and error-code mapping

| HTTP status | Stable code examples | Use |
|---|---|---|
| `400 Bad Request` | `invalid_request`, `invalid_filter`, `invalid_cursor` | Malformed request, unsupported query/filter/sort, malformed cursor or invalid header syntax. |
| `401 Unauthorized` | `authentication_required`, `session_expired`, `invalid_credentials` | Missing/invalid/revoked identity. Include the appropriate authentication challenge when applicable; do not disclose account existence. |
| `403 Forbidden` | `permission_denied`, `mfa_required`, `policy_denied` | Authenticated principal lacks the required capability or policy gate. This is the general authorization-denial result required by `FR-GOV-03`. |
| `404 Not Found` | `resource_not_found` | Resource does not exist or is intentionally concealed to prevent cross-tenant existence disclosure. Do not distinguish those cases in `detail`. |
| `409 Conflict` | `state_conflict`, `idempotency_conflict`, `duplicate_resource`, `approval_conflict` | Current resource state prevents the command, idempotency key was reused with a different request, or a duplicate/unique conflict occurred. |
| `412 Precondition Failed` | `version_mismatch` | `If-Match` or expected resource version does not match the current version. |
| `413 Content Too Large` | `upload_too_large` | Request or uploaded object exceeds the approved limit. |
| `415 Unsupported Media Type` | `unsupported_media_type`, `file_signature_mismatch` | Content type/signature or request representation is unsupported. |
| `422 Unprocessable Content` | `validation_failed`, `invalid_transition`, `invalid_currency` | Well-formed request fails schema/domain validation or attempts a disallowed transition. |
| `429 Too Many Requests` | `rate_limited`, `quota_exceeded` | Caller or tenant exceeds a limit; include `Retry-After` when known. |
| `500 Internal Server Error` | `internal_error` | Unexpected defect; return only safe text and trace ID, log diagnostics securely. |
| `503 Service Unavailable` | `dependency_unavailable`, `temporarily_unavailable` | Temporary dependency/service failure. Use `Retry-After` only when retry is safe. |

Do not use `200` with a success-shaped error body. If a durable asynchronous command is accepted, return `202`; later failures appear on its domain operation/resource and are not rewritten as an earlier HTTP success.

## 3. Validation and client correction

- Return a field error with a JSON Pointer to the failing request property and a stable field error code. Avoid returning invalid submitted secrets or sensitive financial/document values in the body.
- Differentiate syntactic/schema errors (`400`) from a valid JSON request that violates a domain invariant (`422`), and stale state (`412`/`409`).
- For money, state the expected string-decimal/currency format; never round invalid or over-precision values silently.
- For state-machine commands, return a stable `invalid_transition` or `state_conflict`, without revealing unauthorized target state.
- Unknown request properties are rejected for commands with a safe `unknown_field` validation error. Unknown query filters/sorts return `400`; do not silently broaden results.

## 4. Authentication, authorization, and information disclosure

- Missing, expired or revoked authentication returns `401`; an authenticated but unauthorized operation returns `403` in accordance with `FR-GOV-03`.
- A resource outside the caller's tenant or otherwise intentionally concealed may return the same `404` as an absent resource. Use consistent response body, timing controls where practical, and never leak a title, count, filename, amount, relationship or audit event.
- Field masking is applied before serialization. Do not return restricted values with a UI-only instruction to hide them.
- Do not echo Authorization/Cookie headers, OTPs, raw idempotency values, signed URLs, access tokens, provider errors or internal identifiers in logs or traces.

## 5. Retries and idempotency

Clients retry only explicitly retryable operations. Include `Idempotency-Key` on supported commands; identical retries return the stored original status/body or a stable reference. Key reuse with a different normalized request returns `409 idempotency_conflict`. A timeout with unknown result is resolved through the same key or operation status URL, not by submitting a new financial command.

`429` and retryable `503` responses may include `Retry-After`; clients use bounded exponential backoff with jitter. Do not automatically retry non-idempotent commands without a key. Permanent validation, authorization, state-conflict, unsupported-file and policy errors are not retried as infrastructure failures.

## 6. Logging and support

Log a server-generated/effective request ID, error code, endpoint template, authenticated actor/tenant where authorized, and safe dependency classification. Exclude credentials, document bytes/text, bank narratives, sensitive amounts and masked fields. Correlate with restricted internal traces. Keep the public error stable even if internal diagnostics change.

## 7. Related documents

- [API Architecture](./api-architecture.md)
- [API Endpoint Catalogue](./api-endpoint-catalogue.md)
- [API Versioning Policy](./api-versioning-policy.md)
- [Authorization Matrix](./authorization-matrix.md)
- [Tenant Security Model](./tenant-security-model.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
