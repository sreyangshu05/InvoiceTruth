# InvoiceTruth Accessibility Specification

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-033 - Responsive, Accessible & Interaction Design  
**Status:** Proposed accessibility target; rendered-product conformance must be evaluated  
**Date:** 2026-12-01

## 1. Target and scope

Evaluate the InvoiceTruth customer and staff experiences against **WCAG 2.2 Level AA** for applicable web content and interactions. This is a target, not a claim of conformance. Validate both automated findings and manual keyboard, screen-reader, zoom/reflow, contrast and touch behavior on representative rendered workflows.

Apply the stricter product conventions in the [Component Library](./component-library.md), [Design Token Architecture](./design-tokens.md), and component/domain specifications. Accessibility applies to charts, documents, financial tables, dialogs, asynchronous operations, the customer shell, auditor experience and the separate platform staff app.

## 2. Keyboard navigation and focus

- All functionality is operable with a keyboard without requiring pointer, hover, drag, path-based gesture or timed keystrokes, except where a criterion's exception applies.
- Use native controls where possible. Custom menus, listboxes, tabs, dialogs, tables and viewers must implement expected keyboard behavior and expose correct roles, names, values and states.
- Provide a skip link to the main content, logical tab sequence, visible focus, and no keyboard trap. Modal dialogs may contain focus while open, but must support appropriate dismissal and return focus to the trigger.
- Focus must not be entirely obscured by sticky headers, banners, drawers, overlays or virtual keyboard (WCAG 2.2 Focus Not Obscured AA). Programmatically move/announce focus on route changes and major workflow transitions without stealing it during ordinary updates.
- Drawers, tabs, pagination, tables, row actions, document controls, charts and filters must support predictable arrow/tab/Enter/Space behavior as applicable.
- Ensure focus remains visible during hover, active, selected, disabled and high-contrast states. The proposed 3px outline/2px offset is a design convention, not proof of sufficient contrast or criterion conformance.

## 3. Screen-reader and semantic structure

- Use semantic `header`, `nav`, `main`, `footer`, headings, lists, forms, buttons, links and tables. One clear H1 per page; heading levels reflect structure rather than appearance.
- Give each control a programmatic name. Icon-only controls have an accessible name; decorative icons are hidden from assistive technology.
- Associate form labels, instructions, required state and errors programmatically. A placeholder is never the only label.
- Tables have a caption or accessible name, properly associated row/column headers and meaningful reading order. Responsive cards retain the original field names as labels.
- Statuses include text. Do not expose state only by color, shape, placement, symbol, sound or animation.
- Use `aria-live`/status roles only where appropriate. Announce loading, completion, result count changes, validation failures and consequential action outcomes without repeatedly reading the entire page.
- Keep announcements concise and do not move focus for routine background refreshes.

## 4. Forms, validation and authentication

- Identify required/optional fields in text and do not rely on color or an asterisk without explanation.
- Provide clear constraints before entry where useful; use examples that do not leak real personal/financial data.
- On submit failure, show an error summary with links to invalid controls, plus field-level error text associated to each field. Preserve safe entered values and focus the summary or first invalid field according to the form pattern.
- Distinguish invalid, unavailable, pending verification and accepted values. A format check must not imply external verification.
- For asynchronous validation, announce the result and retain a way to review or correct input.
- Authentication and security flows must not block password managers, paste, autofill or accessible authentication methods unless a documented security exception applies; follow WCAG 2.2 Accessible Authentication (Minimum) AA.
- Destructive/high-impact forms identify the target, effect and recoverability before final confirmation. Never make a toast the only result.

## 5. Contrast, color and visual presentation

- **Text contrast:** At least 4.5:1 for normal text and 3:1 for large text, according to WCAG definitions, including labels, placeholders that convey information, disabled/read-only text where applicable, and text over images.
- **Non-text contrast:** At least 3:1 for meaningful control boundaries, focus indicators, selected states and graphical information necessary to identify controls/state.
- Check the actual rendered foreground/background pair, opacity, hover/active/focus/disabled/selected/error state, theme, zoom and surrounding surface. Token spot-checking alone is insufficient.
- Color is never the only means to distinguish exact/partial/unmatched/conflict, severity, positive/negative financial direction, required fields or errors. Use text labels and, where useful, icons/patterns.
- Support text resize and reflow at 200% zoom without loss of content/functionality or two-dimensional page scrolling except content that inherently requires it (e.g. complex data tables, maps or diagrams). Provide a responsive alternative where possible.
- Avoid visual-only instructions such as “click the green button.” Preserve source document color faithfully; do not rely on color conversion as the only viewing mode.

## 6. Tables, charts and financial data

- Every data visualization has a concise text title/description, accessible summary of the key trend/comparison and an equivalent data table or list with the same authorized scope.
- Chart axes, units, currency, period/date basis, aggregation, source and freshness are available to nonvisual users; do not require hover to discover values.
- Provide keyboard-accessible data-point inspection only when interactive chart exploration is essential; otherwise use a linked accessible table.
- Financial tables retain semantic headers in desktop and mobile representations. Never merge columns in a way that loses the association among amount, currency, sign, unit, source and status.
- Show missing, true zero, unknown, stale, partial and not applicable distinctly. Chart and table use equivalent data and filters.
- For long tables, offer caption, filter summary, sortable headers with programmatic sort state, predictable pagination and clear focus when results update.
- Data/record access continues to be permission-filtered; assistive labels and summaries must not disclose fields the user cannot access.

## 7. Documents, diagrams and evidence

- Document preview provides an accessible title, page number/total when available, keyboard controls, zoom controls and a clear status when content is unavailable.
- Provide a text alternative or accessible extracted/metadata view for the source where permitted. Do not describe a text alternative as a verified extraction if it is unreviewed OCR.
- Ensure visual highlight/region overlays are also identified by field name and source page/region in text.
- Sequence/relationship diagrams include a structured list or table equivalent with entity names and relationship labels; line style/color alone is insufficient.
- File upload supports browse/select in addition to drag/drop and camera. Announce per-file accepted, rejected, queued, processing and failed states in an understandable order.
- Safe preview failures and quarantined content are communicated without exposing restricted document contents or internal security details.

## 8. Motion, timing, touch and pointer alternatives

- Honor `prefers-reduced-motion`; remove or minimize nonessential movement, parallax, auto-scrolling and animated transitions. Do not use flashing or motion as the sole status signal.
- Avoid automatically moving/rotating content; provide pause/stop controls if any auto-updating content is introduced and required by WCAG.
- Any drag operation has a single-pointer alternative that does not require dragging (WCAG 2.2 Dragging Movements AA), such as move-up/down buttons or select-then-place.
- Use at least 44x44 CSS px targets for core touch actions as the product design target. Also evaluate WCAG 2.2 Target Size (Minimum) AA, whose 24x24 CSS px minimum has defined spacing/other exceptions; do not assume 44px removes the need to check placement and spacing.
- Adjacent destructive and ordinary actions are visually separated and have distinct accessible names.
- Do not make a short timeout the only way to finish a review or form. Give warning/extension or preserve safe draft state when timeouts are required for security.

## 9. WCAG 2.2 AA evaluation checklist

Review applicable success criteria, including:

- Perceivable: text alternatives, information/relationships, meaningful sequence, sensory characteristics, contrast (minimum), text resize, reflow, non-text contrast, content on hover/focus, orientation and consistent identification.
- Operable: keyboard, no keyboard trap, timing, seizure safety, navigation, focus order/visible/focus not obscured, pointer gestures/dragging alternatives, target size minimum and accessible authentication.
- Understandable: language, predictable navigation/input, labels/instructions, error identification/suggestion/prevention and status messages.
- Robust: valid names/roles/values, status messages and compatibility with assistive technology.

The implementation team should map each defect to a criterion and affected component/flow, prioritize blockers in authentication, document review, reconciliation, approval and export, then retest with representative assistive technologies and browsers. Automated scans help find issues but cannot establish full WCAG conformance.

## 10. Required validation modes

1. Keyboard-only pass through each core journey, including dialogs, tables, charts, upload, preview, approval and async status.
2. Screen-reader pass for page landmarks/headings, form labels/errors, status announcements, table relationships, document controls and chart alternatives.
3. Zoom/reflow pass at 200% and 400% where applicable; test desktop viewport plus narrow mobile.
4. Contrast checks on rendered text, controls, focus, status and chart graphics in every supported theme.
5. Touch/pointer pass for minimum target size, spacing, dragging alternatives and no hover-only requirement.
6. Reduced-motion and high-contrast/system preference pass.
7. Test errors, empty, loading, partial, permission-revoked and long/localized content, not only the happy path.

## 11. Related specifications

- [Responsive Design](./responsive-design.md)
- [Interaction Guidelines](./interaction-guidelines.md)
- [Component State Matrix](./component-state-matrix.md)
- [Component Library](./component-library.md)
- [Design Token Architecture](./design-tokens.md)
- [Responsive Breakpoints](./responsive-breakpoints.md)
- [Data Table Specification](./data-table-specification.md)
- [Chart Guidelines](./chart-guidelines.md)
- [Document Viewer Specification](./document-viewer-specification.md)
