# InvoiceTruth Financial Data Model

**Phase:** 01 - System Architecture  
**Prompt:** P01-009 - Financial Data Model & Business Rule Architecture  
**Status:** Proposed model for review  
**Date:** 2026-11-30

## 1. Scope and assumptions

This model extends [P01-007's financial data strategy](./financial-data-strategy.md) and the [P01-008 entity model](./entity-relationship-model.md). It focuses on accounts-payable supplier documents, payments, bank imports, supplier statements, adjustments, and deterministic balances. The PRD remains a review baseline: launch geography, tax jurisdiction, data residency, retention, and some automation thresholds are unresolved. V1 multi-currency FX and full AR are out of scope.

InvoiceTruth records evidence and reconciliation state; it is not the legal issuer of supplier invoices or a general ledger. A supplier's invoice/credit/debit number and values remain source facts. The system assigns its own immutable internal reference.

## 2. Financial entities

All records are tenant-scoped and use UUID primary keys unless stated otherwise. Tenant-owned foreign keys should include `tenant_id` in a composite constraint. Money and quantity precision proposals are in [Money and Currency Policy](./money-and-currency-policy.md).

| Entity | Key fields and relationships | Owner and integrity purpose |
|---|---|---|
| `PurchaseInvoice` | `id`, `tenant_id`, supplier role, optional business entity, `document_kind`, original supplier number, invoice/due dates, currency, gross/net/tax totals, source document and extraction version, internal reference, status axes | Procurement owns canonical AP invoice facts. `document_kind` distinguishes invoice, credit note, debit note, and adjustment source documents without changing their source values. |
| `PurchaseInvoiceItem` | `id`, `tenant_id`, `purchase_invoice_id`, sequence, source description, quantity/unit, unit price, discount, net/gross amounts | Procurement owns ordered line rows and their source provenance. A line belongs to one invoice; values are exact decimals. |
| `InvoiceTaxComponent` | `id`, `tenant_id`, `purchase_invoice_id`, optional `purchase_invoice_item_id`, source/normalized tax code, jurisdiction, taxable base, rate, amount, currency, policy version | Procurement owns normalized header- or line-level tax breakdown. Each component belongs to one invoice and at most one line. |
| `InvoiceAdjustment` | `id`, `tenant_id`, target invoice and optional line, optional source credit/debit note, kind, issuer, positive amount, currency, payable effect, effective date, approval/reversal references | Procurement owns each application of a note or approved deduction to an invoice. One note can be applied across multiple invoices/lines; each application is unique and auditable. |
| `SupplierStatement` | `id`, `tenant_id`, supplier role, source `Document`, statement number, period start/end, issue date, currency, opening/closing balance, parser/mapping version, status | Payment module owns the normalized statement header and validation state. Original statement bytes and raw values remain in Document/evidence storage. |
| `SupplierStatementLine` | `id`, `tenant_id`, `supplier_statement_id`, source row key/number, transaction date, raw description/reference, debit, credit, optional running balance, normalized line kind | Payment module owns one normalized supplier-ledger line. The line's sign convention is explicit and is not inferred from a bank statement convention. |
| `Payment` | `id`, `tenant_id`, optional business entity, `payment_kind`, direction, positive source amount, currency, transaction/posted/value dates, supplier, source reference, optional `reverses_payment_id` or `refunds_adjustment_id`, source evidence | Payment module owns the normalized cash event. A refund or reversal is a new Payment row linked to the prior payment or supplier-credit adjustment, never a rewrite of it. |
| `BankTransaction` | `id`, `tenant_id`, imported statement/document, source row key, transaction/posted/value dates, positive debit/credit, currency, running balance, optional `payment_id` | Payment module owns immutable imported bank facts and parser provenance. One row maps to at most one normalized Payment; one Payment may group statement rows. |
| `PaymentAllocation` | `id`, `tenant_id`, `payment_id`, `purchase_invoice_id`, positive amount/currency, `allocation_kind`, allocation date, idempotency key, actor/source, optional reversed-allocation reference | Reconciliation owns the application of payment value to invoice liability. `allocation_kind` is `apply` or `reverse`; a reversal points to one prior application and cannot exceed its remaining net amount. |
| `ReconciliationCandidate` | Session, tenant, optional typed references to invoice/note/line, payment/bank transaction, supplier statement line, PO, delivery, and receipt | Reconciliation owns proposals and decisions. A candidate is not a financial posting; only an approved allocation/adjustment changes derived balances. |

### Source document versus normalized record

`Document`/`DocumentVersion` preserve the uploaded invoice, credit/debit note, supplier statement, payment voucher, or bank statement. `PurchaseInvoice`, `SupplierStatement`, and `BankTransaction` are typed normalized records linked to that evidence. Corrections create a new source version, extraction result, or explicitly authorized financial event; they never edit the immutable source document or accepted source values.

### Supplier statement records

Each `SupplierStatement` covers one supplier, one statement period, and one currency. A statement that presents multiple currencies is split into currency sections or separate normalized statements. Preserve source period, issue date, source number, row order, raw debit/credit labels, and importer mapping version.

Normalize statement amounts from the **supplier's ledger perspective**: a debit increases the balance the supplier says is owed; a credit decreases it. Store debit and credit as non-negative exact decimals, with exactly one non-zero per line (a zero-value memo row may have both zero). If opening and closing balances are provided:

```text
expected_closing = opening_balance + sum(debit_amount) - sum(credit_amount)
```

If running balances are present, validate each row using the same normalized convention. Keep raw values and report breaks as `needs_review`; never repair a mismatch by silently inserting or changing a line. If the statement's sign convention is unknown, stop automatic matching until an authorized mapping is selected.

## 3. Financial submodel relationships

The following diagram is a focused supplement to the core [ER diagram](./diagrams/er-diagram.mmd); it expands the financial records and is not a second source of truth for entity ownership.

<!-- mermaid-checked: every attribute is `<type> <name> [<key>] ["<description>"]` with at most one of PK/FK/UK, no \n in descriptions, no {} in descriptions, every relationship label is double-quoted -->
```mermaid
erDiagram
    Organization ||--o{ PurchaseInvoice : "owns"
    BusinessPartnerRole ||--o{ PurchaseInvoice : "supplies"
    PurchaseInvoice ||--|{ PurchaseInvoiceItem : "contains"
    PurchaseInvoice ||--o{ InvoiceTaxComponent : "has tax components"
    PurchaseInvoiceItem o|--o{ InvoiceTaxComponent : "may carry"
    PurchaseInvoice ||--o{ InvoiceAdjustment : "receives adjustment"
    PurchaseInvoice o|--o{ InvoiceAdjustment : "is adjustment source"
    PurchaseInvoiceItem o|--o{ InvoiceAdjustment : "may be adjusted"
    InvoiceAdjustment o|--o{ Payment : "may be refunded by"
    Organization ||--o{ SupplierStatement : "owns"
    BusinessPartnerRole ||--o{ SupplierStatement : "is reported by"
    Document o|--o{ SupplierStatement : "provides source"
    SupplierStatement ||--o{ SupplierStatementLine : "contains"
    SupplierStatementLine o|--o{ ReconciliationCandidate : "is considered in"
    Organization ||--o{ Payment : "owns"
    Organization ||--o{ ReconciliationSession : "runs"
    ReconciliationSession ||--o{ ReconciliationCandidate : "evaluates"
    Payment o|--o{ BankTransaction : "is represented by"
    Payment ||--o{ PaymentAllocation : "funds"
    PurchaseInvoice ||--o{ PaymentAllocation : "is settled by"
    Payment o|--o{ Payment : "is original for refund"

    PurchaseInvoice {
        uuid id PK
        uuid tenantId FK
        uuid supplierRoleId FK
        string documentKind
        string supplierDocumentNumber
        date invoiceDate
        string currencyCode
        decimal grossAmount
    }
    PurchaseInvoiceItem {
        uuid id PK
        uuid tenantId FK
        uuid purchaseInvoiceId FK
        int lineNumber
        decimal quantity
        decimal lineGross
    }
    InvoiceTaxComponent {
        uuid id PK
        uuid tenantId FK
        uuid purchaseInvoiceId FK
        uuid purchaseInvoiceItemId FK
        decimal taxableBase
        decimal taxRate
        decimal taxAmount
    }
    InvoiceAdjustment {
        uuid id PK
        uuid tenantId FK
        uuid targetInvoiceId FK
        uuid sourceNoteId FK
        string adjustmentKind
        string payableEffect
        decimal amount
    }
    SupplierStatement {
        uuid id PK
        uuid tenantId FK
        uuid supplierRoleId FK
        uuid documentId FK
        date periodStart
        date periodEnd
        string currencyCode
    }
    SupplierStatementLine {
        uuid id PK
        uuid tenantId FK
        uuid supplierStatementId FK
        int rowNumber
        date transactionDate
        decimal debitAmount
        decimal creditAmount
    }
    Payment {
        uuid id PK
        uuid tenantId FK
        uuid reversesPaymentId FK
        uuid refundsAdjustmentId FK
        string paymentKind
        string direction
        decimal amount
        string currencyCode
    }
    BankTransaction {
        uuid id PK
        uuid tenantId FK
        uuid paymentId FK
        date transactionDate
        decimal debitAmount
        decimal creditAmount
        string currencyCode
    }
    PaymentAllocation {
        uuid id PK
        uuid tenantId FK
        uuid paymentId FK
        uuid purchaseInvoiceId FK
        decimal amount
        string currencyCode
    }
    ReconciliationCandidate {
        uuid id PK
        uuid tenantId FK
        uuid sessionId FK
        uuid supplierStatementLineId FK
        uuid purchaseInvoiceId FK
        uuid paymentId FK
        string status
    }
    ReconciliationSession {
        uuid id PK
        uuid tenantId FK
        string policyVersion
        string status
    }
    Organization {
        uuid id PK
        string displayName
    }
    BusinessPartnerRole {
        uuid id PK
        uuid tenantId FK
        uuid partyId FK
        string roleKind
    }
    Document {
        uuid id PK
        uuid tenantId FK
        string documentType
        string processingStatus
    }
```

`InvoiceAdjustment.sourceNoteId` references a `PurchaseInvoice` whose `document_kind` is `credit_note` or `debit_note`; its `targetInvoiceId` references the affected invoice. A check constraint ensures the source and target are different and the adjustment belongs to the same tenant. For adjustments not sourced from a note (for example an approved withholding or rounding adjustment), the source note is null and the adjustment must carry a reason, policy version, and authorized actor.

## 4. Derived liability and settlement values

Store original invoice totals and source adjustments. Derive payable and settlement amounts from immutable source rows; a cached balance is only a transactionally maintained projection that can be rebuilt and verified.

```text
net_amount_due =
    invoice_gross
    + sum(approved InvoiceAdjustment.amount with payable_effect = increase)
    - sum(approved InvoiceAdjustment.amount with payable_effect = decrease)

outstanding_balance =
    max(net_amount_due - sum(valid payment allocations), 0)

invoice_credit_balance =
    max(sum(valid payment allocations) - net_amount_due, 0)

unapplied_payment_credit =
    sum(eligible outbound supplier payments)
    - net valid allocations
    - refunds applied against unapplied supplier credit
```

All formula inputs are same-tenant and same-currency for V1. `InvoiceAdjustment` includes note applications, withholding, early-payment discounts, approved write-offs, and explicit rounding adjustments; each row is counted once through its `payable_effect`. `net_amount_due`, outstanding, and unapplied credit are computed as exact decimals under a pinned formula/policy version. A refund applied to an already allocated payment requires corresponding allocation-reversal rows; it cannot make allocations exceed the net payment value.

An invoice-credit balance can result when a valid credit note or later correction reduces the due amount after a payment was allocated. It is a supplier-credit position, not a negative invoice payable; future use or refund requires an explicit application/refund event. Note amounts beyond the target invoice's eligible balance remain unapplied on the note unless a separately approved policy allows an on-account supplier credit.

`PurchaseInvoiceItem` and `InvoiceTaxComponent` preserve source and normalized values separately. Header totals are cross-checked against line/tax totals. A mismatch creates a discrepancy or explicit rounding adjustment; it never silently rewrites the supplier's source values.

## 5. Requirement traceability

- Fixed-point amount/quantity/tax storage and atomic allocations: `DATA-04`, `NFR-INT-02`.
- AP matching and distinct payable/settlement state: `FR-FIN-01`, `FR-PRC-03`.
- Bank transaction imports and balance continuity: `FR-FIN-03`, `FR-FIN-04`, `BR-11`.
- Partial payments, advances, withholding, and discounts: `FR-FIN-06`, `BR-09`.
- One payment to many invoices and multiple payments per invoice: `FR-FIN-07`.
- Credit notes and applied/unapplied credit: `FR-FIN-08`.
- Debit note direction/sign: `FR-FIN-09`, `BR-10`.
- Preserve M:N evidence relationships: `DATA-01`.
- Exclude void, duplicate, and unresolved discrepancies from tax-verified exports: `BR-12`.

## 6. Related documents

- [Financial Business Rules](./financial-business-rules.md)
- [Money and Currency Policy](./money-and-currency-policy.md)
- [Financial Data Strategy](./financial-data-strategy.md)
- [Entity Relationship Model](./entity-relationship-model.md)
- [Entity Catalogue](./entity-catalogue.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
