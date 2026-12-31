# InvoiceTruth Colour System

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-010 - Colour System & Semantic Status Design  
**Status:** Complete proposal for approval; not formally approved  
**Date:** 2026-12-01

## 1. Purpose and source of truth

This colour system centralizes brand, interface, interaction, financial-status and chart colours for consistent use across InvoiceTruth modules. The canonical values live in [color-tokens.json](./tokens/color-tokens.json); other visual components should consume semantic tokens rather than raw hex values.

The **Evidence-first Ledger** direction remains the design recommendation. The light theme is the proposed baseline. Dark theme is a candidate mapping for review and is not approved for initial release. Token-level results are documented in [Contrast Validation](./contrast-validation.md); they do not constitute a WCAG conformance claim for a rendered product.

## 2. Brand and secondary palette

| Role | Light value | Dark value | Use |
|---|---|---|---|
| Primary ink | `#17324D` | `#E7EEF3` | Primary text and hierarchy |
| Secondary ink | `#35536B` | `#C2D0DA` | Secondary labels and headings |
| Muted text | `#526575` | `#A7B8C5` | Helper text; still readable |
| Brand action teal | `#006B64` | `#57C7BB` | Primary action, key link, selected state |
| Teal hover | `#00564F` | `#78D6CD` | Primary interactive hover |
| Teal pressed | `#00443F` | `#3EA99D` | Primary action pressed/active |
| Informational blue | `#245B8F` | `#83B9EE` | Information, processing and matched-state family |
| Chart purple | `#6B4E9B` | `#C2A8FF` | Data-series distinction only |
| Chart orange | `#9A4F15` | `#F0A078` | Data-series distinction only |

Purple and orange are secondary data-visualization accents, not new brand actions or status meanings. Do not use chart colours as an ad-hoc severity scale.

## 3. Neutral surfaces, text and borders

| Semantic role | Light | Dark | Rule |
|---|---|---|---|
| Canvas | `#F5F7F8` | `#111A22` | Overall app background |
| Default surface | `#FFFFFF` | `#17232D` | Cards, tables, dialogs |
| Subtle surface | `#EDF2F4` | `#202F3B` | Header bands, disabled surfaces, neutral state fill |
| Raised surface | `#FFFFFF` | `#1C2A35` | Overlay surface, with elevation token |
| Control boundary | `#7D8F9B` | `#718696` | Required visible input/control outline |
| Subtle separator | `#D5DEE3` | `#3A4B58` | Grouping only; never the sole control/selection cue |

Preserve strong text contrast and clear boundaries in both themes. Source-document previews remain faithful to the source; do not invert or recolor document content.

## 4. Interactive states

| State | Light treatment | Dark treatment | Required behavior |
|---|---|---|---|
| Default primary | Teal `#006B64`, white foreground | Teal `#57C7BB`, ink `#111A22` | One primary action per decision context |
| Hover | `#00564F` | `#78D6CD` | Keep label and border legible |
| Pressed/active | `#00443F` | `#3EA99D` | Pair with shape and interaction state |
| Focus | `#005FCC` ring | `#91C5FF` ring | 3px visible ring with 2px offset; preserve keyboard focus |
| Disabled | Text `#526575`, surface `#EDF2F4`, border `#D5DEE3` | Text `#A7B8C5`, surface `#202F3B`, border `#3A4B58` | Keep disabled action discernible; do not imply completion |
| Destructive | Blocking red `#9B2C2C` / `#FF9A91` | Blocking red `#9B2C2C` / `#FF9A91` | Require clear action wording and consequence confirmation |

The dark destructive foreground uses the dark semantic status token `#FF9A91`; its fill is `#4A2528`. Do not use a destructive colour for routine warnings or unresolved differences.

## 5. Semantic status families

| Family | Light text / surface | Dark text / surface | Meaning |
|---|---|---|---|
| Neutral | `#35536B` / `#EDF2F4` | `#C2D0DA` / `#202F3B` | Draft, not started, no candidate |
| Information | `#245B8F` / `#FFFFFF` | `#83B9EE` / `#17232D` | Processing, source updated, candidate/matched |
| Warning/review | `#7A4B00` / `#FFF3D6` | `#F1C36D` / `#483719` | Partial, disputed, pending human review |
| Blocking/error | `#9B2C2C` / `#FCE8E6` | `#FF9A91` / `#4A2528` | Failure or blocked next action with reason/recovery |
| Verified | `#24613B` / `#E8F4EA` | `#8CD29D` / `#1E3C2B` | A specifically scoped evidence/record verification |

Exact state-to-family rules are in [Status Colour Map](./status-colour-map.md). Every status includes a visible text label and may include a non-colour icon; colour never changes the underlying business state.

## 6. Financial visualizations

| Series token | Light | Dark |
|---|---|---|
| `series-1` | `#245B8F` | `#83B9EE` |
| `series-2` | `#006B64` | `#57C7BB` |
| `series-3` | `#6B4E9B` | `#C2A8FF` |
| `series-4` | `#9A4F15` | `#F0A078` |
| `series-5` | `#526575` | `#A7B8C5` |

Use explicit legend labels, direct values or a table equivalent. Vary markers, line styles or labels so colour is not the only way to distinguish series. Do not encode debit/credit direction only with red/green; retain sign, currency and explicit direction text/symbol.

## 7. Rules for consistent use

1. Use semantic names (`status.warning.text`) in components, not raw palette values.
2. The same semantic state uses the same family across Documents, Procurement, Reconciliation, Payments, Reports and Administration.
3. Keep `Matched`, `Verified`, `Approved`, `Delivered` and `Settled` distinct in both text and meaning.
4. Green is allowed for `Settled` only when authoritative settlement evidence establishes that state. If only a payment reference or bank line is recorded, display **Payment evidence recorded** in a neutral/information family.
5. `Unmatched` is not automatically an error or failed payment; use neutral styling unless a separate rule makes the workflow blocking.
6. Warning means review or uncertainty, not misconduct. A dispute is not proof of fraud.
7. Dark mode must retain the same state mapping, labels and focus treatment. It remains gated on complete accessibility/usability review.
8. Revalidate colour pairs whenever a token changes. See [Contrast Validation](./contrast-validation.md).

## 8. Approval gates

- Product/design stakeholders approve the proposed primary/secondary palette and theme status.
- Design review confirms semantic status wording and state ownership with product/business rules.
- Accessibility review tests actual rendered component states, including focus, hover, disabled, selected and high zoom.
- Dark mode remains an exploration until approved separately.

## 9. Related documents

- [Status Colour Map](./status-colour-map.md)
- [Contrast Validation](./contrast-validation.md)
- [Design Token Architecture](./design-tokens.md)
- [Color Token JSON](./tokens/color-tokens.json)
- [Visual Identity](./visual-identity.md)

