# InvoiceTruth Component Library Architecture

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-014 - Component Library Architecture  
**Status:** Proposed architecture for approval  
**Date:** 2026-12-01

## 1. Purpose and scope

The component library is the shared presentation layer for the InvoiceTruth customer workspace. It standardizes interaction, accessible behavior and visual states without owning financial rules, permissions, persistence or authoritative business status.

The complete 30-component specification is organized into:

- [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md)
- [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md)
- [Data and Evidence](./component-specifications/data-and-evidence.md)
- [Component Variants](./component-variants.md)
- [Financial Data Components](./financial-data-components.md)
- [Financial Data Table Specification](./data-table-specification.md)
- [Chart Guidelines](./chart-guidelines.md)
- [Financial Formatting Guidelines](./financial-formatting-guidelines.md)

The static gallery remains a design prototype; these documents do not introduce a runtime package or authorize implementation of a deferred product capability.

## 2. Component architecture

### Layers

1. **Primitives:** focus handling, tokens, icons, typography, spacing and interaction helpers.
2. **Controls:** buttons, form controls, date/search, upload.
3. **Content and navigation:** cards, badges, menus, tabs, breadcrumbs and pagination.
4. **Feedback:** toast, progress, skeleton, empty/error states and status indicators.
5. **Domain presentation:** tables, document viewer and financial summaries. These render authorized data passed by feature modules; they do not calculate, mutate or authorize financial outcomes.

Prefer composition and semantic HTML over a component that embeds an entire workflow. Components should expose typed props, have a clear single purpose, and keep application data/state ownership with the feature using them.

### Ownership boundaries

- Feature/domain modules own resource loading, server authorization, business validation, state transitions and persistence.
- Shared components own presentation and interaction mechanics such as focus, keyboard movement, validation display, loading states and responsive layout.
- A hidden or disabled control is not an authorization check. The server remains the authority for access and every consequential action.
- Amounts and statuses are supplied with currency, unit, source and semantic meaning. Components must not infer that a match is verified, an approval is settled, or a reference means payment was executed.
- Source documents are rendered read-only; transformations, OCR confidence and review outcomes remain explicit.

## 3. Shared API conventions

- Use explicit names and types for props. Avoid opaque `data` bags and catch-all `style` variants.
- Inputs are controlled by their owning form (`value` + `onValueChange`) unless a clearly documented uncontrolled composition is needed.
- `id`, accessible label, help/error association, disabled/read-only state, and a stable key are available where the component semantics require them.
- Async components expose `loading` and `error` rather than silently rendering success-shaped fallback content.
- Callbacks describe user intent (`onSelect`, `onSubmit`, `onDismiss`) and do not imply that a server operation succeeded.
- Keep icon choice semantic and use an accessible name for icon-only actions. See the [iconography system](./iconography-system.md).
- Variants and sizes use the shared vocabulary in [Component Variants](./component-variants.md); component-specific behavior is in the grouped specifications.

## 4. Accessibility baseline

- Use native HTML controls and semantics wherever appropriate. A custom widget must implement the full expected keyboard and assistive-technology pattern.
- Every form control has a persistent label; placeholder text is not a label. Help and error text are programmatically associated with the control.
- Maintain visible keyboard focus, logical tab order, sufficient contrast, and a minimum 44px interactive target even when a visual control is smaller.
- Do not use color, icon, position, animation, or tooltip as the sole carrier of meaning.
- Announce async outcomes and validation appropriately; do not make a toast the only record of an important operation.
- Respect reduced motion, browser zoom, text resizing, locale, RTL direction and narrow reflow.

## 5. Component inventory and traceability

| # | Component | Specification |
|---:|---|---|
| 1 | Buttons | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#1-buttons) |
| 2 | Icon buttons | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#2-icon-buttons) |
| 3 | Inputs | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#3-text-inputs) |
| 4 | Textareas | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#4-textareas) |
| 5 | Select controls | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#5-select-controls) |
| 6 | Multi-select controls | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#6-multi-select-controls) |
| 7 | Checkboxes | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#7-checkboxes) |
| 8 | Radio buttons | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#8-radio-buttons) |
| 9 | Switches | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#9-switches) |
| 10 | Date pickers | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#10-date-pickers) |
| 11 | Search fields | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#11-search-fields) |
| 12 | File uploaders | [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md#12-file-uploaders) |
| 13 | Cards | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#1-cards) |
| 14 | Badges | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#2-badges) |
| 15 | Tooltips | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#3-tooltips) |
| 16 | Dropdowns | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#4-dropdown-menus) |
| 17 | Tabs | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#5-tabs) |
| 18 | Breadcrumbs | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#6-breadcrumbs) |
| 19 | Pagination | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#7-pagination) |
| 20 | Toast notifications | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#8-toast-notifications) |
| 21 | Progress indicators | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#9-progress-indicators) |
| 22 | Skeletons | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#10-skeletons) |
| 23 | Empty states | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#11-empty-states) |
| 24 | Error panels | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#12-error-panels) |
| 25 | Status indicators | [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md#13-status-indicators) |
| 26 | Data tables | [Data and Evidence](./component-specifications/data-and-evidence.md#1-data-tables) |
| 27 | Dialogs | [Data and Evidence](./component-specifications/data-and-evidence.md#2-dialogs) |
| 28 | Drawers | [Data and Evidence](./component-specifications/data-and-evidence.md#3-drawers) |
| 29 | Document viewers | [Data and Evidence](./component-specifications/data-and-evidence.md#4-document-viewers) |
| 30 | Financial summaries | [Data and Evidence](./component-specifications/data-and-evidence.md#5-financial-summary-components) |

## 6. Reuse and quality gates

- Reuse a component when purpose and interaction semantics are the same; compose domain-specific content rather than adding one-off variants.
- A new variant must solve a documented usability need and be added to the variant matrix before adoption.
- Test keyboard-only operation, focus return, screen-reader names/states, loading/error/empty data, 200% zoom, narrow layouts and representative long/localized values.
- Domain presentation components must receive already-authorized data; test that restricted values are absent, not merely visually hidden.
- Review high-impact flows (approval, allocation, deletion, export, role changes) for exact target, effect, safe retry and durable outcome.

## 7. Related design sources

- [Design Token Architecture](./design-tokens.md)
- [Typography System](./typography-system.md)
- [Layout System](./layout-system.md)
- [Iconography System](./iconography-system.md)
- [Status Colour Map](./status-colour-map.md)
- [Financial Data Components](./financial-data-components.md)
- [Data Table Specification](./data-table-specification.md)
- [Chart Guidelines](./chart-guidelines.md)
- [Financial Formatting Guidelines](./financial-formatting-guidelines.md)
- [High-Fidelity Design Specification](./high-fidelity-design-specification.md)

