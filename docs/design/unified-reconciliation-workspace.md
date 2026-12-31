# InvoiceTruth Unified Reconciliation Workspace

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-027 - Unified Reconciliation Workspace Design  
**Status:** Proposed interface; matching, approval and financial policies remain subject to approval  
**Date:** 2026-12-01

## 1. Purpose and decision boundary

The Unified Reconciliation Workspace (REC-02) brings related invoice, purchase order, delivery/receipt, payment, supplier, and supporting-document evidence into one explainable review. It shows which records are linked, what agrees or conflicts, what is missing, and which actions are available to the current user.

A candidate link, exact comparison, confidence score, and verified reconciliation are distinct from entity identity, physical delivery, approval, payment allocation, bank settlement, or accounting posting. The workspace may propose or record an authorized relationship; only the owning Procurement, Delivery, Payment, Entity Registry, or Approval workflow may commit its domain change.

## 2. Entry and scope

- Canonical detail route: `/t/:tenantSlug/reconciliation/:matchId`, linked from the reconciliation queue, invoice/PO/payment detail, or an assigned review task.
- Identify the active tenant/business entity, reconciliation run, selected relationship, and source versions at the top of the page.
- Show an AP-focused V1 scope. Customer receivables and AR views remain unavailable unless separately approved and implemented.
- Scope every record, candidate, preview, amount, search result and action to server-resolved tenant/entity/resource/field permissions. A relation in the diagram does not grant access to either record.
- Load evidence, confidence/reasons, discrepancies, history and action eligibility independently. Clearly mark any missing, stale, loading, or unavailable section.

## 3. Workspace layout

### A. Header and state summary

Header content:

- Breadcrumb and safe reconciliation/invoice reference.
- Supplier identity and separate entity-match result.
- Run timestamp, run state, pinned policy version, and source freshness.
- Candidate outcome, reconciliation state, evidence verification, approval/readiness, settlement and fulfillment as separate labeled status dimensions.
- Concise explanation of the current blocker or next review action.

Do not compress these into one green “success” banner. A `verified` reconciliation can coexist with unpaid or partially settled status; linked delivery evidence is not itself accepted quantity.

### B. Relationship map

Use the invoice as the selected focus record and draw labeled, directional/typed relationship lines to:

- Purchase order and applicable immutable revision.
- Delivery notes, GRNs, PODs and authorized accepted-quantity records.
- Payment records, bank statement rows and posted allocations.
- Supplier identity and entity-match candidates.
- Linked invoice, credit/debit note, discrepancy or other evidence when relevant.

Each node shows a safe reference, source type, version/date, relationship state and a short reason. Line labels name the relationship (for example **candidate PO match**, **accepted receipt**, **payment allocation**) rather than using an unlabeled visual connector. Use solid/dashed/broken line styles plus labels/icons; color is supplementary. Unmatched, partial, conflicting and inaccessible records remain distinct. Do not imply that every node is already confirmed.

### C. Evidence comparison

The main comparison area aligns the focused invoice against the selected PO, delivery/receipt and payment evidence. Keep one comparison dimension per row/group and show:

- Source-observed values and source/version/page reference.
- Normalized/accepted values separately, with the normalization or policy basis where relevant.
- Exact signed variance and unit/currency when calculable.
- Rule result, tolerance and policy version if applied.
- Positive evidence, missing evidence and contradictions behind the result.
- A direct link/highlight to the corresponding source page/region where available.

See [Reconciliation Comparison Layout](./reconciliation-comparison-layout.md) for matrix and responsive behavior.

### D. Supporting evidence preview

Provide a persistent preview pane or evidence drawer with tabs for authorized invoice, PO, delivery, payment/bank source and other supporting documents. Each preview identifies document/version/page and evidence type. A click on a comparison cell opens the exact source and highlights the mapped region if reliable coordinates exist. If no region is mapped, state that rather than guessing.

Render only clean, integrity-verified preview derivatives. A bank row or document reference is not proof of settlement or delivery. Preview failure does not erase the comparison or imply that evidence is absent.

### E. Findings and actions

Show discrepancy cards with category, severity, blocking/non-blocking effect, affected comparison, exact impact or `not quantifiable`, current owner, and safe next step. Group related findings to avoid double-counting exposure.

Actions are capability- and state-gated:

- Confirm/reject/select an alternative candidate, defer, or mark insufficient evidence.
- Open the owning workflow to correct extraction, entity mapping, PO/receipt/payment data, or discrepancy evidence.
- Request or attach evidence where permitted.
- Propose a reasoned discrepancy disposition or approval request.
- Approve/reject only an assigned, eligible approval request after reviewing its exact target and effect.
- Re-run reconciliation after source or policy changes.

Do not expose a generic “Fix” or “Approve all” control. Candidate confirmation, discrepancy resolution, reconciliation verification, payment approval and allocation are separate actions.

## 4. Required comparison groups

1. **Supplier identity:** extracted source name/tax ID, canonical supplier and entity-match status/evidence. Entity-match confidence is independent of record-match confidence.
2. **Invoice to PO:** invoice number/revision, PO number/revision, supplier, currency, dates, header/line amount, price, quantity, UOM and tax terms.
3. **Invoice to delivery/receipt:** invoiced versus ordered, delivered, accepted, returned/rejected and remaining quantities by line and UOM. Include each partial receipt; do not aggregate away its source.
4. **Invoice to payment:** payment reference, direction, account/source scope, amount, currency, transaction/posted/value dates, allocation and unapplied/outstanding amounts. An unposted suggestion is not an allocation.
5. **Amount and tax:** source total, normalized/calculated amount, subtotal, discounts, taxable bases, rates, tax components and totals, exact variance, and pinned rounding/tax policy. Unknown mapping/basis is review-required, not zero.
6. **Dates:** compare named date types (invoice, due, PO, receipt, transaction, posted, value, accounting/effective). Do not substitute upload/import time or use one generic “date.”
7. **Confidence and explanation:** identify match type, score/calibration or uncalibrated rank, score band, margin/alternatives, positive evidence, missing evidence and hard conflicts. A score ranks candidates; it does not prove correctness.

## 5. Candidate and reconciliation states

Use exact terms from the reconciliation model and explain them in context:

| State | User meaning |
|---|---|
| Exact match | Required comparisons agree under the selected rule and no hard conflict exists. This does not prove real-world delivery/payment. |
| Probable match | Evidence supports a candidate, but confirmation is missing or policy requires review. |
| Partial match | Only part of a relation, quantity, amount, delivery or payment is evidenced; retain the matched and outstanding portions separately. |
| Unmatched | No eligible candidate is found or available evidence is insufficient. Explain what evidence is missing. |
| Conflicting evidence | Material source facts disagree or a hard constraint vetoes the candidate. Keep both source facts visible. |
| Requires review | Ambiguity, weak/uncalibrated confidence, unsupported unit/tax/date, duplicate, or policy gate requires a human decision. |
| Verified reconciliation | Required evidence scope has been checked and findings passed or were explicitly resolved under authorized policy. Not approval, payment, settlement or proof of physical delivery. |

Candidate outcome, run lifecycle, reconciliation state, evidence verification, approval/readiness, settlement, and fulfillment remain separate status dimensions. Use exact approved product wording and keep prior states in history.

## 6. Review history

Show an ordered history of immutable reconciliation runs and decision events: source record/version snapshot, policy/rule/model version, candidate alternatives, score/reasons, selected/rejected relationship, discrepancy events, reviewer/approver, reason, timestamp, owning-module command outcome, and successor/superseded run. Respect field-level access when showing diffs. A new source or policy version starts a linked run; it does not rewrite an old decision.

## 7. Responsive and accessibility behavior

- Desktop: relationship map and comparison matrix as the primary area; evidence preview and findings in adjacent/resizable panels.
- Tablet: collapse the map into a compact relationship strip; keep comparisons and one evidence pane readable.
- Mobile: step/accordion sequence for **Summary**, **Relationships**, **Compare**, **Evidence**, **Findings**, **History**. Preserve selected record, row and page when navigating between steps.
- Use semantic headings/tables, persistent labels, keyboard-operable relationships/actions, visible focus, announced status changes, and text alternatives to all visual links and states.
- Keep amount/currency, quantity/UOM, signed variance and source/normalized distinction visible at narrow widths; never clip critical financial values.
- Do not use color, confidence percentage, connector style, or icon alone to express match or verification.

## 8. Related specifications

- [Reconciliation Comparison Layout](./reconciliation-comparison-layout.md)
- [Reconciliation Interaction Specification](./reconciliation-interaction-spec.md)
- [Screen Inventory](./screen-inventory.md)
- [Financial Data Components](./financial-data-components.md)
- [UERE Architecture](../architecture/reconciliation-engine-architecture.md)
- [Reconciliation Rules](../architecture/reconciliation-rules.md)
- [Reconciliation State Machine](../architecture/reconciliation-state-machine.md)
- [Matching Confidence Model](../architecture/matching-confidence-model.md)
- [Discrepancy Taxonomy](../architecture/discrepancy-taxonomy.md)
- [Approval Model](../architecture/approval-model.md)
- [Money and Currency Policy](../architecture/money-and-currency-policy.md)
