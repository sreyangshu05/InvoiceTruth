# Wireframes 02 - Dashboard and Documents

V1 authenticated workspace screens. Shared organization header and capability-filtered sidebar apply as described in the [wireframe index](../wireframe-index.md).

## 6. Main dashboard / Overview

Route: `/t/:tenantSlug/dashboard`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER: Organization | Search | + Upload / Import | Notifications | User  |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Overview                         Updated: [time]       |
| > Overview            | [Needs review 12] [Exceptions 4] [Unmatched 8]           |
|   Documents           | [Ready-to-pay* 3] [Age buckets]                         |
|   Purchasing          +--------------------------------------------------------+
|   Deliveries          | ATTENTION NEEDED                                       |
|   Payments            | ! Possible duplicate | Supplier | Age | [Review]       |
|   Reconciliation      | ! Quantity variance  | PO/Inv   | Age | [Open]         |
|   Exceptions          +--------------------------------------------------------+
|   Tasks               | RECENT ACTIVITY / IMPORT STATUS                         |
|   Reports & Audit     | Document | State | Last update | [Open]                |
|   Settings*           +--------------------------------------------------------+
+-----------------------+--------------------------------------------------------+
*Show only if authorized; summary is not a payment action.
```

- **Header:** Organization, global search, authorized quick actions, notifications, profile.
- **Sidebar:** Primary workspace areas; capability-filtered.
- **Content hierarchy:** Role-safe summary, actionable exceptions/tasks, recent durable activity.
- **Main information area:** Metric cards link to authoritative lists; queue rows show status/age and next step.
- **Actions:** Open queue, assigned task, upload/import when authorized.
- **Data table/form:** Compact exception/activity tables; no freeform form.
- **Modal:** None; action confirmation occurs in owning workflow.
- **States:** Per-card loading and freshness; empty onboarding guidance; service error per widget (never zero fallback); success refreshes server data.
- **Responsive:** Cards stack; activity rows become labeled cards; no financial summaries for Receiver.

## 7. Document list / DocumentHub

Route: `/t/:tenantSlug/documents`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Documents                         [Upload documents]  |
|                       | [Search ref/supplier...] [Type v] [Status v] [Date v] |
|                       |--------------------------------------------------------|
|                       | Select | Document | Type | Supplier | State | Updated |
|                       | [ ]    | INV-...  | Bill | ...      | Review| ...     |
|                       | [ ]    | PO-...   | PO   | ...      | Ready | ...     |
|                       | [ ]    | ...      | ...  | ...      | ...   | ...     |
|                       | [Pagination / result count]                            |
+-----------------------+--------------------------------------------------------+
```

- **Header/sidebar:** Shared workspace shell.
- **Content hierarchy:** Page title/upload CTA; search and filters; results; pagination.
- **Main information area:** Authorized inbox; status labels distinguish quarantine, queued, needs review, duplicate and complete.
- **Actions:** Open document; upload; safe selection/batch action only when supported.
- **Data table/form:** Sortable table; fields/columns omitted by server according to role; no record means empty state not zero row.
- **Modal:** Upload opens dedicated page or drawer; confirm only for supported bulk action.
- **States:** Table skeleton; no documents with authorized upload action; no search results with clear filters; parse/scan error per item; upload accepted does not equal OCR success.
- **Responsive:** Cards with type/reference/status/date; filters in accessible sheet; upload remains prominent.

## 8. Document detail

Route: `/t/:tenantSlug/documents/:documentId`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Documents / INV-...                 [More actions v]  |
|                       | State: Needs review | Source version v1 | [Review]     |
|                       +-----------------------------+--------------------------+
|                       | SOURCE PREVIEW              | RECORD SUMMARY           |
|                       | [Page 1 of n] [Zoom]        | Supplier: ...            |
|                       |                             | Doc type/status: ...     |
|                       | [Original PDF/image]        | Extracted fields (read)  |
|                       |                             | Linked PO / delivery     |
|                       +-----------------------------+--------------------------+
|                       | Tabs: Versions | Linked evidence | Processing history   |
+-----------------------+--------------------------------------------------------+
```

- **Header/sidebar:** Shared shell; breadcrumb to Documents.
- **Content hierarchy:** Record identity/status, source and summary, linked records, versions/history.
- **Main information area:** Exact immutable source preview adjacent to record metadata; separate processing and business states.
- **Actions:** Review extraction, open linked PO/delivery/reconciliation, download authorized version.
- **Data table/form:** Related evidence list and version history; no inline mutation of original document.
- **Modal:** Reprocess confirmation only if authorized; file actions confirm destructive/irreversible intent.
- **States:** Source and metadata load independently; quarantine prevents preview; missing preview provides safe retry; duplicate links only authorized existing record; success shows queued/review state.
- **Responsive:** Source/summary switcher or stacked layout; retain page position and return link.

## 9. OCR review / TruthOCR

Route: `/t/:tenantSlug/documents/:documentId/review`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER: Document / INV-...                 [Save correction] [Leave review] |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | SOURCE PAGE                         EXTRACTED FIELDS   |
|                       | [Page -] [Zoom] [Rotate]          Supplier [value]    |
|                       | +-------------------------+        Invoice # [value]  |
|                       | | highlighted source     |        Date [value]       |
|                       | | region for selected    |        Total [value]      |
|                       | | field                   |        Confidence/reason  |
|                       | +-------------------------+        Lines [expand]     |
|                       | [Previous field] [Next field]    [Version diff]       |
+-----------------------+--------------------------------------------------------+
```

- **Header/sidebar:** Shared workspace shell; sticky save/leave controls.
- **Content hierarchy:** Source locator and structured fields; field confidence and reason; version/diff context.
- **Main information area:** Field selection scrolls/highlights source region; correction is a new metadata version.
- **Actions:** Save correction, mark reviewed if policy supports, reclassify, leave unresolved/request evidence.
- **Data table/form:** Editable extraction fields and line-item grid; original source is read-only.
- **Modal:** Unsaved-changes confirmation; version conflict resolved in comparison dialog/panel.
- **States:** Source/fields loading separately; no extraction gives manual review/retry; OCR failure keeps original; save conflict preserves draft; success displays new version and downstream processing.
- **Responsive:** Desktop side-by-side; mobile tabs “Source” and “Fields,” with persistent selected field/page context; keyboard navigation supported.

