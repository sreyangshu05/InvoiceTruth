# InvoiceTruth Typography System

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-011 - Typography System  
**Status:** Proposed system for approval; typeface bundling and final values pending review  
**Date:** 2026-12-01

## 1. Purpose and source of truth

Typography must support two equally important tasks: comfortable reading of explanations and precise inspection of dense financial evidence. The canonical primitive font families, weights, sizes, line heights and text styles are in [typography-tokens.json](./tokens/typography-tokens.json); [typography-scale.json](./typography-scale.json) defines the responsive role-to-scale specification for product and prototype use.

The proposed primary family is Inter with system fallbacks. This remains a proposal until licensing, glyph coverage and representative-language rendering are verified. No font download or embedding is implied by these design tokens.

## 2. Typeface selection and fallback

### Primary family

Use **Inter** for interface text when it is available locally or is bundled after license and distribution approval. It has a neutral, highly legible sans-serif design suited to compact labels, tables and mixed-case financial identifiers. Use tabular numerals for comparable numeric columns.

### Fallback families

Use `system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif` after Inter. The browser/platform fallback is preferred over forcing a second branded family: fewer font files reduce loading and glyph-substitution risks while allowing native coverage on each operating system.

For multilingual deployment, validate the actual selected font and fallback chain for supported scripts before release. Candidate system fallbacks include `"Noto Sans"` for broad script coverage, `"Noto Sans CJK SC"` / `"Noto Sans CJK JP"` / `"Noto Sans CJK KR"` for relevant CJK locales, and `"Noto Sans Arabic"` for Arabic where installed or separately approved for bundling. These are fallback candidates, not required downloads. Do not mix scripts within a financial identifier unless the source contains them.

Use the browser's locale-aware fallback for currency symbols and localized text. Set document language and direction (`lang`, `dir`) from the active locale; support right-to-left layout explicitly rather than relying on glyph mirroring. Test line wrapping and table overflow for each supported script.

### Monospaced text

Use the existing system monospace stack only for technical correlation IDs, code-like payload excerpts or other data where fixed-width characters improve scanning. Do not use a monospace face for normal invoice amounts or general tables by default.

## 3. Type scale and hierarchy

Use sentence case and hierarchy before decorative weight or color. The compact application uses a restrained scale; do not make dense pages appear legible by shrinking essential content.

| Role | Desktop size / line height | Narrow size / line height | Weight | Typical use |
|---|---:|---:|---:|---|
| Display / marketing title | 32px / 1.2 | 28px / 1.2 | 700 | Public landing hero only |
| Page title (H1) | 26px / 1.25 | 24px / 1.25 | 700 | One main heading per page |
| Section title (H2) | 19px / 1.35 | 18px / 1.35 | 600 | Major content group |
| Subsection title (H3) | 16px / 1.35 | 16px / 1.35 | 600 | Table, panel or form section |
| Body | 14px / 1.5 | 14px / 1.5 | 400 | Default application copy |
| Body large | 16px / 1.5 | 16px / 1.5 | 400 | Introductory text, long-form help |
| Control label / button | 14px / 1.4 | 14px / 1.4 | 600 | Persistent labels and actions |
| Table data | 13px / 1.45 | 13px / 1.45 | 400 | Dense row content; do not go below 13px |
| Financial amount | 14px / 1.4 | 14px / 1.4 | 500 | Primary amount columns and totals |
| Table heading | 12px / 1.35 | 12px / 1.35 | 600 | Compact column labels |
| Helper / caption | 12px / 1.35 | 12px / 1.35 | 400 | Secondary instructions, source metadata |
| Eyebrow / compact ID label | 11px / 1.35 | 11px / 1.35 | 700 | Short metadata only; never essential instructions |
| Error text | 13px / 1.4 | 13px / 1.4 | 500 or 600 | Field-level error, beside a persistent label |

An H4 or deeper heading should use 14px / 1.4 semibold and be used sparingly. Avoid skipping heading levels for visual styling. Maintain semantic heading order even where visual size differs.

## 4. Component typography

### Forms and errors

- Keep labels persistent and associated with the control; use 14px semibold.
- Inputs use 14px regular text. Placeholder text is supplementary and never substitutes for a label.
- Helper and error text use at least 12px with line-height 1.35 or greater; longer explanations use 13px.
- An error is identified by text and association (for example `aria-describedby` and invalid state), not color alone. State what needs correction and preserve safe user input.

### Buttons and actions

- Use 14px semibold for primary, secondary and destructive button labels.
- Keep labels sentence case and action-oriented. Do not shrink labels to accommodate excessive button text; wrap or use a wider layout.
- Icon-only buttons retain a programmatic accessible name and tooltip/visible context where appropriate.

### Tables and financial data

- Use 13px regular for ordinary table cells and 12px semibold for compact headings. Financial amounts should use 14px medium in high-priority comparison columns; 13px is the minimum in exceptionally dense tables.
- Apply tabular numerals (`font-variant-numeric: tabular-nums`) to amounts, quantities, percentages and aligned identifiers where comparison is useful.
- Right-align numeric values and align decimal positions where the table structure allows. Preserve a clear currency code/symbol, sign, unit and date context.
- Do not use font size, weight or color alone to imply approval, payment or confidence. Totals can use 600 weight and a rule/spacing distinction without becoming oversized.
- Allow users to zoom/reflow. Avoid truncating amounts; if space is constrained, use responsive column priorities and a labeled detail view rather than hiding precision.

## 5. Financial number formatting

Typography controls legibility; locale and domain rules control the formatted value. Format normalized monetary values with locale-aware currency formatting (for example `Intl.NumberFormat` with an explicit locale and currency code) and apply these rules:

1. Use the record's currency, not the viewer's presumed default. Display an ISO 4217 code in tables or headers whenever symbols could be ambiguous or currencies are mixed.
2. Derive fraction digits from the currency/domain precision and stored value. Do not hard-code two decimal places for every currency; respect zero-, two- and three-decimal currencies where applicable.
3. Keep the authoritative stored precision and raw/source-extracted string. A display-rounded number must not overwrite the source or accounting value.
4. Preserve explicit sign and transaction direction. A negative amount uses the locale's negative format; debit/credit direction also has a textual or structural cue and is never communicated only by red/green.
5. Group digits and place decimal separators according to the active locale. Do not manually insert separators or concatenate a currency symbol without locale-aware formatting.
6. Percentages, rates, quantities and unit prices follow their own domain precision and unit rules; do not apply currency formatting to them.
7. If a number is missing, display a truthful missing state such as “Not provided” rather than rendering zero. Keep values unrounded in calculations; presentation formatting must not change reconciliation arithmetic.

## 6. Responsive behavior

Use the same content hierarchy at all widths. Scale only the largest display and page headings on narrow viewports; preserve body, labels, table text and financial values. The specified 480px narrow breakpoint follows the existing design tokens.

- On narrow screens, wrap titles naturally and allow action groups to stack; do not clip headings or remove meaningful context.
- Keep interactive controls at the established minimum touch target even when their label type remains 14px.
- For dense wide tables, use the existing responsive card/detail pattern with field labels, or horizontal scrolling with clear affordance. Do not reduce type below the defined minimum to fit the viewport.
- At 200% zoom, verify no text, currency symbol, error message, focus ring or primary action is clipped or obscured.
- The scale in [typography-scale.json](./typography-scale.json) is the normative responsive role map; media-query behavior must preserve user text zoom.

## 7. Accessibility and quality checks

- Use semantic headings, labels and table header associations. Typography roles do not replace HTML semantics.
- Verify text resizing and reflow at 200% zoom, browser text scaling, keyboard focus, screen-reader announcements and long translated strings.
- Test Inter and fallback rendering with currency glyphs, minus signs, decimal/group separators, non-Latin scripts and mixed-direction text.
- Ensure financial columns remain aligned when fallback fonts are used; tabular figures may not be present in every font, so confirm actual rendering.
- Do not claim accessibility conformance based only on token values. Review rendered screens in all supported locales and theme states.

## 8. Approval and related sources

Inter licensing/bundling, supported locales, financial precision policy and final scale values require owner review. The type system remains a proposal until those decisions and rendered usability checks are complete.

- [Typography tokens](./tokens/typography-tokens.json)
- [Typography scale](./typography-scale.json)
- [Design Token Architecture](./design-tokens.md)
- [Visual Identity](./visual-identity.md)
- [High-Fidelity Design Specification](./high-fidelity-design-specification.md)

