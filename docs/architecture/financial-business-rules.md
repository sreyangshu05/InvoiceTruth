# InvoiceTruth Financial Business Rules

**Phase:** 01 - System Architecture  
**Prompt:** P01-009 - Financial Data Model & Business Rule Architecture  
**Status:** Proposed rules for review  
**Date:** 2026-11-30

## 1. Governing invariants

1. A financial event is stored once with an explicit tenant, business entity where applicable, currency, source, effective dates, and actor/system provenance.
2. Source values are immutable. Normalization, correction, approval, adjustment, reversal, allocation, and reconciliation are new versioned records/events.
3. Amounts are exact decimals. A client-supplied tenant ID, supplier ID, currency, status, or calculated balance is not trusted without server-side authorization and validation.
4. `document_verification`, `reconciliation`, `approval/readiness`, and `settlement` are separate state dimensions. A paid invoice is not thereby verified; a verified invoice is not thereby paid.
5. Any state change affecting amount due, allocation, credit, or approval is atomic with its audit event and idempotent on retry.
6. V1 calculations are single-currency per invoice, payment, statement, and allocation. Currency conversion is not inferred or silently applied.

## 2. Invoice identity and numbering

- Preserve the supplier's original invoice/document number exactly as received, along with a normalized search form, supplier identity, invoice date, source file, and extraction provenance. Do not alter source punctuation, leading zeros, or case in the preserved value.
- The supplier's number is not assumed globally unique. Duplicate detection uses tenant, supplier, normalized number, date, amount, currency, and source evidence as signals. A possible duplicate is held for review; do not reject or merge records solely on a number collision.
- Assign InvoiceTruth an immutable internal reference based on a globally unique record ID, such as `IT-INV-<UUID>`. Credit/debit note records use distinct internal type prefixes. This is not a statutory invoice number, has no fiscal-year reset, is never reused, and is not presented as the supplier's number.
- InvoiceTruth does not issue supplier invoices in V1. Statutory numbering/format/series rules remain jurisdiction-specific and require approval if invoice issuance is added later.
- Credit/debit note source numbers are preserved in the same manner and have their own internal references. They link to one or more original invoices through `InvoiceAdjustment` applications.

## 3. Document verification, readiness, reconciliation, and settlement

Do not compress these meanings into one overloaded invoice status:

| State dimension | Suggested states | Deterministic meaning |
|---|---|---|
| Document verification | `received`, `extracting`, `needs_review`, `verified`, `rejected`, `duplicate`, `void` | Evidence and extracted/source fields have or have not been reviewed. `verified` requires an authorized reviewer or an approved automation policy and preserved provenance. |
| Reconciliation | `not_started`, `candidate`, `matched`, `discrepant`, `resolved`, `reconciled` | Required PO/delivery/invoice/payment/statement links have or have not been evaluated. `reconciled` requires all configured evidence checks and no unresolved critical discrepancy. A waiver is an explicit approved resolution, not deletion of the discrepancy. |
| Payment readiness | `blocked`, `ready`, `approved`, `cancelled` | `ready` requires verified evidence, an acceptable match/confidence, no blocking discrepancy, and required approval/SoD gates. `approved` is permission to pay, not proof that payment occurred. |
| Settlement | `unpaid`, `partially_settled`, `settled`, `overdue` | Derived from due date and valid allocations/deductions against net amount due. `overdue` means a positive outstanding balance after the tenant-local due date. |

The status values above are a proposed vocabulary; actual state transitions are defined here and are validated by the owning module. Store separate reason, actor, timestamp, and policy version for each transition.

Allowed transition outline:

| Dimension | Allowed progression | Reopen/correction rule |
|---|---|---|
| Document verification | `received → extracting → needs_review → verified` or `rejected`/`duplicate` | A changed source or corrected extraction creates a new DocumentVersion/ExtractionResult. Prior verification remains attributable; a new review result supersedes it. `void` is a reasoned terminal disposition. |
| Reconciliation | `not_started → candidate → matched` or `discrepant → resolved → reconciled` | A corrected source, policy, or decision starts a new reconciliation run. A waiver requires approval/reason and remains a visible resolved exception. Reopening creates a new run/event. |
| Payment readiness | `blocked → ready → approved` or `cancelled` | New discrepancy, expired approval, or changed amount returns readiness to `blocked` through an audited transition. Approval never asserts that cash moved. |
| Settlement | Derived: `unpaid → partially_settled → settled` | A reversal, refund that reverses an allocation, or approved adjustment can reopen a balance. Recompute from the immutable ledger rows; do not force a status value. `overdue` is a date-derived overlay while outstanding is positive. |

PRD `BR-06` gives a default 95% confidence gate (or an approved tenant-configured threshold) and requires zero blocking discrepancies before automated `Ready to Pay`. Threshold selection remains subject to `D-08`/`D-09`; the system must not silently lower it. Blind-receiving permissions continue to mask prices and bank balances.

`reconciled` may be reached before settlement only when the configured evidence/reconciliation scope is complete; `settled` may be reached from payment records while evidence remains unverified, but such an invoice remains blocked from tax-verified reporting and any payment-readiness automation. The system records reality without conflating the states.

## 4. Payable, partial payment, overpayment, and underpayment

Use the formula and exact-decimal rules in [Financial Data Model](./financial-data-model.md). Recompute from approved invoice values, `InvoiceAdjustment` rows, and `PaymentAllocation` rows. Do not trust a browser total or stale reporting projection.

### Partial payments and advances

- One payment may be split across multiple invoices, and one invoice may be settled by multiple payments. Each application is a separate `PaymentAllocation` row with a unique idempotency key and explicit currency.
- A partial allocation leaves a positive outstanding balance and yields `partially_settled`; it never marks the invoice `settled`.
- An advance not yet applied to an invoice remains unapplied credit on the originating payment/supplier balance. Applying it later creates a new allocation and audit event.
- Apply TDS/withholding, early-payment discounts, and approved write-offs as explicit `InvoiceAdjustment` entries with type, direction, amount, evidence/policy version, and approval. Do not report the withheld amount as cash paid to the supplier.

### Overpayments

- Never allocate more than the payment's unallocated amount or more than the invoice's eligible outstanding amount.
- If an observed payment exceeds the invoice amount due, allocate only the eligible amount. Keep the excess as unapplied supplier credit/advance or create an explicit refund/receivable resolution. Do not inflate invoice settlement or hide the excess in a rounding tolerance.
- If an approved adjustment is posted after an invoice has already been paid and reduces payable below the net allocations, preserve the allocations and show the difference as `invoice_credit_balance`; do not rewrite the payment. Apply or refund that credit through a separately audited event.
- If multiple payments create an apparent overpayment due to duplicate bank rows, stop automatic allocation and raise a duplicate/discrepancy candidate. Do not discard an imported bank transaction.
- A supplier refund is a new inbound `Payment` of kind `refund` with its own bank transaction/evidence and a typed link to the original payment (`reverses_payment_id`) or applied supplier-credit adjustment (`refunds_adjustment_id`). Exactly one origin is required for a refund. It does not change the original payment amount or erase its allocation history. A refund of unapplied advance credit reduces that credit; a refund of a payment already allocated to an invoice requires explicit linked allocation-reversal rows in the same transaction. The refund itself is never allocated as a supplier payment.

### Underpayments and short settlement

- If allocations and approved deductions are below net amount due, the remaining positive amount stays outstanding; label the invoice `partially_settled` or `unpaid`, and `overdue` only when its due date has passed in the tenant's timezone.
- An unexplained short payment is a discrepancy, not an accepted discount. A configured withholding or early-payment discount must have its own explicit approved adjustment record.
- A rounding tolerance may resolve a documented total/tax rounding difference only. It must not hide missing bank cash, an unapproved deduction, a quantity overbill, or an unexplained underpayment.
- Any write-off or waiver is an explicit, reasoned, permission-checked adjustment and remains visible in audit/reporting.

## 5. Credits, debits, refunds, and invoice adjustments

- Credit and debit notes are separate immutable source documents represented by `PurchaseInvoice.document_kind`; they have independent numbers, dates, amounts, currency, tax components, verification, and evidence.
- `InvoiceAdjustment` represents the *application* of an adjustment document (or approved deduction) to a target invoice and optionally a target line. One note may be applied across multiple original invoices/lines, and an application may not be duplicated.
- Record note issuer, note kind, source amount, currency, target invoice, applied amount, tax effect, effective date, approval, and reason. Source note amounts remain positive source values; a separate `payable_effect` (`increase` or `decrease`) determines the AP effect.
- A supplier-issued credit note normally decreases payable. A buyer-issued debit note for shortage/overcharge also decreases payable. A supplier-issued debit note may increase payable. The effect follows issuer, note purpose, and approved accounting treatment—not the word “debit” or an assumed negative sign. This implements PRD `BR-10`.
- An adjustment cannot exceed the remaining unapplied note amount. If it exceeds the affected invoice/line amount, retain the source record, block or flag the application, and require authorized review; do not silently clamp it.
- Corrections/reversals create a linked reversal adjustment with its own reason, actor, date, and audit event. Never delete or overwrite a posted adjustment.
- A refund is a new cash event, not a credit note. It may settle an unapplied supplier credit or reverse a prior payment; it cannot change the supplier's original invoice amount.

## 6. Supplier statements and bank statements

### Supplier statement

- Preserve the original statement document, statement number, supplier, statement date/period, currency, opening/closing balances, source row order, raw fields, and parser/mapping version.
- Normalize each statement row as supplier-ledger debit/credit. Validate `opening + total debits - total credits = closing` and any row running balances exactly when balances are supplied. Missing totals are `not_provided`, not assumed zero.
- Duplicate overlapping imports are detected by source hash/statement period and line fingerprints. Preserve import history; merge/ignore only through an idempotent, audited resolution.
- Match statement lines to supplier invoices, credit/debit notes, and payments through reconciliation candidates. Unmatched lines and balance breaks remain visible as `needs_review`; a matched line is not itself a payment allocation or a posted adjustment.
- Statement statuses: `received`, `parsed`, `balance_validated`, `needs_review`, `partially_reconciled`, `reconciled`, `superseded`, or `failed`. A failed parse never reports success-shaped balances.

### Bank statement and payment event

- Preserve each imported source row and raw description. Normalize bank amounts as non-negative debit and credit columns with exactly one non-zero amount for a cash movement; store account currency and source transaction identity.
- If running balance is present, apply PRD `BR-11` in bank perspective: `previous_balance + credit - debit = next_balance`. A discontinuity flags a possible missing/misread row; it does not change the row amount.
- A bank row is not automatically a payment allocation. Link it to a normalized `Payment` only after a deterministic match or authorized confirmation; split/combined settlements require explicit allocations.
- Deduplicate overlapping imports with stable source keys/fingerprints and an idempotent import batch. Preserve original rows even when marked duplicate.

## 7. Transaction, concurrency, and audit rules

An allocation/adjustment command uses one database transaction:

1. Resolve actor, membership, tenant, business-entity scope, currency, source status, and idempotency key.
2. Lock the payment/note and all affected invoice balance rows in deterministic UUID order.
3. Re-read authoritative allocations/adjustments and recalculate available amounts and balances using exact decimal arithmetic.
4. Enforce same-tenant/same-currency links, prevent duplicate applications, and verify allocation/adjustment bounds.
5. Insert immutable allocation/adjustment rows; update only rebuildable projections and state versions.
6. Append audit/outbox events in the same transaction, then commit. Any failed invariant rolls the whole command back.

Retries with the same idempotency key return the original result. A new key does not bypass balance validation. External bank, accounting, email, or object-storage calls occur outside the transaction; use an outbox and idempotent consumers for subsequent work. Posted source transactions are reversed by new linked events rather than deleted.

## 8. Required deterministic tests

- Decimal parsing and serialization preserve `NUMERIC(18,4)` values as JSON strings without JavaScript `Number` conversion.
- Currency mismatch, unsupported currency precision, tax-rate scale, and rounding boundary are rejected or handled by the pinned policy.
- Invoice total equals the defined line/tax aggregation or produces an explicit discrepancy/rounding adjustment.
- Supplier statement opening/closing and row running-balance equations pass/fail at exact one-unit boundaries.
- Partial allocations leave the exact remainder; payment split across invoices and multiple payments to one invoice work.
- Concurrent allocation cannot over-allocate payment, invoice, credit/debit note, or supplier advance; retry with the same key is idempotent.
- Overpayment remains unapplied credit; underpayment remains due; neither is silently treated as a rounding difference.
- Credit/debit sign cases cover supplier credit, buyer debit, supplier debit, reversal, duplicate application, and unapplied remainder.
- Refund is a separate immutable payment event and does not rewrite the source payment/allocation.
- Separate verification, readiness, reconciliation, and settlement state transitions reject illegal transitions and retain actor/reason.
- Audit append and financial state change commit or roll back together.

## 9. Related documents

- [Financial Data Model](./financial-data-model.md)
- [Money and Currency Policy](./money-and-currency-policy.md)
- [Entity Relationship Model](./entity-relationship-model.md)
- [Entity Catalogue](./entity-catalogue.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
