# InvoiceTruth Layout System

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-012 - Spacing, Grid & Layout System  
**Status:** Proposed system for approval  
**Date:** 2026-12-01

## 1. Purpose and source of truth

This layout system provides reusable spacing, containers, grids, app-shell dimensions, and density choices across InvoiceTruth. The existing [spacing tokens](./tokens/spacing-tokens.json) remain the primitive source; [spacing-system.json](./spacing-system.json) maps those values to layout roles and responsive variants. Prototype CSS is maintained in [tokens.css](./high-fidelity-screens/tokens.css).

Use the 4px base spacing scale. Prefer consistent whitespace and alignment over nested cards, incidental offsets, or one-off dimensions. Dense financial pages may use more of the available width but must not reduce table text or interactive targets to force fit.

## 2. Spacing scale and common roles

| Token | Value | Typical role |
|---|---:|---|
| `spacing.1` | 4px | Icon/text gap, compact label spacing |
| `spacing.2` | 8px | Inline controls, compact row rhythm |
| `spacing.3` | 12px | Form control gaps, compact card padding |
| `spacing.4` | 16px | Standard card padding and form groups |
| `spacing.5` | 20px | Tablet page gutter, medium group separation |
| `spacing.6` | 24px | Desktop page gutter, section separation |
| `spacing.8` | 32px | Major content section separation |
| `spacing.10` | 40px | Large page-level separation |
| `spacing.12` | 48px | Marketing/empty-state breathing room |

Use only scale steps for routine layout. A unique measurement is acceptable only when required by a component constraint (for example 1px borders or 44px touch targets), and should be represented by a named token when reused.

## 3. Application shell and containers

| Element | Desktop | Tablet | Narrow/mobile |
|---|---:|---:|---:|
| Header height | 64px | 64px | 56px |
| Expanded sidebar | 248px | 248px or collapsed | Off-canvas drawer |
| Collapsed sidebar | 72px | 72px | Not used |
| Page gutter | 24px | 20px | 16px |
| Main content max width | 1440px | 1440px | Available width |
| Main panel minimum width | 300px | 280px when paired | Full width |

The 1440px value is a content maximum, not a requirement to center every work surface inside a smaller fixed column. Wide operational tables and evidence review may use all remaining viewport width. Center public marketing content separately where it benefits reading.

At tablet widths, collapse the sidebar only when needed and preserve an explicit menu affordance. At narrow widths, use a drawer and prioritize the current page, organization context, search, notifications and profile. Drawer state must not obscure the page's primary action or keyboard focus.

## 4. Grids and common layouts

The grid is fluid, minmax-based and content-aware. Use gutters from the spacing scale, and allow cards/columns to wrap instead of forcing minimum widths that cause viewport overflow.

| Viewport | Grid | Use |
|---|---|---|
| Wide desktop (>=1440px) | 12 columns | Dashboard, analytics, wide workspaces |
| Desktop (1200-1439px) | 12 columns | Standard authenticated shell |
| Compact/tablet grid (481-1199px) | 8 columns | Panels wrap; dashboard cards use at most two columns |
| Narrow grid (<=480px) | 4 columns | Single-column content, labeled data cards |

The 481-767px range uses the compact eight-column grid as a transition, while the shell already uses narrow navigation and gutters. Primary content patterns should still stack when their content needs it.

Common patterns:

- **Dashboard:** 12-column grid; KPI cards span 3 columns (four across) at wide desktop and 6 columns (two across) at tablet, then full width or horizontal scroll with labels on narrow screens. Main attention queue typically spans 8 columns with a 4-column supporting panel.
- **Document/evidence review:** maintain the existing approximate 55/45 source-to-extraction split on wide desktop; allow each pane to scroll independently. On tablet, retain two panes only if both remain usable; otherwise use a labeled tab/step pattern. On mobile, use source/extracted tabs or a sequential review flow.
- **Reconciliation:** candidate list and evidence/detail panel may use 5/7 columns on desktop. Stack or switch between list and detail on narrow screens; preserve the selected candidate.
- **Forms:** single-column for short/high-stakes forms; use two columns only for related fields with clear reading order. Never use layout order that differs from DOM/focus order.
- **Tables:** retain key identifiers, amount, status and row action. At narrow widths use the established labeled-card pattern or deliberate horizontal scroll with a visible affordance.

See [Grid System](./grid-system.md) for sizing and breakpoint behavior.

## 5. Component spacing and dimensions

### Cards and sections

| Density | Card padding | Section gap |
|---|---:|---:|
| Compact | 12px | 16px |
| Comfortable (default) | 16px | 24px |
| Spacious | 24px | 32px |

Separate headings and groups with whitespace before adding borders. Avoid nested cards as the default. A raised surface/shadow is reserved for overlays rather than routine dashboard panels.

### Tables

| Density | Row minimum | Cell horizontal padding | Cell vertical padding | Use |
|---|---:|---:|---:|---|
| Compact | 44px | 12px | 4px | Expert/high-volume review; never below interactive target minimum |
| Comfortable (default) | 48px | 12px | 8px | Standard lists and finance tables |
| Spacious | 56px | 16px | 12px | Lower-density views and touch-heavy contexts |

Use tabular numerals, right alignment for numeric values, clear headers and row focus. Do not select compact density automatically from viewport width if it makes controls difficult to operate. Density preferences may be user-selected when the layout supports them, but must not change data, calculations, access or meaning.

### Forms and dialogs

| Density | Field/group gap | Control padding |
|---|---:|---:|
| Compact | 12px | 8px vertical / 12px horizontal |
| Comfortable (default) | 16px | 8px vertical / 12px horizontal |
| Spacious | 24px | 12px vertical / 16px horizontal |

Keep controls at the established 40px visual height and preserve 44px minimum touch targets. Modal widths: small 400px, medium 560px, large 800px, bounded by viewport width with 16px minimum side gutter. At narrow widths, dialogs become nearly full-screen sheets; constrain internal content to the viewport and scroll the dialog body rather than losing header/actions. Keep modal height within `calc(100vh - 32px)` and preserve visible action buttons.

## 6. Density policy

Comfortable is the default across the application. Compact and spacious are optional presentation modes for tables, card layouts and forms where they materially support the user task.

- Use the same density within a related screen region; avoid mixed row heights in one table.
- Density cannot hide required fields, status labels, evidence, or actions.
- Retain minimum text sizes and touch-target dimensions at every density.
- Persist user preference only if product settings include an explicit choice; do not silently infer preference from screen width.
- Respect browser zoom and text scaling; density must reflow rather than clip.

## 7. Responsive behavior

Use the breakpoint values in [Responsive Breakpoints](./responsive-breakpoints.md) as starting points, not device categories. Break layouts when their content no longer fits. At 200% zoom, treat the effective viewport as narrow and verify keyboard flow, reading order, labels and action visibility.

Avoid horizontal page scrolling. Horizontal overflow may be used for a clearly identified data table only when a labeled mobile-card equivalent is not more effective. Do not use absolute positioning for primary content or actions.

## 8. Related documents

- [Spacing System JSON](./spacing-system.json)
- [Grid System](./grid-system.md)
- [Responsive Breakpoints](./responsive-breakpoints.md)
- [Primitive Spacing Tokens](./tokens/spacing-tokens.json)
- [Component Tokens](./tokens/component-tokens.json)
- [High-Fidelity Design Specification](./high-fidelity-design-specification.md)

