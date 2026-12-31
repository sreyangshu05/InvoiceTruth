# InvoiceTruth Financial Data Table Specification

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-015 - Data Tables, Financial Forms & Data Visualization  
**Status:** Proposed specification  
**Date:** 2026-12-01

## 1. Shared table contract

Financial tables compare records; they do not calculate authoritative balances, authorize actions, or mutate business state. Feature modules provide authorized data, stable row IDs, formatted values, and action capabilities. Use the shared [Data Table component](./component-specifications/data-and-evidence.md#1-data-tables) with the layouts below.

### Structure and content rules

- Use semantic table markup, a caption or accessible name, column headers with correct scope, and a stable row identity.
- Keep the object identifier and type visible. Financial fields have explicit names, currency, unit, date basis and source where relevant.
- Align text left and numeric values right. Use tabular numerals; preserve exact values and never truncate an amount into ambiguity.
- Separate business axes: matching, evidence verification, approval and settlement are not one combined status.
- Render missing as “Not provided”/“Not available,” never as zero. Render true zero explicitly as zero.
- Rows link to an authorized detail view. Row actions are named, scoped to the record and checked server-side.

### Sorting

- Header sort controls expose current direction and can be activated by keyboard.
- Sort dates as dates, exact decimals as exact numeric values, and status by domain state—not formatted label/color.
- Use deterministic secondary ordering (stable record ID) for equal values and pagination.
- Null/missing values sort consistently and distinctly from zero. Do not silently sort by a hidden or sensitive field.
- Server-side sorting is preferred for paginated data; the displayed sort state must match the query used.

### Filtering

- Filters are labeled, typed and specific to the table's date/value/status semantics.
- Show applied filters as removable chips and provide an explicit clear/reset operation.
- Date-range filters name the date field and resolved start/end dates; use tenant timezone for instants and business dates for date-only values.
- Filter results distinguish no records from no matches. Do not reveal whether hidden unauthorized records exist.
- Preserve filter values in navigation/page changes only through an approved safe route/state mechanism; never place sensitive financial data in URL parameters.

### Pagination and column visibility

- Default to server pagination for large result sets. Expose result range and total only when the total is known; cursor pagination must not fabricate a total.
- Keep page size stable while paging; on filter changes reset to the first valid page. Use stable sort and row identity.
- Column chooser may hide optional presentation columns only. Required identity, amount/currency, status, and action context remain available; a hidden column is not an authorization boundary.
- Save column preferences only as a user presentation preference; changes do not alter exported data scope or permission.
- At narrow sizes, prefer a labeled card/detail representation. If horizontal scroll is necessary, show an affordance and keep row/column headers and row identity understandable.

### Row selection and bulk actions

- Only show selection for operations that are valid for every selected row and authorized for the user.
- Selection is opt-in; disabled or ineligible rows explain why. Header selection selects only the current page unless the UI explicitly offers “select all matching results.”
- For cross-page selection, show the exact selected count, selection scope and clear action. Filters changing must not silently expand the selection.
- Bulk actions state their effect and target count, require confirmation for consequential actions, and report per-record success/failure. Never imply all selected items succeeded when only some did.
- High-impact financial actions should normally occur in record detail with source and effect context rather than a generic bulk command.

### Export controls

- Exports use the same authorized filter/scope as the current view, but server authorization and field-level redaction are rechecked at generation and download.
- Show the requested scope, selected/all-matching behavior, columns/fields and file type before export. Do not expose hidden/inaccessible columns.
- Large or sensitive exports are asynchronous jobs with durable status and authorized download; a toast is not the only result.
- Exported decimal text is canonical and paired with currency code. Locale formatting belongs to an explicitly selected export profile.
- Do not embed signed download URLs in routes, logs or persistent notifications.

### Empty, loading and error states

Use distinct loading skeleton, true-empty, filtered-empty, permission-limited, partial-data and error states. Filtered-empty offers “Clear filters” when authorized. Errors describe safe recovery and whether an operation's outcome is known; do not show a blank table as though there are no records.

## 2. Table-specific specifications

### Invoice table

**Purpose:** Review supplier invoices, liability and evidence state.

**Recommended columns:** Supplier invoice/reference; supplier; invoice date; due date; currency; gross/source total; outstanding amount; match state; evidence/review state; approval state if applicable; settlement state only if established; source document.

**Rules:** Gross, payable, outstanding and allocated totals remain separate labels. Do not aggregate mixed currency rows into one total. Credit/debit notes and adjustment kinds are explicitly identified; source number/value is preserved. Default sort may be due date or received date only if visibly labeled.

### Supplier table

**Purpose:** Find suppliers and inspect identity/document context.

**Recommended columns:** Supplier display name; masked registration identifier where permitted; known aliases/count; active/identity-review state; recent document count; open invoice count; exposure/outstanding by explicit currency; last activity.

**Rules:** Do not merge ambiguous identities through display. Financial totals are separated by currency, permission and as-of date. Avoid showing a single balance when the supplier has multiple currencies.

### Payment table

**Purpose:** Review recorded outbound/inbound payment events and supporting evidence.

**Recommended columns:** Internal payment reference; supplier/counterparty; transaction/posted/value date as available; direction/kind; amount; currency; allocation total/remaining; evidence source; allocation state; settlement state if supported.

**Rules:** InvoiceTruth records payment evidence and does not execute payments. “Payment reference recorded” is not “Settled.” Refunds/reversals are separate linked events, never overwrite the original payment.

### Imported transaction table

**Purpose:** Review bank-statement transaction rows and mapping/reconciliation.

**Recommended columns:** Source row/date; masked account/statement reference; bank narration (only fields allowed to this role); separate debit and credit; currency; running balance when supplied; import/mapping state; linked payment/reconciliation; source document.

**Rules:** Preserve source row identity, raw narration, row order and parser/mapping provenance. Debit and credit are non-negative source amounts with explicit direction. Do not collapse into a signed amount without also retaining direction and source meaning. Mask unnecessary sensitive account details.

### Reconciliation table

**Purpose:** Review candidate relationships and make permitted matching decisions.

**Recommended columns:** Invoice/record reference; counterparty; candidate payment/statement reference; source amount and candidate amount; currency; signed difference; match reason/evidence; candidate state; review/approval state; assigned reviewer.

**Rules:** Show both compared values, comparison basis, currency and difference. Matching confidence is not verification. The table must distinguish suggestion, confirmed association, review and settlement. Do not apply a candidate or allocation silently.

### Discrepancy table

**Purpose:** Triage explicit differences requiring investigation.

**Recommended columns:** Discrepancy ID/type; invoice/PO/receipt references; source and normalized values; signed variance/currency or quantity/UOM; reason; priority; age/created date; owner; resolution state.

**Rules:** Use neutral language (“Quantity differs,” “Tax total mismatch”), not accusations. Show values and comparison basis; do not use red as the only severity or infer fraud. Preserve open, disputed and resolved states.

### Audit table

**Purpose:** Inspect immutable, permission-scoped events and provenance.

**Recommended columns:** Event time in tenant display timezone (with UTC/offset in detail); actor/system; action; target type/reference; result; changed fields or event summary; reason/source; correlation/event ID.

**Rules:** Append-only presentation; no row editing/deletion. Redact secrets and unnecessary sensitive values. Before/after display follows field-level authorization; do not expose restricted content in search, export or tooltips. Explain whether an event is business evidence or operational telemetry.

## 3. Financial formatting in tables

Use the rules in [Financial Formatting Guidelines](./financial-formatting-guidelines.md). Every amount column identifies currency; if one table has multiple currencies, show code per row and do not sum across currencies. Keep exact numeric sort independent of display text. A decimal shown rounded for readability must not replace the source/canonical amount or affect calculations.

## 4. Related specifications

- [Financial Data Components](./financial-data-components.md)
- [Chart Guidelines](./chart-guidelines.md)
- [Financial Formatting Guidelines](./financial-formatting-guidelines.md)
- [Component Library: Data and Evidence](./component-specifications/data-and-evidence.md)
- [Financial Data Model](../architecture/financial-data-model.md)

