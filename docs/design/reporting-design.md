# InvoiceTruth Reporting Design

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-031 - Reporting, Analytics & Business Intelligence Design  
**Status:** Proposed reporting catalog; formulas, access and report availability require policy approval  
**Date:** 2026-12-01

## 1. Purpose and reporting principles

Reporting helps authorized users inspect operational and financial evidence, investigate exceptions, and understand defined period or snapshot measures. Each report states its source scope, filters, date basis, calculation meaning, currency/unit, exclusions and freshness.

An authoritative figure is calculated from eligible source-of-truth records and approved policies. An operational estimate, candidate, potential exposure, asynchronous projection or incomplete import is explicitly labeled and never presented as a verified balance. No report authorizes payment or changes an owning-module record.

## 2. Report catalog

| Report/screen | V1 availability | Scope and principal measures | Required interpretation |
|---|---|---|---|
| Financial overview | V1, role/capability scoped | AP liability/outstanding payable snapshots, invoice counts, posted allocations, reconciliation/discrepancy workload | Separate snapshot from period flows; exact currency groups; `as of` timestamp |
| Accounts payable | V1 core, where financial-read capability exists | Supplier invoices, approved adjustments, open liability and aging by invoice/due date | Balance is derived from source invoices less approved adjustments and posted allocations; exclude void/duplicate per policy |
| Accounts receivable | Not available in V1; future only | Customer invoices, credits, receipts/allocations, aging and open receivables if AR is approved and implemented | Do not render a zero, placeholder, demo or implied V1 capability |
| Outstanding invoices | V1 AP scope | Eligible AP invoice total, approved adjustments, posted allocation, outstanding amount, due/overdue grouping | Outstanding is not payment instruction; snapshot basis, currency, due-date/timezone semantics |
| Payment reconciliation | V1, sensitive financial-read scope | Imported bank rows, normalized payments, candidate/confirmed links, posted allocations and unmatched remainder | Candidate match is not allocation; allocation is not settlement proof unless authoritative payment evidence establishes it |
| Unmatched transactions | V1, scoped | Imported bank transaction rows by status, direction, currency, age and reason | Amount is source bank movement, not invoice exposure or loss; preserve debit/credit direction and account scope |
| Supplier performance | V1 only for defined operational measures and authorized scope | Documented invoice/PO/receipt timeliness, mismatch counts/rates and review duration if complete data supports them | Define denominator, eligibility and period; do not score, rank or imply supplier quality from incomplete evidence |
| Discrepancy report | V1, scoped | Cases by category/severity/status/owner, known variance, estimates and potential exposure | Separate impact kinds and currencies; group shared exposure to prevent double counting; severity is not intent |
| Document-processing report | V1 operational | Intake volumes, processing states, failures/retries, review queue, completion times | Operational counts/latency only; not financial totals or extraction correctness unless separately validated |
| Reconciliation activity | V1, scoped | Runs/candidates/decisions by period, outcome and rule/policy; unresolved and superseded runs | Explain run denominator and source/policy version; a reconciled count does not mean approved, delivered or settled |

Customer filters and the AR report remain hidden/unavailable until a separately approved AR release exists. In V1, customer names or data may not be exposed merely because a filter control is present in the design.

## 3. Report page anatomy

Each report uses the same information hierarchy:

1. **Title and purpose:** plain-language question answered, report owner and availability scope.
2. **Scope summary:** active tenant/organization, entity/branch restrictions, included record classes and excluded states.
3. **Filters:** date range plus selected date field, entity/organization, supplier (where relevant), customer only for enabled AR scope, status and report-specific criteria.
4. **Applied-filter summary:** readable chips/summary with clear-all and resolved date endpoints.
5. **Summary measures:** precisely named values/counts with currency/unit, formula definition and `as of`/period context.
6. **Chart or table:** choose by task; charts have an equivalent accessible table and share identical filters/scope.
7. **Record-level detail:** sortable/paginated rows with links to authorized source records, evidence and audit history.
8. **Export controls:** only for supported export types and authorized users; show exact export scope and included fields before submission.
9. **Methodology/help:** calculation definitions, freshness, known limitations and policy/version reference.

## 4. Filter semantics

- **Date range:** User selects the date field (invoice date, due date, transaction date, posted date, value date, import/received date, reconciliation event date or discrepancy event date) where more than one exists. Show exact start/end and inclusive/exclusive behavior. Date-only business values remain date-only; timestamp filters use tenant timezone.
- **Organization/entity:** Active tenant context is mandatory. A legal entity/branch filter narrows only within the user's authorized scope; it cannot switch tenant or increase permissions.
- **Supplier:** Available only when the report and user are authorized for supplier fields; supplier scope is tenant-specific. Search/filter result counts must not reveal hidden suppliers.
- **Customer:** Disabled/not rendered for V1; enabled only within future approved AR/customer-report scope.
- **Status:** Use report-specific state dimensions. Do not mix candidate outcome, reconciliation, approval, settlement and fulfillment into one status filter.
- **Currency:** Group by ISO currency or select one currency. V1 does not sum or chart different currencies together and does not infer FX.
- **Freshness:** Show snapshot `as of` time or last successful import/run. A date filter does not imply a snapshot was recalculated at that time.
- **Search/filters:** Apply authorization and row/field masking before aggregation, counts, facets, chart data, result pagination or export generation.

## 5. Authoritative values and operational estimates

Label every measure with one of these bases:

| Basis | Use and presentation |
|---|---|
| Authoritative source-derived | Recomputed/read from eligible source records and approved adjustments/allocations/policies; show exact basis, currency and as-of/period |
| Materialized projection | Rebuildable derived view; show last successful refresh and known lag; never use as a consequential approval/allocation authority |
| Operational estimate | Derived from stated assumptions (for example quantity variance × approved unit price); label **Estimated**, formula, inputs and policy |
| Potential exposure | Amount potentially at risk (such as a possible duplicate); label **Potential exposure**, not realized loss/payment |
| Candidate/review result | Proposed association or unresolved result; never count as confirmed allocation, delivery, approval or settlement |
| Incomplete/unavailable | Show missing source(s), partial status or error; never substitute zero or a success-shaped value |

Financial amounts use exact decimal data and explicit currency. Report display rounding is presentation only; exports retain canonical decimal strings and separate currency codes. Missing data, true zero, not applicable, unknown, stale and unavailable remain distinct.

## 6. Charts, tables and summaries

- Use charts only for trends, distributions or comparisons that are clearer than a table. Every chart states measure, unit/currency, period/date field, aggregation, cohort, source and freshness.
- Status charts use labeled states and do not conflate association, evidence verification, approval and settlement.
- Do not chart mixed currencies/units, forecast without an approved method, interpolate missing periods as zero, or use red/green alone for financial direction.
- Tables support sorting, pagination, column visibility where safe, accessible row headers and exact record drill-in. The total row must explain its filtered cohort, currency and excluded states.
- Supplier performance uses named metrics and complete denominators (for example, invoice-to-PO variance rate only if eligible invoice/PO comparisons are available); avoid opaque composite “score” or causal claims.
- Document-processing and reconciliation reports describe workload/engine outcomes, not financial correctness or payment success.

## 7. Role, permission and privacy behavior

Authorize report route, measures, rows, fields, aggregations, filters, links, charts and exports independently. Receiver roles do not receive prices, invoice totals, unit prices or bank balances. Procurement access is scoped; Owner and Organization Admin do not bypass financial capabilities. Auditor access is time-bound, read-only and limited to explicitly shared reports/evidence.

Recheck membership and resource access for drill-through and export download. Do not leak protected values in chart tooltips, totals, facets, filenames, URLs, analytics or notification previews. Clear cached data on tenant switch or access revocation.

## 8. Empty, stale and error states

- **No matching records:** state that applied filters produced no results; offer clear filters.
- **True zero:** show only after a successful complete query for the stated scope.
- **Not configured/not in release:** explain that the report is unavailable; do not show zero/dummy data.
- **Partial:** identify missing source/import/partition and suppress any total that would imply completeness.
- **Stale:** show last successful `as of` timestamp and safe refresh path.
- **Unavailable/error:** describe failed report section and safe retry/correlation reference; retain filters and other working sections.
- **Permission changed:** clear inaccessible data and recompute only the allowed scope.

## 9. Related specifications

- [Analytics Dashboard](./analytics-dashboard.md)
- [Report Export Workflows](./report-export-workflows.md)
- [Business Dashboard](./business-dashboard.md)
- [Financial Data Components](./financial-data-components.md)
- [Chart Guidelines](./chart-guidelines.md)
- [Financial Formatting Guidelines](./financial-formatting-guidelines.md)
- [Financial Data Strategy](../architecture/financial-data-strategy.md)
- [Financial Data Model](../architecture/financial-data-model.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
