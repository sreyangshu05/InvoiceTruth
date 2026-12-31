# InvoiceTruth Product Design Direction

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-001 - Product Design Direction & Visual Identity  
**Status:** Recommended direction; stakeholder approval pending  
**Date:** 2026-12-01

## 1. Decision summary

Recommend **Evidence-first Ledger**: a calm, precise and approachable professional interface that puts source evidence, financial facts and the next review action in a clear hierarchy. Use a light, neutral workspace by default, restrained teal as the primary action/accent, and explicit text-and-icon status treatments. Support dense desktop finance work without sacrificing accessible mobile capture and review.

This direction applies the existing product and frontend architecture. It does not change the React/TypeScript application, API, roles, tenant boundaries, data model, or security rules.

## 2. Source status and design scope

The design is grounded in:

- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md), especially the V1 AP evidence loop and primary personas.
- [P00-010 User Personas](../P00-010-User-Persona-Development.md) and [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md).
- [Frontend Architecture](../architecture/frontend-architecture.md), including one role-aware application shell, responsive workflows, server-authoritative permissions, mobile capture and WCAG 2.1 AA.
- [High-Level System Architecture](../architecture/high-level-architecture.md), particularly immutable evidence, human review, distinct confidence and reconciliation states, and no implication that recorded documents prove real-world delivery or settlement.

**Approval limitation:** The PRD identifies itself as pending stakeholder sign-off. The consolidated P01-024 architecture blueprint requested by the preceding prompt is not present in the workspace; this recommendation uses the existing architecture decisions and frontend/high-level architecture instead. The visual direction is therefore a recommendation for review, not a claim that either the PRD or this design has received formal approval.

## 3. Users and primary design jobs

| Group | Priority | Core design job | Design consequence |
|---|---|---|---|
| Bookkeeper/accountant (PER-07) | Primary daily operator | Triage documents, correct extraction, import statements, verify matches, resolve exceptions and prepare audit exports | Efficient review queue, keyboard-friendly tables, predictable batch actions, evidence visible beside values |
| Business owner (PER-01/PER-02) | Primary buyer and risk owner | Understand exceptions and exposure, review approvals, confirm the business is not paying for unsupported items | Clear summary before detail; explicit pending/verified/approved/settled distinctions; no exaggerated “savings” or certainty |
| Receiver/capture-only user (ROLE-07) | Focused mobile operator | Capture delivery evidence quickly without seeing confidential prices or balances | One-purpose mobile capture, large targets, obvious upload progress, server-side omission of restricted fields |
| Finance manager/procurement user | Secondary operator/approver | Inspect line-level differences, enforce approval separation, and make reasoned decisions | Comparable values, policy/tolerance context, approval history and author/approver separation |
| Read-only auditor | Restricted, time-bound user | Trace source documents, decisions and corrections | Chronology, provenance, immutable source links, read-only affordances and scope visibility |
| Platform administrator | Operational user, not a tenant finance role | Operate service configuration under restricted access | Separate operational shell and identity boundary; no routine cross-tenant finance view |

Roles describe permission profiles, not different products. Present a single coherent application shell with navigation and actions derived from server-provided capabilities.

## 4. Product personality and design principles

### Personality

- **Trustworthy, not grandiose:** State what the evidence supports; do not imply that software proves intent, delivery or payment beyond recorded data.
- **Professional, not institutional:** Use orderly grids and restrained color without imitating a bank portal or government form.
- **Human-in-control:** Automation proposes and explains; a person can inspect sources and remains responsible for consequential decisions.
- **Calm under exception:** Variances are actionable findings, not alarmist fraud accusations.
- **Efficient, not sparse:** Keep useful context near the work while using progressive disclosure for secondary detail.

### Principles

1. **Evidence before conclusion:** Show the original source or a direct, authorized route to it beside extracted/computed values.
2. **One status, one meaning:** Keep document verification, OCR/extraction confidence, entity-match confidence, reconciliation, approval/readiness, delivery evidence and settlement distinct.
3. **Make differences scannable:** Align comparable amounts, dates and quantities; show source, calculated value, variance, currency/UOM and explanation.
4. **Preserve provenance:** Identify source version, correction history, rule/policy context and decision actor for consequential review.
5. **Protect the user's attention:** Default to the next unresolved action, with filters and saved/reloadable view state for high-volume work.
6. **Keep permission boundaries visible but safe:** Indicate restricted roles and read-only views without revealing hidden financial fields or cross-tenant existence.
7. **Design mobile for capture, desktop for investigation:** Responsive layouts adapt information order; they do not squeeze desktop tables into unreadable cards.
8. **Accessibility is structural:** Semantic controls, visible focus, keyboard interaction, screen-reader labels, adequate contrast and non-color status apply from the first component.

## 5. Three design directions considered

| Direction | Visual/interaction idea | Strengths | Risks for InvoiceTruth |
|---|---|---|---|
| **A. Ledger Precision** | Cool white/blue-gray surfaces, compact tables, strong typography, restrained green for confirmed states | Familiar to accounting teams; high information density; straightforward comparisons | Can feel dated, spreadsheet-only or overly austere; may obscure document evidence and the human-review workflow |
| **B. Evidence-first Ledger (recommended)** | Warm neutral workspace, deep ink typography, measured teal accents, clear document/evidence pane, explicit status labels and dense-but-readable grids | Connects source proof with financial operations; balances owner overview and accountant throughput; supports calm exception handling | Needs disciplined hierarchy so the evidence pane, dashboard and dense tables do not compete |
| **C. Contemporary Fintech** | Dark navy surfaces, bright gradients, large KPI cards, animated charts and generous whitespace | Modern and recognizable; can make onboarding and high-level summaries feel approachable | Consumes space, may impair long-session document review, can overemphasize summary metrics, and may imply certainty through decorative scores |

Score (1 = weak, 5 = strong; relative design assessment):

| Criterion | Ledger Precision | Evidence-first Ledger | Contemporary Fintech |
|---|---:|---:|---:|
| Dense financial review | 5 | 4 | 2 |
| Source/evidence legibility | 3 | 5 | 2 |
| Calm discrepancy handling | 4 | 5 | 3 |
| Owner-level orientation | 3 | 4 | 5 |
| Mobile capture suitability | 3 | 4 | 4 |
| Accessibility and status clarity | 4 | 5 | 3 |
| Long-session usability | 4 | 5 | 2 |
| **Total (out of 35)** | **26** | **32** | **21** |

The scores are a design comparison against InvoiceTruth's stated user tasks, not results from user research. Validate the recommended direction with bookkeepers, owners and receivers in prototype testing.

## 6. Information hierarchy and density

### Page hierarchy

1. **Context:** active organization/entity and current workflow area.
2. **Task:** what needs attention and why, with count/age only where accurate and authorized.
3. **Decision facts:** source value, system-read value, variance and status meaning.
4. **Evidence:** source file/page/row, extraction/version provenance and related records.
5. **Action:** review, request clarification, approve/waive, reject, or open investigation—each with its authorization, reason and consequence.
6. **History:** prior decisions, actor/time, source or policy version, and audit/export route.

Use overview cards for orientation rather than as the only representation of financial truth. Put queue work and table/detail views first for bookkeepers. In high-impact flows, show the item's source and key comparisons before a confirmation action.

### Density modes and responsive behavior

- Desktop defaults to a comfortable operational density with compact row rhythm and visible columns; offer a user preference for denser tables only after readability and accessibility testing.
- Do not hide currency, sign, units, row labels, or status explanations to save width.
- On small screens, transform tables into explicitly labeled key-value rows or focused record detail; retain sort/filter context and never rely on horizontal scrolling as the only way to find the primary action.
- Mobile capture prioritizes camera/gallery, retake, progress, upload state and safe retry. Reconciliation and multi-document comparisons may require a deliberate stacked or step-based layout.
- Avoid simultaneous opening of multiple dense side panels; the evidence comparison workspace should provide one clear primary task and a stable exit/return route.

## 7. Data presentation conventions

- Use tabular numerals for money, balances, quantities and dates in aligned columns (`font-variant-numeric: tabular-nums`).
- Display money with explicit currency code/symbol, locale-aware grouping, and precision appropriate to the approved currency policy. Never use color alone for debit/credit or positive/negative direction.
- Show source value and normalized/computed value in separate labeled columns/rows; distinguish an estimated impact from a known variance.
- Display timestamps in a consistent tenant/user-local presentation with an explicit timezone where the business event requires it; retain source date/time provenance.
- Keep quantity and UOM together; do not compare or aggregate incompatible units without an approved conversion.
- Use signed amount and quantity deltas with words/labels (e.g. “Invoice exceeds PO by …”) and an explanation/source reference.
- Format identifiers so they remain copyable and searchable; avoid ambiguous truncation of invoice, UTR, PO or supplier references.
- Use aligned row heights and consistent decimal places within a table; blank/unknown values display “Not provided” or “Needs review,” never a misleading zero.
- Confidence is a supporting explanation tied to a field or candidate, not a replacement for categorical business state. Show why a result is uncertain and what evidence is missing.
- Statuses include text and, where helpful, a consistent icon and color. Examples: “Needs review,” “Evidence verified,” “Approval pending,” “Partially settled.” Do not equate any of these.

## 8. Interface tone and language

Use concise, neutral, specific wording:

- Prefer “Possible duplicate invoice” to “Fraud detected.”
- Prefer “Delivery evidence is missing” to “Goods were not delivered.”
- Prefer “Payment appears partially allocated” to “Payment failed.”
- Prefer “OCR suggested ₹…” / “Source document shows …” to “AI confirms …”
- Explain a blocked action and its required next step without disclosing inaccessible resource details.
- Distinguish a saved upload, queued processing, extraction completion, human verification, approved readiness and observed settlement in confirmations.

Avoid celebration, blame, false urgency, opaque “AI confidence” labels, or success messages that conceal a pending asynchronous operation.

## 9. Light and dark themes

- **Default:** Light theme with warm-neutral page canvas, white/near-white work surfaces, dark ink text and restrained teal accent. This supports printed-document comparison and long financial review.
- **Dark theme:** A later optional theme candidate, not required for initial design delivery. Use dark neutral blue-gray surfaces rather than pure black; recalculate and test every text, border, focus, disabled and status pairing.
- Theme selection changes presentation only; it must not change status semantics, evidence availability or permissions. Preserve source-document colors and offer clear contrast/zoom controls in previews where feasible.
- Both themes must meet WCAG 2.1 AA contrast and keyboard/focus requirements. Do not promise conformance from palette names or token values alone.

## 10. Anti-patterns to avoid

- Copying a competitor's navigation, page layout, illustration, iconography, product language or distinctive visual combination.
- Consumer-style giant KPI cards that push actual reconciliation tasks below the fold.
- Green “matched” indicators that imply payment or delivery; using one generic status for all workflow states.
- Red-only errors, green-only success, or color-only severity/match indicators.
- Decorative confidence gauges, ungrounded AI scores, confetti or gamified financial actions.
- Hiding source evidence behind multiple clicks while showing an automation conclusion prominently.
- Unexplained variance numbers, silent rounding, mixed currencies, inconsistent sign conventions or fabricated zero values.
- Dense grids with clipped headings, unreadable tiny text, hover-only actions or keyboard traps.
- Displaying Receiver-restricted prices/balances and merely hiding them with CSS.
- Ambiguous destructive actions, one-click financial approval without context, or silent edits to immutable history.

## 11. Validation before adoption

Prototype and test the same end-to-end tasks across the three directions with representative users: capture a delivery photo on mobile; correct an extraction beside its source; review a price/quantity discrepancy; identify whether payment is merely matched or settled; and export an audit package. Measure task completion, misinterpretation of state, time, correction/reversal errors, keyboard completion and screen-reader comprehension.

**Recommendation:** Adopt Evidence-first Ledger as the P02-001 design baseline after product/stakeholder review. Do not treat it as formally approved until the Phase 00 PRD and P01-024 architecture blueprint approval statuses are resolved and the visual direction is accepted.

## 12. Related design artifacts

- [Visual Identity](./visual-identity.md)
- [Design Reference Board](./design-reference-board.md)
- [Design Decisions](./design-decisions.md)
