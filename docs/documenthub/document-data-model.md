# DocumentHub Data Model

**Prompt:** P06-003 — Document Metadata Model & Database Schema  
**Status:** Implemented in source; live PostgreSQL migration not verified  
**Assessment date:** 2026-12-03

## Document record

The current `documents` table stores one document identity and metadata reference. It does not store binary content.

| Field | Purpose | Trust boundary |
|---|---|---|
| `id` | Stable UUID primary key | Server/database generated |
| `organization_id` | Owning business tenant | Set from verified session membership; every repository lookup requires it |
| `uploader_user_id` | Upload actor | Verified session actor |
| `idempotency_key` | Retry-safe upload key, unique per organization when supplied | Validated request header; does not grant access |
| `original_filename` | Display name | Sanitized basename; not used for storage path |
| `storage_bucket`, `storage_key` | Private object reference | Server configuration and generated opaque key; never returned by public API |
| `content_type` | Supported media type | Compared to extension and byte signature |
| `file_size_bytes` | Actual byte length | Calculated by backend |
| `checksum_sha256` | Digest of exact uploaded bytes | Calculated by backend; optional client digest is comparison only |
| `category` | User-selected business category | Editable allowlist; not an automated/verified classification |
| `lifecycle_status` | Intake/archive lifecycle | Server-controlled; not equivalent to OCR status |
| `security_scan_status` | `quarantined`, `clean`, `rejected`, `unavailable` | Defaults to `quarantined`; no scanner currently promotes to clean |
| `processing_status`, `review_status` | Independent future processing/review facts | Null until real workflow executes |
| `is_deleted`, `deleted_at` | Soft-delete storage fields | No public delete endpoint until retention policy is approved |
| `created_at`, `updated_at` | Server timestamps | Database/server managed |

## Constraints and query scope

- Foreign keys associate the document with an organization and uploader.
- Check constraints restrict lifecycle, processing, review, and scan statuses.
- A partial unique index scopes object key and idempotency uniqueness to an organization.
- Tenant list queries filter `organization_id` and exclude soft-deleted rows.
- Identifier lookups require both document ID and organization ID; missing tenant context cannot be omitted from the repository method.
- Listing uses database pagination, controlled sorting, category/status/date filters, and bounded filename search.

## Audit and migrations

Alembic revision `0008_documents` creates the initial metadata table. Revision `0009_document_security_audit` adds quarantine/scan status, scoped idempotency keys, and a dedicated append-only-by-application `document_audit_events` table. Events include document, organization, actor, outcome, correlation ID, reason code, and timestamp. Audit insert and document mutation share the request transaction.

Offline SQL generation succeeds through 0009. Docker/PostgreSQL were unavailable in the inspected Phase 03 validation, so applying the migrations to a live disposable PostgreSQL database remains unverified.

## Deliberately absent pending decisions

There is no `DocumentVersion` entity, retention/legal-hold policy, permanent deletion operation, classification prediction model, OCR extraction result, or processing job linkage yet. The Phase 01 document model proposal includes these concerns, but it remains proposed and must be approved before they become production contracts.
