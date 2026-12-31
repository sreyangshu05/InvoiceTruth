# InvoiceTruth Design Token Architecture

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-009 - Design Token Architecture  
**Status:** Proposed token system; visual direction and token values still require stakeholder approval  
**Date:** 2026-12-01

## 1. Purpose and source of truth

This token system centralizes the visual values used by InvoiceTruth components and themes. The JSON files in `docs/design/tokens/` are the canonical design-token proposal; `high-fidelity-screens/tokens.css` is the CSS custom-property mapping used by the static screen gallery and must stay synchronized until a token build pipeline is adopted.

The design direction is **Evidence-first Ledger**. The light theme is the initial design target. Dark tokens are included as an exploratory candidate, not an approved release theme. Tokens do not define authorization or business status semantics.

### Token files

| File | Ownership |
|---|---|
| [Color tokens](./tokens/color-tokens.json) | Primitive brand/neutral/status colors and semantic light/dark mappings |
| [Spacing tokens](./tokens/spacing-tokens.json) | Spacing, layout dimensions, border widths, radii, shadows/elevation, z-index, transitions and breakpoints |
| [Layout system](./layout-system.md) | Shared shell, spacing, density, grid and modal conventions |
| [Spacing system](./spacing-system.json) | Responsive layout roles and density mappings based on canonical spacing/component tokens |
| [Grid system](./grid-system.md) | Column behavior and reusable dashboard/evidence/form patterns |
| [Responsive breakpoints](./responsive-breakpoints.md) | Content-driven reflow and validation guidance |
| [Typography tokens](./tokens/typography-tokens.json) | Font stacks, weights, sizes, line heights, letter spacing and text styles |
| [Typography scale](./typography-scale.json) | Responsive text roles, component typography and financial-number formatting guidance |
| [Component tokens](./tokens/component-tokens.json) | Button, input, table, card, status, focus and app-shell component-level decisions |
| [Component library architecture](./component-library.md) | Shared component layers, API conventions, accessibility baseline and inventory |
| [Component specifications](./component-specifications/actions-and-inputs.md) | Props, variants, states, accessibility, behavior and responsive rules for all 30 shared components |
| [Component variants](./component-variants.md) | Shared variant vocabulary and component variant matrix |
| [Financial data components](./financial-data-components.md) | Financial summary, breakdown, tax, allocation, quantity and reconciliation patterns |
| [Financial data tables](./data-table-specification.md) | Financial table schemas, sorting/filtering, selection, pagination, export and responsive overflow |
| [Chart guidelines](./chart-guidelines.md) | Accessible financial trend and reconciliation visualizations |
| [Financial formatting](./financial-formatting-guidelines.md) | Currency, exact decimal, date, quantity, tax and export display rules |
| [Prototype CSS mapping](./high-fidelity-screens/tokens.css) | CSS variables consumed by the static gallery |

## 2. Token layers

### Primitive tokens

Raw scale values with no component intent: brand and neutral color ramps, spacing steps, radii, font weights/sizes, durations and layer numbers. Primitive values are not referenced directly in product component styles unless the primitive is itself a reusable neutral scale.

### Semantic tokens

Meaning-bound aliases that adapt by theme: `surface.canvas`, `text.primary`, `action.primary`, `status.warning.text`, `border.control`, and `focus.ring`. Components use these tokens rather than raw hex values. Dark theme changes the semantic mapping while preserving the meaning.

### Component tokens

Component-specific sizing and semantic mappings: primary button foreground/background, input height/border, compact table row, status badge padding and app-shell dimensions. Component tokens reference semantic and scale tokens rather than inventing unrelated values.

## 3. Format, naming and references

- JSON uses a DTCG-style token shape: `$type`, `$value`, and optional `$description`, with explicit namespace roots (`color`, `spacing`, `typography`, `component`).
- Token names use lowercase kebab-case for multiword leaf names. Paths are stable API: `color.semantic.light.text.primary`.
- Merge the files by combining their top-level keys without stripping or adding namespace levels: the color file retains its `color` root, spacing retains `spacing`, typography retains `typography`, and the component file's `component` and `theme` groups remain at the collection root. Do not flatten the contents of `color`, `spacing`, or `typography`.
- Token aliases use `{group.path.to.token}` notation and resolve against the merged collection using full paths, including the root namespace, such as `{color.primitive.brand.teal-700}`, `{spacing.primitive.spacing.3}`, `{typography.primitive.font-weight.semibold}`, and `{component.button.height}`.
- Dimension values include units (`px`, `ms`); unitless values are used only for line-height, weights where supported, and z-index.
- Color values use six-digit hex except alpha-composited shadows, which use explicit RGBA.
- Do not add aliases that create cycles; every alias must resolve to one primitive or semantic token.
- `meta.status` is `proposed`. The format/version metadata describes this project collection, not a claim of formal DTCG certification.

## 4. Theme model

| Theme | Purpose | Status |
|---|---|---|
| Light | Baseline finance/evidence review | Proposed initial design target |
| Dark | Candidate semantic remapping for review | Exploratory; not approved for initial release |

Themes change only semantic values, not the business interpretation of a state. Source documents remain source-faithful and are never color-inverted. Status labels and icons remain present in both themes.

## 5. Token coverage

| Property | Token group |
|---|---|
| Brand, neutral and semantic colors | `color-tokens.json` |
| Font family, weights, sizes and line heights | `typography-tokens.json` |
| Spacing scale and layout dimensions | `spacing-tokens.json` |
| Border widths, radii, shadows and elevation | `spacing-tokens.json` |
| Z-index layers, transitions and animation durations | `spacing-tokens.json` |
| Responsive breakpoints | `spacing-tokens.json` |
| Focus outline and offset | `component-tokens.json` |
| Component-specific sizing, density and color usage | `component-tokens.json` |

## 6. CSS consumption and migration

Current CSS variables in `tokens.css` are the consumption layer for the gallery. The preferred mapping is:

| CSS variable | Canonical token |
|---|---|
| `--color-*`, `--canvas`, `--surface`, `--surface-subtle` | `color.semantic.*.surface.*` |
| `--color-text-*`, `--ink`, `--ink-secondary`, `--muted` | `color.semantic.*.text.*` |
| `--color-action-*`, `--color-status-*`, legacy `--teal`/`--blue`/`--amber`/`--red`/`--green` | `color.semantic.*.action/status.*` |
| `--space-*`, `--layout-*`, `--radius-*`, `--shadow-*`, `--z-index-*`, `--duration-*`, `--breakpoint-*` | `spacing.primitive.*` |
| `--font-ui`, `--font-size-*`, `--font-weight-*`, `--line-height-*`, `--letter-spacing-*` | `typography.primitive.*` |
| `--focus` / `--color-focus-ring` | `color.semantic.*.focus` |
| `--focus-width` | `spacing.primitive.border-width.focus` |
| `--focus-offset`, `--button-*`, `--input-*`, `--table-*`, `--card-*`, `--status-*` | `component.*` |

When product implementation begins, consume the canonical tokens through the team's chosen build framework. Until then, changes to JSON token values must be reflected in the CSS mapping in the same change. Do not copy raw values into screens when a semantic/component token exists.

## 7. Accessibility and motion rules

- Pair every status color with visible text and, where helpful, an icon; color is never the sole status carrier.
- Preserve visible keyboard focus with a 3px outline and 2px offset; test against each theme's actual adjacent surface.
- Maintain accessible target size for touch controls (44px target even when compact visual controls are 40px high).
- Honor `prefers-reduced-motion`; transitions and nonessential animation must be removed or minimized.
- Never communicate financial sign/direction through color alone; retain currency, sign and an explicit label/icon.
- Token-level contrast spot-checks are preliminary only. Test rendered text, controls, boundaries, focus, selected, hover and disabled states before claiming WCAG conformance.

## 8. Governance and approval

1. Product/design stakeholders approve the visual direction and primitive brand palette.
2. Design owner reviews semantic names and component ownership before implementation.
3. Every new token includes a purpose, value, type, and theme mapping where applicable.
4. Prefer reusing an existing scale step over adding a one-off value. Add a new primitive only with a documented need.
5. Breaking token renames require a migration map; avoid silently changing the meaning of an existing token.
6. Dark theme remains gated until representative workflows and semantic states pass contrast, accessibility and usability review.
7. Release tokens only after the PRD/design approval gate is satisfied; these files currently remain proposals.

## 9. Related design sources

- [Visual Identity](./visual-identity.md)
- [High-Fidelity Design Specification](./high-fidelity-design-specification.md)
- [Visual Review](./visual-review.md)
- [Design Decisions](./design-decisions.md)

