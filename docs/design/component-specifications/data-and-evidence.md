# Component Specifications: Data and Evidence

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-014 - Component Library Architecture  
**Status:** Proposed specifications  
**Date:** 2026-12-01

## 1. Data tables

- **Purpose:** Compare, filter and act on structured records and financial evidence.
- **Props:** `columns`, `rows`, `getRowId`, `sort`, `filters`, `selection`, `pagination`, `density`, `loading`, `emptyState`, `onRowActivate`.
- **Variants / sizes:** Standard, compact/comfortable/spacious, selectable, sortable, server-paginated, responsive card fallback.
- **States:** Loading, populated, selected, sorted, filtered, empty, no results, partial/error.
- **Accessibility:** Semantic table headers and scope; sortable buttons announce sort direction; selection inputs labeled by record; row actions independently focusable. Do not use `role=grid` unless full grid keyboard behavior is implemented.
- **Interaction:** Sorting/filtering/pagination preserve stable record identity. Bulk actions report exact target count and require confirmation where consequential. Financial math and authorization stay outside the table.
- **Responsive:** Keep key identifiers, amount, status and actions. Use labeled cards or explicit horizontal scroll; preserve column headers and keyboard navigation. Do not shrink text below the typography system minimum.

## 2. Dialogs

- **Purpose:** Handle focused decisions or short tasks without losing page context.
- **Props:** `open`, `title`, `description`, `size`, `dismissible`, `primaryAction`, `secondaryAction`, `onOpenChange`, `busy`.
- **Variants / sizes:** Confirm, form, informational; small 400px, medium 560px, large 800px max width.
- **States:** Closed, open, validating, submitting, success, failure, unknown outcome.
- **Accessibility:** Modal dialog semantics, labelled title/description, focus trap, initial focus, Escape behavior where safe, and focus restoration to trigger.
- **Interaction:** No nested modal. Destructive/financial confirmations state exact target, effect, amount/currency and reason. During submission prevent duplicate actions; unknown outcome requires status lookup.
- **Responsive:** Bounded by viewport with safe gutters and max height; body scrolls independently; on narrow view use near-full-screen sheet with visible actions.

## 3. Drawers

- **Purpose:** Show navigation or contextual content while retaining the current page.
- **Props:** `open`, `side`, `title`, `size`, `modal`, `dismissible`, `onOpenChange`, `children`.
- **Variants / sizes:** Navigation drawer, record detail/context drawer; small/medium/large constrained widths.
- **States:** Closed, open, loading, error, focus within, dismissing.
- **Accessibility:** Modal drawers trap/restore focus and expose dialog semantics; nonmodal side panels remain in logical tab order and have a heading/landmark.
- **Interaction:** Escape/outside dismissal only when unsaved/consequential state allows; preserve selected record and scroll. Do not put full reconciliation investigation into a cramped context drawer.
- **Responsive:** Navigation drawer on narrow screens; contextual desktop drawer becomes full-screen/route-level on mobile when evidence requires space.

## 4. Document viewers

- **Purpose:** Inspect an authorized source document and relate it to extracted or business data.
- **Props:** `documentId`, `sourceUrl` (short-lived/authorized only), `pageCount`, `currentPage`, `zoom`, `rotation`, `highlights`, `readOnly`, `onPageChange`, `onZoomChange`.
- **Variants / sizes:** Read-only preview; evidence comparison with extraction pane; unsupported/blocked document state.
- **States:** Loading, ready, page change, unsupported, access denied, scan/quarantine pending, processing, failed.
- **Accessibility:** Viewer controls have labels and keyboard support; document title/type/page are text. Provide accessible text/transcript or fallback download when legally/technically available. Do not rely on highlighted color alone.
- **Interaction:** Source is immutable/read-only. Preserve source-to-field association and page/region identity. Authorization and secure URL issuance are owned by the feature/data layer; never expose persistent signed URLs in logs or routes.
- **Responsive:** Desktop may use source/data split; tablet keeps split only if usable; mobile uses source/extraction tabs or sequential review. Keep selected page/field when switching.

## 5. Financial summary components

- **Purpose:** Present a scoped total, balance, variance or reconciliation measure with supporting context.
- **Props:** `amount`, `currency`, `unit`, `period`, `asOf`, `comparison`, `source`, `freshness`, `state`, `breakdown`, `onOpenDetails`.
- **Variants / sizes:** Single KPI, comparison pair, grouped financial summary, variance/aging summary.
- **States:** Loading, available, stale/partial, unavailable, mixed currency/unit, zero, negative, missing.
- **Accessibility:** Include label, currency/code, period/as-of date and sign/direction in text. Use tabular numerals; chart/colour is supplementary. Missing is not zero.
- **Interaction:** Component displays supplied authoritative or explicitly labeled cached data; it does not calculate financial truth, combine incompatible currencies, or claim settlement. Detail link is permission-checked by the feature.
- **Responsive:** Stack comparisons and expose each label/value; never truncate amount/currency precision; maintain text size and localized formatting.

Financial-specific table and summary behavior is further defined in [Data Table Specification](../data-table-specification.md) and [Financial Data Components](../financial-data-components.md).

