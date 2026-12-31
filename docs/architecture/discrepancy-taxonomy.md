# InvoiceTruth Discrepancy Taxonomy

**Phase:** 01 - System Architecture  
**Prompt:** P01-014 - Discrepancy Detection & Investigation Architecture  
**Status:** Proposed taxonomy for review  
**Date:** 2026-11-30

## 1. Taxonomy rules

Categories describe an observable accounting/evidence condition, not cause or intent. A single event may produce related findings (e.g. duplicate bank import and potential duplicate payment), but group them to avoid duplicate work and double-counted exposure. Keep source facts, calculated variance, impact estimate, severity, and resolution distinct.

Severity labels follow `FR-INT-05` (`Critical`, `High`, `Medium`, `Low`) and are assigned by the approved policy using exposure, blockage, due date, evidence quality, and age. The category table gives a suggested default routing level, not a fixed severity; tenant/financial policy may adjust it.

## 2. Category catalogue

| Category | Detection rule / trigger | Evidence and impact | Suggested default / handling |
|---|---|---|---|
| Missing invoice | Explicit expected invoice evidence exists (e.g. supplier statement line, accepted receipt with configured invoicing expectation, or referenced invoice), but no invoice is linked by the approved age/window rule. Absence of an upload alone is not proof an invoice is missing. | Expected receipt/statement/PO/GRN and search/run scope. Amount only if a source states it; otherwise `not_quantifiable`. | Medium; raise priority when due/close cutoff or payable decision is blocked. Request supplier invoice or record not-applicable. |
| Duplicate invoice | Semantic duplicate candidate from same supplier/customer plus invoice number, amount, date window, line overlap and evidence. An exact hash duplicate at intake is recorded by Document Management and is not automatically a financial discrepancy unless separate invoice records/exposure exist. | Both immutable documents/versions, extraction fields, supplier identity, hash or semantic comparisons. Potential exposure is the amount at risk, not realized loss. | Critical/High when payable/readiness is at risk; semantic candidate always requires human disposition before `Ready to Pay`. |
| Duplicate payment | Multiple posted payment records/allocations appear to represent the same cash movement; an idempotent replay of one imported source row is handled by import deduplication and is not by itself a duplicate-payment discrepancy. Same amount alone is insufficient. | Raw bank rows/import batch, transaction/reference, direction, account scope, payment records and allocations. Potential duplicate amount only if duplicate exposure can be calculated. | Critical/High if duplicate allocation may have settled/overpaid; otherwise review import idempotency. Never discard source rows. |
| Quantity mismatch | Billed quantity exceeds accepted receipt quantity or ordered quantity where receipt evidence is not required; also detect short/over receipt and line quantity disagreement. `BR-04` is zero tolerance for billed over-quantity. | PO revision, invoice line, accepted GRN/challan/return line, UOM/conversion policy. Exact unit variance; estimated money only using approved unit price/tax. | High for billed over-quantity; partial delivery may be Medium/informational until invoice, deadline, or policy makes it blocking. |
| Price mismatch | Invoice unit price/line total differs from eligible PO/contract source beyond configured comparison policy. | Exact source values, item identity, UOM, currency, tax/discount basis, policy/tolerance version. Signed variance; avoid tax double count. | High when material or payment-blocking; lower only under approved impact bands. |
| Tax mismatch | Tax code/type, jurisdiction, rate, taxable base, inclusive/exclusive basis, or component amount conflicts with source/pinned policy, or invoice arithmetic is inconsistent. | Invoice/PO tax fields, tax mapping/calculation policy, source page/line, exact computed delta if valid. | High for material or unverified reporting impact; unknown mapping is review-required, not zero tax. |
| Currency mismatch | Compared invoice, PO, payment, statement, or allocation uses incompatible/ambiguous currency, or currency symbol cannot be resolved. | Raw currency evidence and canonical ISO codes from typed records. Do not convert/aggregate across currencies; impact remains separate/unknown. | High when payment/allocation is blocked; require explicit source correction or approved FX workflow (FX is out of V1 scope). |
| Supplier mismatch | Related records resolve to conflicting supplier IDs, names, tax IDs, or payment counterparties, or party identity is ambiguous. | Source document fields, validated tax IDs, tenant-scoped entity match candidates, references. Financial impact only if a payable/customer allocation is implicated. | High before payment/approval; name similarity alone cannot resolve or merge canonical suppliers. |
| Missing delivery evidence | Relationship/policy requires a GRN/challan/POD/accepted receipt, but no eligible evidence is linked by the configured review point. | PO/invoice and evidence requirement/policy, search scope, intake history. Potential exposure may be invoice amount pending proof, not proven loss. | High before payment when proof is required; otherwise Medium/Low information based on policy. |
| Partial delivery | Accepted received quantity is below PO ordered quantity, with remaining open quantity or an explicitly recorded close-short state. | PO line, all receipt/return versions, accepted quantity ledger, date and UOM. Remaining quantity; estimated value only when a policy/unit price exists. | Medium while expected delivery window remains open; escalate when late or billed above accepted quantity. |
| Partial payment | Valid payment allocations are below eligible invoice net due; partial installment may be expected or may be a short payment. | Invoice due/adjustments, posted allocations, currency, value date and terms. Exact unpaid remainder. | Medium/Low while within agreed terms; High/aging after due or where unexplained. Do not treat as settled. |
| Overpayment | Posted cash allocations exceed eligible invoice net due after approved adjustments, or duplicate cash records create apparent over-allocation. If a later approved adjustment alone reduces payable below prior allocations, record the resulting invoice credit balance per financial policy rather than mislabeling it as a payment fault. | Exact invoice balance, adjustment and allocation ledger, source bank/payment evidence. Potential/excess amount; distinguish unapplied credit from cash loss. | High; block further allocation and create explicit credit/refund resolution. Never rewrite allocations. |
| Underpayment | Posted/observed payment is less than due without approved discount, withholding, credit, or other adjustment; distinguish valid partial payment. | Net due calculation, approved adjustments, payment/statement evidence and due date. Exact remaining due; retain currency. | Medium/High based on due date and amount; do not absorb into rounding tolerance. |
| Unallocated payment | Payment is validly recorded but has no eligible invoice/transaction allocation after a configured grace/processing window. | Payment reference, bank row, counterparty candidate, open invoices, import time and policy window. Exact unapplied amount by currency. | Medium; escalate with age or where duplicate/unknown counterparty risk blocks close. Unapplied credit remains explicit. |
| Unmatched bank transaction | Imported bank row remains unmatched to a payment, invoice, transfer, fee, refund, or other configured transaction type after a policy window. | Original statement/row, account scope, raw narration, amount/direction/currency, balance continuity result. Amount is recorded movement, not automatically invoice exposure. | Medium; prioritize unexplained high-value or aged rows. Allow classification as fee/transfer/refund/other with evidence. |
| Conflicting document information | Two accepted/extracted source records disagree on identity, invoice number, dates, currency, quantity, totals, tax, or document kind beyond policy. OCR arithmetic mismatch is included when source values conflict with calculated values. | Both source versions, field/provenance/bounding boxes, extraction versions and comparison policy. Exact variance if calculable. | Medium/High based on affected field and payment/reporting impact; request correction/review rather than infer which source is true. |

## 3. Severity and priority guidance

| Severity | Routing intent | Examples (subject to approved policy) |
|---|---|---|
| Critical | Immediate owner/Finance Manager attention; block relevant payment/readiness; fastest escalation | Credible duplicate invoice/payment exposure before payout, material wrong-party payment candidate, severe confirmed over-allocation. “Critical” describes business urgency, not fraud. |
| High | Prompt action by the owning role; block affected high-risk workflow | Billed quantity exceeds accepted amount, material price/tax/currency conflict, required delivery proof missing before payment, overdue unexplained underpayment. |
| Medium | Standard investigation queue with due-date/age tracking | Unmatched bank row, partial delivery/payment requiring follow-up, non-urgent missing invoice/evidence, ambiguous supplier mapping. |
| Low | Informational or non-blocking review with normal SLA | Small non-blocking source formatting/date difference, fully explained variance pending routine documentation, low-impact unresolved item within an approved policy. |

Severity policy considers potential/known impact and workflow stage but never automatically concludes wrongdoing. A threshold change must be versioned and may not hide a `FR-INT-03` variance beyond configured tolerance.

## 4. Impact-estimation contract

| Impact kind | Meaning |
|---|---|
| `known_variance` | Exact signed difference between source/calculated values using the pinned decimal/tax policy. |
| `estimated_variance` | Derived quantity or tax effect using an approved unit price/rate and policy; formula and assumptions are retained. |
| `potential_exposure` | Amount potentially at risk (e.g. duplicate invoice or missing proof) but not a proven loss/payment. |
| `not_quantifiable` | Currency/value/UOM/tax/reference is missing or ambiguous. Do not store zero as a substitute. |
| `not_applicable` | No direct monetary/quantity impact (e.g. unlinked document metadata conflict). |

Each impact stores decimal string/NUMERIC amount, explicit currency, sign/direction, formula, source refs, tolerance/policy version, and whether it is potential or actual. Multiple currencies remain separate. Related findings do not sum the same underlying exposure twice.

## 5. Related documents

- [Discrepancy Detection Engine](./discrepancy-engine.md)
- [Investigation Workflow](./investigation-workflow.md)
- [Reconciliation Rules](./reconciliation-rules.md)
- [Reconciliation State Machine](./reconciliation-state-machine.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Money and Currency Policy](./money-and-currency-policy.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
