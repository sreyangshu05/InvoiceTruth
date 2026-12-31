# InvoiceTruth Visual Identity

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-001 - Product Design Direction & Visual Identity  
**Status:** Proposed visual system; approval pending  
**Date:** 2026-12-01

## 1. Identity concept

**Working concept:** “Clear evidence. Confident decisions.”

InvoiceTruth should feel like a well-organized finance workbench: calm enough for high-stakes review, direct enough for daily operations, and human enough to make uncertainty and follow-up visible. The interface should signal disciplined evidence handling, not promise that automation knows more than the source material.

This is a product-interface identity proposal, not a final marketing brand, logo, or registered mark. Brand name, logo, typography licensing, and legal clearance remain separate decisions.

## 2. Core palette

Use semantic tokens rather than raw colors in components. The values below are initial design tokens; verify rendered contrast and states in the actual components before claiming WCAG conformance.

| Token | Initial value | Use |
|---|---|---|
| `ink-900` | `#17324D` | Main text, navigation structure, strong headings |
| `ink-700` | `#35536B` | Secondary headings and labels |
| `slate-600` | `#526575` | Secondary text when contrast-tested |
| `canvas` | `#F5F7F8` | App background |
| `surface` | `#FFFFFF` | Cards, tables, dialogs, review work areas |
| `border` | `#7D8F9B` | Default visible control boundary; checked to exceed 3:1 on white and light canvas |
| `teal-700` | `#006B64` | Primary action, selected state and key links |
| `teal-100` | `#E5F3F1` | Soft selected/neutral info background |
| `blue-700` | `#245B8F` | Informational link/state when distinct from primary action |
| `amber-800` | `#7A4B00` | Warning text/icon and attention states |
| `amber-100` | `#FFF3D6` | Warning background |
| `red-800` | `#9B2C2C` | Error/blocking text/icon |
| `red-100` | `#FCE8E6` | Error/blocking background |
| `green-800` | `#24613B` | Confirmed/complete state, only when confirmation is semantically correct |
| `green-100` | `#E8F4EA` | Confirmed/complete background |

Color is not the sole carrier of meaning. Pair statuses with a text label and optional icon; use shape/pattern or explicit sign/arrow for financial direction. Ensure focus, selected, disabled, hover, high-contrast and dark-theme variants are independently tested.

## 3. Typography and numerals

- Use a clear sans-serif interface face, with `Inter` as a candidate and robust system sans-serif fallbacks. Confirm font license and supported glyph coverage before bundling.
- Use a restrained type scale: page title, section title, body, compact table label and helper text. Avoid miniature labels as a substitute for information architecture.
- Prefer sentence case; reserve all-caps for short IDs or compact table headers where legibility is retained.
- Use tabular numerals for aligned financial and operational data. Keep font weight and color consistent across columns so alignment—not decoration—supports comparison.
- Preserve source text as source content; do not silently reformat original invoice identifiers, supplier references or extracted strings.
- Ensure zoom/reflow and text scaling do not clip table actions, dialog controls or evidence labels.

## 4. Spacing, shape and elevation

- Use a 4px base spacing scale with a small number of documented steps.
- Prefer square-to-softly-rounded controls and surfaces (initial radius range 4-8px); avoid pill-shaped finance tables or overly playful cards.
- Use borders and whitespace before shadows to define hierarchy. Reserve stronger elevation for temporary overlays such as menus and dialogs.
- Table row density should be adjustable by design token; keep an accessible target size for actionable controls and meet the existing mobile touch-target requirements.
- Use consistent icon stroke/weight and a single icon family; every icon-only action requires an accessible name and visible or discoverable explanation.

## 5. Semantic status system

Status color is assigned to semantic intent and must not redefine business states:

| Semantic family | Visual treatment | Example labels |
|---|---|---|
| Neutral/in-progress | Slate or teal tint; progress indicator only where determinate | Queued, Processing, Not started |
| Information | Blue/neutral; no implied approval | Source updated, Policy note |
| Review/warning | Amber with icon + text | Needs review, Evidence incomplete, Possible duplicate |
| Blocking/error | Red with icon + explicit reason and recovery action | Upload rejected, Conflicting evidence, Approval blocked |
| Verified/complete | Green with explicit scope of what was verified | Evidence verified, Export ready |
| Read-only/restricted | Neutral lock/eye label, with scope where safe | Read-only, Limited access |

“Matched,” “verified,” “approved,” “delivered” and “settled” are not interchangeable; each keeps its own domain definition. A green tone alone never signals that money was paid or goods physically received.

## 6. Imagery, illustration and iconography

- Prefer real product evidence and restrained diagrams in onboarding/help materials; never use fabricated invoices or customer data as background decoration.
- Product screenshots and examples use clearly fictional or synthetic names, amounts, identifiers and files.
- Avoid generic stock images of people holding laptops in core finance workflows. Any illustration should clarify capture, provenance, or process rather than imply guaranteed financial outcomes.
- Use icons for recognizable actions and supplementary scanability; pair with text for consequential actions such as approve, waive, reverse, export or delete.
- Use no competitor marks or copied product screenshots in InvoiceTruth product chrome.

## 7. Theme guidance

The initial shipped visual target is the light theme. A dark theme may be explored after the light system and primary workflows are validated. Dark tokens must preserve the same semantic colors and legibility without using brightness alone to distinguish risk or state.

## 8. Design-system adoption and quality checks

Before component implementation, create token samples and test:

- Text, large text, icons, boundaries, selection, focus and disabled control contrast.
- Table density with realistic synthetic invoice/payment/line-item values.
- Long identifiers, large and negative amounts, multiple currencies and localized dates.
- Screen magnification/reflow, keyboard-only interaction and screen-reader status announcements.
- Light-theme and candidate dark-theme status parity.
- Receiver and Auditor views with restricted values absent from the returned UI data, not merely obscured.

## 9. Related design artifacts

- [Design Token Architecture](./design-tokens.md)
- [Design Direction](./design-direction.md)
- [Design Reference Board](./design-reference-board.md)
- [Design Decisions](./design-decisions.md)
- [Iconography System](./iconography-system.md)
- [Illustration Guidelines](./illustration-guidelines.md)
