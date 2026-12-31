# InvoiceTruth DocumentHub Design

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-021 - DocumentHub Interface Design  
**Status:** Proposed interface; lifecycle, retention and search decisions remain subject to approval  
**Date:** 2026-12-01

## 1. Purpose and terminology

DocumentHub is the Documents workspace for finding, uploading and inspecting immutable source evidence and its processing history. It is not a separate product, accounting ledger, payment service or proof that an invoice was paid or goods physically received.

The interface presents source files and derived metadata/extractions separately. Every route, search result, preview, download, field and action is filtered by current tenant/entity scope and server-resolved capability. A filename, document ID, search term or URL is not authorization.

## 2. Information architecture

```text
Documents
├── Overview / inbox
├── Document list and search
├── Upload
├── Document detail
│   ├── Preview
│   ├── Metadata
│   ├── Processing status
│   ├── Version/history
│   └── Linked evidence and domain records
├── Duplicate review / warning
├── Failed or blocked processing
└── Archive view (conditional on approved lifecycle implementation)
```

Use the existing route proposals:

- `/t/:tenantSlug/documents`
- `/t/:tenantSlug/documents/upload`
- `/t/:tenantSlug/documents/:documentId`
- `/t/:tenantSlug/documents/:documentId/review`

Preview, metadata and history are sections/tabs/drawers of document detail, not redundant top-level routes. Duplicate and failure states retain the document/intake context. Archive is not a promised V1 route until the retention lifecycle is approved and implemented.

## 3. Documents overview and list

### Overview

The Documents landing view prioritizes:

1. A clear Upload action, only for users with `document.upload`.
2. Processing/review queues and safely scoped counts.
3. Recently added records with status and event time.
4. Search and common filters.
5. Intake guidance for currently enabled channels only.

Do not show a “processed successfully” total that combines queued, quarantined, failed and reviewed states. Distinguish zero records from data unavailable and from a filtered empty result.

### Document list

Use a responsive table/list with stable document ID and safe columns:

- Document/source name or safe internal reference.
- Document type/classification state.
- Supplier or related record only if authorized and available.
- Upload/source channel and uploader only when permitted.
- Uploaded/received date with date semantics visible.
- Processing/review state and last update.
- Optional safe reason indicator for failure/duplicate/review.

Sort by an explicitly named field (uploaded date, status, supplier/reference when allowed). Filters include processing state, document type, date field/range and permitted supplier/source fields. Persist non-sensitive filters on navigation; do not place sensitive filenames, bank references or extracted values in query strings.

### Bulk selection

- Selection is opt-in with row checkboxes and an accessible select-all for the current page/result scope.
- Announce selection count and scope; partial-page selection must not imply all matching records are selected.
- Offer only explicitly authorized supported batch actions. No bulk delete, payment action, approval, archive or reprocessing is enabled by default.
- If an authorized export workflow is available, show its scope and permission checks before job creation. Recheck all selected resources server-side.

## 4. Search and filtering

- Search only within records and fields the user is authorized to discover; apply tenant/entity and field rules before ranking, counts, facets, snippets and links.
- Make the current query, filters, date basis and sort visible and clearable.
- Distinguish “No documents match these filters” from “No documents are available in your scope,” and from search failure.
- Do not imply full PDF OCR-text search. Open question OQ-04 leaves full-text OCR indexing versus extracted-field-only search unresolved; expose only confirmed indexed fields and identify the search scope.
- Search terms and document content must not be sent to marketing analytics or exposed in operational logs.
- Search results are reauthorized at navigation time. Revoked resources disappear or resolve to a safe unavailable state without confirming protected existence.

## 5. Document status language

Use separate, human-readable status text for intake, security, processing and review:

| State family | Example label | Meaning |
|---|---|---|
| Transfer | Uploading / Upload interrupted | Bytes are being transferred; this is not accepted evidence yet |
| Validation/security | Checking file / Quarantined / Blocked | Signature, parser or malware checks are pending or blocked; no preview/OCR/download before clean release |
| Duplicate | Exact duplicate / Similar document to review | Exact same-scope hash blocks reprocessing; similarity is a review suggestion, not proof |
| Accepted | Uploaded; processing queued | Original is durable; classification/extraction may still be pending |
| Processing | Processing / Needs classification / Needs review | Asynchronous work or human action remains |
| Failed | Processing failed / Scan unavailable / Password required | Original may remain available only if it was clean and durably accepted; show the precise safe next action |
| Complete | Processing complete / Review complete | State exactly which operation completed; not proof of reconciliation, approval, delivery or settlement |

Never use one generic green “verified” badge for upload, OCR, document relationship, approval and payment settlement.

## 6. Document preview and detail

- Render only clean, integrity-verified files using a constrained preview derivative. Prefer rasterized PDF pages and safe image derivatives; do not render active content, HTML, SVG or embedded files.
- Keep original bytes immutable. A corrected extraction creates a new attributed/versioned result; it never overwrites the original.
- Detail shows a safe document identity, current status, source/creation context, metadata, extraction versions and links to related PO/invoice/delivery/payment evidence that the viewer can access.
- Source facts, normalized metadata and user corrections are visually distinct and versioned.
- Preview loading, unavailable source, renderer failure and page-specific errors are distinct; never substitute a blank/success-shaped preview.
- Narrow layouts switch between preview and metadata panes while preserving page/field context. Keyboard zoom/page controls are available.

See [Document Viewer Specification](./document-viewer-specification.md) for preview, metadata, history and download rules.

## 7. Archive and lifecycle boundary

“Archive” in this UI means an authorized view of records whose storage class/lifecycle state is archived, if that concept is enabled. It does not mean deletion, concealment from audit or permission to change retention.

Retention duration and archive timing remain unresolved. Until approved:

- Do not show a manual “Archive” or “Delete permanently” control.
- Do not imply that archived records are erased or immediately retrievable.
- If archive is implemented, display archived/restoring/restored status, last known version/hash and restoration delay/status.
- Require fresh authorization and audit restore/access transitions. Legal holds and retention locks cannot be bypassed by UI.

## 8. Roles and permissions

- Upload: `document.upload`, tenant/entity, quotas, format and channel policy.
- Read/preview/search: `document.read` plus resource, field and scope checks.
- Metadata edits, classification, extraction correction and reprocessing have separate capabilities; no implicit permission from upload.
- Download: recheck permission for the exact immutable version at request time.
- Receiver: only assigned/capture-scoped content and permitted fields; no supplier rates, unit prices, invoice totals or bank data.
- Auditor: separate read-only grant scope; download only if explicitly granted, current and unexpired.
- Revocation clears cached rows/previews and blocks fresh URLs. Menu visibility is not the security boundary.

## 9. Responsive and accessibility behavior

- Desktop: list/table with filters and optional side-by-side detail preview.
- Tablet: collapsible filter panel and two-pane layout only when both remain readable.
- Mobile: prominent authorized camera/file picker, list cards, stepwise preview/metadata and visible per-file status; no critical control is drag-only.
- Use persistent labels, status text, keyboard-operable selection, focus visibility, semantic table/list structure and screen-reader announcements for upload/processing updates.
- Support zoom, mobile safe-area/keyboard, reduced motion and readable long filenames/statuses. Do not rely on color alone.

## 10. Related specifications

- [Document Upload Flows](./document-upload-flows.md)
- [Document Viewer Specification](./document-viewer-specification.md)
- [Screen Inventory](./screen-inventory.md)
- [Document Ingestion Workflow](../architecture/document-ingestion-workflow.md)
- [Document Storage Architecture](../architecture/document-storage-architecture.md)
- [Document Security Model](../architecture/document-security-model.md)
- [Document Intelligence Pipeline](../architecture/document-intelligence-pipeline.md)
- [Open Product Decisions](../InvoiceTruth_Open_Decisions.md)

