# InvoiceTruth Dashboard Widget Specifications

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-020 - Business Dashboard & BusinessPulse Design  
**Status:** Proposed widget contracts; finance-policy approval pending  
**Date:** 2026-12-01

## 1. Shared widget contract

Every widget has a stable title, measure definition, authorized scope, applicable period/snapshot basis, source/freshness, current state and safe destination. Financial amounts come from authoritative decimal values and carry an explicit ISO currency. Widgets do not aggregate currencies, infer missing data as zero, authorize an action, or make a partial data set look complete.

| State | Required presentation |
|---|---|
| Loading | Labeled skeleton and accessible progress announcement |
| Available | Value, definition, scope/time basis and source freshness |
| Zero | Explicit numeric zero only for a successful, complete query |
| Empty | No records in this viewer's authorized scope; safe next action where useful |
| Missing | Not provided/not configured, with the cause and setup link if authorized |
| Partial | Mark partial and identify missing source/data; suppress derived totals that imply completeness |
| Stale | Last successful as-of time and refresh action |
| Error | Per-widget error, safe retry and sanitized correlation reference |
| Forbidden | Clear cached value; omit widget or show a safe access notice without exposing prior data |

Quick links are destination hints only. Target routes and records are re-authorized server-side.

## 2. Widget catalog

| ID | Widget | Default measure | Time/snapshot basis | Typical destination |
|---|---|---|---|---|
| DW-01 | Documents processed | Count of distinct evidence documents with processing completed | Selected processing-completion period | Documents |
| DW-02 | Pending document reviews | Count of open review tasks visible to viewer/authorized queue | Current open queue snapshot | Documents/review queue |
| DW-03 | Unmatched invoices | Count of eligible AP invoices currently in unmatched state | Current state snapshot; period filter only when explicitly selected | Purchasing/invoice queue |
| DW-04 | Unmatched payments | Count of imported AP bank rows/payment records without an eligible association | Current imported-data snapshot | Payments/reconciliation |
| DW-05 | Outstanding payables | Authoritative open AP amount after permitted adjustments and posted allocations | As-of balance, not a period total | Payables/invoices |
| DW-06 | Outstanding receivables | Not available in V1; no zero placeholder | Deferred AR/O2C | None in V1 |
| DW-07 | Delivery discrepancies | Count of open documentary/quantity discrepancy items | Current open issue snapshot or selected created-date period | Deliveries/Exceptions |
| DW-08 | Reconciliation completion | Reconciled eligible records divided by complete eligible cohort | Explicit cohort period and as-of time | Reconciliation |
| DW-09 | Recent activity | Authorized audit/business events | Most recent N events within policy | Relevant authorized record/audit view |
| DW-10 | Upcoming payment deadlines | Count/list of eligible invoice due dates, outstanding balance and currency | Due-date window, as-of balance | Invoice detail/queue |
| DW-11 | Recent investigations | Recent/open discrepancy cases with status, reason, age and assignee | Created/updated time; label choice | Exceptions |
| DW-12 | Important notifications | Count/list of actionable, authorized unread/active items | Current notification state | Authorized task/record |

## 3. Individual specifications

### DW-01 — Documents processed

- **Definition:** Distinct evidence documents whose processing reached a completed state during the selected period. Do not count retries as multiple documents; define treatment of reprocessing/version updates in the product metric contract.
- **Display:** Count, selected period, “processed” state definition, and last data update. If OCR/extraction failed or is awaiting human review, do not call it completed without explicit definition.
- **Access:** Only document metadata the user can discover; exclude hidden files/tenant data.
- **Actions:** Open Documents with the same safe period filter; upload only if authorized.
- **States:** No documents is distinct from processing failure, pending queue, partial ingestion or unavailable data.

### DW-02 — Pending document reviews

- **Definition:** Count of actionable open document-review tasks within viewer's assigned or explicitly granted queue. Do not count unassigned or inaccessible tasks.
- **Display:** Count, oldest item age when useful, urgency/reason and assignment state. Do not expose OCR source text in the card.
- **Action:** Open the authorized review queue.
- **States:** Empty copy says there is no review work in this scope; task retrieval error is separate.

### DW-03 — Unmatched invoices

- **Definition:** Eligible supplier AP invoices currently lacking a confirmed allowed relationship under the current reconciliation state; exclude void/duplicate and other policy-ineligible records from the count and disclose filter basis.
- **Display:** Count, as-of time, and optional reason breakdown (no PO/evidence, candidate, missing evidence, discrepancy) only when data is complete.
- **Action:** Open the invoice/reconciliation queue.
- **Do not:** Treat a probable candidate as a match, or imply that “matched” means approved/paid.

### DW-04 — Unmatched payments

- **Definition:** Imported AP bank transactions/payment evidence with no eligible confirmed relationship/allocation under the selected V1 policy. Clearly separate transaction match state from settlement.
- **Display:** Count of rows or records—never a sum unless a separate authorized, currency-scoped amount is explicitly designed. Show import/source freshness.
- **Access:** Finance/payment/reconciliation capabilities; Receiver and unprivileged Procurement views must not contain bank values.
- **Action:** Open Payments/Reconciliation queue, not payment execution.
- **States:** No import yet is “Not configured/No import,” not zero unmatched; stale imports show last import time.

### DW-05 — Outstanding payables

- **Definition:** Sum of eligible AP liability balances after approved adjustments and posted allocations, from an authoritative as-of projection. Reconciliation match alone cannot reduce the balance; payment execution is not provided.
- **Display:** Exact decimal and currency; split into one total per currency where necessary, or require a currency filter. Include as-of time and a link to included records.
- **Exclude:** Voids, duplicates and records excluded by the approved financial-reporting contract. Do not exclude merely because an invoice matched or was approved.
- **Access:** Explicit financial read capability at record/field level. Organization Admin has no implicit financial access.
- **States:** If any liability source is incomplete/stale, mark partial/stale and do not call the total verified.

### DW-06 — Outstanding receivables

- **V1 behavior:** Do not render a card, zero, teaser, or blank chart slot. AR/O2C and customer import are outside V1.
- **Future behavior:** Only after product approval, implementation and authorization: define invoice/customer scope, credit/refund treatment, currencies, as-of calculation and permissions. Never re-use AP payable formulas or labels.

### DW-07 — Delivery discrepancies

- **Definition:** Open documentary evidence, quantity or receipt-review issues in authorized delivery/exception scope.
- **Display:** Count; optional breakdown by reason and age; explicit state label such as “Evidence review” or “Quantity variance.”
- **Action:** Open delivery evidence or exception case, preserving queue state.
- **Do not:** Claim physical delivery was verified or failed solely from document matching.
- **Access:** Receiver sees only assigned/branch-scoped evidence and no price, invoice-total or bank data; Procurement sees permitted procurement context.

### DW-08 — Reconciliation completion

- **Definition:** `count(eligible records in reconciled state) / count(all eligible records in the explicitly defined cohort)`. The calculation is illustrative until the owner defines cohort membership and denominator rules.
- **Display:** Numerator/denominator and percentage; named cohort, period field, currency/record-type scope and as-of time. Provide counts by candidate, matched, discrepant, resolved and reconciled only where the cohort supports them.
- **Suppress:** Percentage if denominator is unknown, sources are incomplete, or eligibility changed during the query; show “Not available” with the reason.
- **Do not:** Equate reconciled with paid, delivered, accepted, tax-filed, or complete books.
- **Action:** Open the matching queue filtered to the same cohort.

### DW-09 — Recent activity

- **Definition:** Authorized audit/business events from the selected period, ordered by event timestamp. Page views are not activity events.
- **Display:** Safe actor display, event verb, safe object reference, status and timestamp; protect PII and financial details by role.
- **Action:** Open the canonical record if currently authorized; otherwise omit or show a safe revoked-access state.
- **States:** Empty period, delayed event stream, partial feed and retrieval error have distinct messages.

### DW-10 — Upcoming payment deadlines

- **Definition:** Eligible open supplier invoices whose recorded due date falls in a configured upcoming window. Due date is not a scheduled transfer or payment promise.
- **Display:** Invoice/supplier safe identifier, due date, outstanding amount and currency only when authorized; order by due date and then defined tie-breaker.
- **Access:** Financial read capability. Procurement and Receiver do not see balances by default.
- **Action:** Open invoice evidence or reconciliation task; no “pay” action.
- **States:** Missing due date is not overdue; all date comparisons use the tenant/business calendar policy. Explain the as-of time.

### DW-11 — Recent investigations

- **Definition:** Recent/open discrepancy or investigation cases visible to the current user, ordered by latest meaningful event.
- **Display:** Reason, status, age, assigned owner if permitted and evidence links. Avoid exposing comments or amounts beyond field scope.
- **Action:** Open case; action buttons appear only when the user can perform them and SoD permits.
- **States:** No cases, no assigned cases, stale assignments and load failure remain distinct.

### DW-12 — Important notifications

- **Definition:** Current actionable notices that are still relevant and authorized, such as assigned review/approval work or processing/import failure. Do not duplicate every activity event.
- **Display:** Concise message, event time, unread/active status and safe reference. Unread count is per-user presentation, not business/audit state.
- **Action:** Open destination after authorization check; mark read only under notification policy.
- **States:** Empty, stale/revoked target, delayed delivery and service error each have explicit text.

## 4. Period and amount formatting

- Each widget declares the date field it filters (processed-at, created-at, due-date, imported-at, event-at). Keep this visible.
- Use tenant timezone for instants; keep business date-only fields date-only.
- Amounts use exact decimals, explicit ISO currency, currency-specific precision and tabular numerals. Never use a currency symbol without a code where ambiguity exists.
- Do not add a percent change unless comparison period, source completeness and formula are defined; always show the baseline/context.

## 5. Related specifications

- [Business Dashboard](./business-dashboard.md)
- [Dashboard Role Variations](./dashboard-role-variations.md)
- [Financial Data Components](./financial-data-components.md)
- [Financial Formatting Guidelines](./financial-formatting-guidelines.md)
- [Money and Currency Policy](../architecture/money-and-currency-policy.md)
- [Reconciliation State Machine](../architecture/reconciliation-state-machine.md)
- [Role and Permission Model](../architecture/role-permission-model.md)

