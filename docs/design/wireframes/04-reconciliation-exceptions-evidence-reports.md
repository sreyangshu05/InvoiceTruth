# Wireframes 04 - Reconciliation, Exceptions, Evidence and Reports

## 17. Reconciliation workspace

Routes: `/t/:tenantSlug/reconciliation` and `/t/:tenantSlug/reconciliation/:matchId`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Reconciliation                                       |
|                       | [Candidates] [Unmatched] [Review] [Completed*]       |
|                       | Queue: Invoice | Supplier | State | Reason | [Open]  |
|                       +-----------------------------+--------------------------+
|                       | RECORD A / SOURCE           | RECORD B / SOURCE        |
|                       | PO / invoice / delivery     | Bank/payment evidence    |
|                       | Amount/date/qty/UOM        | Amount/date/reference     |
|                       | Evidence + candidate reason / alternatives            |
|                       | [Confirm] [Reject] [Defer] (only if authorized)         |
+-----------------------+--------------------------------------------------------+
```

- **Header/sidebar:** Shared shell.
- **Content hierarchy:** Queue tabs/filters; comparison workspace; rule/evidence reasons; action history.
- **Main information area:** Candidate source and linked evidence side by side, with currencies, quantities and state dimensions explicit.
- **Actions:** Inspect candidate, confirm/reject/defer if authorized, open discrepancy or evidence.
- **Data table/form:** Queue table and comparison rows; no user-editable computed totals.
- **Modal:** Confirmation summarizes relationship decision and effect; allocation is a separate authorized operation.
- **States:** Candidate loading; no candidates links to import/request evidence; engine failure shows failed run and safe rerun; success states candidate decision separately from verified/delivered/approved/settled.
- **Responsive:** Desktop comparison; mobile stepwise evidence cards with source and normalized value labels.

## 18. Discrepancy list

Route: `/t/:tenantSlug/exceptions`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Exceptions                                            |
|                       | [Open] [Assigned to me] [Awaiting evidence] [Resolved]|
|                       | [Category v] [Severity v] [Age v] [Assignee v]       |
|                       | Case | Category | Evidence gap | Owner | Age | [Open] |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Actionable counts, filters, neutral case list.
- **Actions:** Open case; assign/reassign if allowed; request evidence through detail.
- **Data table/form:** Category, severity, state, assignment, safe impact summary; no assertion of fraud.
- **Modal:** Assignment/reassignment confirm if target has consequences; no resolution dialog in list.
- **States:** Empty queue explains no open cases; no results clears filters; data failure not zero; success refreshes updated case.
- **Responsive:** Case cards show category/state/owner/age and one primary action.

## 19. Discrepancy detail

Route: `/t/:tenantSlug/exceptions/:exceptionId`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER: Exceptions / DSC-...         Status | Owner | [Assign] [More v]    |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | SUMMARY: category, compared values, reason, impact     |
|                       +-----------------------------+--------------------------+
|                       | SOURCE A                    | SOURCE B                 |
|                       | [Evidence preview/link]     | [Evidence preview/link]  |
|                       +-----------------------------+--------------------------+
|                       | Investigation notes / evidence requests / timeline     |
|                       | [Add note] [Request evidence] [Propose resolution]     |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Neutral discrepancy summary, source comparison, investigation activity, permitted next action.
- **Actions:** Add note, assign, request evidence, correct source, propose disposition/approval.
- **Data table/form:** Comparison values and append-only notes; no silent overwrites.
- **Modal:** Resolution confirmation requires disposition/reason; approval opens separate approval screen.
- **States:** Missing source links remain explicit; error preserves draft; success only says note/proposal saved; resolved requires command/approval completion.
- **Responsive:** Stacked source cards, persistent case status, notes form at end; keyboard navigation to evidence.

## 20. Evidence vault

Routes: `/t/:tenantSlug/audit`, `/t/:tenantSlug/evidence/:evidenceId`, `/t/:tenantSlug/exports`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Reports & Audit / Evidence                            |
|                       | Search/filter: Record | Event | Date | Type            |
|                       | Timeline: Actor | Event | Source version | Time       |
|                       | [Open source] [View provenance] [Request export]       |
|                       +-----------------------------+--------------------------+
|                       | SOURCE VIEW (when selected)| Hash/version/links       |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Search/timeline, event detail, exact source/version, provenance and export entry.
- **Actions:** Inspect source/history; request permitted export; download only with current authorization.
- **Data table/form:** Read-only event timeline and evidence references.
- **Modal:** Export scope confirmation; grant-expiry warning is inline.
- **States:** Empty timeline explains scope; missing file vs revoked permission are distinct; success means viewed/export job ready only, not evidence truth.
- **Responsive:** Timeline cards and source/provenance tabs; preserve chronology and read-only context.

## 21. Reports

Route: `/t/:tenantSlug/reports`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Reports & Audit                    [Export]           |
|                       | Report: Reconciliation health       As of [time]      |
|                       | [Date range v] [Status v] [Apply]                    |
|                       | [Matched] [Discrepant] [Unmatched] [Ready-to-pay*]   |
|                       | Trend/chart (optional) | Accessible data table         |
|                       | Definitions / freshness / source links                |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Report title/definition, date filters, key measures, accessible chart/table, freshness and export action.
- **Actions:** Apply filters; open authorized underlying queue; request core CSV/export.
- **Data table/form:** Metric table and report filters; financial values role-scoped.
- **Modal:** Export scope confirmation only; deferred report types are absent.
- **States:** Loading with filter preservation; empty range distinct from unknown data; error per query; success shows report freshness and scope.
- **Responsive:** Chart has table equivalent; filters collapse; metric cards stack; labels and units remain visible.

