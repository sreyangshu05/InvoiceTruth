# InvoiceTruth Document Upload Flows

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-021 - DocumentHub Interface Design  
**Status:** Proposed interaction design; runtime limits must be confirmed before release  
**Date:** 2026-12-01

## 1. Entry and destination

The upload flow starts from Documents, a permitted quick action, or a supported capture entry. Keep the active organization/entity and intended document context visible. The server creates an idempotent upload intent; the browser never chooses a storage key or tenant path.

Only document uploads belong here. CSV/OFX and schema-approved XML/JSON may be directed to their specific import flows rather than presented as ordinary invoice images. Show enabled intake channels only.

## 2. Supported inputs and limits

Use the active server-configured allowlist in the UI. The current architecture proposes the following allowlist; validate it against the release before advertising:

| Use | Proposed supported input |
|---|---|
| Financial document/image | PDF 1.4–2.0, JPEG/JPG, PNG, HEIC |
| Structured imports | CSV UTF-8/Windows-1252, OFX, and approved schema-specific XML/JSON through the appropriate import flow |
| Batch transport | ZIP only when the bounded batch feature is enabled; validate every entry independently |

Document Storage Architecture proposes a 25,000,000-byte single-file cap, 250,000,000-byte ZIP container cap, up to 100 files and a 250,000,000-byte expanded-total cap. These values require confirmation before they are displayed as product guarantees; populate limits from approved runtime policy, not hard-coded UI constants.

Unsupported formats include arbitrary DOC/DOCX, XLS/XLSX, TIFF, RTF, SVG, HTML and nested/arbitrary archives unless a reviewed allowlist update is approved. A file extension/MIME hint is not authoritative; the server validates signature and parser result.

## 3. Standard browser upload flow

1. **Open uploader:** Show active organization/entity destination, accepted file types, configured limits, privacy/use note and accessible file picker. Drag-and-drop is an enhancement, not the only control.
2. **Select files:** File picker, multi-select, or camera capture where the current browser/device supports it. Show selected name, type, size and remove/retake option before transfer.
3. **Client preflight:** Provide immediate format/size guidance for user experience. Clearly state the server performs final validation; never mark an input accepted based only on client checks.
4. **Create upload intent:** Server checks identity/session, current membership, `document.upload`, entity scope, quota and allowed type/size; creates an idempotent intent and exact object target.
5. **Transfer:** Upload bytes to private quarantine with per-file progress, pause/resume only when supported, and safe cancellation before completion. Do not expose a staging object as previewable.
6. **Complete and validate:** Server verifies actual size/object version; trusted processing validates format, parses within limits, hashes exact bytes, scans for malware and checks tenant-scoped duplicates. Show these asynchronous steps.
7. **Resolve outcome:** For clean new files, register the immutable original and queue classification/extraction. For blocked, duplicate or invalid input, show the typed per-file result and recovery option.
8. **Continue:** Keep user on results or take them to document detail only after authorization. A successful transfer is not OCR completion or reconciliation.

## 4. Drag-and-drop, file picker and camera

- Drop zone has a persistent “Choose files” button and keyboard access. Announce drag/drop instructions to assistive technology; do not require users to drag.
- Reject unsupported/ineligible items before transfer where possible and explain each file separately. Multi-file batches must not hide a failure because another file succeeded.
- Mobile capture may use device camera/file picker where supported; provide retake, rotate/preview, and a manual file alternative. Capture permission denial offers a file-picker route.
- Avoid uploading on drop immediately. Present destination and selected-file summary with explicit **Upload** confirmation.
- Preserve selection across recoverable connection issues only when safe; clear local content/previews on sign-out or session expiry.

## 5. Per-file progress and results

| Stage | User-visible text | Allowed next step |
|---|---|---|
| Selected | Ready to upload | Remove, retake or upload |
| Intent created | Preparing upload | Continue transfer or cancel safely |
| Transferring | Uploading `x%` / Upload interrupted | Retry/resume same intent if supported; otherwise restart safely with deduplication |
| Staged/checking | Checking file and security | Wait; do not preview/download |
| Password required | Encrypted PDF; password needed before processing | Enter password only through the approved protected flow, or cancel/leave blocked |
| Quarantined | File blocked for security review | Contact authorized support/review path; no preview/download |
| Duplicate | Exact duplicate or similar record needs review | Open existing record only after access recheck; review near-duplicate suggestion |
| Accepted | Original saved; processing queued | Open detail or upload another file |
| Processing | Classifying/extracting | View status; retry only if offered by policy |
| Needs review | Human review required | Open authorized review |
| Failed | Processing/scan/promotion failed | Show safe typed reason and safe retry/status action |

Progress is per file and announced with accessible status text. Aggregate progress is supplementary and never masks a failed or quarantined item.

## 6. Duplicate warning

- **Exact duplicate:** Exact SHA-256 match within the authorized tenant/entity scope blocks reprocessing. Tell the user the current upload was not reprocessed. Link to the existing document only if they have permission to discover it; otherwise use a non-disclosing duplicate state.
- **Near duplicate:** Perceptual/metadata similarity is a review suggestion, not proof. Show the authorized candidate details and offer “Review possible duplicate” or “Continue as a new document” only if policy permits.
- Preserve an auditable intake attempt. Do not silently delete, merge or overwrite a document based on similarity.
- A prior void/rejected duplicate does not necessarily block a legitimate new upload; defer to the server's authoritative result.

## 7. Failed, blocked and canceled uploads

### Typed failure behavior

- **Unsupported/too large/corrupt/MIME mismatch:** Explain the input issue and acceptable format/limit; allow corrected selection.
- **Malware or quarantine:** Explain that the item is blocked; do not preview, download, or send for OCR. Only an authorized review/release process can change it.
- **Scanner unavailable/scan failed:** Fail closed and show “Security check pending/failed”; never say the file is clean.
- **Password-protected PDF:** Preserve encrypted original in private blocked state. If password unlock is supported, request it through a protected one-job flow; never store/log it. Otherwise offer cancel or support.
- **Network interruption:** Query intent/job status before retry. Reuse the same idempotency identity when safe; do not create duplicate versions.
- **OCR/provider failure after clean acceptance:** Keep the durable original available to authorized users; show processing failure separately from upload acceptance and offer supported retry/manual review.
- **Promotion or metadata failure:** Do not show accepted/queued until durable object and metadata state is verified. Provide status refresh/retry that is idempotent.
- **Cancellation:** Before durable completion, cancel the transfer/intent where possible. After original registration, closing the panel only dismisses progress; it does not delete the original or silently cancel the processing record.

### Recovery affordances

- Retry, refresh status, choose corrected file, open document detail, or contact the approved support/review path.
- Preserve error context and safe correlation reference; do not expose storage keys, malware signatures, internal scanner details or stack traces.
- Report each file's outcome separately, including partial batch result if the enabled batch contract permits partial acceptance.

## 8. Accessibility and responsive behavior

- Use a labeled file input, keyboard-operable drop zone/button, clear focus, descriptive remove/retake controls and announced progress/results.
- Never communicate only by progress-bar color or visual motion.
- Maintain ≥44px touch targets where practical; camera-first on mobile but not camera-only.
- Respect reduced motion, narrow width, virtual keyboard and safe-area insets.
- Screen readers receive filename, stage, percent where meaningful, result and next action without repeated noisy announcements.

## 9. Related specifications

- [DocumentHub Design](./documenthub-design.md)
- [Document Viewer Specification](./document-viewer-specification.md)
- [Document Ingestion Workflow](../architecture/document-ingestion-workflow.md)
- [Document Storage Architecture](../architecture/document-storage-architecture.md)
- [Document Security Model](../architecture/document-security-model.md)
- [Document Intelligence Pipeline](../architecture/document-intelligence-pipeline.md)
- [Screen Specifications](./screen-specifications.md)

