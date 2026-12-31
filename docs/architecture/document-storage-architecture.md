# InvoiceTruth Document Storage Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-010 - Document Storage & Ingestion Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Decision summary

Store original financial evidence in private, encrypted, region-pinned object storage, with tenant-scoped metadata and authorization in PostgreSQL. Separate temporary quarantine, immutable original versions, generated previews, and export archives. A client-supplied tenant ID, filename, storage path, MIME header, or object URL is never authorization.

The design follows `DATA-02`, `DATA-07`, `FR-DOC-01/02/05/06/07`, `NFR-PRF-04`, `NFR-INT-01`, and `NFR-BKP-01`. The PRD is still pending decision sign-off. Cloud vendor/region (`D-07`), retention duration (`D-10`), and the upload-size baselines remain subject to approval/validation.

## 2. Supported formats and limits

### Supported V1 input formats

| Class | Supported formats | Handling |
|---|---|---|
| Financial documents | PDF 1.4–2.0, JPEG/JPG, PNG, HEIC | Preserve original bytes; create a safe preview and submit clean supported files to classification/extraction. |
| Bank/accounting imports | CSV (UTF-8 or Windows-1252), OFX, XML/JSON | Accept only named, versioned import profiles and bounded schemas; parse as data, never as executable content. |
| Batch transport | ZIP containing up to 100 supported files | Treat ZIP as a transport container, not as a document. Scan the archive, enforce expanded-size/count limits, and validate every extracted entry independently. |

This list matches `NFR-CMP-01` and `FR-DOC-01`. Additional formats such as DOC/DOCX, XLS/XLSX, TIFF, RTF, SVG, HTML, and arbitrary archives are not enabled by default. Add one only after a documented business need, parser/preview security review, representative corpus test, and explicit allowlist update. A format not on the active allowlist is rejected or quarantined with a clear status.

### Proposed upload caps

| Limit | Proposed value | Enforcement |
|---|---:|---|
| Single file | 25 MB = 25,000,000 bytes | Enforce at upload-intent creation, storage upload, completion, and server-side stream validation. |
| ZIP batch container | 250 MB = 250,000,000 bytes | Enforce before and after transfer. |
| Files per batch | 100 | Count regular-file entries only; reject nested archives, links, and unsafe entries. |
| Expanded batch total | 250 MB = 250,000,000 bytes | Additional proposed safety cap to bound decompression/storage work; validate against representative pilot ZIPs. |
| Entry in ZIP | 25 MB = 25,000,000 bytes | Same per-file format and validation rules as a direct upload. |

The PRD calls these limits “MB”; this design makes the implementation threshold decimal bytes to avoid ambiguity. Reconfirm this interpretation before acceptance testing. Exceeding any cap returns an explicit `413`/validation error and does not create a processable document.

## 3. Storage topology and namespaces

Use one private object-storage account/bucket per approved environment and region, with logically isolated prefixes rather than a bucket per SMB tenant. This keeps provisioning and operations manageable while providing tenant-aware authorization, encryption, retention, and audit. Higher-isolation tenants may later route to dedicated accounts/buckets under the tenancy strategy.

| Storage area | Contents | Access and lifecycle |
|---|---|---|
| Quarantine/staging | Partial uploads, unscanned direct uploads, inbound email attachments, and ZIP containers | Private write-only upload scope; no user preview or OCR. Incomplete objects expire after a proposed 24 hours; hold longer only for an active scan/retry or legal/security investigation. |
| Originals | Clean, accepted source document versions and extracted batch entries | Private immutable object versions; object-lock/WORM according to approved retention policy; no overwrite. |
| Derived previews | Rasterized PDF pages and normalized image previews | Private, regenerable, tenant-scoped derivatives; separate lifecycle from originals and never treated as evidence originals. |
| Exports | Authorized audit/offboarding archives and manifests | Private, encrypted, requester/scope-bound, short-lived availability, then deleted under the approved export policy. |

Use opaque server-generated keys, for example:

```text
<region>/<environment>/tenant/<tenant_uuid>/entity/<entity_uuid>/document/<document_uuid>/version/<version_uuid>/original
<region>/<environment>/tenant/<tenant_uuid>/document/<document_uuid>/version/<version_uuid>/preview/<profile>/<page_number>
<region>/<environment>/tenant/<tenant_uuid>/intake/<intake_uuid>/quarantine/<object_uuid>
```

The entity segment is omitted or replaced with a fixed organization-scope token when the document is not branch-scoped. Object keys contain no supplier name, invoice number, email, user filename, or other customer-controlled/PII value. Paths and tags help operations but do not grant authorization. Never accept a raw object key from a browser as proof of tenant ownership.

Keep all object replicas, backups, logs, malware scanning, preview processing, and OCR in regions approved for the tenant under `D-07`. The cloud provider and exact regional topology remain undecided.

## 4. Metadata and version model

PostgreSQL owns searchable and authorization-relevant metadata; object storage owns file bytes. A `Document` is the stable logical record. Each accepted byte payload is an immutable `DocumentVersion`; derived extraction/correction versions are append-only metadata and do not rewrite the binary.

Required metadata includes:

- `tenant_id`, optional `business_entity_id`, `document_id`, `document_version_id`, owning module and typed evidence links.
- Server-generated object key and immutable object version ID; original filename stored only as display metadata.
- Claimed extension/MIME and independently detected media type/signature; actual byte size and page/file count.
- SHA-256 of exact source bytes; scanner name/version, scan completion, result, and any limitation.
- Source channel (web/mobile, approved email forwarding, supported import, or batch), intake ID/idempotency key, actor/sender, received time, correlation ID, and source row/entry number.
- Document classification/type and classification history; processing/preview status; extraction versions are in the OCR model.
- Retention class, retention start/expiry, legal-hold state/reason, archive tier, deletion/tombstone state, and audit references.
- Encryption/key reference and storage provider version metadata where required for restore and key rotation.

Do not store raw authentication credentials, email mailbox passwords, or unnecessary full email bodies. Preserve sender/transport metadata needed for audit and provenance.

### Version rules

1. The original uploaded bytes are stored exactly as received and never modified or overwritten (`BR-01`).
2. Explicitly replacing/re-uploading a document creates a new immutable `DocumentVersion` and links it to the same logical document with actor/reason.
3. OCR retries, reclassification, field corrections, and review decisions create new extraction/document-metadata history; they do not create a changed original blob.
4. Previews and normalized working copies are derivative objects with source version, transform profile/version, and checksum; they can be rebuilt and are never substituted for the original.
5. Optimistic version checks prevent concurrent metadata edits from silently overwriting one another.

## 5. Checksums and duplicate detection

- Compute SHA-256 over the exact original bytes in a trusted server/worker path. A browser-provided checksum may be used for transfer-integrity comparison but is not the authoritative stored hash.
- Verify the completed object size and checksum before promotion to the immutable-original namespace. Periodically re-read/sample objects or run a scheduled integrity check against stored checksums; alert and quarantine/disable retrieval on mismatch.
- Enforce `BR-03` exact duplicate detection within the same tenant and business-entity scope (organization-wide when no entity scope exists). An active exact match blocks reprocessing and links the intake attempt to the existing document only when the requester is authorized to see it.
- A prior `void`/rejected duplicate does not permanently block a legitimate new upload. Keep the historical record and require the new upload to create a new intake/document version with an explicit relationship where appropriate.
- Never compare or reveal hashes across tenants in a way that discloses another tenant's document existence.
- Perceptual/metadata near-duplicate checks create review alerts, not automatic deletion. A blurry photo and its later PDF may be related evidence but are not byte-identical.

## 6. Retrieval, preview, and download

- Every retrieval begins with server authentication, active membership, document-read permission, tenant match, and business-entity scope check. Re-check current authorization; an object path or possession of a URL is not sufficient.
- Use an authorization service that resolves a `document_id` and exact immutable version to the private object. Deny missing, quarantined, deleted, held, or tenant-mismatched objects unless an authorized recovery/operations flow applies.
- Render safe previews from clean files in a constrained, network-disabled worker. Rasterize PDF pages to images; honor image orientation when producing a preview while preserving the original bytes. Do not execute PDF JavaScript, embedded files, macros, HTML, or active content.
- Serve preview derivatives through an authenticated viewer/API or a short-lived URL bound to one exact object, operation, and content disposition. Do not expose bucket listing, reusable credentials, or raw object keys.
- Original downloads require the same authorization and are served as attachments with a safe filename and `nosniff` behavior. Use a short-lived URL (proposed maximum five minutes) or an authenticated streaming gateway. Signed URLs are bearer capabilities; do not log them, expose them in referrers, or place them in long-lived pages. Where immediate revocation is required, use a gateway rather than relying on URL expiry.
- Apply tenant-scoped derivative cache keys and purge preview/download caches on revocation, deletion, or tenant offboarding.

## 7. Retention, archive, deletion, and recovery

### Retention and archive

`D-10` is unresolved. The PRD mentions statutory retention such as 7–8 years as an example, not an approved universal default. Before production, Legal/Product must approve retention by jurisdiction, document class, tenant contract, and legal-hold policy. The database records the policy/version and effective dates for each object.

After an approved inactive period, eligible originals may transition to a lower-cost archive tier if the selected provider supports the required immutability and recovery targets. Archival changes storage class, not bytes, hash, version, or retention deadline. Restores are authorized, logged, integrity-checked, and visible as pending until the original version is readable. Do not set a fixed archival age until access latency and cost requirements are validated.

### Deletion/offboarding

1. Authenticate a tenant owner/admin with required re-authentication; verify export requests, legal holds, statutory retention, and outstanding investigations.
2. Mark tenant/document `deletion_pending`, block new retrieval and new jobs, revoke upload/download capabilities, and write an audit event.
3. Cancel or drain related queues; purge temporary uploads, derivatives, search/cache references, and unprotected exports under their policies.
4. Delete original object versions only when retention and legal-hold rules permit. If object lock prevents deletion, retain a deletion tombstone and schedule deletion at expiry; report the constraint rather than claiming success.
5. Retain the minimum audit/tombstone metadata required to prove the deletion action and prevent a restore from resurrecting an erased document, subject to approved law/retention.
6. Verify object versions, metadata references, tenant namespaces, derivatives, export copies, and credentials; record completion and any retained exceptions.
7. Backup copies age out under the approved encrypted-backup schedule. Live deletion does not imply immediate rewriting of immutable backups.

### Recovery

Database point-in-time recovery and object-store versioning/replication are separate controls and must be coordinated. Restore tests verify document metadata against object version IDs and SHA-256 manifests, then apply deletion tombstones/legal holds before the restored tenant is accessible. Missing or corrupt blobs produce an explicit unavailable/integrity-failure status and alert; never return a success-shaped empty preview.

## 8. Related documents

- [Document Ingestion Workflow](./document-ingestion-workflow.md)
- [Document Security Model](./document-security-model.md)
- [High-Level System Architecture](./high-level-architecture.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [Database Architecture](./database-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
