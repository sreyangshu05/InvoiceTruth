# InvoiceTruth Dashboard Role Variations

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-020 - Business Dashboard & BusinessPulse Design  
**Status:** Proposed role-aware dashboard variants  
**Date:** 2026-12-01

## 1. Role-aware composition

The dashboard composes from effective server-resolved capabilities, field visibility, assignment and entity/branch scope—not a display-role name alone. Users may have multiple roles; the server decides the intersection/effective grants. A hidden widget is not an authorization control: every query, link, field and action is reauthorized.

V1 variants are task-focused arrangements of shared widgets, not separate calculation systems. Each variant keeps consistent definitions and state behavior from [Dashboard Widget Specifications](./dashboard-widget-specifications.md).

## 2. Variant matrix

| User context | First-priority widgets | Secondary widgets/actions | Hidden or constrained |
|---|---|---|---|
| Owner | Outstanding payables (if financial read), reconciliation overview, pending reviews, open discrepancies | Documents processed, unmatched invoices/payments, due invoices, investigations, audit activity; upload/invite if authorized | No assumed authority to self-approve SoD-controlled work; no AR/O2C in V1 |
| Finance Manager / approver | Assigned approvals/reviews, reconciliation status, open exceptions, payable exposure where explicitly granted | Unmatched bank rows, due dates, investigation history, reports | Cannot approve own covered work; do not show actions that fail current SoD/policy |
| Bookkeeper | Pending document review, unmatched invoices/payments, import/processing status, reconciliation queue | Payables and due dates only with financial-field permission; recent tasks and permitted activity | Creating/correcting data does not imply approval; own covered work remains subject to SoD |
| Accountant/CA | Review/reconciliation queue, exceptions, authorized audit/export status | Payables or activity only where the active organization and field scopes grant access | No cross-entity practice switcher unless separately approved; auditor grant remains read-only and scoped |
| Procurement | PO/invoice evidence tasks, delivery discrepancies, assigned investigations | Supplier/document counts and permitted activity; supplier import if authorized | No bank balances, payment amounts, or broad financial approval by default |
| Receiver / capture-only | Assigned delivery capture, missing evidence, upload progress and assigned delivery tasks | Safe instructions and relevant notification | No invoice totals, unit prices, supplier rates, payables/receivables, bank rows, or financial dashboards |
| Organization Admin | Organization setup status, pending invitations, enabled channel health and safe access-administration reminders | Invite/manage members if permitted; safe onboarding checklist | Admin status alone gives no financial read, approval or payable widget |
| Auditor (read-only) | Separate restricted evidence/audit overview: shared records, grant expiry/scope, permitted export status | Read-only timeline and authorized evidence links | Not the customer Overview dashboard; no tenant switch, mutation, approvals, financial discovery or unshared activity |
| Platform Administrator | Separate staff operations console, outside this customer dashboard | Service-health/operational work according to staff role | No default tenant-data access or customer financial dashboard; support access requires separate grant |

## 3. Default layouts

### Owner

1. First row: payable exposure (if authorized), pending reviews, unmatched AP invoices, open discrepancies.
2. Middle: reconciliation overview and due-date list, with same-currency totals.
3. Lower: recent investigations, activity and important notifications.
4. Actions: upload/import evidence, review assigned work, invite a teammate—only when allowed.

### Finance Manager

1. First row: assigned approvals, unresolved exceptions, unmatched payments, reconciliation completion.
2. Middle: payables and due dates only if capability allows; no net-cash or receivables projection.
3. Lower: recent investigations/activity and approved report/export status.
4. A “Needs my decision” queue must exclude items the actor cannot decide due to SoD.

### Bookkeeper / Accountant

1. First row: documents awaiting review, unmatched invoices, unmatched imported bank rows, processing failures.
2. Middle: reconciliation queue and exception reasons; optional payable balances only if explicitly granted.
3. Lower: recent activity and assigned investigations.
4. Quick actions: upload, import bank statement, open review queue. Never imply that a suggested match was approved.

### Procurement

1. First row: assigned PO/invoice tasks and delivery discrepancies.
2. Middle: evidence completeness and supplier-related exceptions with pricing fields filtered by permission.
3. Lower: safe activity/notifications and delivery work.
4. No bank or financial-summary card unless separately authorized; do not infer payment status.

### Receiver / capture-only

Use a mobile-first task landing rather than a finance overview: assigned delivery, capture/upload action, required evidence checklist, upload state and safe retry. Preserve blind-receiving masking across dashboard data, search, notifications, preview and destination. If no task is assigned, show a non-financial next step/help state.

### Read-only Auditor

Use the separate external-audit shell and grant-bound overview. Show scope, grant expiry and only explicitly shared evidence, audit timeline and permitted report/download state. Do not show general business KPIs or infer missing records outside the grant.

## 4. Cross-role consistency and transitions

- Same metric, formula, date basis and freshness semantics across roles; only authorized scope changes.
- When permission is removed, clear cached widget values before rerendering and avoid revealing a prior total in loading/error states.
- A user changing organization sees a new query context; never blend counts or financial values across tenants.
- Deep links from a card preserve filters but not sensitive values in the URL.
- Role/capability changes update visible widgets on next policy refresh; stale permissions do not persist in browser state.

## 5. Overwhelm and personalization limits

- Show at most four summary cards in the first row; select cards by role relevance and data availability.
- Keep user preferences to ordering/hideable non-critical widgets only; users cannot expose a prohibited metric through customization.
- Avoid duplicate representations of the same queue across cards, notifications and activity. The card links to the queue; the feed summarizes an event.
- Hide inactive, unavailable and deferred widgets rather than showing empty placeholders.
- Preserve one consistent “Overview” destination; role variants do not imply separate product editions.

## 6. Related specifications

- [Business Dashboard](./business-dashboard.md)
- [Dashboard Widget Specifications](./dashboard-widget-specifications.md)
- [Information Architecture](./information-architecture.md)
- [Navigation Hierarchy](./navigation-hierarchy.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Financial Data Components](./financial-data-components.md)

