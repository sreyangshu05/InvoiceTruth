# Document State Transitions

**Prompt:** P06-002 — Document Lifecycle, Status Model & Business Rules  
**Phase:** 06 — Document Ingestion & Management Foundation  
**Status:** Proposed for approval  
**Date:** 2026-12-03  
**Approver:** Product Owner / Principal Software Architect / Database Architect

## 1. Purpose

This document defines the complete state transition matrix for the DocumentHub `lifecycle_status` field. It specifies:

- All valid state transitions and their triggers
- All invalid state transitions and the reasons they are rejected
- State transition ownership and required permissions
- Processing status transitions (separate from lifecycle status)
- Review state transitions (separate from lifecycle status)

## 2. Document Lifecycle Status Transition Matrix

### States

| Status | Description |
|---|---|
| `pending_upload` | Upload initiated, bytes not yet stored |
| `uploading` | Bytes being transferred to storage |
| `uploaded` | Bytes stored, metadata recorded, not yet processed |
| `upload_failed` | Storage failed; metadata may be partial |
| `processing` | Document intelligence (OCR/classification) in progress |
| `processing_failed` | Intelligence failed; document still stored and usable |
| `ready` | Document available for business workflows |
| `archived` | Document preserved but inactive |
| `deleted` | Soft-deleted; preserved for audit |

### Valid Transition Matrix

```
                    TO
              p_u   upl   upl   u_f   proc  p_f   ready arch  del
FROM
pending_upload  -     Y     -     Y     -     -     -     -     -
uploading       -     -     Y     Y     -     -     -     -     -
uploaded        -     -     -     -     Y     -     Y     -     -
upload_failed   -     Y     -     -     -     -     -     -     -
processing      -     -     -     -     -     Y     Y     -     -
processing_failed -    -     -     -     Y     -     Y     -     -
ready           -     -     -     -     -     -     -     Y     Y    
archived        -     -     -     -     -     -     -     -     Y    
deleted         -     -     -     -     -     -     -     -     -    

Key: Y = valid transition, - = invalid transition
```

### Transition Details

| From → To | Trigger | Actor | Precondition | Postcondition |
|---|---|---|---|---|
| `pending_upload` → `uploading` | Upload started | System | Document record exists with `pending_upload` | `lifecycle_status = 'uploading'` |
| `pending_upload` → `upload_failed` | Upload failed before bytes transferred | System | Document record exists with `pending_upload` | `lifecycle_status = 'upload_failed'` |
| `uploading` → `uploaded` | Upload completed successfully | System | Bytes durably stored; checksum verified | `lifecycle_status = 'uploaded'` |
| `uploading` → `upload_failed` | Upload failed during transfer | System | Bytes partially or not stored | `lifecycle_status = 'upload_failed'` |
| `upload_failed` → `uploading` | Retry upload | User or system | Document in `upload_failed`; actor has `document.upload` | `lifecycle_status = 'uploading'`; new storage key generated |
| `uploaded` → `processing` | Document intelligence started | System or user | Document in `uploaded`; actor has `document.upload` or `document.manage` | `lifecycle_status = 'processing'`; `processing_status = 'processing'` |
| `uploaded` → `ready` | Document marked ready without processing | System or user | Document in `uploaded`; actor has `document.upload` or `document.manage` | `lifecycle_status = 'ready'` |
| `processing` → `ready` | Processing completed successfully | System | Document in `processing`; OCR/classification complete | `lifecycle_status = 'ready'`; `processing_status = 'completed'` |
| `processing` → `processing_failed` | Processing failed | System | Document in `processing`; OCR/classification failed | `lifecycle_status = 'processing_failed'`; `processing_status = 'failed'` |
| `processing_failed` → `processing` | Retry processing | User or system | Document in `processing_failed`; actor has `document.manage` | `lifecycle_status = 'processing'`; `processing_status = 'processing'` |
| `processing_failed` → `ready` | Manual override | User | Document in `processing_failed`; actor has `document.manage` | `lifecycle_status = 'ready'`; document usable without OCR |
| `ready` → `archived` | Document archived | User | Document in `ready`; actor has `document.manage` | `lifecycle_status = 'archived'` |
| `ready` → `deleted` | Document soft-deleted | User | Document in `ready`; actor has `document.manage` | `lifecycle_status = 'deleted'`; `is_deleted = TRUE`; `deleted_at = now()` |
| `archived` → `deleted` | Archived document soft-deleted | User | Document in `archived`; actor has `document.manage` | `lifecycle_status = 'deleted'`; `is_deleted = TRUE`; `deleted_at = now()` |

## 3. Invalid State Transitions

| From → To | Reason | Error Code |
|---|---|---|
| `deleted` → *any* | Soft-deleted documents cannot transition to any other state | `document_transition_not_allowed` |
| `archived` → `uploading` | Archived documents cannot be re-uploaded; use versioning instead | `document_transition_not_allowed` |
| `archived` → `uploaded` | Same as above | `document_transition_not_allowed` |
| `processing_failed` → `uploaded` | Cannot regress to an earlier storage state | `document_transition_not_allowed` |
| `ready` → `uploading` | Ready documents cannot be re-uploaded without versioning | `document_transition_not_allowed` |
| `ready` → `pending_upload` | Cannot regress to pre-upload state | `document_transition_not_allowed` |
| `pending_upload` → `ready` | Cannot skip upload and processing | `document_transition_not_allowed` |
| `pending_upload` → `processing` | Cannot process without successful upload | `document_transition_not_allowed` |
| `upload_failed` → `ready` | Cannot mark as ready without successful storage | `document_transition_not_allowed` |
| `deleted` → `archived` | Cannot un-delete through archival path | `document_transition_not_allowed` |

## 4. Processing Status Transitions (Separate from Lifecycle Status)

Processing status tracks document intelligence (OCR/classification) independently of storage lifecycle.

| Status | Meaning |
|---|---|
| `pending` | Processing not yet started |
| `processing` | OCR/classification/entity resolution in progress |
| `completed` | Processing completed successfully |
| `failed` | Processing failed; document still usable |

### Valid Processing Transitions

| From → To | Allowed? | Trigger | Actor |
|---|---|---|---|
| `pending` → `processing` | ✅ | OCR/classification started | System |
| `processing` → `completed` | ✅ | Processing completed successfully | System |
| `processing` → `failed` | ✅ | Processing failed | System |
| `failed` → `processing` | ✅ | Retry processing | User or system |

### Invalid Processing Transitions

| From → To | Reason |
|---|---|
| `completed` → `processing` | Cannot reprocess without new document version |
| `failed` → `completed` | Cannot skip processing |
| `pending` → `completed` | Cannot skip processing |
| `completed` → `failed` | Cannot retroactively fail completed processing |

## 5. Review State Transitions (Separate from Lifecycle Status)

Review state tracks human review workflow independently.

| State | Meaning |
|---|---|
| `unreviewed` | No human review has occurred |
| `in_review` | A user is actively reviewing the document |
| `reviewed` | Human review completed; findings recorded |
| `review_required` | Processing or business rules flag the document for review |

### Valid Review Transitions

| From → To | Allowed? | Trigger | Actor |
|---|---|---|---|
| `unreviewed` → `in_review` | ✅ | Review started | User with review permission |
| `unreviewed` → `review_required` | ✅ | System flags for review | System |
| `in_review` → `reviewed` | ✅ | Review completed | User with review permission |
| `in_review` → `unreviewed` | ✅ | Review abandoned | User with review permission |
| `review_required` → `in_review` | ✅ | Review started on flagged document | User with review permission |
| `review_required` → `reviewed` | ✅ | Review completed without separate in_review | User with review permission |
| `reviewed` → `unreviewed` | ✅ | Review reopened | User with review permission |

## 6. Version Lifecycle Transitions

| From → To | Allowed? | Trigger | Actor |
|---|---|---|---|
| v1 (original) → v2 (replacement) | ✅ | Corrected replacement uploaded | User with `document.upload` |
| vN → v(N+1) | ✅ | Further corrected replacement uploaded | User with `document.upload` |

### Version Rules

- Each version has its own storage key and checksum
- All versions share the same document ID and `lifecycle_status`
- Version 1 (original) is never mutated or deleted
- New versions do not change the document's `lifecycle_status`

## 7. State Transition Validation Rules

### Rule L1: Status Existence
A document must exist in the `documents` table before any transition can be applied.

### Rule L2: Status Validity
The target status must be one of the defined lifecycle statuses.

### Rule L3: Transition Validity
The transition from current status to target status must be in the valid transition matrix.

### Rule L4: Authorization
The actor must hold the required permission for the transition (see Section 5).

### Rule L5: No Self-Assigned Privileges
A user cannot transition a document to a state requiring privileges they do not hold.

### Rule L6: Audit Append
Every successful transition must append an `IdentityAuditEvent` with event type `document.lifecycle.transitioned` in the same transaction.

### Rule L7: No Concurrent Transitions
Only one transition can be applied to a document at a time; concurrent transitions to the same document must be serialized.

## 8. State Transition Ownership Matrix

| Transition | Owner | Required Permission | Can Be System-Triggered? |
|---|---|---|---|
| `pending_upload` → `uploading` | System | None | Yes |
| `pending_upload` → `upload_failed` | System | None | Yes |
| `uploading` → `uploaded` | System | None | Yes |
| `uploading` → `upload_failed` | System | None | Yes |
| `upload_failed` → `uploading` | User or system | `document.upload` | Yes (retry) |
| `uploaded` → `processing` | System or user | `document.upload` or `document.manage` | Yes |
| `uploaded` → `ready` | System or user | `document.upload` or `document.manage` | Yes |
| `processing` → `ready` | System | None | Yes |
| `processing` → `processing_failed` | System | None | Yes |
| `processing_failed` → `processing` | User or system | `document.manage` | Yes (retry) |
| `processing_failed` → `ready` | User | `document.manage` | No |
| `ready` → `archived` | User | `document.manage` | No |
| `ready` → `deleted` | User | `document.manage` | No |
| `archived` → `deleted` | User | `document.manage` | No |

## 9. Implementation Pseudocode

```python
# Conceptual validation function (implemented in backend/src/invoicetruth/document/lifecycle.py)

VALID_TRANSITIONS = {
    "pending_upload": {"uploading", "upload_failed"},
    "uploading": {"uploaded", "upload_failed"},
    "upload_failed": {"uploading"},
    "uploaded": {"processing", "ready"},
    "processing": {"ready", "processing_failed"},
    "processing_failed": {"processing", "ready"},
    "ready": {"archived", "deleted"},
    "archived": {"deleted"},
    "deleted": set(),  # No valid transitions from deleted
}

TRANSITION_OWNERSHIP = {
    ("pending_upload", "uploading"): None,           # system
    ("pending_upload", "upload_failed"): None,        # system
    ("uploading", "uploaded"): None,                  # system
    ("uploading", "upload_failed"): None,             # system
    ("upload_failed", "uploading"): "document.upload",
    ("uploaded", "processing"): "document.upload",
    ("uploaded", "ready"): "document.upload",
    ("processing", "ready"): None,                    # system
    ("processing", "processing_failed"): None,        # system
    ("processing_failed", "processing"): "document.manage",
    ("processing_failed", "ready"): "document.manage",
    ("ready", "archived"): "document.manage",
    ("ready", "deleted"): "document.manage",
    ("archived", "deleted"): "document.manage",
}

def validate_transition(current_status: str, target_status: str, actor_permissions: set[str]) -> None:
    """Validate that a lifecycle status transition is allowed."""
    if current_status not in VALID_TRANSITIONS:
        raise DocumentLifecycleError(f"Invalid current status: {current_status}")
    
    if target_status not in VALID_TRANSITIONS[current_status]:
        raise DocumentLifecycleError(
            f"Transition from {current_status} to {target_status} is not allowed"
        )
    
    required_permission = TRANSITION_OWNERSHIP[(current_status, target_status)]
    if required_permission is not None and required_permission not in actor_permissions:
        raise DocumentLifecycleError(
            f"Insufficient permission: {required_permission} required"
        )
```

## 10. Related Documents

- [DocumentHub Architecture](./documenthub-architecture.md)
- [DocumentHub Implementation Audit](./documenthub-implementation-audit.md)
- [DocumentHub Dependencies](./documenthub-dependencies.md)
- [Document Lifecycle Model](./document-lifecycle.md)
- [Identity Architecture (P04-001)](../identity/identity-architecture.md)
- [Identity Decision Register (P04-001)](../identity/identity-decision-register.md)
