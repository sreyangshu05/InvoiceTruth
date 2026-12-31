# InvoiceTruth Document Viewer Specification

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-021 - DocumentHub Interface Design  
**Status:** Proposed viewer and lifecycle specification; retention/search policies remain open  
**Date:** 2026-12-01

## 1. Viewer layout

Document detail uses one record header and a flexible workspace:

```text
┌─────────────────────────────────────────────────────────────────────┐
│ Back to Documents | Safe document reference | Current status        │
│ Type / supplier (if authorized) | uploaded date | permitted actions │
├─────────────────────────────────┬───────────────────────────────────┤
│ Safe preview                    │ Details | History | Related       │
│ page controls / zoom / download │ Metadata / extraction / versions  │
└─────────────────────────────────┴───────────────────────────────────┘
```

On narrow screens, switch between Preview and Details/History sections while preserving the selected page and context. Do not put secret signed URLs, raw object keys, full bank references or sensitive extracted data into the route.

## 2. Preview behavior

- Render only clean, integrity-verified file versions using a sandboxed renderer. Rasterize PDF pages and serve safe image derivatives; never inline active content, HTML, SVG or embedded files.
- Keep original bytes immutable. A preview is a derivative and never replaces or edits source evidence.
- Provide page navigation, zoom, fit-to-width, rotation only for the viewer, and clear current page/total when available. Viewer-only rotation does not alter source bytes.
- Display loading separately for preview and metadata. Page conversion failure, missing source, quarantine, integrity mismatch and unsupported renderer are distinct states.
- For malware-positive/quarantined, scan-unknown, corrupt or integrity-failed content, do not provide preview or download. Show safe status and authorized recovery path.
- Encrypted PDF is blocked until a supported protected password flow completes and decrypted bytes are rescanned. Never cache or display the password.
- If OCR/extraction fails but the original is clean and accepted, permit authorized source inspection while keeping extraction status clearly failed/needs review.

## 3. Metadata and extracted values

Separate content into:

1. **Source metadata:** Original filename (safe display/permissions), file type/size, uploaded by/source, received/uploaded date, exact hash visibility only where useful and permitted.
2. **Document metadata:** classification/type, supplier/reference/date/currency/amount fields when available and authorized.
3. **Derived extraction:** extracted value, confidence/review state and source page/region; never present unreviewed output as verified.
4. **Corrections:** corrected value, reason where required, actor/time and new extraction/version reference.
5. **Links:** authorized related PO, invoice, delivery, payment or exception; label each relationship by its actual state.

Raw source and normalized values remain distinguishable. Metadata edits do not mutate source bytes. Corrections are append-only and auditable; saved changes create a new version or correction record according to the product data contract.

Respect field-level masking. Receiver views must not contain supplier price, invoice totals, unit prices or bank balances. Search snippets, metadata tabs and download names must apply the same authorization.

## 4. History and processing timeline

Show an ordered, paginated timeline of relevant events when the viewer is authorized:

- Intake/transfer created and completed.
- Validation and scan outcomes at safe user-facing granularity.
- Exact duplicate result or authorized resolution.
- Classification/extraction attempts and current status.
- Review/correction versions, actor and timestamp.
- Related evidence links and downstream processing state.
- Preview/download/export access events where audit policy allows.
- Archive/restore lifecycle events only if those capabilities are implemented.

Do not expose raw tokens, malware signatures, internal storage paths, provider secrets or stack traces. Events are immutable; a new action appends history instead of rewriting prior events. A page may state “History unavailable” if the source cannot be loaded; do not show an empty timeline as proof that no activity occurred.

## 5. Download and action permissions

- Download original is an explicit action with a fresh server authorization check for the exact tenant, document and immutable version.
- Serve as a safe attachment with a sanitized filename/content disposition. Use a short-lived exact-object capability or authenticated gateway; never expose bucket listing/public ACL.
- Revoke access to new URLs immediately when membership/resource permission is removed; use a gateway when immediate revocation is required.
- Preview access is separate from original download permission. A user may view a safe derivative without having permission to download the original.
- Requesting an export is separate from a direct download; show asynchronous job status and reauthorize at download time.
- Reprocess, classify, correct metadata, archive or restore are separate actions with their own capabilities, confirmation and state semantics. Do not render an action merely because the user can read.
- No permanent-delete action is part of the ordinary document detail screen. Retention and deletion require approved policy and audited lifecycle workflows.

## 6. History, duplicate and failed-processing states

### Duplicate

- Exact duplicate state names that processing was blocked and links to the existing record only if authorized.
- Similarity warning is explicitly tentative and allows review, not automatic merge/delete.
- Preserve both the intake attempt and existing document provenance.

### Failed processing

- Present upload acceptance and processing outcome separately: e.g. “Original saved; extraction failed.”
- Show safe reason category, attempt time and retry/manual-review action only if authorized and supported.
- A failed OCR job does not corrupt or replace the original. Reprocess creates a new attempt/version and records its model/schema/policy reference as permitted.
- Unknown submission outcomes are resolved by status lookup before a second job is created.

### Archive

- Archive means lifecycle/storage-class state, not delete. Retention duration is unresolved; avoid a fixed age or universal retention promise.
- Hide archive/restore actions unless Product, Legal and Security approve the policy and the lifecycle is implemented.
- When enabled, show archived, restore-requested, restoring, restored and restore-failed states, including last available status and retry path.
- Restoration is asynchronous, authorized, logged and integrity-checked; do not show a preview/download as ready until exact original version is readable and verified.
- Legal hold or object-lock retention cannot be bypassed. Do not promise immediate erasure or recovery from a backup that remains locked.

## 7. Processing and viewer states

| State | Viewer behavior |
|---|---|
| Loading | Independent preview/details skeletons; no stale prior document |
| No preview derivative | Explain generating/unsupported state; offer safe retry only if supported |
| Processing queued | Show original accepted and processing pending; no invented completion estimate |
| Needs review | Show review entry only for a permitted reviewer |
| Failed extraction | Keep clean original available by permission; separate failure reason and retry/review |
| Quarantined/scan unknown | Block preview and download; display safe security state |
| No metadata | Say metadata is not available/not extracted; do not show blank zeros |
| No history | Distinguish no events from unavailable history |
| Permission revoked | Clear viewer/cache and return safe access state |
| Deleted/unavailable | Follow retention/lifecycle policy; do not expose prior object URLs |

## 8. Search specification

- Provide a dedicated Document search entry in the list and an optional shortcut from DocumentHub.
- Search only confirmed indexed fields: safe document reference/name and authorized metadata/extracted fields where implemented.
- Full-text OCR indexing inside original PDFs is unresolved (OQ-04). Do not advertise or imply full document text search until the decision and index are implemented.
- Filters include status, document type, date field/range, source and supplier only where current user can access those fields.
- Sort options name the field and direction. Preserve non-sensitive query/filter/sort state when opening a result; clear it on sign-out or tenant switch.
- Empty results, no authorized results, index lag, partial indexing and search service error have distinct messages.
- Recheck authorization before rendering snippets and again on open; never leak counts/facets from records the user cannot discover.

## 9. Responsive and accessible behavior

- Keyboard-operable previous/next page, zoom, tabs/sections, download and back navigation; visible focus at all times.
- Provide a text alternative for status and metadata; do not use color alone for scan, extraction, duplicate or review state.
- Keep viewer controls labeled and screen-reader announcements concise; announce page changes and loading/error state.
- Mobile uses source/details switching and respects zoom, safe area and virtual keyboard. Avoid forcing horizontal scroll for metadata.
- Support 200% zoom and high contrast; do not truncate the only identifier needed to distinguish documents.

## 10. Related specifications

- [DocumentHub Design](./documenthub-design.md)
- [Document Upload Flows](./document-upload-flows.md)
- [Document Security Model](../architecture/document-security-model.md)
- [Document Storage Architecture](../architecture/document-storage-architecture.md)
- [Document Intelligence Pipeline](../architecture/document-intelligence-pipeline.md)
- [Financial Data Components](./financial-data-components.md)
- [Open Product Decisions](../InvoiceTruth_Open_Decisions.md)

