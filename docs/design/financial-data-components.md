# InvoiceTruth Financial Data Components

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-015 - Data Tables, Financial Forms & Data Visualization  
**Status:** Proposed design specification; finance policy approval pending  
**Date:** 2026-12-01

## 1. Purpose and domain boundaries

These components support inspection and reconciliation of accounts-payable evidence. They present source facts, normalized values, calculations and workflow states as distinct information. They do not execute payments, overwrite source documents, infer settlement from a match, or replace server-side authorization.

V1 is single-currency per invoice/payment/allocation operation; cross-currency allocation and FX conversion are out of scope. Use exact decimal data from the domain layer and explicit currency/unit metadata. The proposed numeric and precision policy is in [Money and Currency Policy](../architecture/money-and-currency-policy.md).

## 2. Financial summary cards

### Purpose and composition

Use a summary card for a small number of high-value, scoped measures: outstanding invoices, unreconciled transactions, a period total or a discrepancy count. Each card includes:

- A precise title, measure definition and currency/unit.
- Time scope and `as of` timestamp/date where relevant.
- Source/freshness or “data current through” information when results can be delayed.
- An explicit comparison period/baseline if showing a trend or delta.
- A link to the authorized underlying records where useful.

### Props and behavior

Conceptual props: `label`, `value`, `currencyCode`, `unit`, `period`, `asOf`, `source`, `freshness`, `comparison`, `state`, `href`.

The card formats and displays its supplied value. It does not calculate a balance or sum incompatible currencies. Financial balances and consequential reconciliation outcomes use authoritative reads; if a projection/cache is displayed, identify its freshness and do not use it as payment authorization. A total is never represented by a color alone.

### States and accessibility

Support loading, available, stale/partial, unavailable, zero, negative and missing states. Distinguish `0` from “Not available” and “Not provided.” Screen readers receive the measure label, value, currency/unit, period and as-of context in a logical sequence. Any chart sparkline is decorative if the same trend is stated in text.

On narrow screens, stack cards or use a labeled, keyboard-operable carousel only when needed. Never truncate a currency value or hide its currency/unit.

## 3. Amount breakdowns

Use an amount breakdown to explain how a total is composed, for example invoice lines, discounts, adjustments, tax and gross amount.

| Row | Required presentation |
|---|---|
| Source total | Label as source-observed; include source field/document reference when available |
| Normalized/calculated subtotal | Separate from source amount and identify calculation/policy when meaningful |
| Adjustment/discount | Show type, signed payable effect, currency, reason and approval/reference |
| Tax | Link to individual tax components or the tax breakdown below |
| Final total / amount due | Name the exact measure; do not reuse “total” for gross, payable and outstanding |
| Variance | Show source and calculated values, signed difference, currency, status and evidence link |

Use a vertical key/value layout or compact table with right-aligned exact values. A difference must not be hidden in a tooltip. Use an explicit sign and label (increase/decrease or debit/credit meaning); color is supplementary. Missing amounts remain missing, not zero.

## 4. Tax breakdowns

### Required information

Display source tax label/code, normalized code if mapped, jurisdiction, taxable base, rate with `%`, tax amount and currency, inclusive/exclusive treatment, and whether the component is header- or line-level. Preserve links to the source field/document and calculation-policy version when the displayed amount is normalized or recalculated.

### States and behavior

Support known/mapped, unknown code, ambiguous basis, source/calculated mismatch, and approved correction states. Unknown tax mapping or ambiguous inclusive/exclusive treatment is visibly “Needs review”; do not default tax to zero or hard-code a jurisdiction/rate. Preserve source values separately from normalized/calculated values and corrections.

Tax totals use the approved, versioned jurisdiction/policy rules. Any residual is a separately identified adjustment; never distribute it across lines silently. A “tax verified” state is not a settlement state or a guarantee of filing eligibility.

Use a semantic table with `Taxable base`, `Rate`, `Tax amount`, `Currency`, and `Treatment` headings. Accessible summaries name the currency and basis and expose every row value. At narrow widths, rows become labeled key/value groups without dropping source-vs-normalized distinction.

## 5. Payment allocation interface

### Purpose and structure

The allocation workspace proposes application of an already recorded payment to one or more eligible invoices. It does not initiate a payment. Show source payment identity/evidence beside candidate invoices and current allocation totals.

Required context:

- Payment source reference, date, direction, amount, currency and evidence link.
- Allocated, remaining allocatable and (where valid) unapplied amounts.
- Each invoice's supplier, identifier, due/outstanding amount, currency and state.
- Proposed allocation for each selected invoice, remaining invoice balance and resulting total.
- Distinct selection of `apply` versus `reverse`; reversals remain new auditable events.

### Props, rules and interactions

Conceptual props: `payment`, `eligibleInvoices`, `allocations`, `currency`, `policy`, `busy`, `onProposeAllocation`, `onSubmit`.

All values use exact-decimal strings and explicit currency. V1 requires payment, invoice and allocation currency to match. Reject cross-currency allocation; do not apply a hidden FX rate. A proposed amount cannot exceed remaining eligible payment or invoice liability under the approved policy. Partial allocation is supported. Server recomputes and validates before persistence; browser preview is advisory.

Show validation at the affected amount and summary level. On concurrent/stale balances, refresh authoritative values and ask the user to confirm the new proposal. Submitting once must not produce duplicate allocations; unknown outcomes go to status lookup rather than an unsafe retry. A reversal names and references the original allocation and cannot exceed its remaining net amount.

### Accessibility and responsive layout

Use a labeled amount input with currency permanently visible, a semantic table or list with row labels, and a live summary that does not announce every keystroke. Keyboard selection and amount entry work without drag-and-drop. At narrow widths use a stepwise payment/invoice review, preserve selected invoices, and keep the remaining amount and submit/cancel controls visible.

## 6. Quantity comparison interface

Compare purchase-order quantity, received/verified quantity, invoiced quantity, accepted quantity and variance at the line level. Show source and unit of measure (`UOM`) for every quantity.

- Use exact quantity precision and retain source text where supplied.
- Compare only compatible units; conversions require an explicit approved factor/source.
- Preserve multiple deliveries and partial receipts as separate evidence contributions.
- Label signed variance and its basis (for example, invoice minus received); do not rely on red/green.
- Show configured tolerance and policy version separately from actual variance.
- A quantity match does not establish physical delivery; link to receipt evidence and its verification state.

If units differ or source quantity is ambiguous, show a review state and prevent a false aggregate. On mobile, use a labeled line-item comparison rather than shrinking columns.

## 7. Reconciliation status visualizations

Present distinct state axes rather than one composite “success” indicator:

1. **Association:** candidate / matched / partially matched / unmatched.
2. **Evidence review:** pending review / verified / disputed / failed.
3. **Approval:** pending / approved / rejected, only where the workflow defines approval.
4. **Settlement:** recorded evidence / settled / reversed or refunded, only when source evidence establishes that state.

Use labeled status indicators or a compact timeline with event, actor/source, timestamp and supporting evidence. `Matched` is not `Verified`; `Verified` is not `Approved`; `Approved` is not `Settled`. Green is only for the precisely scoped verified/settled state from the status policy. Any visual connector between records represents a candidate or recorded relationship—not proof of payment, receipt or authenticity.

## 8. Date-range filters

Conceptual props: `startDate`, `endDate`, `dateField`, `locale`, `tenantTimeZone`, `onApply`, `onClear`, `preset`.

Provide a labeled date field selector where records contain several dates (invoice, due, transaction, posted, value, accounting, imported). Keep the selected field visible in the applied filter. Date-only business fields are not shifted through UTC; instants display in tenant timezone. Start/end inclusivity and “as of” semantics must be explicit, especially for timestamps and overdue/aging reports.

Presets may include Today, This week, This month and Custom range only where the business meaning is clear; show exact resolved dates. The range is not applied until the user applies it (or it is clearly documented as live filtering). Preserve timezone, filters and date field when paging/exporting. On narrow screens use a labeled sheet with Apply and Clear actions.

## 9. Related specifications

- [Data Table Specification](./data-table-specification.md)
- [Chart Guidelines](./chart-guidelines.md)
- [Financial Formatting Guidelines](./financial-formatting-guidelines.md)
- [Financial Data Model](../architecture/financial-data-model.md)
- [Status Colour Map](./status-colour-map.md)

