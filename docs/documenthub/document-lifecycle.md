# DocumentHub Document Lifecycle Model

**Prompt:** P06-002 — Document Lifecycle, Status Model & Business Rules  
**Phase:** 06 — Document Ingestion & Management Foundation  
**Status:** Lifecycle utilities exist; lifecycle and retention semantics remain proposed  
**Date:** 2026-12-03  
**Approver:** Product Owner / Principal Software Architect / Database Architect

## 1. Purpose and Scope

This document defines the complete document lifecycle model for DocumentHub. It establishes:

- Document lifecycle states and their meanings
- Upload lifecycle states (storage-focused)
- Processing lifecycle states (OCR/classification-focused, separate from storage)
- Document review states
- Archival and deletion behavior
- Restoration behavior
- Version lifecycle
- Valid and invalid state transitions
- State transition ownership
- Lifecycle audit requirements
- Document status terminology

**Critical principle:** Document storage status, OCR status, classification status, and reconciliation status are **separate concerns**. They must not be collapsed into a single misleading status. A document can be successfully stored but awaiting OCR, classified but not reviewed, linked to an invoice, or used as reconciliation evidence — these are independent facts.

### Current runtime gate

The document model has a separate `security_scan_status` which defaults to `quarantined`. No approved scanner is configured, so the API does not mark content clean. Preview and download remain unavailable until a trusted scan workflow exists. Upload means private bytes and metadata were received; it does not mean safe evidence or processing completion.

## 2. Document Lifecycle Statuses

The `lifecycle_status` field on the `documents` table represents the overall document lifecycle state. It is a single server-managed field that reflects the document's position in the overall lifecycle.

| Status | Meaning | Can be read? | Can be written? | Can be deleted? |
|---|---|---|---|---|
| `pending_upload` | Upload initiated, bytes not yet stored | No | Yes (uploader only) | No |
| `uploading` | Bytes being transferred to storage | No | Yes (system only) | No |
| `uploaded` | Bytes stored, metadata recorded, not yet processed | Yes | No (system only) | Yes (with `document.manage`) |
| `upload_failed` | Storage failed; metadata may be partial | Yes | Yes (uploader/system, for retry) | Yes (with `document.manage`) |
| `processing` | Document intelligence (OCR/classification) in progress | Yes | No (system only) | Yes (with `document.manage`) |
| `processing_failed` | Intelligence failed; document still stored and usable | Yes | Yes (system/user, for retry or manual override) | Yes (with `document.manage`) |
| `ready` | Document available for business workflows | Yes | No (system only) | Yes (with `document.manage`) |
| `archived` | Document preserved but inactive; not in default query results | Yes (with explicit request) | No (system only) | Yes (with `document.manage`) |
| `deleted` | Soft-deleted; preserved for audit; excluded from default queries | No | No | No |

### Status Terminology

| Term | Definition |
|---|---|
| **Stored** | The original file bytes exist in object storage and are retrievable. Applies to `uploaded`, `processing`, `processing_failed`, `ready`, `archived`. |
| **Processed** | Document intelligence (OCR/classification) has completed successfully. Applies to `ready`. |
| **Available** | The document can be used in business workflows (matching, reconciliation, approval). Applies to `ready`. |
| **Archived** | The document is preserved for compliance/audit but removed from active workflows. Applies to `archived`. |
| **Soft-deleted** | The document record and bytes are preserved but marked as deleted. Applies to `deleted`. |

## 3. Upload Lifecycle States

Upload lifecycle states track the storage operation specifically. They are a subset of the overall lifecycle focused on getting bytes into object storage.

| State | Entry Condition | Exit Condition | Next States |
|---|---|---|---|
| `pending_upload` | Document record created; upload not yet started | Upload initiated | `uploading`, `upload_failed` |
| `uploading` | Upload request accepted; stream to storage in progress | Storage write complete or failed | `uploaded`, `upload_failed` |
| `uploaded` | Bytes durably stored in object storage; checksum verified | Processing started or document marked ready | `processing`, `ready` |
| `upload_failed` | Storage write failed at any point | Retry initiated or document abandoned | `uploading`, `ready` (manual override) |

### Upload Rules

- A document in `pending_upload` or `uploading` state is **not** readable by business users.
- A document in `upload_failed` state retains its metadata record but has no retrievable bytes.
- Retrying an upload from `upload_failed` generates a new storage key; the failed attempt's partial object (if any) is cleaned up.
- Upload retries are audited as separate lifecycle transitions.

## 4. Processing Lifecycle States

Processing lifecycle states track document intelligence (OCR, classification, entity resolution) **separately** from storage status. A document can be stored (`uploaded`) but not yet processed (`processing`), or processed (`ready`) after a failed attempt (`processing_failed` with manual override).

| State | Meaning | Can proceed to business use? |
|---|---|---|
| `pending` | Processing not yet started | No (awaiting `processing`) |
| `processing` | OCR/classification/entity resolution in progress | No |
| `completed` | Processing completed successfully | Yes (if `lifecycle_status` is also `ready`) |
| `failed` | Processing failed; document still usable without intelligence | Yes (with `document.manage`, manual override) |

### Processing Status vs Lifecycle Status

The `lifecycle_status` and `processing_status` are **independent fields**:

| `lifecycle_status` | `processing_status` | Interpretation |
|---|---|---|
| `uploaded` | `pending` | Document stored, OCR not yet started |
| `uploaded` | `completed` | Document stored and processed, ready for use |
| `processing` | `processing` | Upload complete, OCR in progress |
| `processing_failed` | `failed` | Upload complete, OCR failed; document usable without OCR |
| `ready` | `completed` | Fully processed and available |
| `ready` | `failed` | Available for business use despite processing failure (manual override) |

## 5. Document Review States

Document review states describe the human review workflow that may follow processing. They are tracked separately from lifecycle and processing status.

| Review State | Meaning | Used By |
|---|---|---|
| `unreviewed` | No human review has occurred | All documents by default |
| `in_review` | A user is actively reviewing the document | Bookkeeper, accountant, finance manager |
| `reviewed` | Human review completed; findings recorded | Business users with review permission |
| `review_required` | Processing or business rules flag the document for review | System (based on low OCR confidence, variance detection, etc.) |

Review state does not block document availability in `ready` status; it is an advisory workflow signal.

## 6. Archival Behavior

Archival moves a document from active workflows to long-term preservation.

| Aspect | Behavior |
|---|---|
| Trigger | User with `document.manage` permission initiates archive |
| Precondition | Document must be in `ready` status |
| Effect | `lifecycle_status` changes to `archived`; document excluded from default library queries |
| Retrieval | Archived documents remain retrievable by explicit request with `document.manage` permission |
| Reversibility | Archival is **not** reversible through self-service; restoration requires explicit administrative action |
| Audit | Archive transition is audited with actor, reason, and timestamp |

## 7. Deletion Behavior

Deletion in DocumentHub is **soft deletion** — original bytes and metadata are preserved.

| Aspect | Behavior |
|---|---|
| Trigger | User with `document.manage` permission initiates deletion |
| Precondition | Document must be in `ready` or `archived` status |
| Effect | `lifecycle_status` changes to `deleted`; `deleted_at` timestamp set; `is_deleted` flag set |
| Retrieval | Soft-deleted documents are excluded from default queries; administrative queries may include them with explicit authorization |
| Reversibility | Soft deletion is **not** reversible through self-service; restoration requires explicit administrative action |
| Permanent deletion | Permanent deletion of bytes and metadata is **not** supported in V1 without explicit retention and deletion policy approval |

## 8. Restoration Behavior

Restoration brings a soft-deleted or archived document back to active use.

| Aspect | Behavior |
|---|---|
| Trigger | User with `document.manage` permission initiates restoration |
| Precondition | Document must be in `deleted` or `archived` status |
| Effect | `lifecycle_status` changes to `ready`; `deleted_at` cleared; `is_deleted` set to FALSE |
| Authorization | Requires `document.manage` permission on the organization |
| Audit | Restoration is audited with actor, reason, previous status, and new status |

## 9. Version Lifecycle

Version management applies to documents that are replaced or corrected.

| Aspect | Behavior |
|---|---|
| Version 1 | The original upload; never mutated or overwritten |
| New version | Created when a corrected replacement file is uploaded; receives a new storage key |
| Version metadata | Version number, storage key, checksum, uploader, timestamp, reason for change |
| Original preservation | Version 1 (original bytes) is **never** mutated or deleted |
| Access | Users may view any version; current version is the default in listings |
| Relationship | All versions share the same document ID; version is a sub-entity of the document |

## 10. Valid State Transitions

The following state transition matrix defines all permitted transitions for `lifecycle_status`.

| From → To | Allowed? | Trigger | Actor |
|---|---|---|---|
| `pending_upload` → `uploading` | ✅ | Upload started | System |
| `pending_upload` → `upload_failed` | ✅ | Upload failed before start | System |
| `uploading` → `uploaded` | ✅ | Upload completed successfully | System |
| `uploading` → `upload_failed` | ✅ | Upload failed during transfer | System |
| `upload_failed` → `uploading` | ✅ | Retry upload | User or system |
| `uploaded` → `processing` | ✅ | Document intelligence started | System or user |
| `uploaded` → `ready` | ✅ | Document marked ready without processing | System or user |
| `processing` → `ready` | ✅ | Processing completed successfully | System |
| `processing` → `processing_failed` | ✅ | Processing failed | System |
| `processing_failed` → `processing` | ✅ | Retry processing | User or system |
| `processing_failed` → `ready` | ✅ | Manual override (document usable without OCR) | User with `document.manage` |
| `ready` → `archived` | ✅ | Document archived | User with `document.manage` |
| `ready` → `deleted` | ✅ | Document soft-deleted | User with `document.manage` |
| `archived` → `deleted` | ✅ | Archived document soft-deleted | User with `document.manage` |

### Version Lifecycle Transitions (within a document)

| From → To | Allowed? | Trigger | Actor |
|---|---|---|---|
| v1 (original) → v2 (replacement) | ✅ | Corrected replacement uploaded | User with `document.upload` |
| vN → v(N+1) | ✅ | Further corrected replacement uploaded | User with `document.upload` |

## 11. Invalid State Transitions

The following transitions are **explicitly prohibited**. Any attempt must be rejected with a safe error.

| From → To | Reason |
|---|---|
| `deleted` → *any* | Soft-deleted documents cannot transition to any other state |
| `archived` → `uploading` | Archived documents cannot be re-uploaded (use versioning instead) |
| `archived` → `uploaded` | Same as above |
| `processing_failed` → `uploaded` | Cannot regress to an earlier storage state |
| `ready` → `uploading` | Ready documents cannot be re-uploaded without versioning |
| `ready` → `pending_upload` | Cannot regress to pre-upload state |
| `pending_upload` → `ready` | Cannot skip upload and processing |
| `pending_upload` → `processing` | Cannot process without successful upload |
| `upload_failed` → `ready` | Cannot mark as ready without successful storage |
| `deleted` → `archived` | Cannot un-delete through archival path |

## 12. State Transition Ownership

Each transition has a defined owner who is authorized to initiate it.

| Transition | Owner | Required Permission |
|---|---|---|
| `pending_upload` → `uploading` | System | None (system-triggered) |
| `pending_upload` → `upload_failed` | System | None (system-triggered) |
| `uploading` → `uploaded` | System | None (system-triggered) |
| `uploading` → `upload_failed` | System | None (system-triggered) |
| `upload_failed` → `uploading` | User or system | `document.upload` |
| `uploaded` → `processing` | System or user | `document.upload` or `document.manage` |
| `uploaded` → `ready` | System or user | `document.upload` or `document.manage` |
| `processing` → `ready` | System | None (system-triggered) |
| `processing` → `processing_failed` | System | None (system-triggered) |
| `processing_failed` → `processing` | User or system | `document.manage` |
| `processing_failed` → `ready` | User | `document.manage` |
| `ready` → `archived` | User | `document.manage` |
| `ready` → `deleted` | User | `document.manage` |
| `archived` → `deleted` | User | `document.manage` |

**Never silently grant administrative privileges.** All role-based transitions require explicit capability checks.

## 13. Lifecycle Audit Requirements

Every state transition must be audited. Audit records are append-only and never contain credentials or document contents.

| Audit Field | Description |
|---|---|
| `event_type` | `document.lifecycle.transitioned` |
| `actor_user_id` | User who initiated the transition |
| `subject_document_id` | Document being transitioned |
| `organization_id` | Tenant context |
| `previous_status` | Status before transition |
| `new_status` | Status after transition |
| `reason_code` | Safe code explaining the transition (e.g., `upload_completed`, `processing_failed`, `manual_override`, `archived_by_admin`) |
| `correlation_id` | Request trace identifier |
| `occurred_at` | Timestamp |
| `reason` | Human-readable reason (optional, no PII or document content) |

### Audit Events for Lifecycle

| Event Type | When Emitted |
|---|---|
| `document.lifecycle.transitioned` | Every status change |
| `document.version.created` | New version uploaded |
| `document.archive.initiated` | Archive started |
| `document.delete.initiated` | Soft deletion started |
| `document.restore.initiated` | Restoration started |

## 14. Business Rules

| Rule | Description |
|---|---|
| R1 | A document must be `uploaded` before it can be `processing` or `ready` |
| R2 | A document in `upload_failed` state has no retrievable bytes |
| R3 | A document in `processing_failed` state retains its stored bytes and is usable |
| R4 | `ready` status means the document is available for business workflows, regardless of processing status |
| `processing_status` is independent of `lifecycle_status`; a document can be `ready` with `processing_status = failed` |
| R5 | Original file bytes (version 1) are never mutated or overwritten |
| R6 | Soft-deleted documents (`deleted`) are excluded from default queries |
| R7 | Archived documents (`archived`) are excluded from default queries but retrievable by explicit request |
| R8 | All transitions are audited; audit records are append-only |
| R9 | Cross-tenant document access is denied at the repository level |
| R10 | Transition ownership is enforced; callers cannot self-assign privileged transitions |

## 15. Implementation Notes for Repository Layer

The document repository must:

- Filter `is_deleted = FALSE` by default (soft-deleted documents excluded)
- Filter `lifecycle_status != 'deleted'` by default
- Provide methods to include deleted/archived documents with explicit administrative authorization
- Validate state transitions before applying them
- Append an audit event in the same transaction as the status change
- Never allow direct SQL updates to `lifecycle_status` bypassing the transition validator

## 16. Related Documents

- [DocumentHub Architecture](./documenthub-architecture.md)
- [DocumentHub Implementation Audit](./documenthub-implementation-audit.md)
- [DocumentHub Dependencies](./documenthub-dependencies.md)
- [Document Data Model (P06-003)](./document-data-model.md)
- [Identity Architecture (P04-001)](../identity/identity-architecture.md)
- [Identity Decision Register (P04-001)](../identity/identity-decision-register.md)
