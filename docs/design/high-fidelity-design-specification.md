# InvoiceTruth High-Fidelity Design Specification

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-008 - High-Fidelity Visual Design  
**Status:** Proposed high-fidelity design for stakeholder approval; not formally approved  
**Date:** 2026-12-01

## 1. Design status and scope

The PRD is pending sign-off, the consolidated P01-024 architecture blueprint is not present, and P02-001's Evidence-first Ledger identity/tokens are recommendations with approval pending. This package translates those recommendations into a concrete, reviewable high-fidelity proposal. It must not be described as formally approved until the product owner/stakeholders approve it.

- [High-fidelity screen gallery](./high-fidelity-screens/prototype.html) is a static, self-contained HTML prototype with all 25 P02-007 screen concepts; it uses synthetic data and no external assets.
- [Design token architecture](./design-tokens.md) and its [JSON source files](./tokens/) define the proposed token system; [CSS mapping](./high-fidelity-screens/tokens.css) consumes it in the gallery.
- [Visual Review](./visual-review.md) records screen coverage, design constraints and unresolved approval/accessibility gates.
- Deferred pages are present only to review future layout patterns and are explicitly marked V1.5, conditional, TBD or Staff-only. They must not be exposed in V1 navigation before approval and implementation.

The design changes presentation only. It does not change product scope, API contracts, authorization, domain state, data model or architecture.

## 2. Visual foundation

### Design principle

Use the **Evidence-first Ledger** direction: calm surfaces, deep ink hierarchy, restrained teal actions, compact but readable financial tables, and source evidence adjacent to extracted or computed values. Prefer typography, spacing and explicit labels over gradients, ornamental charts or elevated cards.

### Token source

The [JSON token collection](./tokens/) is canonical and extends the initial proposals in [Visual Identity](./visual-identity.md). `tokens.css` maps semantic values to CSS custom properties for the static gallery. Components should use semantic/component names rather than arbitrary values. Values remain proposals; rendered component states still need contrast and accessibility testing.

| Category | Proposed baseline |
|---|---|
| Primary canvas | `#F5F7F8` |
| Content surface | `#FFFFFF` |
| Main ink | `#17324D` |
| Secondary ink | `#35536B` |
| Primary action / link | `#006B64` |
| Information | `#245B8F` |
| Warning | `#7A4B00` on `#FFF3D6` |
| Blocking/error | `#9B2C2C` on `#FCE8E6` |
| Verified | `#24613B` on `#E8F4EA`; only for a precisely scoped verified state |
| Borders | `#7D8F9B` for control boundaries; lighter separators only where not essential |
| Type | Inter candidate, then system sans fallback; tabular numerals for money/quantity |
| Radius | 4–8px; dialogs/cards avoid pill styling |
| Elevation | Border and whitespace first; restrained shadow only for overlays |

### Typography

- Use Inter where bundled/licensing and glyph coverage are approved; otherwise use `system-ui, -apple-system, "Segoe UI", sans-serif`.
- Page title 24–28px/1.25, section title 18–20px/1.35, body 14–16px/1.5, table data 13–14px/1.45, helper 12–13px/1.4. Do not reduce type to fit more columns.
- Sentence case for labels; short uppercase only for compact reference/kicker text.
- Use `font-variant-numeric: tabular-nums` for aligned figures. Preserve source identifiers exactly; truncation must retain copy/search access.

### Spacing and layout

- 4px base grid; tokens at 4, 8, 12, 16, 20, 24, 32, 40 and 48px.
- Desktop app frame target: 1440px artboard, 64px header, 248px sidebar, 24px page gutter, content max width 1440px; dense work areas may use full remaining width.
- Main control height 40px; compact table rows 44–48px; core touch targets at least 44px on mobile.
- Separate data groups with whitespace and section headings, not nested cards. Keep one primary action per page/decision context.
- Responsive breakpoints are starting points: 1200px wide desktop, 768px tablet, 480px narrow mobile. Validate with content reflow and browser zoom, not device names alone.

## 3. Application chrome and visual hierarchy

### Authenticated header and sidebar

- Header: active organization switcher (only when multiple memberships exist), global search, authorized quick action, notifications, help and profile.
- Sidebar: Overview, Documents, Purchasing, Deliveries, Payments, Reconciliation, Exceptions, Tasks and Reports & Audit; Settings only where applicable. Capability-filter the destinations; never treat visibility as authorization.
- Current route uses an opaque text label and a restrained selected background/border. Focus state is visible and distinct from selected state.
- On mobile, use a menu drawer with current organization/page and persistent access to search, notifications and profile; avoid icons without accessible labels.
- Restricted external auditor uses a separate read-only shell with explicit scope and expiry. Platform staff use a separate identity/app.

### Financial tables

- White surface on neutral canvas, clear header band, fine separators, aligned labels/values and tabular numerals.
- Keep currency code/symbol, debit/credit direction, quantity/UOM, status and source reference visible. Do not rely on color for sign or direction.
- Freeze only the minimum useful header/identifier columns; horizontal overflow cannot hide the primary action or row meaning.
- Right-align numeric amounts, align decimals, do not aggregate incompatible currencies or units, and show “Not provided”/“Needs review” rather than zero for missing data.
- Row actions are named text or an accessible menu. High-impact actions remain in record detail with effect/reason context.

### Evidence comparison and document preview

- Desktop: document/source pane (about 55%) and extraction/record pane (about 45%) with independent scrolling and one shared selected field.
- Source header includes document type, page number, zoom/rotate and version; extraction fields show value, source location, confidence/reason and review state.
- Field selection highlights source region with outline plus label; color alone is not used. Original source remains visibly read-only.
- Mobile: source and extracted field tabs or step sequence; preserve selected field/page when switching; never shrink source to an illegible thumbnail.

### Status and notification system

Statuses use semantic token + explicit text + optional icon. Never use a green pill to mean generic success. Keep `candidate`, `matched`, `verified`, `approval pending`, `approved`, `delivery/receipt`, `allocated` and `settled` distinct.

- Neutral: queued/processing/not started.
- Information: source updated/policy note.
- Warning: needs review, possible duplicate, missing evidence.
- Blocking: upload rejected, conflicting evidence, action blocked.
- Complete: evidence verified/export ready only when that exact condition is true.
- Notification center is persistent and task-linked; toast can supplement but cannot be the only evidence of a sensitive action.

## 4. Component styling and interactions

| Component | High-fidelity treatment |
|---|---|
| Primary button | Teal fill, white text, 40px minimum height; one per decision area; clear disabled/loading text |
| Secondary button | White/surface with visible border and ink text; use for safe alternative or navigation |
| Destructive/blocking action | Explicit red text/icon with confirmation; never style as a default primary action |
| Text input/select | Surface fill, visible 1px boundary, 40px target, persistent label, helper/error association |
| Status badge | Text and optional icon, low-saturation semantic background; never color-only |
| Table | Clear column headings, tabular numerals, 44–48px rows, visible row focus/selection, responsive card fallback |
| Dialog | Narrow single-purpose overlay, explicit title/body, primary and cancel actions, focus trap/restore; no nested modal |
| Side panel | Only for lightweight context; evidence investigation remains a full-page workflow |
| Chart | Restrained 2D chart only when it answers a task; always paired with accessible table/data labels |
| Empty state | Plain explanation, one authorized next step, no decorative illustration required |
| Error state | What failed, persistence/outcome, retry safety and next action; sanitized correlation ID as appropriate |

### Forms and confirmation

- Forms show labels, validation summary, field-level error and preserved safe input.
- Confirmation summarizes exact target, effect, currency and reason before approval, waiver, allocation, export, revocation or role change.
- A timeout yields “Checking status” until the durable outcome is queried; do not invite an unsafe duplicate submit.
- Success messages describe what was saved or queued, not implied business outcomes.

## 5. Responsive and dark-theme treatment

### Responsive

- Desktop supports multi-column evidence comparison and dense tables.
- Tablet allows the sidebar to collapse while retaining breadcrumbs, search and page actions.
- Mobile prioritizes capture, assigned tasks and single-record review; use labeled cards for tables and stepwise compare for wide evidence.
- At 200% zoom/reflow, controls, table details and dialogs remain usable; no primary action is clipped or reachable only via horizontal pan.

### Dark theme

Light is the **initial/recommended** theme. Dark mode is a candidate for review because P02-001 explicitly defers final dark-theme implementation. The CSS includes a tokenized dark palette only to evaluate contrast/semantic parity; it is not an approval to ship the theme.

- Keep document pages source-faithful; dark chrome must not invert the original source image.
- Preserve semantic status wording, borders and focus; do not merely invert colors.
- Review monetary table readability, warning/error contrast, selected/focus states, charts and embedded preview separately.
- User preference may be considered later; do not infer system preference until the complete interaction and accessibility review passes.

## 6. Screen collection and design mapping

The static prototype includes all 25 screens from [P02-007](./wireframe-index.md). The screen gallery is interactive only for switching the presented screen and toggling a review-only dark theme; it does not connect to APIs or simulate authoritative financial actions.

| Core screen family | High-fidelity components/layout |
|---|---|
| Landing, registration, login, recovery, onboarding | Public/identity shell, CTA/form hierarchy, provider entry and stepper |
| Dashboard | Role-filtered metric strip, attention queue, recent activity |
| Documents | Search/filter table, upload action, source/detail view, version history |
| OCR review | 55/45 source/extraction comparison, source location and versioned save |
| Supplier and procurement | Canonical supplier list/detail, PO table/line detail, evidence chain |
| Delivery and payments | Receiver-safe task list/capture, CSV import/transaction evidence |
| Reconciliation | Candidate queue, source comparison, reasons and decision actions |
| Discrepancies | Neutral exception queue, investigation evidence, notes, resolution request |
| Evidence and reports | Audit timeline, source viewer, scoped report with table equivalent |
| Integrations/users/settings | Conditional connection cards, member/role list, settings sections |
| Administration | Separate staff console and scoped support-grant workflow |
| Customer management | Future AR list/detail layout; gated V1.5 |

### P02-007 screen-by-screen coverage

| Wireframe screen | Gallery screen | Release/status |
|---|---|---|
| 1. Landing page | `landing` | TBD; marketing claims/content unapproved |
| 2. Registration | `register` | V1 identity entry; provider-dependent |
| 3. Login | `login` | V1 |
| 4. Forgot password | `recovery` | V1 |
| 5. Business onboarding | `onboarding` | V1 |
| 6. Main dashboard | `dashboard` | V1 |
| 7. Document list | `documents` | V1 |
| 8. Document detail | `doc-detail` | V1 |
| 9. OCR review | `ocr-review` | V1 |
| 10. Supplier list | `suppliers` | V1 |
| 11. Supplier detail | `supplier-detail` | V1 |
| 12. Customer list | `customers` | V1.5; disabled/gated |
| 13. Purchase order list | `purchase-orders` | V1 |
| 14. Purchase order detail | `po-detail` | V1 |
| 15. Delivery records | `deliveries` | V1; receiver-safe data |
| 16. Payment records | `payments` | V1 evidence capture; does not execute payments |
| 17. Reconciliation workspace | `reconciliation` | V1 |
| 18. Discrepancy list | `discrepancies` | V1 |
| 19. Discrepancy detail | `exception-detail` | V1 |
| 20. Evidence vault | `evidence` | V1 |
| 21. Reports | `reports` | V1 limits apply |
| 22. Integration management | `integrations` | Conditional; provider approval required |
| 23. User management | `users` | V1; capability-gated |
| 24. Organization settings | `settings` | V1; capability-gated |
| 25. Administration dashboard | `admin` | Staff-only separate console |

## 7. Data, privacy and state guardrails

- Prototypes use synthetic supplier, organization, invoice and bank identifiers only.
- Receiver screens and payloads omit unit prices, invoice totals and bank balances; no CSS masking.
- Auditor views are explicit read-only scopes with expiry; no tenant switching or mutation controls.
- An evidence link or match does not assert that physical delivery happened. Approval does not mean payment executed. Settlement requires its own recorded evidence.
- Inaccessible and nonexistent resources may share a generic route presentation to avoid existence leaks.
- No provider secrets, private documents, real bank narration or production PII in screen captures.

## 8. Approval and quality gates

Before calling these screens “approved” or implementing them as final:

1. Product owner approves PRD scope and Evidence-first Ledger visual direction.
2. Stakeholders approve brand/name, primary token values, typography/license and public content.
3. Representative owners/bookkeepers/procurement/receivers validate dashboard, list density, document review and reconciliation prototypes.
4. Accessibility review checks contrast (including hover/focus/disabled), keyboard flow, screen reader semantics, 200% zoom and narrow reflow.
5. Security verifies receiver payload omission, auditor scope, tenant-switch cache clearing and export behavior.
6. Dark theme remains out of initial release until all semantic/contrast tests and usability checks pass.

## 9. Related documents

- [Visual Identity](./visual-identity.md)
- [Design Direction](./design-direction.md)
- [Design Decisions](./design-decisions.md)
- [Wireframe Index](./wireframe-index.md)
- [Screen Specifications](./screen-specifications.md)
- [Visual Review](./visual-review.md)

