# InvoiceTruth OCR Field Components

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-022 - TruthOCR Document Review Interface  
**Status:** Proposed component specification  
**Date:** 2026-12-01

## 1. Shared field-row anatomy

Every reviewable extraction field uses the same semantic structure:

1. Persistent field label and optional required/critical designation from the active extraction profile.
2. Editable canonical candidate or an explicit missing/unresolved state.
3. Source-observed raw text when available, kept distinct from normalized value.
4. Per-field extraction confidence and review state, not a document-wide score alone.
5. Validation finding(s) with severity, named rule and concise reason.
6. Evidence affordance: page number and source-region jump where provenance exists.
7. Correction state: unchanged, edited, cleared, unresolved, or human-corrected.

An input's placeholder is not its label. Make errors and help text programmatically associated with the control. Do not rely on color, icon, or position alone.

## 2. Component contracts

| Component | Purpose and content | Interaction/states | Accessibility and responsive behavior |
|---|---|---|---|
| `OcrFieldRow` | Common wrapper for label, candidate, raw value, confidence, validation and evidence | Read-only, editable, changed, missing, unresolved, invalid, conflict, saving | Semantic group with persistent label; compact stacks to a single column on mobile |
| `EvidenceValueInput` | Correct one supported scalar while preserving the source observation | Focus/edit/clear/restore candidate; input errors; server conflict | Visible focus; keyboard action to jump to source; never put raw data only in a tooltip |
| `ConfidenceIndicator` | Display calibrated field-extraction confidence and review need | High/low/unavailable/uncalibrated; optional details show score method/calibration only when approved | Text label plus optional icon; no inferred threshold or color-only meaning |
| `ValidationMessage` | Explain format, arithmetic, missing-value or schema checks | Informational, warning, blocking, not evaluated | Associate with field; distinguish “not evaluated” from passed |
| `EvidenceLink` | Navigate between a field and its page/region | Known region, page only, no location, preview unavailable | Keyboard-operable; announce page/region; retain field focus when returning |
| `LineItemGrid` | Review stable line rows and per-cell provenance | Add/edit/clear supported cells; row add/remove only when schema and policy permit; row-level findings | Stable row IDs, table semantics, mobile row cards with field labels, never index-only identity |
| `TaxComponentList` | Review multiple header/line tax components | Edit supported label/rate/base/amount; add/remove only when allowed; total mismatch | Group related values and currencies; preserve component provenance and ordering |
| `ReviewHistoryPanel` | Show immutable extraction/correction/reprocess versions and audit events | View/diff prior versions; no historical mutation | Chronological list/table with actor/time and screen-reader labels |

Components render authorized data supplied by the feature. They do not determine role permissions, financial policy, thresholds, entity identity, or persisted state.

## 3. Field type behavior

- **Text identifiers and names:** Preserve punctuation, leading zeros and raw spelling. Normalization is separately labeled; never silently equate extracted supplier text with a canonical supplier record.
- **Dates:** Display raw source and canonical date separately. Ambiguous locale/order remains unresolved until corrected under an approved locale.
- **Currency and money:** Pair every monetary amount with explicit currency. Keep edit values as exact decimal strings; show source amount and calculated check result separately. Do not accept a symbol as currency identity.
- **Quantity and unit price:** Keep exact decimal text and unit. Do not coerce quantity to an integer.
- **Tax:** Keep each rate, taxable base, component amount, currency and source separate. Do not synthesize tax allocations from a header total.
- **Booleans/enums/classification:** Provide controlled, accessible choices and expose whether a choice is machine-proposed or human-confirmed.
- **Missing/null:** Distinguish not extracted, not present, not applicable, and unresolved only when the data contract supports the distinction. Do not convert a missing amount to zero.

## 4. Confidence and validation presentation

Confidence applies to the specific extracted field/cell and is not proof of correctness. Use calibrated field-extraction confidence for review cues; raw provider/OCR confidence may appear in an expandable diagnostic detail only for users permitted to see it. Label uncalibrated or unavailable values explicitly. Do not show a single average as a substitute for individual critical-field status.

Validation states are separate from confidence:

- **Passed:** Named check ran and passed; this does not increase extraction confidence.
- **Warning:** Review is recommended but saving may be allowed by policy.
- **Blocking:** Required data or a policy check prevents the next transition.
- **Not evaluated:** Inputs/rule are unavailable or unresolved; never present as pass.

The policy/service determines severities. The component displays them but does not embed a tax jurisdiction, hard-coded confidence threshold, currency precision, or rounding rule.

## 5. Line items and tax breakdown

The line-item grid contains description, quantity/unit, unit price, discount where present, tax references/components, and line amount. Each cell has its own edit value, confidence, validation and evidence link. Preserve stable row identity across re-extraction and correction; if row matching is uncertain, show a row-add/remove diff rather than silently shifting edits to another line.

The tax breakdown supports multiple components, optional header-level and line-level tax, and source values that may be incomplete. Show source and calculated totals as separate values with named policy/check context. Never rebalance or redistribute a difference automatically.

## 6. Variants and states

| Variant | Use |
|---|---|
| Compact | Dense header details where the user still needs confidence, error and source affordances |
| Standard | Default field review row |
| Table cell | Line-item use; keeps label/header and row identity accessible |
| Read-only | Auditor or view-only users; preserves evidence/status without edit affordance |
| Restricted | Omits unauthorized field data entirely and indicates only that a field is unavailable when policy permits |

Every component supports loading, unavailable, permission-denied and server-error states without stale or success-shaped fallback content. Unsaved edits are visually distinct from saved human-corrected versions.

## 7. Related specifications

- [TruthOCR Review Workspace](./truthocr-review-workspace.md)
- [Document Correction Interactions](./document-correction-interactions.md)
- [Component Library Architecture](./component-library.md)
- [Financial Data Components](./financial-data-components.md)
- [Financial Formatting Guidelines](./financial-formatting-guidelines.md)
- [Document Extraction Schema](../architecture/extraction-schema.md)
- [Money and Currency Policy](../architecture/money-and-currency-policy.md)
