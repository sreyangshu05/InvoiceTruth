# InvoiceTruth Business Dashboard

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-020 - Business Dashboard & BusinessPulse Design  
**Status:** Proposed Overview dashboard; metric owners and visual approval pending  
**Date:** 2026-12-01

## 1. Purpose and naming

The authenticated **Overview** dashboard helps each user see the most important authorized work and evidence conditions, then open the right queue. “BusinessPulse” is a working prompt label only; it is not an approved product/module name. The dashboard complements—not replaces—the detailed Documents, Payments, Reconciliation, Exceptions and Reports workspaces.

V1 is an accounts-payable evidence loop. The dashboard must not imply that a match proves delivery, that reconciliation means paid, or that InvoiceTruth executes payments. Customer receivables/AR is outside V1 and must not appear as a zero-valued card or an available workflow.

## 2. Information hierarchy

```text
Overview
├── Context controls: period, currency where needed, data freshness
├── Role-relevant summary cards (up to 4 visible on first row)
├── Reconciliation overview: eligible records, current states, denominator
├── Work needing attention: pending reviews, unmatched items, delivery issues
├── Upcoming invoice due dates (not payment instructions)
├── Recent investigations
├── Recent activity
└── Important notifications and role-authorized quick actions
```

Keep the first viewport focused on work requiring attention, not decorative charts. The first card row and following modules vary by effective capabilities. Link every actionable number to its authorized, pre-filtered source list.

## 3. Dashboard regions

### Header and scope controls

- H1 is **Overview**. Show active organization context per the [Application Shell](./application-shell.md).
- Period selector applies only to measures with a defined event/date basis. Label the date field and selected interval; do not silently mix invoice date, transaction date, import date and due date.
- Show an “As of” or “Data current through” timestamp for asynchronous/import-derived measures. Stale, partial or unavailable data is labeled, not rendered as current.
- V1 does not convert currencies. When a widget includes multiple source currencies, group/compare by ISO currency or require a currency filter; never sum unlike currencies or infer FX.
- Filters are independent of authorization. Every refresh rechecks permissions and row/field scope.

### Summary cards

Use a small, role-relevant set: pending document reviews, unmatched invoices/payments, open delivery discrepancies, outstanding payables, and reconciliation status where authorized. Each card names its measure, count/amount, currency if applicable, period or snapshot basis, freshness, and destination.

Use counts for queues and exact-decimal amounts from authoritative data for financial balances. A missing, stale or partial measure is not formatted as zero. For full rules see [Dashboard Widget Specifications](./dashboard-widget-specifications.md).

### Reconciliation overview

Show a compact state breakdown over a defined eligible cohort: candidate/review, matched, discrepant, resolved and reconciled as supported. State the denominator, time/date scope, currency context if an amount appears, and `as of` timestamp. A percentage is allowed only when both numerator and denominator are authoritative and the cohort is complete.

Do not call an invoice reconciled merely because a candidate matched. Keep evidence comparison, delivery/receipt, approval/readiness, payment allocation and settlement as separate states. A row marked reconciled does not mean paid, bank-cleared, goods accepted, or tax filed.

### Attention, investigations and notifications

- **Pending reviews:** Show work assigned to the viewer or their authorized queue; include safe item identifier, reason, age and next action.
- **Unmatched items:** Link invoices and imported bank rows to their respective workspaces. Do not mix totals from each side.
- **Delivery discrepancies:** Show documentary evidence/quantity issues and their review state; do not label them proof of physical delivery failure.
- **Recent investigations:** Show open/recent case, reason, owner, age and state. Avoid exposing restricted finance fields to Procurement/Receiver roles.
- **Important notifications:** Prioritize actionable assigned work and failed/review-required processing/import jobs. A notification is not an audit record or proof that an action succeeded; destination rechecks authorization.
- **Recent activity:** A short, chronological feed of authorized events with actor label, action, safe object reference and timestamp. Use audited event data where available; do not synthesize events from page views.

### Due dates and payables

Upcoming payment deadlines are invoice due dates from eligible payable records, not scheduled or promised transfers. Show vendor/invoice safe identifier, due date, outstanding amount and currency only with permission. Distinguish overdue from due soon and link to the invoice/reconciliation queue. Do not show “pay now” or execution controls.

Outstanding payables must be an authoritative, as-of total of eligible open AP liabilities after approved adjustments and posted allocations. Exclude void/duplicate records according to the financial reporting contract; describe basis and currency. Never use a candidate match as a settled allocation.

## 4. Time filters and refresh

Offer a small set of explicit presets such as current period, previous period and custom range only where each widget has a compatible event date. The selected filter remains visible. Snapshot measures (for example, open payable balance) are not time-window totals; label them “As of [time]” and do not imply that a date filter rewrites their meaning.

When a job is still running, show its processing state and source freshness. Refresh uses authoritative server results; stale cached summaries are identified. If a widget uses a partial set, state what is missing and prevent the user from interpreting the result as complete.

## 5. Quick actions

Offer only shipped and authorized actions, with role-specific ordering:

- Upload document(s).
- Import a bank statement when the user has permission.
- Open assigned review or investigation work.
- Capture delivery evidence for a scoped Receiver.
- Invite a teammate only for a user with membership-invite permission.
- Import suppliers only where the supported import is enabled.

Do not offer payment execution, customer import/receivables, live accounting connectors, direct bank feeds, or actions requiring a capability the viewer lacks. A quick action starts a workflow; its appearance is not evidence of success.

## 6. Empty, loading, stale and error states

| State | Presentation |
|---|---|
| Loading | Stable card/table skeleton with accessible loading announcement; keep labels and context visible; no fake zero values |
| No activity | “No recent activity in this period” plus a relevant safe next action; distinguish from load failure |
| Empty queue | Explain there are no authorized items to review; do not imply all organizational items are empty if scope is limited |
| Zero | Show numeric zero only when the query completed successfully for the stated scope and period |
| Missing/not configured | “Not available” or “Set up required information” with reason; never substitute zero |
| Partial | Clearly label partial data, source and missing component; do not calculate a verified total from incomplete inputs |
| Stale | Show last successful update and retry/refresh; do not present as current |
| Error | Name the failed widget/action and safe retry; preserve other working widgets; include sanitized correlation ID when useful |
| Permission changed | Clear newly unauthorized cached values immediately; re-query available scope without leaking previous values |

Widget failure is isolated: one error must not suppress all other accessible dashboard sections or show success-shaped fallback content.

## 7. Responsive and accessible behavior

- Desktop: use a 12-column content grid with no more than four top summary cards; chart/overview and attention queues follow.
- Tablet: cards use at most two columns; queue content can stack.
- Mobile: priority is assigned work, upload/capture and exception recovery. Stack cards; show full currency and status labels; allow horizontal table treatment only with clear labels and keyboard access.
- Use semantic headings, list/table labels, visible focus, accessible names for card links, logical screen-reader order and 44px touch targets where practical.
- Status is never conveyed by color alone. Red is reserved for defined failure/overdue/discrepancy semantics, with text/icon labels.
- At 200% zoom, no total, currency, date scope or important action is clipped.

## 8. Data integrity and anti-misrepresentation rules

1. Every number has a defined formula, source, permission scope, time basis, freshness and owner.
2. Show exact currency/unit and sufficient precision; do not sum across currencies or present estimated values as authoritative.
3. Missing data, incomplete import, stale projection and zero are different states.
4. Reconciliation completion is cohort-scoped; do not claim all books or all invoices are reconciled unless completeness is proven.
5. Match, verification, approval/readiness, allocation and settlement are separate.
6. Receivables are unavailable in V1; omit the widget rather than show zero, placeholder data or a roadmap card.
7. An import timestamp is not a bank-feed freshness guarantee. V1 bank data is file-based.
8. A dashboard amount never authorizes payment or changes a financial record.

## 9. Related specifications

- [Dashboard Widget Specifications](./dashboard-widget-specifications.md)
- [Dashboard Role Variations](./dashboard-role-variations.md)
- [Information Architecture](./information-architecture.md)
- [Financial Data Components](./financial-data-components.md)
- [Data Table Specification](./data-table-specification.md)
- [Reconciliation State Machine](../architecture/reconciliation-state-machine.md)
- [Money and Currency Policy](../architecture/money-and-currency-policy.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Application Shell](./application-shell.md)

