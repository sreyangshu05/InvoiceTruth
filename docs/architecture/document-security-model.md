# InvoiceTruth Document Security Model

**Phase:** 01 - System Architecture  
**Prompt:** P01-010 - Document Storage & Ingestion Architecture  
**Status:** Proposed security model for review  
**Date:** 2026-11-30

## 1. Security objectives and trust boundaries

Protect confidentiality, integrity, availability, provenance, and tenant ownership of financial documents from upload through retention/deletion. Assume all clients, filenames, MIME headers, archives, document bytes, email headers, and OCR output are untrusted. Preserve the immutable source while ensuring unsafe content cannot reach preview, OCR, download, or external processors before validation.

| Boundary | Assets / threat | Required controls |
|---|---|---|
| Browser/mobile/email source | Forged metadata, oversized/corrupt files, replay, unauthorized tenant selection | TLS, authenticated membership or authenticated email webhook/tenant route, upload intent, quotas, server-side validation, idempotency |
| Quarantine/object storage | Unauthorized reads, overwrite, cross-tenant path manipulation, public exposure | Private-by-default storage, server-generated keys, no list access, scoped service identities, immutable versions, encryption, storage audit |
| Parser/scanner/preview/OCR workers | Malformed files, parser exploit, resource exhaustion, malicious document content | Separate non-privileged sandbox, no network by default, bounded CPU/memory/time/pages/expanded bytes, read-only exact-version input, ephemeral scratch space, no secrets |
| Tenant application/database | Missing filters, confused deputy, object ID guessing, stale membership | Server-verified tenant/entity context, tenant-aware repositories, PostgreSQL RLS, composite tenant FK, authz on every operation |
| External OCR/email/storage providers | Data leakage, retention/training, wrong region, credential compromise | Data-minimization, approved region/DPA/zero-retention terms, scoped credentials, encryption, provider selection gates `D-05`/`D-07` |
| Platform operations/backups | Privileged misuse, backup restore resurrecting deleted objects | Separate privileged identity, MFA, short-lived approved access, audited support actions, encrypted backups, restore-time tombstone/legal-hold replay |

## 2. Tenant isolation and authorization

- Resolve tenant from the authenticated membership or approved intake route on the server. Client-provided `tenant_id`, entity ID, document ID, filename, bucket/key, email sender display name, or queue payload is only an untrusted selector.
- Bind every `UploadIntent`, `Document`, `DocumentVersion`, typed evidence link, preview, export, malware result, and queue job to `tenant_id`; add `business_entity_id` when the user has branch-limited access.
- Enforce authorization in the application and with tenant-aware repositories plus RLS on PostgreSQL metadata. Storage IAM/service identity permits only required private object operations; tenant prefixes alone are not authorization.
- For each preview/download, verify user, active membership, permission, tenant, entity scope, document state, exact version, retention/deletion state, and current legal/operational restrictions.
- Background workers receive opaque IDs, not user credentials or arbitrary object keys. They reload and validate metadata and scope before accessing storage; the object key is resolved server-side.
- Cross-tenant duplicate checks are prohibited from revealing hash matches or document existence. Do not return distinct responses that let a caller probe another tenant's hash/document.
- Support, legal-hold, export, and recovery access use separate privileged roles, justifications, expiry, and append-only audit. Routine platform staff cannot browse tenant objects.

## 3. Upload and content validation controls

### Type and parser safety

- Maintain a server-side allowlist for PDF 1.4–2.0, JPEG, PNG, HEIC, CSV UTF-8/Windows-1252, OFX, and approved schema-specific XML/JSON; ZIP is only a bounded batch container.
- Compare extension, declared MIME, file signature, and parser-detected type. Never trust a browser-provided `Content-Type`; reject mismatch, polyglot/ambiguous, corrupt, or unsupported data.
- Parse formats in separate least-privilege workers with no general network access and bounded CPU, memory, wall time, file/page count, nesting, and expanded archive bytes. Do not execute embedded scripts, macros, launch actions, external references, or active content.
- Reject archive traversal, symlinks, nested archives, encrypted ZIP entries, and any over-limit entry. Generate internal object names; never write using archive paths.
- Parse CSV/XML/JSON as bounded data with explicit schema/encoding; prohibit DTD/external entity resolution and unbounded expansion. Reject unsupported schemas with an explicit outcome.
- Encrypted PDFs follow `FR-DOC-02`: preserve the original in private blocked/quarantine state, show `Extraction Blocked — Password Required`, and do not preview/OCR until a user supplies the password to an isolated ephemeral worker. Never store/log the password; scan the decrypted content before processing.

### Malware and quarantine

- Scan every accepted direct file and every extracted ZIP entry before promotion, preview, OCR, or external OCR submission. Retain scanner engine/version/signature version, time, and result.
- `clean` requires a completed successful scan. If the scanner is unavailable, times out, or cannot inspect content, keep the item quarantined and retry or route for controlled review; do not fail open.
- Malware-positive or corrupt content is isolated under quarantine with no user preview/download or OCR. Provide a reason/status and controlled false-positive review/release process; never run it to “test” it.
- Limit how much untrusted content is exposed to parsers/previewers and apply separate worker resource quotas. Scanner or parser crashes must not affect API availability or neighboring tenant jobs.
- Do not upload unvalidated or unapproved document content to external OCR/LLM providers. `D-05`, `D-07`, processor terms, regional availability, and no-training/zero-retention terms must be approved first.

## 4. Encryption, integrity, and immutable evidence

- Require TLS 1.2+ in transit (TLS 1.3 preferred per PRD) for browser/API, service/object storage, and provider connections.
- Encrypt quarantine, original objects, previews, exports, metadata stores, and backups at rest with managed keys. Keep key permissions separate from application access; rotate according to approved provider/key policy. Provider and customer-managed/per-tenant key model remain open.
- Store source bytes as unique immutable object versions; deny ordinary application overwrite/delete on the original namespace. Use object versioning and WORM/object lock for approved retention periods. Corrections are append-only metadata/extraction versions.
- Independently compute SHA-256 of exact source bytes; persist it with the object version and intake record. Verify destination copy hash and verify checksums on restore/export. A hash mismatch marks the item unavailable/integrity-failed, alerts operations, and blocks processing/retrieval until resolved.
- Store no secrets in object metadata or names. Log opaque IDs, status, tenant-safe correlation, and scanner/hash outcomes; redact filenames, invoice data, bank details, PII, signed URLs, and upload tokens.
- Ensure audit records for intake, duplicate resolution, scan/quarantine release, versioning, preview/download, export, retention change, deletion, and privileged recovery are append-only and tenant-scoped.

## 5. Preview and download authorization

- Generate previews only from clean, verified object versions using sandboxed converters. Prefer rasterized PDF pages and safe image derivatives; strip metadata/EXIF from derivatives where not required while retaining original bytes.
- Serve previews from an authenticated isolated viewer origin with strict content security controls and safe image media types. Never render uploaded HTML/SVG/office documents or serve original active content inline.
- Require a fresh authorization check before creating a short-lived, exact-object download capability. Proposed signed URL lifetime is at most five minutes; where revocation must be immediate, proxy through an authenticated download gateway.
- Bind a capability to one immutable object version, one operation, and safe response headers. Never issue bucket-wide/list/write capabilities to clients; no public object ACLs.
- Treat URLs as bearer secrets: do not log, analytics-capture, put in referrer/query-rich pages, or retain in browser history longer than necessary. Disable cache/shared CDN behavior for private originals; scope preview cache keys by tenant/document/version and purge on revoke/delete.
- A revoked membership stops new URLs immediately; already-issued URLs expire quickly. Document this short residual exposure to Product/Security and use gateway downloads for higher-assurance tenants.

## 6. Retention, legal hold, archival, and deletion

Retention duration is unresolved under `D-10`; the PRD's 7–8 year statutory example is not a universal approved setting. Apply a policy by jurisdiction, document class, tenant contract, and legal hold. Do not shorten object-lock retention to satisfy a deletion request or claim that locked backup copies were erased.

- Temporary incomplete uploads have short, bounded expiry (proposed 24 hours) and are removed after completion, cancellation, or expiry.
- Clean originals, derivatives, exports, scan artifacts, and metadata have distinct retention classes. Derived previews can be regenerated; original evidence is retained under the approved statutory/contractual policy.
- Legal hold suspends eligible deletion and archive expiration, records legal authority/reason, owner, start, review date, and release actor.
- Deletion is an authenticated state transition: block new access/jobs, revoke links, clean caches/derivatives, delete eligible object versions, retain required audit/tombstone records, and verify. Report any object-lock/backup retention exception clearly.
- On recovery, replay tenant deletion tombstones and legal-hold state before restored data is exposed. Verify object hashes and regional placement against the DB/export manifest.
- Archive tier changes are logged, reversible through authorized restore, and never modify original bytes or checksum.

## 7. Security verification matrix

Required tests before production:

| Test | Expected result |
|---|---|
| User changes tenant/entity/document ID in upload or retrieval request | Server denies access; no existence or hash information leaks. |
| Attempt to read/write/list arbitrary object key or overwrite original | Denied by service authorization/storage policy; original version remains intact. |
| Forged MIME, wrong extension/signature, corrupt PDF/image, unsupported format | Quarantined/rejected with typed status; no preview/OCR. |
| Malware-positive file or scanner outage | Quarantined; no promotion, preview, OCR, or fail-open path. |
| Password-protected PDF | Password-required state; password never appears in logs/storage; successful unlock is rescanned. |
| ZIP traversal, symlink, nested/encrypted archive, count/expanded-size excess | Batch or affected unsafe entry rejected/quarantined; no arbitrary filesystem/storage write. |
| Cross-tenant exact hash match | No cross-tenant match disclosure; dedupe is only in authorized entity scope. |
| Expired/revoked signed URL, deleted/held document | New access denied; existing URL expires within configured TTL; legal hold blocks deletion. |
| Object tampering or restore checksum mismatch | Processing/retrieval blocked and integrity alert raised. |
| Restore after tenant offboarding | Tombstones/legal holds applied before data is accessible; retained objects are reported. |

## 8. Related documents

- [Document Storage Architecture](./document-storage-architecture.md)
- [Document Ingestion Workflow](./document-ingestion-workflow.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Tenant Isolation Strategy](./tenant-isolation-strategy.md)
- [High-Level System Architecture](./high-level-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
