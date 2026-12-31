# InvoiceTruth Responsive Design

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-033 - Responsive, Accessible & Interaction Design  
**Status:** Proposed responsive system; validate in implementation  
**Date:** 2026-12-01

## 1. Purpose and principles

Every core InvoiceTruth journey must remain usable across supported viewport sizes, touch, keyboard and assistive technology. Reflow content according to available space and task needs, not device labels. Preserve meaning, authorization, record context and safe action availability when layouts change.

Use the canonical breakpoints in [Responsive Breakpoints](./responsive-breakpoints.md) and [Spacing Tokens](./tokens/spacing-tokens.json). Breakpoints are starting points; components may reflow sooner. Avoid page-level horizontal scrolling. Never hide required fields, financial meaning, evidence provenance, validation or the only way to complete an action.

## 2. Viewport profiles

| Profile | Suggested width | Shell and layout | Typical content behavior |
|---|---:|---|---|
| Mobile / narrow | <=480px | 56px header; off-canvas navigation drawer; 16px page gutter; single-column forms/cards | Prioritize capture, assigned work and focused review; labeled record cards; section/viewer switchers |
| Large mobile / small tablet | 481-767px | Narrow shell behavior; use available width without forcing desktop sidebar | Two-column summaries only when labels/values fit; otherwise stack; filters in accessible panel |
| Tablet | 768-1199px | 64px header; sidebar collapses to 72px or becomes a drawer; 20px gutter | Two-column grids; master/detail or one-comparison-at-a-time layouts |
| Laptop / desktop | 1200-1439px | 64px header; 248px expanded sidebar; 24px gutter; 12-column content grid | Multi-pane workspaces and semantic tables; fit content without compressing financial values |
| Wide desktop | >=1440px | Same shell; content width remains capped and centered where appropriate | Use extra space for evidence comparison and optional detail, not oversized line lengths |

Test at 480, 768, 1200 and 1440px boundaries, immediately below/above each, and at intermediate widths. At 200% zoom, treat the resulting layout as narrow even on a desktop monitor.

## 3. Shell and navigation adaptation

- **Desktop/laptop:** Keep the labeled main sidebar expanded by default. Allow an explicit collapse control with `aria-expanded` and an accessible name; collapsed icons retain accessible labels and tooltips on hover/focus.
- **Tablet:** Collapse to a labeled 72px rail or use a drawer when the content requires space. Preserve active destination, organization context and a visible route to search, notifications and profile.
- **Mobile:** Use an off-canvas modal navigation drawer with a visible Menu button, Escape dismissal, focus containment while open, focus return on close, and a clear current page. Do not use a permanently icon-only rail.
- Keep organization identity visible; show a switcher only when multiple authorized memberships exist. On tenant switch, clear prior tenant data and overlay state before rendering the new tenant.
- Menus and utility actions must work by touch and keyboard. Hover must never be the only way to expose a required navigation path or action.

## 4. Content, tables and data presentation

### Tables

1. Prefer desktop semantic tables for comparison, sorting and dense records.
2. At tablet widths, hide only explicitly optional columns or allow a clearly signaled, keyboard-scrollable table region with row identity and headers retained.
3. On mobile, prefer a labeled card/key-value representation in a meaningful reading order. Keep record identity, currency/unit, status, date basis and essential action visible.
4. If horizontal scrolling remains necessary, confine it to the table region, label that region, expose a scroll hint, retain header/row associations and never require horizontal scrolling for the entire page.
5. Do not truncate the only amount, currency, record identifier or state explanation. Long values may wrap or expose an explicit detail view.
6. Filters and bulk actions move into a clearly labeled panel; selection scope and selected count remain visible.

### Mobile data presentation

- Preserve exact value, sign, currency code, unit, source and period/as-of semantics for financial figures.
- Separate missing, zero, stale, partial, unavailable and not-applicable states.
- Avoid color-only status, unlabeled values, hover-only tooltips and hidden overflow actions.
- Use compact, scannable information hierarchy; defer secondary metadata to a clearly labeled expandable section.
- Keep bulk/high-impact actions explicit and available only when authorized; never convert a desktop hover action into an accidental swipe action.

## 5. Document preview and evidence review

- **Wide desktop:** Source preview and metadata/extraction panel may be side by side. Keep page/zoom controls close to the source and preserve selected field/source context.
- **Tablet:** Keep split view only when both panels remain usable; otherwise let the user switch between labeled Preview and Details/Fields sections.
- **Mobile:** Use a source/details switcher or sequential review. Preserve page, zoom, selected field and scroll position when switching. Keep download/correction/reprocess separate and capability-gated.
- Do not shrink source text to fit. Allow zoom/pan of the preview independently of browser zoom and support keyboard controls.
- Announce page changes and preview errors. Source and metadata may load independently; no stale document is shown while a new one loads.
- Never make drag/drop the only upload path; provide file picker and supported camera/gallery alternatives. Keep per-file status and retry/removal actions readable.

## 6. Reconciliation workspace adaptation

- **Wide desktop:** Candidate/list panel, central source comparison and evidence/detail panel can coexist; maintain clear relationship labels and source/version attribution.
- **Laptop:** Keep the selected anchor and one or more counterpart records visible where practical; allow collapsible evidence/context panes rather than compressing comparison text.
- **Tablet:** Use master/detail: candidate/anchor list, then selected record with a counterpart selector. Preserve selection and comparison row when opening evidence.
- **Mobile:** Use a labeled record-card sequence and counterpart selector (invoice, PO, delivery, payment). Each comparison card shows source values, normalized values, variance basis, currency/unit, result and evidence link. Do not collapse materially different currencies or units into an unlabeled figure.
- Approval, allocation, correction and verification actions must remain distinct and require explicit context. A candidate or confidence score never becomes a verified financial fact due to responsive layout.
- Focus returns to the originating comparison row after preview/detail navigation. A selected item remains programmatically identifiable.

## 7. Forms, dialogs and actions

- Forms become one column at narrow widths; group related fields without changing reading/tab order.
- Keep labels, helper text, required markers, inline errors and error summary in the same logical sequence. Do not place form errors solely in a toast.
- Dialogs are width-capped on desktop/tablet and may become a near-full-screen sheet on mobile. Keep title, consequence, primary action and cancel/close visible; allow the body to scroll.
- Prevent sticky headers, drawers, virtual keyboards and software zoom from obscuring the focused field, error, dialog action or page heading.
- Make touch targets at least 44x44 CSS px where practical; WCAG 2.2 AA minimum target-size evaluation applies with its defined exceptions. Provide adequate spacing between adjacent destructive actions.
- Do not hide critical actions in hover, swipe, long-press or a pointer-only context menu.

## 8. Responsive validation matrix

| Journey | Required checks at mobile/tablet/desktop |
|---|---|
| Sign-in and recovery | Keyboard/virtual keyboard, zoom, errors, password visibility, provider handoff and return focus |
| Organization setup and invitations | Single-column fields, step/progress context, recipient/role confirmation, safe retry |
| Document upload and search | File picker/camera alternative, per-file progress, duplicate/failed states, filters, accessible results |
| OCR review and correction | Source/field switching, source provenance, confidence/warnings, save/retry and no lost context |
| Reconciliation and approval | Comparison values/units, evidence links, decision consequences, no hidden action or status conflation |
| Discrepancy investigation | Evidence, assignment, comments and resolution/approval remain readable and distinct |
| Reports and exports | Filters and applied scope, chart equivalent table, exact currency/freshness, export permission and job status |
| Settings and integrations | Tenant context, permissions, scopes/consent, impact review, high-risk confirmation |
| AdminControl | Separate staff context, support grant bounds/expiry, configuration diff and confirmation remain explicit |

For each journey, test keyboard-only and touch operation, 200% zoom, long/localized text, large/negative financial values, multiple currencies, empty/loading/error/partial states, and permission changes. Record issues per breakpoint and verify corrections on rendered layouts.

## 9. Related specifications

- [Responsive Breakpoints](./responsive-breakpoints.md)
- [Application Shell](./application-shell.md)
- [Data Table Specification](./data-table-specification.md)
- [Document Viewer Specification](./document-viewer-specification.md)
- [Reconciliation Comparison Layout](./reconciliation-comparison-layout.md)
- [Accessibility Specification](./accessibility-specification.md)
- [Interaction Guidelines](./interaction-guidelines.md)
- [Component State Matrix](./component-state-matrix.md)
