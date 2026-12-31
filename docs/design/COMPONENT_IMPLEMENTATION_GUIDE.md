# InvoiceTruth Component Implementation Guide

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-034 - Complete Design System Validation & Developer Handoff  
**Status:** Proposed developer guidance; frontend stack recommendation is not yet a production approval  
**Date:** 2026-12-01

## 1. Intended use

Use this guide to implement the UI from the approved screen and component specifications after their approval gates pass. It does not create a component package, dictate business logic, or authorize a deferred product capability.

P01 recommends React + TypeScript + Vite, Tailwind CSS and accessible Radix-based primitives. Treat that as a stack recommendation pending technology/architecture approval. The component contracts below are framework-agnostic where practical; if another frontend stack is selected, retain the semantic, state, responsive and accessibility behavior.

## 2. Source-of-truth map

| Implementation concern | Required source |
|---|---|
| Product scope, release state and role boundaries | PRD/MVP/open decisions, architecture authorization matrix and [Screen Role Matrix](./screen-role-matrix.md) |
| Per-screen route/layout/data/states | [Screen Specification](./INVOICETRUTH_SCREEN_SPECIFICATION.md) plus linked module screen specs |
| Component API, variants and state | [Component Library](./component-library.md), [Component Specifications](./component-specifications/actions-and-inputs.md), [Component Variants](./component-variants.md), [Component State Matrix](./component-state-matrix.md) |
| Color/spacing/type values | Canonical JSON in [tokens/](./tokens/); prototype CSS is not the application source of truth |
| Table/chart semantics | [Data Table Specification](./data-table-specification.md), [Chart Guidelines](./chart-guidelines.md), [Financial Formatting Guidelines](./financial-formatting-guidelines.md) |
| Responsive/accessibility/interactions | [Responsive Design](./responsive-design.md), [Accessibility Specification](./accessibility-specification.md), [Interaction Guidelines](./interaction-guidelines.md) |
| Financial rules and data state | Architecture financial data model, money/currency policy and module specifications |

If requirements conflict, stop and log a decision rather than choosing an implementation interpretation silently. Keep the screen ID in route metadata, component stories, tests, analytics event definitions and handoff comments where supported.

## 3. Component architecture and ownership

### Layering

1. **Foundation:** token consumption, typography, icon wrapper, focus utilities and semantic status mappings.
2. **Controls:** buttons, fields, selectors, date/search controls, upload.
3. **Navigation/content:** shell, menus, tabs, breadcrumbs, cards, badges, pagination.
4. **Feedback:** progress, skeleton, empty/error panels, toast/status.
5. **Data/evidence presentation:** tables, charts, document viewer, financial summaries.
6. **Feature workflows:** OCR review, reconciliation, approval, discrepancy investigation, export and administrative flows.

Shared components own presentation and interaction mechanics only. Feature modules own authorization, data fetching, business rules, validation, mutation, persistence and audit. Server results are authoritative; client-side visibility/disabled state is UX, never a security boundary.

### Component API conventions

- Use specific typed props for values, labels, status, loading/error and callbacks; avoid untyped bags or arbitrary style variants.
- Callbacks represent user intent (`onSubmit`, `onSelect`, `onDismiss`) and must not imply persistence.
- Inputs are controlled by their owning form by default. Label, help and error IDs are explicit and associated.
- Async data components expose `loading`, `error`, `empty`, `partial/stale` and permission-revoked behavior as applicable; do not silently default to zero or empty.
- Accessible names are required for icon-only actions. Decorative icons are hidden from assistive technology.
- Stable keys/IDs and deterministic sorting/pagination preserve focus and record context.
- Domain presentation receives normalized/authorized values with source, currency/unit, state and freshness metadata. Components must not calculate money or infer correctness.

## 4. Token consumption

Use semantic/component tokens, not raw values or prototype CSS:

1. Consume color roles (`surface`, `text`, `border`, `action`, `status`, `focus`) from the canonical merged token set.
2. Use spacing, layout, breakpoint, radius, elevation and motion tokens for geometry and transitions.
3. Use typography role tokens for headings, body, labels, helper/error text, tabular financial numerals and dense data.
4. Use component tokens for control height, table density, focus ring, targets and shell sizing.
5. Do not create a new token or override a status meaning locally without design-system approval.
6. Map all component states, including focus/disabled/error and any theme, to actual rendered token pairs. Token-level contrast calculations are screening only.

Design token files remain proposed. The font family/license/glyph coverage and dark theme require approval before production use.

## 5. Interaction and state implementation

Implement the state contract in [Component State Matrix](./component-state-matrix.md):

- Rest, hover, focus, active/pressed, selected/current, disabled/read-only.
- Loading, success, error, empty, partial/stale and permission-revoked.
- Consequential operations additionally distinguish ready, review required, submitting, queued/running, succeeded, partial, failed and outcome unknown.

Required behavior:

- Preserve focus and safe drafts through errors; clear secrets and protected cached data on sign-out, tenant switch or access revocation.
- Prevent duplicate consequential actions; use status/idempotency lookup before retry after ambiguous outcome.
- Use confirmation for consequential, difficult-to-reverse actions only. Name target/effect; recheck permission, state, policy version and SoD on submission.
- Toasts supplement durable job/result/history for important actions.
- Honor `prefers-reduced-motion`; no motion-only state or flashing status.

## 6. Responsive implementation

- Use content-driven CSS reflow based on canonical breakpoints. Test near each boundary and at intermediate widths.
- Desktop tables remain semantic. Mobile may render labeled key/value cards; preserve accessible field names and a meaningful reading order.
- Any horizontal overflow is confined to the table/chart/comparison region, labeled and keyboard-scrollable; avoid page-level overflow.
- Forms stack at narrow widths. Dialogs become scrollable sheets without obscuring their actions or focused content.
- Document viewers preserve current page/zoom/field when switching between preview and details.
- Reconciliation layouts preserve the selected anchor/counterpart, comparison basis and evidence context.
- Interactive target sizing uses 44x44 CSS px as the product target for core touch actions, while evaluating WCAG 2.2 AA minimum-size criteria and exceptions.

## 7. Data safety and domain boundaries

- Do not convert money to binary floating point; amounts remain canonical decimal strings with explicit ISO currency codes. Use approved exact-decimal libraries for non-authoritative client previews only.
- Do not sum unlike currencies or infer FX, sign, status, date basis, UOM or missing-value meaning.
- Do not label candidate as verified, approval as executed, allocation as settled, or documentary delivery as physical delivery.
- Receiver masking is enforced before serialization; never merely hide restricted values with CSS.
- Charts/tooltips/counts/facets/export previews and notifications follow the same permission-filtered field set.
- Never display provider secrets, signed URLs, raw object keys, stack traces or sensitive payloads.

## 8. Screen-level implementation workflow

For each screen in [INVOICETRUTH_SCREEN_SPECIFICATION.md](./INVOICETRUTH_SCREEN_SPECIFICATION.md):

1. Register screen ID and approved route, audience and release availability.
2. Implement shell/layout and component variants from that screen's source spec.
3. Bind to the required authorized data shape; represent loading/error/empty/success/partial states explicitly.
4. Implement keyboard/focus, screen-reader semantics, responsive behavior and role-based field masking.
5. Add component/story coverage for all applicable states, responsive bands and representative long/financial data.
6. Add tests for interaction intent, accessible name/role/state, error announcement, route protection, and core domain invariants at feature/service level.
7. Compare rendered screens with approved design references and run accessibility checks before handoff sign-off.

Do not implement screens marked conditional/future until the release gate and server capability are approved.

## 9. Quality gates for implementation

- Type-safe component contracts and no duplicate feature-specific primitives where shared components exist.
- Keyboard-only and screen-reader review for all critical journeys.
- Rendered contrast and focus visibility checks for rest/hover/focus/active/disabled/error/selected states.
- Responsive validation at <=480, 481-767, 768-1199, 1200-1439, >=1440 and at 200% zoom.
- Data tests for exact decimals, multiple currencies, missing vs zero, partial status, and field-level masking.
- Route/capability checks for direct navigation, stale permission, tenant switch and async job/download reauthorization.
- Visual regression comparison is performed only against approved design artifacts and synthetic fixtures.

## 10. Related references

- [InvoiceTruth Design System](./INVOICETRUTH_DESIGN_SYSTEM.md)
- [InvoiceTruth Screen Specification](./INVOICETRUTH_SCREEN_SPECIFICATION.md)
- [Component Library](./component-library.md)
- [Component Specifications: Actions/Inputs](./component-specifications/actions-and-inputs.md)
- [Component Specifications: Data/Evidence](./component-specifications/data-and-evidence.md)
- [Component Specifications: Navigation/Feedback](./component-specifications/navigation-and-feedback.md)
- [Design Token Architecture](./design-tokens.md)
- [Accessibility Specification](./accessibility-specification.md)
- [Administrative Permission Matrix](./administrative-permission-matrix.md)
