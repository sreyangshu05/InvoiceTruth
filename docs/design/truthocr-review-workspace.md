# InvoiceTruth TruthOCR Review Workspace

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-022 - TruthOCR Document Review Interface  
**Status:** Proposed interface; extraction policies and thresholds remain subject to approval  
**Date:** 2026-12-01

## 1. Purpose and authority

TruthOCR is the human review workspace for comparing a clean source document with machine-extracted candidate data. It helps an authorized reviewer correct extraction mistakes while preserving the original evidence and every prior extraction/correction version.

An OCR or extraction result is not a supplier/customer identity, approved invoice, reconciliation decision, payment, or proof of delivery. The workspace does not directly post or settle a financial record. Any downstream update is an explicit command to its owning module with that module's authorization, validation, audit, and concurrency rules.

## 2. Entry, scope and permissions

- Use the canonical route `/t/:tenantSlug/documents/:documentId/review`; retain a safe return path to DocumentHub.
- Load the exact document version and extraction result together. Show document reference, version, extraction attempt and current review state.
- Require current `document.read`/evidence access to inspect the source and an `extraction.correct` capability to edit or submit corrections. Recheck tenant, entity, resource, and field permissions on every read and action.
- Reprocessing is a separate capability-gated action. Read-only Auditor access, if granted, never exposes edit controls.
- Receiver/capture-scoped views must exclude protected supplier prices, invoice totals, unit prices, and bank data. Never load restricted values and merely conceal them visually.
- If access is revoked or the source is quarantined, scan-unknown, corrupt, or integrity-failed, clear cached content and block source preview and correction.

## 3. Two-panel workspace

### Header and review context

Show breadcrumb, safe document reference, document class, source version, extraction attempt, review state, and a concise status explanation. Keep actions in a labeled toolbar: **Save draft**, **Save corrections**, **Save and resubmit**, **Reprocess**, and **Review history**, each only when permitted and available for the current state.

### Left panel: source evidence

- Render only a clean, integrity-verified preview derivative; do not render active content.
- Provide page number/total, previous/next page, zoom, fit-to-width, and viewer-only rotation. Preserve page and zoom when a reviewer moves between fields.
- Highlight the selected field's source polygon/region on the original page when coordinate mapping exists. Keep a non-color indicator (outline/label) and allow keyboard navigation between the field and source.
- If no reliable source region exists, state that explicitly; do not draw a guessed highlight. Show a safe message if preview rendering is unavailable.
- Never edit or replace source bytes from this panel. Download remains a separate permission-checked action.

### Right panel: extracted data

Organize the candidate into collapsible sections with visible section completion/issues:

1. **Supplier:** extracted name and tax identifiers; entity match status is separate from field extraction.
2. **Customer:** extracted name and tax identifiers when present and applicable.
3. **Invoice details:** document/invoice number, invoice and due dates, currency, PO references, and classification.
4. **Line items:** stable row identity; description, quantity/unit, unit price, discount, tax and line amount where present.
5. **Tax breakdown:** each component's label/code, rate, taxable base, amount and source.
6. **Totals:** subtotal, discounts, tax total, and source total with currency shown beside every amount.

Show raw source text and normalized candidate separately when both exist. Keep decimal values as strings and use the approved currency/locale policy for display. Never infer a currency from a symbol, tenant base currency, or browser locale.

### Responsive behavior

On desktop, use resizable or proportioned side-by-side panels, with a readable source and independently scrollable field panel. On narrow screens, provide explicit **Source** and **Fields** views; preserve selected field, page, scroll position and unsaved draft. Do not require drag-and-drop or color perception for navigation.

## 4. Review states and field signals

Use explicit text, icon/shape and accessible announcements; color is supplementary.

| Signal | Presentation and action |
|---|---|
| Low confidence | Flag the individual field/cell using the approved calibrated field-extraction threshold for its profile; explain that confidence is not correctness. |
| Confidence unavailable | Say “Confidence unavailable”; never display as 100%, zero, or a favorable status. |
| Missing value | Show “Not extracted” or “Not present in source” only when supported by evidence; allow a permitted value entry or explicit unresolved state. |
| Invalid/ambiguous format | Preserve raw text, describe the specific issue (for example ambiguous date, currency, decimal separator, or identifier syntax), and do not silently normalize. |
| Validation finding | Name the deterministic check and show its inputs/context; distinguish blocking checks from warnings according to approved policy. |
| No source region | Keep the field reviewable but explain that no reliable page/region mapping is available. |
| Human corrected | Mark value as corrected and show the correction version/actor/time in history. |

OCR recognizer confidence, field-extraction confidence, classification confidence, and supplier/customer match confidence are separate. Present calibrated field confidence at the field/cell level. Do not introduce a universal threshold or aggregate score that hides low-confidence critical totals, dates, currency, tax identifiers, or line cells.

## 5. Correction and save behavior

- Permit edits only to supported schema fields and cells. Keep untouched values and their provenance unchanged.
- Support explicit correction, clearing a value, and marking unresolved; do not turn an empty field into zero or a default.
- Validate in the UI for feedback, then repeat validation on the server. Arithmetic checks and format checks create findings; they do not rewrite values or improve extraction confidence.
- Show an unsaved-changes guard on navigation, reprocessing, or closing. A conflict preserves the local draft and identifies that a newer base version must be loaded/reconciled.
- **Save draft** persists a private review draft only if this capability is implemented; otherwise keep draft state local and label it as unsaved.
- **Save corrections** creates a new append-only human-corrected extraction version, retaining base result, changed-field diff, actor, time, reason where required, and concurrency token. It does not update a financial record.
- **Save and resubmit** commits the correction version, reruns applicable deterministic validations, and returns the result to the configured review/handoff state. State clearly what was submitted and what remains unresolved. It never means “send the original back to OCR,” approve an invoice, reconcile, or pay.
- Confirm destructive-to-draft actions; do not ask for confirmation for reversible field edits.

## 6. Reprocessing

Reprocessing is distinct from correcting or resubmitting. It requests a new extraction attempt against the selected immutable source version and creates a new candidate result; it never replaces the source, prior extraction, or human correction. Before submission, show the target source version, eligible profile, expected effect, and any reason required by policy. Resolve unknown submission outcomes by status lookup before allowing another job.

When a new result arrives, show a version comparison against the current reviewed candidate. Highlight material changes (supplier, invoice number, date, currency, tax, totals, and line amounts) and require the applicable review before downstream use. Do not silently restore machine values over accepted human corrections.

## 7. Errors, recovery and completion

- **Preview failure:** Keep fields and saved history available if authorized; identify source/render failure separately from OCR failure.
- **Extraction/provider failure:** Preserve clean accepted source and existing results; show attempt state, safe reason and permitted retry/manual-review options.
- **Validation failure:** Keep entered draft and field focus; identify failed checks and safe correction path.
- **Concurrent update:** Preserve draft; show current and base versions and provide a deliberate reload/compare flow.
- **Permission revoked:** Stop editing, clear sensitive cached values and return a safe access state.
- **Partial save/unknown response:** Query authoritative result status before retry; prevent duplicate correction or processing jobs.
- **Success:** Confirm the version saved and list remaining blockers/review items. Do not label it reconciled, approved, paid, or delivered.

## 8. Related specifications

- [OCR Field Components](./ocr-field-components.md)
- [Document Correction Interactions](./document-correction-interactions.md)
- [DocumentHub Design](./documenthub-design.md)
- [Document Viewer Specification](./document-viewer-specification.md)
- [Screen Specifications](./screen-specifications.md)
- [OCR & Document Intelligence Architecture](../architecture/ocr-architecture.md)
- [Document Extraction Schema](../architecture/extraction-schema.md)
- [Document Intelligence Pipeline](../architecture/document-intelligence-pipeline.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Money and Currency Policy](../architecture/money-and-currency-policy.md)
