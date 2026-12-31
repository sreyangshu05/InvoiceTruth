# InvoiceTruth Iconography System

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-013 - Iconography & Illustration System  
**Status:** Proposed system for approval  
**Date:** 2026-12-01

## 1. Purpose and design principles

Icons provide fast recognition and navigation support; they do not replace labels, evidence or business-state text. Follow the **Evidence-first Ledger** direction: restrained, consistent line icons that clarify source, action and status without implying certainty or automation that the product does not provide.

1. One semantic meaning maps to one icon across modules.
2. Prefer recognizable, conventional metaphors; do not invent ambiguous symbols for finance concepts.
3. Use a visible text label for navigation and consequential actions.
4. Status icons supplement status words; color and shape are also supplemental, never the sole cue.
5. Avoid decorative icon clusters, emoji, mixed icon families and icons used only to fill whitespace.
6. Never use an icon to imply payment execution, delivery confirmation, verification, fraud, approval or safety unless the underlying record establishes that fact.

## 2. Recommended icon library

**Recommendation:** Use [Lucide](https://lucide.dev/) through the framework-specific package (for the proposed React frontend, `lucide-react`) for product interface icons, subject to dependency and license review during implementation.

| Criterion | Lucide assessment |
|---|---|
| Visual consistency | Coherent outline set with consistent 24px viewBox and configurable stroke |
| Fit for InvoiceTruth | Neutral line style suits dense tables, navigation, evidence tools and status support |
| Technical integration | SVG output supports sizing, CSS current color, tree-shaking and accessible markup |
| Delivery | Bundle only icons actually used; do not load a third-party CDN at runtime |
| Licensing | Open-source ISC license; preserve required notices and complete legal review before distribution |
| Risk/limitation | Icon names and availability can change between library releases; pin the reviewed version and validate names in that version |

Heroicons and Material Symbols are reasonable alternatives, but introducing multiple packs would create inconsistent geometry and semantics without a demonstrated need. Do not mix a second icon set into the application for individual edge cases. Keep this as a design recommendation; no runtime dependency is introduced by this documentation or the static gallery.

The existing static screen gallery contains text glyph placeholders for a few controls (for example, disclosure, zoom and overflow). Treat those as prototype placeholders only; production components should use the reviewed icon asset and accessible-label rules below.

## 3. Sizing, stroke and alignment

| Size | Typical use | Stroke |
|---:|---|---:|
| 16px | Inline status, table row utility, compact control | 2px |
| 20px | Default navigation, toolbar and button icon | 2px |
| 24px | Prominent standalone action or page context | 2px |
| 32px | Small explanatory diagram only | 2px |
| 48-64px | Restrained empty-state/onboarding illustration elements | 2px, optically balanced |

Use the library's 24px grid and a consistent 2px stroke for UI icons. Scale with CSS/SVG dimensions; do not stretch in one axis, use font glyph icons, or apply per-icon stroke weights to imply severity. Align icons to the text baseline or visual center of their control. For icon + label, use a 4-8px gap. Maintain existing 44px minimum touch targets even when the icon itself is 16-20px.

Use the 16px size only where the adjacent text remains legible and the icon is not the sole control affordance. Never shrink a touch target just because the icon is small.

## 4. Color and states

- Default icon color inherits the adjacent text (`currentColor`).
- Use semantic color tokens only when the icon reinforces a visible status or action label.
- Decorative/informational icons use neutral or brand color; do not assign red/green to financial direction.
- Disabled controls retain the documented disabled contrast and remain labeled; disabled appearance never means completed.
- Focus is applied to the interactive control, not a standalone decorative SVG.
- Do not animate icons by default. A processing spinner may rotate only while active; respect reduced motion and provide “Processing” text.

## 5. Accessibility and fallback behavior

### Accessible names

- Icon-only interactive controls require an accessible name that describes the action and object, e.g. “Open actions for invoice INV-2841,” not “More” alone.
- Prefer visible text next to icons for navigation and consequential actions (approve, reject, export, delete, revoke, allocate).
- When an adjacent label already communicates the exact meaning, mark the SVG decorative (`aria-hidden="true"`, `focusable="false"`). Do not duplicate the label in the accessibility tree.
- If an icon itself conveys information not present in the text, provide a programmatic text alternative; do not rely on a hover-only tooltip or SVG title alone.
- Status badges always expose the status text (e.g. “Pending review”); the icon is decorative when the same state is named.
- Decorative SVGs are not focusable. Icons do not become independent tab stops.

### Fallbacks

- If an icon asset or library entry is missing, preserve the visible text label and omit the decorative icon.
- For an icon-only action, render a visible text fallback or do not render the action; never show an unrelated generic icon or a blank clickable control.
- For document type, use a generic document icon plus a visible type/extension label when a specialized icon is unavailable.
- Avoid emoji, Unicode dingbats and platform-dependent text glyphs as production icon fallbacks.
- If icons fail to load, navigation and actions remain understandable and operable without them.

## 6. Semantic usage

The approved names and intended meanings are enumerated in [Icon Inventory](./icon-inventory.md). A library icon name is a candidate asset mapping, not a state machine or a substitute for domain verification.

### Actions

Use a stable action verb and object. `Plus` means create/add; `Upload` means choose/send a file; `Download` means save/export locally; `Pencil` means edit; `Trash2` means delete and requires visible consequence wording/confirmation. Keep document upload distinct from import, export and payment evidence recording.

### Navigation

Navigation icons accompany visible labels and follow the same meaning on every route. Avoid placing the same icon beside different top-level destinations. Navigation visibility is not authorization; backend permissions continue to govern access.

### Status and financial evidence

The inventory provides distinct icon candidates for Draft, Processing, Matched, Partially matched, Unmatched, Verified, Pending review, Disputed, Failed and Settled. Each is paired with visible status wording. In particular:

- `Link2` means a recorded match relationship, not validation.
- `BadgeCheck` means a scoped verification, not approval or settlement.
- `ReceiptText` is reserved for settlement evidence established by the authoritative source; do not show it for payment intent/reference alone.
- `Unlink` means no association, not failure or fraud.

### Documents and file types

File icons identify broad media/type only. They do not prove file contents, authenticity, malware safety, OCR success or acceptance. Display a textual type/extension and the actual processing/security status separately.

## 7. Illustration language

Use original, simple line-art diagrams for onboarding or a genuinely helpful empty state. Illustrations are optional. See [Illustration Guidelines](./illustration-guidelines.md) for composition, use cases and prohibited implications.

## 8. Governance

- Keep a single reviewed inventory as the source for semantic icon names and accessible labels.
- Confirm each candidate name exists in the pinned library version before implementation.
- Review changes to status/action icon mappings with product and accessibility owners.
- Do not add icons solely to increase visual density or make a screen appear more “finished.”
- Recheck usage after localization, narrow reflow and keyboard/screen-reader review.

## 9. Related documents

- [Icon Inventory](./icon-inventory.md)
- [Illustration Guidelines](./illustration-guidelines.md)
- [Visual Identity](./visual-identity.md)
- [Design Token Architecture](./design-tokens.md)

