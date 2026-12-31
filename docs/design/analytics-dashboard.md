# InvoiceTruth Analytics Dashboard

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-031 - Reporting, Analytics & Business Intelligence Design  
**Status:** Proposed reporting dashboard; metric definitions and release scope require approval  
**Date:** 2026-12-01

## 1. Purpose

The Analytics dashboard gives authorized finance and operations users a concise, filter-aware view of financial position and work conditions. It complements the task-oriented Overview dashboard and links every measure to a report or source queue with the same scope.

It is not a payment authorization surface, forecasting product, or substitute for source records. Distinguish authoritative financial figures from operational counts, estimates, candidates and potential exposure.

## 2. Information hierarchy

```text
Analytics
├── Scope and freshness: tenant/entity, date basis, currency, as-of
├── Financial overview: AP outstanding and due/aging (authoritative snapshots)
├── Payment/reconciliation: imported, linked, allocated and unmatched states
├── Discrepancy exposure: known / estimated / potential, grouped by currency
├── Document operations: intake, processing and review workload
├── Supplier performance: named operational measures, denominator and period
└── Report links and accessible data tables
```

In the first view, prioritize a small set of useful measures and at most two charts. A chart must answer a named business question and have an accessible table or summary. Do not use decorative gauges, a single “health score,” or a blended completion percentage.

## 3. Dashboard widgets

| Widget | Measure and source | Presentation guardrail |
|---|---|---|
| AP outstanding snapshot | Eligible AP invoices less approved adjustments and posted allocations | Exact amount, currency, `as of`; not a period flow or payment instruction |
| Invoice aging | Outstanding AP by due-date bucket under tenant timezone/business-date policy | Buckets and denominator shown; each currency separate; do not use import date |
| Payment reconciliation | Imported transactions by unmatched/candidate/linked/allocated outcome | Counts and amounts separately; candidate link is not allocation or settlement |
| Unmatched transaction activity | Bank rows by status/direction/currency and selected transaction/posted date | Source movement, not loss/exposure; preserve debit/credit basis |
| Discrepancy summary | Cases by category/severity/status and impact kind | Known variance, estimate, potential exposure, and unquantifiable are distinct |
| Document processing | Intake/processing/review counts and elapsed-time distribution | Operational only; label sampled/complete cohort, provider/run freshness and failures |
| Reconciliation activity | Runs and outcomes over a selected event period | Show run count/cohort and policy version; does not claim delivery, approval or settlement |
| Supplier performance | Explicit measures such as eligible comparisons, on-time evidence or discrepancy rate | Define numerator/denominator and exclusions; omit if records are incomplete or not comparable |
| Accounts receivable | No V1 widget | Hide entirely until AR model, report and authorization are approved and implemented |

## 4. Global filter bar

- **Date range and date field:** Select among supported semantic date fields per widget/report; show exact resolved start/end. Snapshot widgets use `as of` and must not be made to look like period totals.
- **Organization/entity:** Tenant is fixed to active context; entity/branch options are intersected with permission scope.
- **Supplier:** Optional for AP/payment/supplier views, only if supplier identity and source rows are authorized.
- **Customer:** Not available in V1; no customer selector that reveals future or unauthorized AR data.
- **Status:** Use dimension-specific filters (document processing, reconciliation candidate/state, approval, settlement or discrepancy), not one overloaded status.
- **Currency:** Explicit ISO code filter or grouped currency panels; never combine unlike currencies or infer conversion.
- **Apply/reset:** Make applied filters visible, use an explicit Apply action when query cost/meaning warrants it, and provide accessible clear/reset.

Every widget indicates which global filters it honors and any report-specific filters. Filters never broaden authorization; aggregation, chart series and totals are computed only after row/field access filtering.

## 5. Summary and visualizations

Each summary card includes measure definition, value/count, currency/unit, period or snapshot basis, `as of`/freshness and link to source detail. Label projected/stale/partial figures. Use true zero only for successful complete queries; otherwise use “Unavailable,” “Partial,” or “Not configured.”

Suggested visualizations:

- Line chart for one authoritative measure over consistent periods (e.g. AP balance, explicitly identified as snapshots vs. movements).
- Labeled bar chart for counts by discrepancy or processing state.
- Aging bar chart with consistent, defined due-date buckets and accessible table.
- No mixed-currency stacked chart, pie chart of financial amount, unapproved forecast, or chart implying causation.

Tables preserve the same authorized scope, filters and calculation basis as the chart. Drill-down retains safe filter context and reauthorizes each row.

## 6. Freshness, estimation and calculation disclosure

Show source/refresh timestamps for asynchronous bank imports, reconciliation runs, document processing and projections. If a widget combines inputs with differing timestamps, show the oldest relevant freshness or explicitly disclose the component freshness separately.

For estimates, display **Estimated** or **Potential exposure**, the exact assumptions/formula and source versions. A missing unit price, currency, tax mapping or source value yields “Not quantifiable,” not a numeric estimate. Do not add estimated amounts to authoritative payable totals. Rebuildable projections are not approval or allocation authority.

## 7. Role variations and access

- Finance Manager/authorized Bookkeeper: financial snapshots, payments, reconciliation and exceptions within granted scope.
- Accountant/CA: permitted financial and audit views; export only with separate capability.
- Procurement: supplier/PO/delivery measures and permitted exception details; no bank balances or restricted prices by default.
- Receiver: operational capture/assigned work only; omit Analytics financial dashboards and masked values.
- Auditor: only explicitly shared report scope, read-only and time-bound.
- Organization Admin: no financial analytics by administrative role alone.

## 8. Loading, error and responsive behavior

- Load widgets independently; isolate unavailable sources and preserve working cards.
- Show skeleton labels while loading; never render a fabricated zero.
- Mark stale, partial and not-configured states in text and link to safe details.
- Desktop: filter bar followed by cards, then charts and detail tables.
- Tablet: two-column cards and charts.
- Mobile: stack summaries and use chart/table switch; preserve exact currency, unit, period and `as of` context.
- Keyboard-operable filters, accessible chart summaries/tables, visible focus, screen-reader labels and no color-only statuses.

## 9. Related specifications

- [Reporting Design](./reporting-design.md)
- [Report Export Workflows](./report-export-workflows.md)
- [Business Dashboard](./business-dashboard.md)
- [Chart Guidelines](./chart-guidelines.md)
- [Financial Formatting Guidelines](./financial-formatting-guidelines.md)
- [Financial Data Strategy](../architecture/financial-data-strategy.md)
- [Money and Currency Policy](../architecture/money-and-currency-policy.md)
