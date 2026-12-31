# UERE Reconciliation Rules

**Phase:** 01 - System Architecture  
**Prompt:** P01-013 - Unified Evidence Reconciliation Engine Architecture  
**Status:** Proposed rules for review  
**Date:** 2026-11-30

## 1. Rule execution contract

Every evaluation is scoped to one authorized tenant/business entity and pins the policy and source versions used. Rules compare immutable recorded evidence; they do not assert unobserved real-world events. Source amounts, quantities, dates, currency, and identifiers are never silently edited to make a match pass.

Each rule emits:

- Typed participants and relationship being evaluated.
- Outcome: exact, probable, partial, unmatched, conflicting evidence, or requires human review.
- Evidence references and comparisons (raw and normalized values, units/currency, dates, source version/row/page).
- Rule/policy version, confidence components, tolerances applied, and exact variance.
- Discrepancy type/severity, explanation/reason code, reviewer/override state, and audit/correlation references.

Run hard scope/type/currency/direction checks before scoring. A contradiction blocks automatic linking even if the similarity score is high.

## 2. Matching priorities and candidate selection

Candidate ordering:

1. Same tenant/business-entity scope, compatible record kinds and lifecycle.
2. Explicit document/business reference (PO number/revision, invoice number plus party, challan/GRN ID, UTR/transaction ID).
3. Confirmed supplier/customer entity association and validated tax/rail identifiers.
4. Exact currency, amount, date semantics, quantity/UOM, tax, and operational status.
5. Product/SKU, line descriptions, source text, bank narration, aliases, and other corroborating content.
6. Fuzzy similarity for candidate ranking only.

Generate candidates from tenant-leading exact indexes, normalized keys, date/amount bands, eligible PO/fulfillment state, and bounded text/trigram retrieval. Candidate caps and deterministic tie-breaks keep runs reproducible. Do not select only the top candidate when close alternatives exist; return `ambiguous` with all relevant candidates and score margin.

## 3. Relationship-specific rules

| Reconciliation | Strong evidence | Additional comparisons / required behavior |
|---|---|---|
| Invoice ↔ PO | Explicit PO reference resolved to correct tenant, supplier/customer, and immutable PO revision | Compare invoice header/lines to eligible PO header/lines: currency, SKU/item, UOM, quantity, unit price, tax, and received/open quantity. Blanket PO, amendment, partial fulfillment, and multiple invoices must remain many-to-many. |
| Invoice ↔ delivery/receipt | Explicit PO/challan/GRN/POD references and confirmed party | Compare item identity, accepted quantity, UOM, source date/location and invoice quantity. A delivery document link is evidence association only; accepted physical quantity requires the owning review/receipt process. |
| PO ↔ delivery | Exact PO/revision/reference plus party and source evidence | Add each authorized partial receipt to the fulfillment ledger; maintain ordered, delivered, accepted, returned/rejected, and remaining quantities separately. |
| Invoice ↔ payment | Exact remittance/reference or strongly corroborated counterparty, direction, currency, amount, and date | Candidate matching is distinct from posting a `PaymentAllocation`. Partial/combined payments create explicit allocation suggestions and retain unapplied remainder. |
| Supplier statement | Same supplier/currency and statement period; exact/normalized invoice, note, or payment reference | Match each source statement row to invoices, notes, or payment records; validate opening/closing and row balances. A matched statement row does not post a ledger adjustment or payment. |
| Bank transaction | Stable bank/source transaction ID or exact UTR/reference in correct tenant/account/rail scope | Check debit/credit direction, currency, amount, posted/value date, counterparty and narration. Validate statement continuity and overlapping-import fingerprints separately. A bank row is not automatically a payment allocation. |
| Customer receivable | Customer entity, invoice/reference/remittance and incoming payment/credit evidence | Link customer PO/POD/credit notes and incoming cash to open AR; preserve partial/unapplied cash. Do not treat outbound shipment documents as proof of customer receipt absent appropriate POD/acceptance evidence. |
| Multi-invoice payment | Exact payment amount/currency/reference and eligible invoice balances | Combination-sum suggestions must be bounded and explainable. User/policy confirms each allocation; never allocate above available payment or invoice balance. |
| Credit note | Issuer, note kind/number, currency, tax and explicit original invoice reference | A note can relate to one or more original invoices; apply only its remaining unapplied amount using the approved adjustment direction. Prevent duplicate application. |
| Return | Return/GRN evidence, original PO/invoice line, returned quantity/UOM, reason and date | Update accepted quantity only through the owning Delivery command. A return may create `Awaiting Credit Note`; it does not imply a credit was issued or applied. |

### Invoice and duplicate-specific guardrails

- Invoice number is not globally unique; compare within supplier/customer and tenant scope.
- Semantic duplicate candidates use entity, amount, date within the `FR-INT-04` `±14 day` window, invoice-number similarity, and line overlap. The date window is a candidate feature only.
- Different monthly period/number or an explicitly recurring supplier charge is not automatically a duplicate. Provide `Mark Recurring / Legitimate`.
- Exact SHA-256 document duplicate blocking follows `BR-03` at ingestion. Semantic duplicates are separate and require human disposition before `Ready to Pay`.
- A credit/debit note or revised invoice is evaluated by kind, issuer, number, revision/date, and explicit adjustment relationship; do not collapse it into the original invoice.

## 4. Quantity, amount, date, tax, currency tolerances

### Quantity tolerance

- Apply **zero tolerance to billed quantity above accepted delivered quantity**, or ordered quantity when the configured process has no receipt evidence, per `BR-04`/`FR-DLV-05`.
- Compare exact decimals after an approved UOM conversion. If units cannot be converted unambiguously, return `UOM mismatch - review`; do not compare numeric magnitudes as if units matched.
- Partial delivery is accumulated by line and receipt version. For example, 60 + 40 received against 100 ordered reaches full delivery only after both source receipts are accepted; a second receipt does not overwrite the first.
- Over-delivery, rejected/returned goods, and closed-short PO state are explicit. A user-approved close-short action records reason/actor; it does not erase the remaining quantity.

### Amount tolerance

- Use exact decimal arithmetic and policy-defined currency scale/rounding boundaries.
- `BR-05` cites example tolerances of ±₹1 and ±$0.05; these remain proposed examples, not global defaults. Configure by tenant/business entity, currency, comparison type, jurisdiction, and effective policy version.
- Rounding tolerance may resolve only a documented total/tax rounding variance with source/calculated values and a versioned rounding result/adjustment. It does not accept a missing cash movement, payment shortfall, quantity overbill, tax-rate mismatch, duplicate, currency mismatch, or unapproved discount/withholding.
- Price/amount variances outside the approved, comparison-specific tolerance create a discrepancy with exact signed variance. Never tune a tolerance to make a particular invoice pass.

### Date tolerance

- Use source-specific date types: invoice date, due date, PO date, delivery/receipt date, statement transaction date, bank posted date, bank value date, or accounting/effective date.
- Candidate-generation windows are configurable per relationship, source and policy version. Do not use a universal date window as proof of a link.
- `±14 days` is the proposed semantic-duplicate search window only, combined with other evidence. For payment/PO/delivery windows, resolve business requirements and pilot data before setting defaults.
- Ambiguous document dates, source/tenant locale conflict, or a date outside expected sequence become review/discrepancy evidence, not silently shifted dates.

### Tax comparison

- Compare jurisdiction, tax code/type, rate, taxable base, inclusive/exclusive basis, and tax amount at the header and line level where available.
- Apply pinned tax-mapping and calculation policy. Unknown tax type/rate/basis is `not_evaluated` or review-required, never zero.
- Preserve source tax data and computed tax separately. Tax/total rounding variance may use the approved rounding tolerance; conflicting tax jurisdiction/rate or unsupported treatment is not rounded away.

### Currency

- V1 requires the same explicit ISO 4217 currency for invoice/payment/allocation/statement comparison. Currency symbol alone is not authoritative.
- Cross-currency links are conflicting/unmatched unless a future approved, immutable FX conversion record and policy exist. Do not infer exchange rates or combine balances across currencies.
- A currency mismatch is a hard block to payment allocation and any auto reconciliation that compares money.

## 5. Confidence, exactness, and outcome semantics

- **Exact match:** required identifiers/amounts/quantities exactly agree under the selected rule and no hard conflict exists. It describes the comparison evidence, not proof of delivery/payment.
- **Probable match:** composite evidence and calibrated confidence support a candidate but one or more independent confirmations are missing; normally human confirmation.
- **Partial match:** only part of the intended relation/quantity/amount is evidenced or fulfilled. Preserve matched and outstanding portions separately.
- **Unmatched:** no eligible candidate or evidence below the suggestion threshold.
- **Conflicting evidence:** material records disagree (e.g. tax ID, currency, direction, PO revision, quantity, amount); an explicit conflict/discrepancy is recorded.
- **Requires human review:** ambiguity, low-quality/missing evidence, low confidence, UOM/tax/date ambiguity, duplicate suspicion, or unauthorized-to-automate outcome.
- **Verified reconciliation:** required evidence scope has been checked and all findings are passed or explicitly resolved by authorized policy/person. Verification does not mean settlement, physical delivery, or approval.

Use the calibrated score bands in [Matching Confidence Model](./matching-confidence-model.md) (`>=95%` potentially eligible, `60-<95%` suggestion, `<60%` manual) only with hard guards. `D-08`, `D-09`, and `OQ-03` remain open; the production display/default and per-tenant/supplier threshold policy need approval.

## 6. Conflict handling and overrides

On conflict, retain all source records and the exact disagreement; do not auto-pick a winner. Create a typed Discrepancy with amount/quantity and source evidence when determinable, assign severity/owner, and block payment readiness or final reconciliation as policy requires.

Authorized resolution actions include confirm candidate, reject candidate, choose another candidate, record missing evidence, approve a waiver/close-short/rounding adjustment, mark duplicate/not duplicate/recurring, or reopen a prior run. Every override requires current permission, tenant/entity scope, actor, timestamp, reason, before/after values/links, policy version, and audit event. Enforce segregation of duties (`BR-07`) for sensitive waivers/approvals. An override changes a decision/status record, never the underlying source evidence.

## 7. Related documents

- [UERE Architecture](./reconciliation-engine-architecture.md)
- [Reconciliation State Machine](./reconciliation-state-machine.md)
- [Reconciliation Examples](./reconciliation-examples.md)
- [Matching Rules](./matching-rules.md)
- [Matching Confidence Model](./matching-confidence-model.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Money and Currency Policy](./money-and-currency-policy.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
