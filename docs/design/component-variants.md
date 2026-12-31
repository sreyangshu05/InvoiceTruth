# InvoiceTruth Component Variants

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-014 - Component Library Architecture  
**Status:** Proposed shared variant vocabulary  
**Date:** 2026-12-01

## 1. Shared variant vocabulary

Use the smallest shared vocabulary that accurately describes appearance or behavior. Do not invent module-specific names for equivalent components.

| Dimension | Shared values | Rules |
|---|---|---|
| Action intent | `primary`, `secondary`, `quiet`, `destructive` | Primary is the main safe action; destructive requires explicit consequence wording |
| Semantic tone | `neutral`, `information`, `warning`, `blocking`, `verified` | Tone does not define business state; pair with text |
| Density | `compact`, `comfortable`, `spacious` | Comfortable is default; never reduce text or touch target below minimum |
| Size | `small`, `medium`, `large` | Size is visual/content sizing; interactive target remains >=44px |
| Emphasis | `default`, `subtle`, `strong` | Presentation only; do not imply priority/authorization without text |
| Orientation | `horizontal`, `vertical` | Reflow based on content and viewport |
| Surface | `plain`, `contained`, `overlay` | Surface does not imply trusted/verified data |
| Loading | `idle`, `loading`, `partial`, `success`, `error`, `unknown` | `unknown` is not success; must resolve from authoritative operation state |

## 2. Component variant matrix

| Component | Approved variants | Size/density default | Avoid |
|---|---|---|---|
| Buttons | Primary, secondary, quiet, destructive | Medium | Multiple competing primary actions |
| Icon buttons | Neutral, quiet, destructive | 20px icon, >=44px target | Unlabeled consequential action |
| Inputs/textareas | Standard, invalid, disabled, read-only | Medium; 40px control | Placeholder-only label |
| Select/multi-select | Native select, searchable combobox, checkbox list | Medium | Custom widget without keyboard model |
| Checkbox/radio/switch | Single, grouped; switch only for binary setting | >=44px target | Switch for a submit/approval action |
| Date picker | Single date, date range, text fallback | Medium | Locale-ambiguous date interpretation |
| Search field | Global, scoped, filter | Medium | Unlabeled scope or hidden filters |
| File uploader | Dropzone, compact attachment, multi-file queue | Medium | Icon/extension used as security status |
| Card | Content, metric, actionable | Comfortable | Nested card stacks |
| Badge | Neutral, information, warning, blocking, verified | Compact | Generic “success” state |
| Tooltip | Plain text, short help | Trigger-sized | Essential instructions in tooltip only |
| Dropdown | Action menu, navigation menu | Content-sized | Select behavior disguised as menu |
| Tabs | Horizontal, vertical | Medium | Tabs used for separate top-level routes |
| Breadcrumbs | Full, compact/collapsed | Content-sized | Current page linked as parent |
| Pagination | Numbered, previous/next, cursor | Medium | Invented total for cursor pagination |
| Toast | Info, warning, error, confirmation | Compact | Durable completion evidence only in toast |
| Progress | Determinate, indeterminate, steps | Content-sized | Fabricated percentage or ETA |
| Skeleton | Text, table, card, preview | Mirrors content | Fake financial values |
| Empty state | First-use, no results, filtered-empty, no candidate | Content-sized | Decorative art without next action |
| Error panel | Inline, section, page, job, unknown outcome | Content-sized | Unsafe retry after unknown outcome |
| Status indicator | Badge, list, timeline, detail | Compact/comfortable | Color-only or inferred state |
| Data table | Standard, selectable, sortable, server-paginated, compact-card fallback | Comfortable density | `role=grid` without full keyboard behavior |
| Dialog | Confirm, form, informational | Medium (560px max) | Nested dialogs |
| Drawer | Navigation, contextual | Content-sized | Cramped evidence investigation |
| Document viewer | Read-only, evidence comparison, blocked | Content-sized | Source mutation or inaccessible preview |
| Financial summary | KPI, comparison, grouped, variance/aging | Comfortable | Mixed-currency sum or zero for missing data |

## 3. State and behavior combinations

- Disabled + loading are not interchangeable. Disabled means unavailable by current UI context; loading means an operation is pending.
- A failure that may have an unknown durable outcome uses `unknown` and a status-check recovery path, not a retry-ready success/error state.
- Empty data, no search results, loading and error are distinct variants and must not share a misleading placeholder.
- Use semantic tone for the named state only. For example, “Matched” is information; “Partially matched” is review; “Settled” requires authoritative settlement evidence.
- Responsive transformations (table to labeled cards, modal to sheet, tabs to select) preserve information, labels and keyboard order.

## 4. Token mapping and governance

Existing component measurements are sourced from [component-tokens.json](./tokens/component-tokens.json), spacing/layout values from [spacing-tokens.json](./tokens/spacing-tokens.json), type from [typography-tokens.json](./tokens/typography-tokens.json), and colors from [color-tokens.json](./tokens/color-tokens.json). Component specs are the behavior contract; tokens supply visual values.

Before adding a variant:

1. Confirm it represents a recurring need across more than one screen or a critical accessibility requirement.
2. Check that the existing shared vocabulary cannot express the requirement.
3. Document its prop/state/keyboard behavior and token mapping.
4. Review loading, error, empty, responsive and permission boundaries.
5. Validate with representative users and remove unused variants.

## 5. Related specifications

- [Component Library Architecture](./component-library.md)
- [Actions, Inputs and Upload](./component-specifications/actions-and-inputs.md)
- [Navigation, Content and Feedback](./component-specifications/navigation-and-feedback.md)
- [Data and Evidence](./component-specifications/data-and-evidence.md)

