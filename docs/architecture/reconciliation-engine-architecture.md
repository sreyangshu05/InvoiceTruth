# Unified Evidence Reconciliation Engine (UERE) Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-013 - Unified Evidence Reconciliation Engine Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Decision summary

UERE is the central, deterministic orchestration and evidence-comparison capability for reconciling typed business records. It creates versioned runs, generates and scores typed candidates, checks financial/quantity/date/tax policies, records discrepancies and evidence references, and routes unresolved outcomes for review. It does not create source facts, assert physical delivery, execute payments, or treat a document link as proof of settlement.

UERE runs in the Reconciliation module of the modular monolith and consumes records through module-owned interfaces/events. It uses PostgreSQL for durable runs/candidates/decisions and the existing asynchronous queue/outbox for bulk work. Payment allocations, PO fulfillment, tax/rounding adjustments, approval, and settlement remain commands owned by their respective business modules.

## 2. Scope and supported reconciliations

| Reconciliation path | Inputs and output |
|---|---|
| Invoice ↔ purchase order | Link invoice header/lines to the correct PO and immutable PO revision; report matched, variance, missing, or partial quantities/prices. |
| Invoice ↔ delivery/receipt | Compare billed lines/quantities with submitted challan, GRN, POD, return, and accepted-quantity evidence. A link does not assert physical receipt. |
| Invoice ↔ payment | Generate payment/reference candidates and explicit allocation suggestions; a link does not prove a bank settlement or allocate funds. |
| Purchase order ↔ delivery | Compare ordered quantities with multiple partial receipts/returns and maintain a cumulative fulfillment view. |
| Supplier statement | Compare statement rows/balances with invoices, credit/debit notes, and payments; retain unmatched rows and validate source balance continuity. |
| Bank transactions | Deduplicate imported rows idempotently, validate statement continuity, and suggest payment/invoice links without treating every bank row as an invoice payment. |
| Customer receivables | Compare customer invoices, customer POs, POD evidence, credit notes, and incoming payments/credits; preserve unapplied cash and open balances. |
| Multi-invoice and partial payments | Suggest exact allocation combinations; owning Payment module validates and atomically posts allocations. Partial balance remains explicit. |
| Partial deliveries | Accumulate receipts and accepted/returned quantities against PO lines; flag over-delivery, under-delivery, and billed-but-unreceived quantities. |
| Credit notes and returns | Link returns/shortages to credit-note evidence and original invoice(s); apply notes only through an approved, non-duplicating adjustment command. |

This scope aligns with `FR-PRC-02/03/05`, `FR-DLV-01/03/04/05`, `FR-FIN-02/04/07/08`, `FR-INT-02/03/04`, and `BR-03/04/05/06/08/10/11`. Supplier-statement matching follows the approved Phase 00 financial rules; feature availability may vary by release priority.

## 3. Component architecture and ownership

| Component | Responsibility | Owner |
|---|---|---|
| Reconciliation coordinator | Creates a scoped run, pins the policy snapshot, schedules typed matching tasks, records run state, aggregates outcomes | Reconciliation module |
| Candidate generator | Uses explicit references, canonical entity IDs, bounded date/amount/currency scopes, and line evidence to produce candidate pairs | Reconciliation module; shared matching primitives from Entity Resolution |
| Evidence normalizer | Builds versioned, non-destructive comparison values and exact-decimal quantities/money from approved domain records | Owning modules provide typed values; normalization profile is versioned |
| Rule evaluator | Applies relationship-specific hard constraints, tolerances, tax/currency/date rules, and status logic | Reconciliation module with approved Finance/Procurement policy |
| Confidence scorer | Returns explainable, calibrated record-match confidence and feature contributions | Reconciliation module, reusing [Matching Confidence Model](./matching-confidence-model.md) |
| Discrepancy manager | Creates typed price, quantity, tax, duplicate, missing-evidence, entity, and payment discrepancies | Discrepancy module through public command/event |
| Review/approval workflow | Presents evidence and alternatives, captures authorized human choices/reasons, enforces role and SoD checks | Workflow and Audit modules |
| Payment/fulfillment command adapters | Validate and persist allocations, fulfillment, accepted returns, and adjustments atomically | Payment, Delivery, Procurement modules |

The engine reads typed records through public module interfaces or events; it must not write another module's tables. Use typed candidate records with tenant-safe foreign keys, not arbitrary entity-type/ID strings. The engine can propose a PO/invoice relationship; Procurement owns PO revisions and quantity ledger; Payment owns allocations and settlement calculations; Audit owns append-only activity events.

## 4. Run and evidence model

Each run is an immutable evaluation snapshot over specific input versions:

- `reconciliation_run_id`, tenant and authorized business-entity scope, initiated-by actor/system, source trigger, idempotency key, start/end timestamps, status.
- Reconciliation policy ID/version, tolerances, currency catalogue, tax mapping, entity/matching scorecard, and rule/model versions pinned at run start.
- Typed participants and immutable source IDs/versions, including document/extraction versions and statement/bank import row references.
- Candidate evaluations, feature/evidence references, match confidence, outcome, validation findings, discrepancies, manual resolutions, and superseded run/decision IDs.
- Audit event and correlation ID for every consequential state transition or command.

Evidence refers to recorded information: an uploaded invoice, PO, delivery note, bank row, supplier statement, signed POD, or authorized human attestation. Store provenance and source versions. A missing document is not inferred to exist; an OCR reading of “received” is not proof of receipt; a payment reference is not proof that cash cleared.

## 5. Execution flow

1. A user or configured trigger requests a reconciliation run with explicit tenant/entity scope and target records.
2. The coordinator authorizes the actor, reloads eligible records, verifies tenant ownership, lifecycle, immutable versions, and non-stale state.
3. Pin effective policy versions and create the durable run/outbox event in one database transaction.
4. Generate bounded candidates using typed references, confirmed entity links, amount/currency/date scopes, and line-level evidence. A candidate is not yet a match.
5. Apply hard constraints and deterministic comparisons first; calculate a match score only for viable candidates. Preserve all relevant candidates and conflicts.
6. Produce relationship-level outcomes (exact/probable/partial/unmatched/conflicting/review) and business findings (price/tax/quantity/missing proof/payment shortfall/duplicate).
7. Auto-link only explicitly eligible, calibrated, unambiguous relationships with no veto or blocking discrepancy. Otherwise create review tasks with source evidence and reasons.
8. A reviewer confirms/rejects/overrides a candidate with a reason; the owning module validates and commits any allocation, fulfillment, adjustment, or status change atomically with audit.
9. Finalize the run as reviewed/verified only when its required scope is complete. Any changed source, policy, or decision starts a new run; previous run remains queryable.

Runs are asynchronous for bulk/statement/batch operations. Use at-least-once queue delivery, idempotent commands, bounded retries, dead-letter capture, and safe replay. A partial failure remains visible at the candidate/record level; do not report the whole run successful if required work failed.

## 6. Matching priority

Evaluate evidence in the following priority order, while keeping matching and reconciliation decisions distinct:

1. **Scope and hard constraints:** tenant, business entity, record type, lifecycle, direction, currency, source/account scope, and compatible document/PO revision.
2. **Explicit, validated references:** exact PO/invoice/challan/GRN/UTR/transaction references and confirmed entity links.
3. **Stable identity evidence:** validated tax identifier, previously confirmed supplier/customer alias, and complete rail/account identifier.
4. **Structured financial/operational evidence:** currency, exact-decimal amounts, dates/value dates, quantities/UOM, tax components, PO line IDs, and fulfillment state.
5. **Corroborating content:** normalized descriptions, product/SKU, invoice number similarity, bank narration tokens, line overlap, document/page evidence.
6. **Fuzzy candidate ranking:** name/reference/description similarity only as one feature in a composite and never sole proof for consequential auto-actions.

Conflicting hard evidence vetoes an automatic match regardless of score. Missing evidence is unknown. A score ranks viable candidates; it does not waive rules.

## 7. Amount, quantity, tax, date, and currency policy

### Quantities and fulfillment

- Use exact decimal quantity/UOM values and approved conversion factors. UOM mismatch or unknown conversion is `requires_human_review`, not a guessed equality.
- `FR-DLV-05`/`BR-04` require **zero tolerance for billed quantity above accepted delivered quantity** (or ordered quantity where no receipt applies): raise a quantity discrepancy with exact unit and financial impact.
- Accumulate each partial receipt/return in the PO Fulfillment Ledger; do not overwrite prior receipts. Compare ordered, delivered-to-date, accepted-to-date, returned/rejected, and invoiced-to-date independently.
- Over-delivery, short receipt, partial fulfillment, and return are explicit outcomes. A tolerance must not hide an overbill.

### Amounts and tax

- Compare exact decimals under the pinned money/tax policy. V1 comparisons require the same ISO currency; no implicit FX conversion.
- `BR-05` example defaults (±₹1 / ±$0.05) are **proposals**, not universal constants. A configured tolerance may auto-resolve only a documented total/tax rounding difference at the policy-defined boundary. Preserve source and calculated values and create an explicit rounding result/adjustment.
- Do not use rounding tolerance for quantity, missing payment, duplicate, currency mismatch, unexplained underpayment, unapproved discount/withholding, or material price variance.
- Compare tax jurisdiction/type/code, tax rate, taxable base, inclusive/exclusive basis, and tax amount. Unknown tax mapping or incompatible rate/basis requires review/discrepancy; never default unknown tax to zero.

### Dates and currency

- Compare the correct date types (invoice date, due date, PO date, delivery/receipt date, bank posted date, bank value date, accounting/effective date). Never substitute import time for source date.
- Use policy-specific date windows for candidate generation; the `±14 day` window in `FR-INT-04` applies to semantic duplicate candidates, not as a universal PO/payment tolerance. Other windows require tenant/jurisdiction/business approval and a pinned policy version.
- Bank transactions use statement/account currency and exact bank debit/credit direction. Incompatible currency or direction is a hard conflict for auto-link/allocation.
- FX matching is out of V1 scope. Cross-currency candidates remain unmatched/review unless a future approved conversion record and policy exist.

## 8. Outcome, discrepancy, and verification

The engine records both the *candidate outcome* and the *business reconciliation state*; it does not overload either with settlement or verification:

- **Candidate outcome:** exact match, probable match, partial match, unmatched, conflicting evidence, or requires human review.
- **Reconciliation state:** `not_started`, `candidate`, `matched`, `discrepant`, `resolved`, `reconciled` (consistent with the existing financial rules).
- **Verification:** `unverified` or `verified`, with actor/approved automation policy and evidence scope.
- **Payment readiness/approval:** separate workflow state; verified evidence alone does not mean ready/approved.
- **Settlement:** derived independently from valid posted allocations/adjustments and outstanding balance (`unpaid`, `partially_settled`, `settled`, with overdue overlay).
- **Delivery/fulfillment:** based only on submitted receipt/return evidence and authorized accepted-quantity records; a linked document alone never establishes physical delivery.

`Verified reconciliation` means the required configured evidence comparisons for this run passed or were explicitly resolved under approved policy, with no unresolved blocking discrepancy. It does not mean a payment cleared, goods physically arrived, or an approval was granted. A reconciliation may be verified while settlement is partial/unpaid; settlement may be recorded while evidence reconciliation remains incomplete.

## 9. Related documents

- [Reconciliation Rules](./reconciliation-rules.md)
- [Reconciliation State Machine](./reconciliation-state-machine.md)
- [Reconciliation Examples](./reconciliation-examples.md)
- [Entity Resolution & Matching Engine Architecture](./entity-resolution-architecture.md)
- [Matching Rules](./matching-rules.md)
- [Matching Confidence Model](./matching-confidence-model.md)
- [Financial Data Model](./financial-data-model.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Money and Currency Policy](./money-and-currency-policy.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
