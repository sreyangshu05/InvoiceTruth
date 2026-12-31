# InvoiceTruth Responsive Breakpoints

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-012 - Spacing, Grid & Layout System  
**Status:** Proposed responsive system for approval  
**Date:** 2026-12-01

## 1. Breakpoint policy

Breakpoints are starting points for content-driven reflow, not device detection. The canonical values are in [spacing-tokens.json](./tokens/spacing-tokens.json). Test around each boundary and at intermediate widths; do not assume one breakpoint is appropriate for every component.

| Name | Token | Width | Typical behavior |
|---|---|---:|---|
| Narrow | `spacing.primitive.breakpoint.narrow` | 480px | Single-column forms/cards; mobile table treatment |
| Tablet | `spacing.primitive.breakpoint.tablet` | 768px | Four/eight-column layouts; sidebar may collapse |
| Desktop | `spacing.primitive.breakpoint.desktop` | 1200px | Full desktop shell and standard desktop grids |
| Wide | `spacing.primitive.breakpoint.wide` | 1440px | Wide-grid composition; content remains capped at max width |

The shell uses tablet navigation behavior below 768px, while the grid uses eight columns from 481px through 1199px and four columns at 480px or below. Desktop uses twelve columns at 1200px and above. This separates shell navigation transitions from content-grid transitions; components may stack earlier when their content requires it.

## 2. Shell behavior

- **>=1200px:** 64px header, expanded 248px sidebar by default, 24px page gutter.
- **768-1199px:** 64px header, sidebar may collapse to 72px or become a drawer when content needs the width, 20px gutter.
- **<768px:** 56px header, off-canvas navigation drawer, 16px gutter; expose current organization and page context.
- Search, notifications, profile, and primary page actions remain available through an explicit control; do not rely on hover-only menus.
- Drawer/modal surfaces must not create inaccessible focus traps or hide the current page context.

## 3. Component behavior

| Component | Desktop | Tablet | Narrow |
|---|---|---|---|
| Dashboard | 4-up KPI cards; 8/4 primary/support split | 2-up KPIs; panels may stack | At 481-767px, compact two-up only where content fits; at <=480px single-column or labeled KPI scroller |
| Evidence review | Source/data panes approx. 55/45 | Keep split only if usable; otherwise tabs | Source/extracted tabs or sequential review |
| Reconciliation | Candidate list + evidence/detail panel | Stack or master-detail | List/detail navigation preserving selection |
| Table | Full semantic table | Priority columns with deliberate overflow policy | Labeled cards or accessible horizontal table |
| Form | One column, two only for related fields | Usually one column | One column, full-width controls |
| Dialog | Small/medium/large constrained modal | Width capped to viewport | Near-full-screen sheet with scrollable body |

## 4. Zoom, text and accessibility

- At 200% zoom, test as a narrow layout even on a desktop display.
- Do not shrink body, form-label, financial or dense-table text below defined typography minima to fit a layout.
- Avoid page-level horizontal scrolling. For a table that requires horizontal overflow, give a clear indication of more columns and preserve row/column headers and keyboard navigation.
- Use the same reading and focus order when columns stack; do not visually reorder content away from its semantic order.
- Ensure sticky headers/drawers do not obscure focused content or validation messages.

## 5. Validation matrix

Review at widths just below, at and just above 480px, 768px, 1200px and 1440px, plus 200% browser zoom. Include long translated labels, long identifiers, negative and large amounts, mixed currencies, empty/error states, keyboard-only navigation, and screen-reader table/form semantics.

## 6. Related documents

- [Layout System](./layout-system.md)
- [Grid System](./grid-system.md)
- [Spacing System JSON](./spacing-system.json)
- [Spacing Tokens](./tokens/spacing-tokens.json)

