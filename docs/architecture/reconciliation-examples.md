# UERE Reconciliation Examples

**Phase:** 01 - System Architecture  
**Prompt:** P01-013 - Unified Evidence Reconciliation Engine Architecture  
**Status:** Illustrative scenarios for review  
**Date:** 2026-11-30

Examples illustrate rule behavior; they do not set a global accounting policy or replace tenant/jurisdiction-specific configuration. Monetary values use exact decimals and an explicit currency.

## 1. Exact invoice-to-PO match, but not proof of delivery/payment

**Evidence:** A verified supplier invoice references PO `PO-1042` revision 3. The supplier identity and currency match. Every invoice line maps to a PO line with identical quantity, unit price, tax basis, and total under the pinned policy. No GRN or bank transaction is present.

**UERE outcome:** `exact_match` for invoice-to-PO; reconciliation state may become `matched` after all configured PO/invoice checks pass. No delivery or payment candidate is fabricated.

**State separation:** Evidence verification may be complete for the invoice/PO comparison. Fulfillment remains `not_started` or as recorded in Delivery. Settlement remains `unpaid`. The invoice is not automatically `Ready to Pay`; its approval, delivery evidence, discrepancy and policy gates still apply.

## 2. Partial delivery with billed over-quantity

**Evidence:** PO line orders 100 units. Two accepted receipt records total 60 units. Invoice bills 100 units. UOM is the same and currency is USD.

**UERE outcome:** PO-to-delivery is `partial_match` (60 of 100 received). Invoice-to-delivery has a 40-unit billed-versus-accepted variance. `FR-DLV-05`/`BR-04` zero-tolerance rule creates a high-severity quantity discrepancy with exact unit and financial impact.

**State separation:** The PO Fulfillment Ledger retains both receipts and 40 remaining units. UERE does not set the delivered quantity to 100, mark the invoice fully reconciled, or treat the invoice as payable. An approved close-short or later receipt creates a new event/run.

## 3. One bank payment allocated across two invoices

**Evidence:** An imported bank debit has a unique UTR, USD amount `1000.00`, and compatible supplier counterparty. Two verified supplier invoices have eligible open balances `700.00` and `300.00` in USD. The reference/counterparty and date context are consistent.

**UERE outcome:** Candidate allocation set `700.00 + 300.00` is an exact amount-combination suggestion, with references and balances shown. The bank row-to-payment relationship can be exact if the UTR/account scope is unique.

**Next action:** An authorized user or approved policy confirms. The Payment module rechecks current balances and payment amount in one transaction, creates two idempotent `PaymentAllocation` rows, and records an audit event. Only then may settlement be recomputed as settled for each invoice if all eligible balance components are zero.

**Guardrail:** The candidate combination itself is not a posted allocation or proof of settlement. If any invoice balance changes before commit, the command fails/recalculates; it never over-allocates.

## 4. Partial payment remains partially settled

**Evidence:** A verified invoice has USD amount due `1200.00`; an authorized bank/payment record supports USD `450.00` with matching direction and reference. No other payment is present.

**UERE outcome:** `partial_match` for payment-to-invoice amount; propose allocation up to `450.00`. After the Payment module posts the allocation, settlement becomes `partially_settled` with `750.00` remaining.

**Guardrail:** Do not call the invoice `settled`, treat the unpaid remainder as rounding, or mark the payment remainder as allocated. Reconciliation may be resolved for the observed partial cash event while the overall invoice remains open.

## 5. Similar supplier names but conflicting tax identifiers

**Evidence:** An invoice name is “ABC Traders”; two tenant suppliers have similar names. The invoice contains a valid tax ID that conflicts with the tax ID on one candidate and is absent on the other.

**UERE outcome:** Conflicting candidate is vetoed. The other remains `requires_human_review` unless supported by independent evidence; name similarity alone cannot choose it.

**Next action:** A reviewer checks the source evidence, may select the correct supplier or leave it unresolved, and records a reason. No supplier merge occurs. A confirmed alias is added only through the authorized Entity Registry workflow.

## 6. Supplier statement row matches an invoice, statement balance does not

**Evidence:** A supplier statement has opening balance USD `500.00`, one debit of `200.00`, and declared closing balance USD `900.00`. The debit row references an invoice whose supplier, number, and amount match. The arithmetic expectation is `500.00 + 200.00 = 700.00`, not `900.00`.

**UERE outcome:** Statement row-to-invoice may be `exact_match`; statement balance continuity is a separate `conflicting_evidence` finding requiring review.

**Guardrail:** Do not mark the entire statement reconciled or change the invoice amount to force the closing balance. Preserve the row, source statement, matching evidence, and `200.00` balance difference for investigation.

## 7. Return recorded; credit note not yet received

**Evidence:** A PO/invoice line bills 10 units. A return record documents 2 damaged units and is accepted through the Delivery workflow. No supplier credit note exists yet.

**UERE outcome:** The return is linked to the original line and quantity ledger. Create/retain `Awaiting Credit Note` evidence/discrepancy state. Do not invent a credit note or automatically reduce the invoice payable.

**Next action:** When a credit note arrives, match issuer, currency, original invoice/reference, tax, amount, and returned quantity. The Payment/Finance owner applies the note through an explicit, idempotent adjustment after approval; duplicate application is rejected.

## 8. Recurring invoice is not a duplicate solely by amount

**Evidence:** Two monthly retainer invoices from the same supplier have the same USD amount but distinct invoice numbers and service months outside the configured duplicate candidate window.

**UERE outcome:** Not an exact duplicate. If other features create a candidate, mark `probable_match`/`requires_human_review` and offer `Mark Recurring / Legitimate`; do not void or block indefinitely.

**Guardrail:** The `FR-INT-04` `±14 day` window is a candidate feature, not proof. Keep both invoices and their history.

## 9. Exact payment reference but contradictory direction/currency

**Evidence:** A bank row has a UTR that exactly matches a payment reference, but the row is a debit while the candidate payment is an incoming customer receipt, or the source currencies differ.

**UERE outcome:** `conflicting_evidence`; exact reference is retained as positive evidence, while direction/currency is a hard veto. No automatic payment-to-invoice link or allocation.

**Next action:** A reviewer checks the imported bank mapping, rail, account, and source payment record. Corrections to the import mapping or payment are versioned and trigger a new run; the raw statement row remains unchanged.

## 10. Related documents

- [UERE Architecture](./reconciliation-engine-architecture.md)
- [Reconciliation Rules](./reconciliation-rules.md)
- [Reconciliation State Machine](./reconciliation-state-machine.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Money and Currency Policy](./money-and-currency-policy.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
