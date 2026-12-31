# InvoiceTruth Document Correction Interactions

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-022 - TruthOCR Document Review Interface  
**Status:** Proposed interaction specification  
**Date:** 2026-12-01

## 1. Interaction principles

- Compare before changing: selecting a field reveals its source evidence and the current extraction/version.
- Preserve provenance: edits create append-only human-corrected extraction versions; never alter original bytes or rewrite prior results.
- Keep independent signals separate: field extraction confidence, OCR confidence, validation findings, entity match and reconciliation state are not interchangeable.
- Make every state recoverable: protect drafts from navigation, network errors and optimistic-lock conflicts.
- Be explicit about effect: correcting or resubmitting extraction data is not invoice approval, posting, reconciliation, settlement or proof of delivery.

## 2. Field correction

1. Reviewer selects a field or line-item cell. Focus moves to its editor; the source panel navigates to the mapped page and highlights the region when available.
2. Show raw source text, current normalized candidate, confidence/review state, any finding, and prior human correction if relevant.
3. Reviewer edits, clears, or marks unresolved. Keep the original raw text and unedited values visible; record the local change as a draft.
4. Run immediate syntax/format feedback without claiming that the value is valid against an external registry or legally correct.
5. Before save, summarize changed fields and material warnings; server validation is authoritative.
6. On success, show the new extraction version, changed field summary, reviewer and timestamp. The prior version remains accessible in history.

For missing values, do not claim “not present in source” unless the source was actually reviewed. A manually entered value without a source region is labeled as human-provided and retains the reason/source note required by policy.

## 3. Line-item and tax corrections

- Each line/cell has stable identity, independent provenance and edit state. Keyboard navigation uses a predictable row-major order and does not change focus unexpectedly after save.
- Adding/removing/reordering rows is available only if supported by the schema and review policy. Confirm row deletion; preserve a diff and reason where required.
- If reprocessing changes table segmentation, show an explicit row/cell comparison. Do not attach an old correction to a different row based only on row number or display order.
- Tax component edits preserve source amount/rate/base, corrected amount/rate/base and calculation-policy version separately. Never silently distribute a header-tax discrepancy across lines.
- A calculated arithmetic mismatch is a finding, not permission to change source values.

## 4. Save, submit and retry

### Save draft

Keep the draft clearly marked **Unsaved** and associated with the base extraction version. If drafts are persisted, save only to the authorized review-draft store with an explicit status; otherwise warn that leaving the page discards local changes. Do not imply that a draft is a correction version.

### Save corrections

Submit an idempotent correction command with base extraction version, changed fields, actor context and concurrency token. The server validates current authorization and policy, appends the corrected version and audit event, and returns its authoritative ID/state. If policy requires a reason, collect it before submission. Never optimistically claim persistence before the response is confirmed.

### Save and resubmit

The label and confirmation explain that this saves a new corrected version and reruns the applicable validation/review handoff. Show unresolved/blocking findings and destination state before submit. It does not create another OCR run and does not approve or post a financial record.

### Retry after uncertain response

For a timeout or interrupted response, query the command/result status using its idempotency identity before enabling another submit. Preserve the draft and avoid duplicate correction versions.

## 5. Reprocessing interaction

Reprocessing is a separate action from saving edits:

1. Check capability, current document version/integrity and eligibility.
2. Show the exact source version and the fact that a new extraction attempt/result will be created.
3. Request an explanation/reason only when policy requires it; do not ask for a reason as a substitute for authorization.
4. Warn that existing extraction/correction history is retained and the new result will require comparison/review.
5. Submit an idempotent request; show queued/running/failed/complete state and attempt ID.
6. If the response is uncertain, check job status before retrying.

A reprocess never mutates the source, silently replaces a reviewed version, or applies candidate fields to the financial ledger.

## 6. Unsaved edits, conflicts and recovery

- **Navigation/close:** If the draft changed, offer “Continue editing,” “Save corrections,” or “Discard draft.” Name the exact effect; destructive discard is deliberate.
- **Version conflict:** Preserve local values, show the new server version and changed fields, and offer reload or field-by-field comparison. Never silently overwrite either version.
- **Permission loss:** Stop submission, clear unauthorized data from client state, and return a safe access-denied state.
- **Validation rejection:** Keep draft values and field focus; map server field errors to the correct editor.
- **Preview/location unavailable:** Keep the field editable if permitted, state that evidence navigation is unavailable, and do not invent a highlight.
- **Partial service outage:** Separate source preview, extraction data, history and correction-save states. Do not show stale data as current or a failed save as successful.
- **Browser/session expiration:** Preserve only according to approved secure draft policy; reauthenticate and reauthorize before showing or submitting sensitive values.

## 7. Review history and comparison

The history panel is read-only and ordered by event time. For each extraction/review version, show safe attempt reference, source version, model/schema/profile reference as permitted, state, actor (for human changes), timestamp, reason when applicable, and field-level diff. Display old and new values only where the viewer has field access. Indicate whether a value was machine-extracted, normalized, human-corrected, or subsequently superseded.

Never edit a historical version in place. A correction to a prior value always branches from the current authorized base with concurrency checks; it does not erase the intervening audit trail.

## 8. Related specifications

- [TruthOCR Review Workspace](./truthocr-review-workspace.md)
- [OCR Field Components](./ocr-field-components.md)
- [Document Viewer Specification](./document-viewer-specification.md)
- [Document Extraction Schema](../architecture/extraction-schema.md)
- [Document Intelligence Pipeline](../architecture/document-intelligence-pipeline.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
