# InvoiceTruth Design System

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-034 - Complete Design System Validation & Developer Handoff  
**Status:** Approved for Phase 05 visual implementation per user instruction dated 2026-12-02; independent product, architecture, security and accessibility gates remain  
**Date:** 2026-12-01

## 1. Purpose and governance

This document is the developer-facing index for InvoiceTruth's visual and interaction language. It consolidates the shared decisions from P02-001 through P02-033 without replacing detailed module specifications, architecture policy or product requirements.

Phase 02 visual and interaction direction is approved for the Phase 05 shell by the user's explicit instruction on 2026-12-02. That approval does not approve the Phase 00 PRD, unresolved Phase 01 architecture choices, vendors, production release, business-module scope, or WCAG conformance. Product/security/legal decisions that affect data, authorization, workflows or release remain independently gated.

When sources differ, apply this precedence and record unresolved conflicts rather than silently selecting a value:

1. Approved product/security/legal decisions and current release scope.
2. Current PRD and architecture baselines, with their approval status respected.
3. This shared design system for presentation and interaction.
4. Module-specific specification for authorized data, controls and workflow meaning.
5. Wireframe/high-fidelity prototype, which illustrates rather than overrides the written contract.

## 2. Product and experience direction

**Evidence-first Ledger** is the proposed visual direction: precise, calm and legible, with evidence and explanation prioritized over decoration. InvoiceTruth complements an accounting system; it is not a general ledger, payment processor, tax filer, inventory system or proof of physical delivery.

Design around the focused AP evidence loop: capture PO/delivery/invoice/bank evidence, review extraction and matches, investigate exceptions, record authorized approval, and preserve an audit trail. Keep source facts, normalized values, estimates, candidates, approvals, allocations and settlement distinct.

### User priorities

- **Owner / wholesale or retail operator:** See material discrepancies and required decisions quickly; use responsive photo capture and clear summaries.
- **Bookkeeper / Accountant:** Process review queues efficiently, compare OCR to source, correct with provenance, reconcile and export evidence.
- **Procurement / Receiver:** Inspect purchase/delivery evidence within task scope. Receiver views omit supplier prices, invoice totals, unit prices and bank balances.
- **Auditor:** Read-only, time-bound, explicitly scoped evidence and audit history.
- **Platform staff:** Operate service/platform tools in a separate application and identity boundary, without default tenant-data access.

Persona evidence and assumptions are documented in the Phase 00 PRD and UX research. Provisional personas are not proof of validated behavior; validate priority flows with pilots.

## 3. Information architecture and navigation

### Customer workspace

Use the shared authenticated shell and shallow primary navigation: Overview, Documents, Purchasing, Deliveries, Payments, Reconciliation, Exceptions, Tasks, Reports & Audit, and authorized Settings. Settings and each child destination appear only for shipped capabilities the current user may access.

Keep the active organization context visible. A switcher appears only for multiple authorized memberships; a route, menu item, notification, search result or client-selected tenant never proves authorization. Organization Settings remain in the customer shell.

### Separate experiences

- Public marketing and identity/authentication pages use a focused public frame.
- External auditor screens use a restricted read-only shell and explicit grant context.
- AdminControl uses a separate staff app, identity provider/session, navigation and platform audit trail. It is not a Settings tab or a customer tenant role.

See [Information Architecture](./information-architecture.md), [Sitemap](./sitemap.md), [Route Hierarchy](./route-hierarchy.md), [Global Navigation](./global-navigation.md), and [Application Shell](./application-shell.md).

## 4. Visual foundations and tokens

The canonical token proposals are the JSON files in [tokens/](./tokens/); the static gallery CSS is a synchronized prototype mapping, not a runtime source of truth.

| Concern | Canonical source | Rule |
|---|---|---|
| Color and semantic status | [Color Tokens](./tokens/color-tokens.json), [Color System](./color-system.md), [Status Colour Map](./status-colour-map.md) | Components use semantic tokens. Status and financial direction always include text/sign/context; never color alone. |
| Typography | [Typography Tokens](./tokens/typography-tokens.json), [Typography System](./typography-system.md) | Use role-based text styles and tabular numerals for comparable financial values. Font selection/license/glyph coverage remain approval checks. |
| Spacing, grid and breakpoints | [Spacing Tokens](./tokens/spacing-tokens.json), [Layout System](./layout-system.md), [Grid System](./grid-system.md), [Responsive Breakpoints](./responsive-breakpoints.md) | Use tokens and content-driven reflow; do not make dense data unreadable to preserve a grid. |
| Component appearance | [Component Tokens](./tokens/component-tokens.json), [Component Variants](./component-variants.md) | Reuse semantic variants; no one-off color/size values without design review. |
| Iconography | [Iconography System](./iconography-system.md), [Icon Inventory](./icon-inventory.md) | Icons support visible text and have accessible names when interactive. |
| Illustration | [Illustration Guidelines](./illustration-guidelines.md) | Decorative assets do not replace meaningful content, status or evidence. |

Light is the proposed initial theme. Dark theme is exploratory and must not be released until its rendered component states and core workflows pass review. The visual identity, logo/brand assets, token values and font are proposals pending approval.

## 5. Component system

The [Component Library](./component-library.md) owns shared presentation mechanics. Its 30-component inventory is specified across action/input/upload, navigation/feedback, and data/evidence specifications.

Core contracts:

- Native semantic HTML/control behavior first; custom widgets implement complete keyboard and assistive-technology patterns.
- Explicit typed props, visible/programmatic labels, associated help/errors, and defined loading/error states.
- Components display feature-provided, already-authorized data; they do not authorize actions or infer financial truth.
- Shared state vocabulary is in [Component State Matrix](./component-state-matrix.md).
- High-impact workflows (approval, allocation, role change, export, disconnect, retention/offboarding) show exact target/effect and reauthorize at submit.
- A toast may supplement, never replace, durable status for consequential or asynchronous outcomes.

## 6. Financial and evidence presentation rules

1. Use exact decimal representations and explicit ISO currency codes. V1 does not perform FX or combine currencies in a total.
2. Preserve source, normalized, calculated, estimated and potential-exposure values as distinct concepts.
3. Label amount, currency, direction/sign, unit, date basis, source, period/snapshot and freshness where relevant.
4. Distinguish true zero from missing, unknown, not applicable, partial, stale and unavailable.
5. Never infer payment, settlement, delivery, approval or correctness from a match, confidence score, provider status or chart.
6. Preserve immutable source evidence and version corrections with actor/time/provenance.
7. Respect role masking in tables, charts, summaries, tooltips, search, exports and notifications, not just rendered columns.

See [Financial Formatting Guidelines](./financial-formatting-guidelines.md), [Financial Data Components](./financial-data-components.md), [Data Table Specification](./data-table-specification.md), [Chart Guidelines](./chart-guidelines.md), and the [Document Viewer Specification](./document-viewer-specification.md).

## 7. Responsive design

Use the canonical content-driven bands: <=480px narrow, 481-767px large mobile/small tablet, 768-1199px tablet, 1200-1439px laptop/desktop, and >=1440px wide. The customer shell uses its established 56px mobile and 64px larger header behavior; detailed dimensions remain governed by spacing tokens and [Responsive Design](./responsive-design.md).

- Mobile/tablet layouts prioritize capture, assigned work and focused review; avoid page-wide horizontal scroll.
- Tables reflow to labeled cards when appropriate; if a data table remains scrollable, retain semantic headers and keyboard access.
- Document preview switches between source and detail on narrow displays while preserving page/field context.
- Reconciliation uses master/detail and labeled counterpart cards; preserve source values, comparison basis, currency/unit and evidence links.
- At 200% zoom, reflow as a narrow layout. Do not hide required content/actions or shrink text to force a desktop composition.

## 8. Accessibility and interaction

Evaluate the rendered product against **WCAG 2.2 AA** as the Phase 02 design target. The PRD baseline currently cites WCAG 2.1 AA; formal alignment/change approval is required. Neither token calculations nor this specification establish conformance.

Provide semantic structure, keyboard operation, visible/unobscured focus, labels/instructions, field and summary errors, non-color status, accessible charts/tables, reduced motion, drag alternatives, target-size checks and support for zoom/reflow. Product convention is a 44x44 CSS px target for core touch actions; assess WCAG 2.2's 24x24 minimum and exceptions as well.

See [Accessibility Specification](./accessibility-specification.md) and [Interaction Guidelines](./interaction-guidelines.md). Validate with automated checks plus keyboard, screen reader, contrast, zoom, touch, reduced-motion and real device/browser testing.

## 9. Release and product scope guardrails

- V1 centers on the AP procure-to-pay evidence loop with file-based/manual fallbacks. AR/customer receivables, FX, general ledger, payment execution, tax filing, live accounting sync and live bank feeds remain outside V1 or otherwise gated by the product/architecture decision register.
- Display only implemented, enabled and authorized capabilities. Conditional/future screens remain clearly unavailable; do not create misleading controls or demo values.
- Do not invent customer testimonials, certifications, partnerships, prices, provider availability or production security claims.
- Audit/export, retention, privacy, integration consent, region and support access follow the architecture and product/legal gates.

## 10. Design-system adoption criteria

Before calling a design approved for implementation:

1. Product and architecture owners resolve the approval status of source requirements and critical release decisions.
2. Reconcile P02 screen IDs/routes, navigation and feature specifications; close the gaps in the [Screen Specification](./INVOICETRUTH_SCREEN_SPECIFICATION.md).
3. Approve visual identity, token/font/license, status semantics and any themes.
4. Validate WCAG target alignment with the PRD, then run rendered contrast, keyboard, screen-reader, zoom/reflow and touch checks.
5. Test usability of the AP golden path with owners/bookkeepers and blind-receiving roles; verify accessibility and tenant masking.
6. Obtain explicit owner approvals recorded in the [Design Readiness Report](./DESIGN_READINESS_REPORT.md), using the [Design Handoff Report](./DESIGN_HANDOFF_REPORT.md) for cross-artifact findings and implementation handoff.

## 11. Source index

- [Design Direction](./design-direction.md), [Visual Identity](./visual-identity.md), [Design Decisions](./design-decisions.md)
- [Personas / UX Research](./ux-research.md), [Usability Strategy](./usability-strategy.md), [Usability Test Scenarios](./usability-test-scenarios.md)
- [Screen Inventory](./screen-inventory.md), [Screen Role Matrix](./screen-role-matrix.md), [Screen Specifications](./screen-specifications.md), [Wireframe Index](./wireframe-index.md)
- [High-Fidelity Design Specification](./high-fidelity-design-specification.md), [Visual Review](./visual-review.md)
- [Responsive Design](./responsive-design.md), [Accessibility Specification](./accessibility-specification.md), [Interaction Guidelines](./interaction-guidelines.md)
- [Architecture Authorization Matrix](../architecture/authorization-matrix.md), [Financial Data Model](../architecture/financial-data-model.md), [System Architecture Decision](../architecture/system-architecture-decision.md)
- [PRD v1.0](../InvoiceTruth_PRD_v1.0.md), [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md), [Open Decisions](../InvoiceTruth_Open_Decisions.md)
