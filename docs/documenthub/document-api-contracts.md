# DocumentHub API Contracts

**Status:** Development API implemented; integration with live PostgreSQL/MinIO unverified  
**Assessment date:** 2026-12-06

All routes require a current server session and active organization context. Document IDs are selectors only; repository queries include the session organization. Mutation routes require the existing CSRF cookie/header and configured web origin.

| Method and path | Capability | Behavior |
|---|---|---|
| `POST /api/v1/documents/upload` | `document.upload` | Multipart `file`; optional `category`, `file_size_bytes`, `checksum_sha256`; required `Idempotency-Key` header. Server calculates actual size/hash. New item is `uploaded` and `quarantined`. |
| `GET /api/v1/documents` | `document.read` | Tenant-scoped list; `limit` (1–100), `offset`, filename `search`, `category`, lifecycle `status`, `processing_status`, UTC date range, and controlled `sort`. Returns `items`, `total`, `limit`, `offset`. |
| `GET /api/v1/documents/{document_id}` | `document.read` | Tenant-scoped metadata. Cross-tenant and missing IDs return the same 404 response. |
| `PATCH /api/v1/documents/{document_id}` | `document.manage` | Only `category` is editable; extra fields are rejected. Appends audit event and commits together. |
| `POST /api/v1/documents/{document_id}/archive` | `document.manage` | Marks the row archived and records an audit event. No bytes are deleted. |
| `POST /api/v1/documents/{document_id}/restore` | `document.manage` | Restores an archived row to the active library, preserving bytes and security-scan status; CSRF-protected and audited. Soft-deleted rows are not restorable through this endpoint. |
| `GET /api/v1/documents/{document_id}/audit` | `document.read` | Returns up to 100 tenant-scoped audit records. |
| `GET /api/v1/documents/{document_id}/download` | `document.read` | Requires `security_scan_status=clean`; current uploads remain quarantined so this returns unavailable until a scanner exists. |

Responses never expose `storage_bucket` or `storage_key`. Upload API errors use the application problem response conventions. File bytes are served as attachment with `Cache-Control: no-store` only after the scan gate passes.

Not implemented: preview, version APIs, duplicate endpoint, soft-deleted-record restoration, permanent deletion, bulk operations, scanner/processing callbacks, extraction, and audit pagination. Do not infer these from the data model or design proposals.
