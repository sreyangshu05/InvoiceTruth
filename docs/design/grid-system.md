# InvoiceTruth Grid System

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-012 - Spacing, Grid & Layout System  
**Status:** Proposed system for approval  
**Date:** 2026-12-01

## 1. Grid principles

Use a responsive, fluid grid with explicit content hierarchy. Columns are layout aids, not fixed card sizes. Components should use `minmax(0, 1fr)` so long supplier names, identifiers and localized text wrap instead of forcing page-level overflow.

- Use 12 columns for desktop and wide desktop, 8 columns from 481px to 1199px, and 4 columns at 480px or below.
- Desktop/tablet gutters use the shared 24px/20px page gutter and 24px/20px grid gap; narrow layouts use 16px.
- Use a maximum main content width of 1440px. Dense ledgers may occupy the remaining application width.
- Keep spacing aligned to the shared 4px scale; avoid per-module grid inventions.
- Preserve semantic DOM and keyboard order when visual columns collapse or reorder.

## 2. Grid and shell measurements

| Range | Columns | Page gutter | Grid gap | Shell behavior |
|---|---:|---:|---:|---|
| >=1440px | 12 | 24px | 24px | Full desktop shell; content max 1440px |
| 1200-1439px | 12 | 24px | 24px | Standard desktop shell |
| 768-1199px | 8 | 20px | 20px | Sidebar may collapse; panels stack when content requires |
| 481-767px | 8 | 16px | 16px | Narrow shell/drawer; use compact grid only where content fits |
| <=480px | 4 | 16px | 16px | Narrow mobile treatment; keep touch actions reachable |

Breakpoints are defined in [Responsive Breakpoints](./responsive-breakpoints.md); choose the layout transition based on content fit and test at intermediate widths. The eight-column grid remains available in the 481-767px transition range, but does not require content to remain multi-column.

## 3. Standard patterns

### Dashboard

- KPI group: four equal columns on wide/desktop; two columns at tablet; one column or a labeled horizontal scroller on narrow screens.
- Primary attention queue: 8/12 columns with the supporting summary or task panel at 4/12 on desktop.
- Stack the queue and supporting panel when the 8/4 split would produce cramped content.
- Keep totals, periods, units and status labels inside each card; do not rely on card color to communicate significance.

### Evidence review and reconciliation

- Source/document and extracted-data panes use approximately 55/45 on wide desktop, each with a minimum usable width.
- At tablet widths, maintain side-by-side review only when both panes remain readable. Otherwise use tabs or a clearly labeled sequential step.
- On narrow screens, switch between source and extraction or between queue and record detail while preserving the active record and position.
- Do not put primary actions below an unbounded scroll area.

### Forms and tables

- Default forms use one column. Two-column form layouts are limited to closely related fields and collapse before labels/values become cramped.
- Tables keep identifiers and key financial values visible; narrow layouts use labeled cards or deliberate table scrolling.
- Use row actions in a consistent trailing column or record detail. Responsive stacking must preserve the relationship between a field label and value.

## 4. Responsive grid implementation

Use CSS grid/flexbox with content-first constraints:

```css
.grid-12 {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: var(--grid-gap);
}
```

At 1200px use twelve columns; below that use eight columns until 480px, then switch to four. Components span explicit columns only where it improves comprehension. Avoid fixed pixel card widths, forced minimum widths wider than their grid track, and layout breakpoints tied only to named devices.

At 200% zoom or enlarged text, the effective content width may require the narrower layout. Verify that focus order, primary actions, and data labels remain visible.

## 5. Related documents

- [Layout System](./layout-system.md)
- [Spacing System JSON](./spacing-system.json)
- [Responsive Breakpoints](./responsive-breakpoints.md)
- [High-Fidelity Design Specification](./high-fidelity-design-specification.md)

