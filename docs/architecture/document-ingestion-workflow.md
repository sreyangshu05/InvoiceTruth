# InvoiceTruth Document Ingestion Workflow

**Phase:** 01 - System Architecture  
**Prompt:** P01-010 - Document Storage & Ingestion Architecture  
**Status:** Proposed workflow for review  
**Date:** 2026-11-30

## 1. Purpose and flow boundary

The intake path authenticates a user or approved tenant email route, validates bounded file inputs, and preserves original evidence before asynchronous classification/OCR. API requests do not buffer large uploads or wait for OCR. Storage/OCR/provider failures remain visible and retryable; they never drop or silently alter an accepted original.

Supported formats, byte caps, storage namespaces, and retention are specified in [Document Storage Architecture](./document-storage-architecture.md). Security controls for each transition are in [Document Security Model](./document-security-model.md).

## 2. Upload state machine

Each upload intent and document-processing state is durable and idempotent. Exact names are proposed; a transition is emitted with actor/system identity, timestamp, reason, and correlation ID.

| State | Entry condition | Allowed next state | Observable behavior |
|---|---|---|---|
| `initiated` | Authorized upload intent created for tenant/entity and allowed file size | `uploading`, `expired`, `rejected` | Return a short-lived, object-specific write capability; no document is processable yet. |
| `uploading` | Bytes are being written to private quarantine | `staged`, `upload_failed`, `expired` | Track provider upload ID/parts, actual bytes, and completion; never expose staging object for preview/OCR. |
| `staged` | Upload completion verified; object exists in quarantine | `validating`, `rejected`, `quarantined` | Verify size, file/container signature, parser integrity, MIME/extension consistency, and batch bounds. |
| `validating` | Validation and scanning jobs started | `clean`, `password_required`, `quarantined`, `scan_failed`, `rejected` | Return asynchronous status; fail closed if validation/scanner results are unknown. |
| `password_required` | Password-protected PDF detected | `validating` after user supplies password, `abandoned`, `expired` | Show `Extraction Blocked — Password Required`; preserve encrypted original; do not preview or OCR until a valid password is supplied and decrypted bytes are rescanned. |
| `clean` | Format valid, malware scan clean, hash computed and duplicate check passed | `promoting`, `duplicate`, `rejected` | The object may be promoted to immutable-original storage; no extraction result is asserted yet. |
| `promoting` | Server-side copy/version into original namespace in progress | `registered`, `promotion_failed` | Verify exact source size/hash and immutable object version before registering a `DocumentVersion`. |
| `registered` | Original durable; metadata and outbox committed | `queued`, `processing`, `needs_classification`, `failed` | The source is accepted and retrievable only by authorized users; extraction is queued asynchronously. |
| `queued` / `processing` | Reference-only queue message consumed by worker | `extracted`, `needs_review`, `failed`, `dead_lettered` | Worker reloads tenant-scoped metadata/object and records extraction version/status. |
| `duplicate` | Exact active SHA-256 match in the same entity scope | `closed` or user review | Block reprocessing; record duplicate intake attempt and authorized link to existing document. No cross-tenant existence is disclosed. |
| `quarantined` | Malware, corruption, unsupported content, or security review required | `rejected`, `released_by_authorized_review` | No user preview/OCR or promotion; visible reason and controlled review path. |
| `rejected` / `expired` | Invalid, over-limit, unsupported, or abandoned upload | terminal | Provide safe reason and supported recovery path; delete temporary bytes under staging lifecycle. |

`scan_failed` and `promotion_failed` are not success states. Retry only an idempotent step using the same intake/version identity and surface exhausted retries to operations/review.

## 3. Direct web/mobile upload

1. **Create intent:** Authenticated API verifies active membership, upload permission, tenant, optional business entity, per-tenant quota/rate policy, format, and declared byte cap. It creates a database `UploadIntent` with an idempotency key and server-generated staging object key.
2. **Authorize transfer:** Return a short-lived write-only URL for that exact staging object (proposed maximum 15 minutes). Bind method/key/content-length where the provider supports it. The URL cannot list, read, overwrite originals, or choose another tenant/key.
3. **Transfer:** Browser uploads directly to quarantine using provider multipart support for bounded large files. The API does not buffer bytes. Incomplete multipart uploads expire automatically; a cleanup worker marks the intent and removes abandoned staging parts.
4. **Complete:** Client calls completion with the upload intent, not an arbitrary object key. Server verifies the intent's tenant/actor and confirms object existence, actual size, provider object version, and transfer checksum.
5. **Validate and hash:** A constrained worker streams the exact bytes, computes authoritative SHA-256, performs signature/parser/format validation, and runs malware scanning. Client MIME and checksum are hints only.
6. **Resolve password-protected PDF:** Preserve it in private quarantine with `password_required`. If the authorized user supplies a password, send it over TLS to an isolated one-job worker, unlock only in memory/ephemeral storage, scan the decrypted content, and immediately discard the password and plaintext workspace after processing. Never persist or log the password. Incorrect/unsupported passwords remain blocked with explicit status.
7. **Duplicate check:** Compare exact hash only inside the resolved tenant/entity scope. Active exact duplicate: persist the intake attempt as duplicate and stop. A hash collision is verified by byte comparison before treating it as identical. Voided prior duplicates do not permanently prevent a legitimate re-upload. Perceptual/metadata similarity raises a review alert only.
8. **Promote and register:** For clean new content, copy to a unique immutable original object/version. Verify the destination checksum and retention controls. In one PostgreSQL transaction, create/attach `Document`, `DocumentVersion`, typed evidence links, status, and an outbox event. Never expose the object until database metadata is committed.
9. **Recover cross-store gaps:** Object storage and PostgreSQL do not share an ACID transaction. If promotion succeeds but DB commit fails, record/retry idempotently; an orphan reaper removes only unreferenced objects after a safety interval and audit check. If DB metadata exists but object durability/hash verification fails, mark the document unavailable and alert; do not enqueue OCR.
10. **Dispatch:** Outbox dispatcher sends an at-least-once queue message containing IDs and tenant reference only, never document bytes/passwords. Worker authorization is revalidated against metadata; idempotency prevents duplicate extraction effects.

## 4. Bulk ZIP and email intake

### ZIP batch

- Accept only a supported ZIP container within configured compressed size, maximum 100 regular files, per-entry 25 MB, and proposed expanded total 250 MB.
- Reject nested archives, encrypted entries, symbolic links, path traversal/absolute paths, duplicate ambiguous names, unsupported entries, corrupted central directory, and any expansion that exceeds limits. Never recursively unpack.
- Generate server-side entry IDs and safe object names; ignore archive paths for storage location. Validate and scan every entry independently. One infected/corrupt entry is quarantined without allowing other entries to bypass validation.
- Preserve the uploaded container and a checksum manifest of entry names/bytes/scan outcomes under the batch's tenant scope. Each accepted contained document receives its own immutable exact-byte version linked to that batch.
- Report per-entry accepted/duplicate/rejected/quarantined states. A partial batch is not represented as a wholly successful batch; retries target only failed idempotent entries.

### Approved email forwarding

- Inbound email is an explicit user-initiated forwarding path, not account scraping. A verified provider webhook and dedicated tenant-address mapping resolve the tenant; sender identity is checked against tenant intake policy and recorded as provenance, not treated alone as proof of membership.
- Do not accept an untrusted `From` header as tenant authorization. Validate authenticated webhook signatures, envelope recipient, tenant route secret, and current route state; rate-limit per route.
- Apply the same per-file and aggregate attachment limits, format allowlist, archive restrictions, checksum, malware scan, duplicate logic, quarantine, and document metadata as browser uploads.
- Each attachment gets its own intake/document identity and source message reference. Do not process the email body as a document unless a supported workflow explicitly requires it; minimize retained headers/body data.
- If email processing is down or ambiguous, retain a bounded encrypted retry item, notify through an approved path, and keep direct web/mobile upload available.

## 5. Validation order and error outcomes

Validation is layered; passing one layer does not imply the file is safe:

1. **Intent/transport:** authorized tenant/entity, quotas, exact size caps, completed multipart upload, allowed channel.
2. **Container:** ZIP signature and bounded archive structure; no paths or symlinks used as object keys.
3. **Type:** compare extension and client MIME with server-detected signature and parser result. Reject mismatches, polyglot/ambiguous formats, corrupt files, and unsupported versions.
4. **Format-specific parsing:** PDF parser confirms supported structure/version and encryption status; image decoder validates supported JPEG/PNG/HEIC; CSV encoding/columns and OFX/XML/JSON schema are selected explicitly.
5. **Malware/content:** run scanner before promotion/preview/OCR; encrypted PDF remains blocked pending password; unsupported scan is not clean.
6. **Integrity/dedup:** compute exact SHA-256; verify storage copy; check active duplicate in same entity scope; store near-duplicate suggestions separately.

Return typed outcomes such as `too_large`, `unsupported_format`, `mime_signature_mismatch`, `corrupt_file`, `malware_quarantined`, `scan_unavailable`, `password_required`, `duplicate_exact`, or `needs_classification`. Do not expose scanner internals, storage credentials, cross-tenant document IDs, or unsafe parser error traces to clients.

## 6. Asynchronous processing and failure handling

- Extraction begins only after validation, clean scan, immutable original registration, and durable outbox commit.
- Workers retrieve the exact object version by `document_version_id`, re-check tenant/entity metadata and checksum, then classify/parse. They do not trust queue-provided storage paths.
- Use idempotent job IDs, bounded attempts/backoff, provider timeouts/circuit breakers, and a dead-letter state with authorized replay. OCR/provider outage does not delete or reject an otherwise valid original.
- Persist every state transition, scanner/parser/provider version, attempt, error class, timestamp, actor/job ID, and correlation ID. Keep secrets and raw financial data out of operational logs.
- Never report accepted or extracted until durable metadata and required object checks have succeeded.

## 7. Operational metrics and acceptance checks

Measure by tenant-safe aggregate dimensions: upload acceptance/rejection reasons, staged age, scan duration/failure, exact/near duplicate counts, orphan-object count, hash mismatch count, queue age, extraction latency, retry/DLQ count, and archive/restore/deletion outcomes. Do not emit filenames, document contents, bank references, or PII as metric labels.

Required acceptance tests include exact limits at 25,000,000 bytes and 250,000,000 bytes; 100 versus 101 files; expanded-size cap; valid/invalid signature pairs; encrypted PDF password-required behavior; malware/corrupt quarantine; exact active and voided duplicate cases; object promotion/DB failure recovery; tenant mismatch denial; scanner outage fail-closed; and queue retries without duplicate DocumentVersions.

## 8. Related documents

- [Document Storage Architecture](./document-storage-architecture.md)
- [Document Security Model](./document-security-model.md)
- [High-Level System Architecture](./high-level-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
