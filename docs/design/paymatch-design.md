# InvoiceTruth PayMatch Payment Reconciliation Interface

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-026 - PayMatch Payment Reconciliation Interface  
**Status:** Proposed module and screen specification; financial model, RBAC, and API contracts remain authoritative  
**Date:** 2026-12-01  
**Release Scope:** **V1 Active** (AP Payments + CSV/OFX Bank Statement Imports)  

---

## 1. Module Architecture & State Separation

**PayMatch** is InvoiceTruth's payment evidence and bank transaction reconciliation workspace (`/t/:tenantSlug/payments*`, `/bank-imports*`, `/bank-transactions*`). It solves the "last-mile" financial blind spot (`P00-002` §9, §16.3) by connecting uploaded bank statement rows (`BankTransaction`) and recorded payment receipts/vouchers (`Payment`) to verified supplier invoices (`PaymentAllocation`) without ever holding bank credentials or executing payments (`BR-14`).

```text
Payments (/t/:tenantSlug/payments*)
├── Overview                                    -> [PAY-00: Payment Overview]
├── /                                           -> [PAY-01P: Payment List]
├── /new                                        -> [PAY-02R: Payment Recording]
├── /unallocated                                -> [PAY-06: Unallocated Payment Queue (payment-allocation-workspace.md)]
├── /:paymentId                                 -> [PAY-04P: Payment Detail]
│   └── /allocate                               -> [PAY-05 / PAY-05P / PAY-05M: Allocation Workspace]
├── /bank-imports                               -> [PAY-01: Bank Import History]
│   ├── /new                                    -> [PAY-02: Bank CSV/OFX Import & Mapping]
│   └── /:importId                              -> [PAY-03: Import Batch & Transaction List]
├── /bank-transactions/:transactionId           -> [PAY-04: Bank Transaction Detail]
└── /discrepancies (or /exceptions?cat=payment) -> [PAY-07: Payment Discrepancy Workbench]
```

### Mandatory 6-State Distinction Matrix (`BT-01`)

PayMatch enforces exact wording so users never misread an unconfirmed entry or candidate match as settled cash:

| State | Authoritative Trigger | Settlement Evidence Present? | Allowed Next Action |
|---|---|---|---|
| **1. Recorded payment** | User creates `Payment` from receipt/voucher/screenshot (`PAY-02R`), no bank row linked | Uploaded receipt/voucher only | Link to `BankTransaction` when statement arrives; allocate to invoices (`PAY-05`) |
| **2. Payment pending** | `Payment` logged with pending instrument (e.g., issued cheque not yet cleared `F-012`) | Initiation record only | Mark cleared via bank statement match or flag stale unpresented cheque (`>30d`) |
| **3. Payment matched** | `ReconciliationCandidate` / `MatchingDecision` associates payment/bank row to invoice(s) | Depends on bank row link | Confirm & post explicit `PaymentAllocation` (`PAY-05`) |
| **4. Payment partially allocated** | `0 < Net Valid Allocations < Payment Amount` | Optional (Recorded or Confirmed) | Allocate remaining `unapplied_payment_credit` (`PAY-06`) |
| **5. Payment confirmed** | `Payment` is linked to authoritative `BankTransaction` settlement row (`Settled`) | **Yes — Bank Statement Row** | Audit/export; allocate if `unapplied_payment_credit > 0` |
| **6. Payment reversed** | New reversal `Payment` (`reverses_payment_id`) or `allocation_kind = 'reverse'` event posted | Original + Reversal both preserved | Inspect audit history; reallocate if reversed due to misapplication |

---

## 2. Screen Specifications

### 2.1 PAY-00 — Payment Overview (`/t/:tenantSlug/payments/overview`)

- **Objective:** Summarize cash-evidence health across recorded payments, unconfirmed pending items, imported bank rows, unallocated credits, and payment discrepancies.
- **KPI & Queue Summary (`financial.read` gated, `asOf` timestamp):**
  - `Bank-Confirmed Payments (Period)` | `Recorded / Pending Clearing` | `Unallocated Payment Credit` | `Unmatched Bank Rows` | `Payment Discrepancies`.
  - **Quick Actions:** `[Import Bank CSV/OFX]`, `[Record Payment Evidence]`, `[Review Unallocated (N)]`, `[Resolve Bank Discrepancies (N)]`.

---

### 2.2 PAY-01P — Payment List (`/t/:tenantSlug/payments`)

- **Objective:** Searchable ledger-evidence directory of all normalized `Payment` events (`GET /organizations/{organizationId}/payments`).
- **Wireframe Layout:**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders] > Payments        [Import Bank CSV] [+ Record Payment]     |
+----------------------------------------------------------------------------------+
| [Search ref, UTR, counterparty, invoice#...] [State v] [Method v] [Alloc v]      |
+----------------------------------------------------------------------------------+
| Tx Date / Val | Ref / Method | Counterparty  | Amount*    | Linked Invoices | St |
|---------------+--------------+---------------+------------+-----------------+----|
| 28 Nov / 28Nov| NEFT-20261128| Sharma & Sons | ₹1,18,000  | INV-301 (Full)  |Conf|
|               | NEFT (Out)   |               | Rem: ₹0    |                 |Allo|
|---------------+--------------+---------------+------------+-----------------+----|
| 29 Nov / —    | CHQ-004912   | CleanCo Supp. | ₹15,000    | Unallocated     |Pend|
|               | Cheque (Out) |               | Rem: ₹15k  | [Allocate]      |Unal|
+----------------------------------------------------------------------------------+
```

- **Columns:** Transaction Date & Value Date (`"—"` if absent), Transaction Reference & Payment Method (`NEFT`, `UPI`, `IMPS`, `RTGS`, `ACH`, `Cheque`, `Card`, `Cash`), Counterparty (`SUP-02` link or `Unresolved`), Amount & Currency (`Debit/Outbound` vs. `Credit/Refund`), Allocated vs. Remaining Unallocated Amount, Linked Invoices summary, and `BT-01` State Badges.

---

### 2.3 PAY-04P — Payment Detail (`/t/:tenantSlug/payments/:paymentId`)

- **Objective:** Authoritative inspection record for a single `Payment`, displaying every required attribute, settlement proof, allocations, reversals, and audit trail.
- **Sections Included (`T-Record`):**
  1. **Header & States (`BT-01`):** Payment ID, Transaction Reference (`UTR/Cheque #`), Payment Method, `Transaction Date`, `Posted Date`, `Value Date` (when available), Direction (`Outbound Supplier Payment` / `Refund`), Counterparty (`SUP-02` link), and distinct status pills (`Confirmed by Bank` / `Partially Allocated`).
  2. **Allocation Summary Bar (`BT-04`):** Exact decimal `Total Amount`, `Allocated Amount`, `Reversed Amount`, and `Remaining Unallocated Amount` (`asOf` authoritative).
  3. **Settlement Evidence Card (`BT-05`):**
     - Linked `BankTransaction` row (statement batch link, row #, raw narration, running balance) OR explicit notice `"No bank statement row linked yet — Recorded Payment Evidence only"`.
     - Uploaded payment screenshot / voucher `Document` (`SHA-256`, `[Preview Source]`).
  4. **Linked Invoices & Allocations Table (`BT-10` / `PAY-05`):** Lists every `PurchaseInvoice` allocated (`INV-301: ₹1,18,000`), invoice `net_amount_due`, remaining invoice balance post-allocation, and `[Reverse Allocation]` action.
  5. **Reversal & Refund History (`BT-08`):** Append-only timeline of `apply`, `reverse`, and `refund` events (`reverses_payment_id` / `refunds_adjustment_id`).
- **Primary Actions:** `[Allocate Remaining Balance]` (`PAY-05`), `[Link to Bank Transaction]` (if unconfirmed), `[Record Refund / Reversal]`, `[Flag Discrepancy]`.

---

### 2.4 PAY-02R — Payment Recording (`/t/:tenantSlug/payments/new`)

- **Objective:** Record a payment made outside automated bank CSV import (e.g., UPI/NEFT screenshot uploaded immediately after transfer, issued cheque awaiting clearing, or cash/petty voucher) — **explicitly distinct from executing a payment**.
- **Form Fields (`T-Form`):**
  - Counterparty (`Supplier` selector — searchable by name/alias/Tax ID; optional `"Unresolved"` if unknown)
  - Payment Kind (`Outbound Supplier Payment`, `Advance Payment`, `Supplier Refund Received`)
  - Payment Method (`UPI`, `NEFT`, `RTGS`, `IMPS`, `ACH`, `Wire`, `Cheque`, `Card`, `Cash`)
  - Amount *(exact decimal > 0)* & Currency *(Org base currency in V1)*
  - **Transaction Date** *(required)* & **Value Date** *(optional)*
  - **Transaction Reference** (`UTR`, `UPI Ref`, `Cheque #`, `Voucher #`)
  - **Initial Status Selection:** `Recorded payment (Evidence attached)` vs. `Payment pending (Issued cheque / awaiting clearing)` — **never** allows user to manually fake `"Confirmed by Bank"` without a `BankTransaction` or policy-authorized settlement proof!
  - **Supporting Evidence Upload:** Attach UPI/NEFT confirmation screenshot or signed voucher (`SHA-256` immutable `Document`).
  - Optional: Immediately chain to `[Save & Allocate to Invoices]` (`PAY-05`).

---

### 2.5 PAY-01 & PAY-02 — Bank Transaction Import (`/t/:tenantSlug/bank-imports` & `/new`)

- **Objective:** Import CSV/OFX bank statements securely (`POST /organizations/{organizationId}/bank-transaction-imports`), validate columns, detect overlapping duplicates, and check running-balance continuity (`BR-11`) without storing bank login credentials (`BR-14`).
- **PAY-01 (Import History):** Lists past statement batches (`Import Date`, `Bank Account Label`, `File Name`, `Period Covered`, `Row Counts: Accepted / Duplicate Skipped / Continuity Warnings`, `Status`, `[Open Batch]`).
- **PAY-02 (Import & Column Mapping Flow — `T-Import`):**
  1. **Select Bank Account Label & File:** Upload `CSV` or `OFX` (V1 baseline; informs user clearly if PDF bank statements require CSV export or V1.5).
  2. **Column Mapping (`BT-07`):** Auto-detects saved bank template or lets user map `Transaction Date`, `Value Date`, `Narration`, `Reference/UTR`, `Debit/Credit` (or signed amount), `Currency`, and `Running Balance`.
  3. **Pre-Submit Validation Preview (`BT-06`):**
     - Shows first 5 normalized rows with explicit `Debit` / `Credit` labels.
     - Displays **Overlapping Rows Detected** (`"38 rows already imported in Batch #14 — will be skipped safely"`).
     - Displays **Balance Continuity Check (`BR-11`)**: flags any gap (`"Row #18 expected ₹2,40,000, found ₹2,27,500"`).
  4. **Submit (`Idempotency-Key`):** Durable async job (`202 Accepted`) transitioning cleanly to `PAY-03`. Explicitly states: *"Importing bank rows records raw bank facts; match and allocate rows to settle invoices."*

---

### 2.6 PAY-03 — Transaction List (`/t/:tenantSlug/bank-imports/:importId` & `/t/:tenantSlug/bank-transactions`)

- **Objective:** Browse imported `BankTransaction` rows (`GET /organizations/{organizationId}/bank-transactions`), filter unmatched debits/credits, spot continuity warnings, and normalize rows into `Payment` links.
- **Columns (`BT-02`):** `Transaction Date`, `Value Date`, `Raw Narration` + parsed `BT-03` UPI/UTR/Counterparty tokens, `Direction` (`Debit` / `Credit`), `Amount & Currency`, `Running Balance`, `Continuity Flag` (`OK` vs. `Break`), `Link Status` (`Unlinked`, `Suggested Match`, `Linked to PAY-xxx`), and `Action` (`[Inspect]`, `[Match / Create Payment]`).
- **Auto-Classification Hints (Non-Invoice Rows):** Allows tagging obvious `Bank Charges / Interest` (`F-013`) or `Inter-Account Transfers` (`F-014`) cleanly so they don't pollute AP supplier discrepancy queues (`P00-003` §8.4).

---

### 2.7 PAY-04 — Transaction Detail (`/t/:tenantSlug/bank-transactions/:transactionId`)

- **Objective:** Inspect a single immutable `BankTransaction` row alongside extracted reference clues, candidate `Payment` / `PurchaseInvoice` matches, and audit history.
- **Content (`T-Record`):**
  - **Immutable Bank Row (`BT-02`):** Exact statement batch, row #, Transaction Date, Posted Date, Value Date, Debit/Credit amount, Currency, Running Balance, and full unedited Narration.
  - **Reference & Entity Extraction (`BT-03`):** Highlights extracted UTR, UPI VPA, Cheque #, and suggested Supplier (`"VPA sharmasons@okicici matched to Sharma & Sons"`).
  - **Candidate Links & Actions:**
    - If a matching `Recorded payment` / `Payment pending` exists (e.g., owner uploaded UPI screenshot earlier), shows `[Confirm Link to Existing Payment PAY-209]` → upgrades `PAY-209` to **`Payment confirmed`**.
    - If no `Payment` exists yet, shows `[Create Payment & Allocate to Invoice(s)]` (`PAY-02R` → `PAY-05` prefilled from bank row).
    - If non-supplier bank fee or internal transfer, `[Classify as Bank Charge / Internal Transfer]`.
    - `[Flag Bank Discrepancy]` (`PAY-07`).

---

### 2.8 PAY-07 — Payment Discrepancy (`/t/:tenantSlug/exceptions?category=payment`)

- **Objective:** Investigate and resolve payment- and bank-related anomalies (`F-011`–`F-014`, `F-017`, `F-019`) with full documentary context.
- **Payment Discrepancy Types Handled:**
  1. **Unmatched Bank Debit (`DSC-10` / `F-011`):** Money left the bank with cryptic narration and no matching supplier invoice or payment record.
  2. **Payment Amount Mismatch (`DSC-09`):** Bank debit differs from Invoice `net_amount_due` beyond rounding tolerance (surfaces TDS/withholding or early-pay discount hypothesis before treating as error!).
  3. **Bank Balance Continuity Break (`BR-11`):** Statement running balance fails arithmetic validation (`BT-06`).
  4. **Stale Pending Cheque / Unconfirmed Payment (`F-012`):** Payment recorded as `Payment pending` > 30 days with no bank clearing row.
  5. **Potential Duplicate Payment:** Two `Payment` / `BankTransaction` rows target the same supplier invoice or share identical UTR/amount/date window.
  6. **Supplier Statement Mismatch:** `SupplierStatement` closing balance disagrees with InvoiceTruth's reconciled supplier payable (`SupplierStatementLine` comparison).
- **Investigation & Resolution Actions:** Attach missing invoice/receipt, resolve unknown counterparty alias (`SUP-02`), record TDS/discount `InvoiceAdjustment`, classify as bank fee/transfer, reverse erroneous allocation (`BT-08`), or submit reasoned `ResolutionProposal` (`POST .../discrepancies/{id}/resolution-proposals`).

---

## 3. Screen-to-Role Authorization Matrix

| Screen / Feature | `Owner` | `Finance Manager` | `Bookkeeper` | `Accountant / CA` | `Procurement` | `Receiver` | `Auditor` (Scoped) |
|---|---|---|---|---|---|---|---|
| `PAY-00 / 01P / 04P` (Payments) | View / Manage | View / Manage | View / Manage | View / Manage | — *(Hidden)* | — *(Hidden)* | Read-only shared |
| `PAY-02R` (Record Payment) | Create | Create | Create | Create *(if granted)* | — | — | — |
| `PAY-01 / 02 / 03 / 04` (Bank Imports & Tx) | View / Import | View / Import | View / Import | View / Import | — | — | Read-only shared |
| `PAY-05 / 05P / 05M / 06` (Allocations) | Allocate / Reverse | Allocate / Reverse | Allocate *(policy-gated)* | Allocate *(if granted)* | — | — | Read-only shared |
| `PAY-07` (Payment Discrepancies) | Investigate / Approve | Investigate / Approve | Investigate / Propose | Investigate / Propose | — | — | Read-only shared |

*(Enforces `authorization-matrix.md`: zero bank/payment visibility for `Receiver` and default `Procurement` roles; all mutations atomic and audited.)*

---

## 4. Acceptance Criteria Verification (PayMatch)

1. **All 12 Screens Covered:** Payment Overview (`PAY-00`), Payment List (`PAY-01P`), Payment Detail (`PAY-04P`), Payment Recording (`PAY-02R`), Bank Transaction Import (`PAY-01`/`PAY-02`), Transaction List (`PAY-03`), Transaction Detail (`PAY-04`), Invoice Allocation (`PAY-05`), Partial Payment Allocation (`PAY-05P`), Multiple Invoice Allocation (`PAY-05M`), Unallocated Payment (`PAY-06`), and Payment Discrepancy (`PAY-07`).
2. **All Required Data Elements Included:** Transaction Reference (`UTR/UPI/Cheque`), Transaction Date, Value Date (when available), exact-decimal Amount, explicit Currency, Payment Method, Counterparty, Linked Invoices, Allocated Amount, Remaining Amount (both unallocated payment credit and remaining invoice due), and Settlement Evidence (`BankTransaction` / receipt `Document`).
3. **All 6 Payment States Unambiguously Distinguished:** `Recorded payment`, `Payment pending`, `Payment matched`, `Payment partially allocated`, `Payment confirmed`, and `Payment reversed` each carry distinct labels, rules, and audit trails — eliminating ambiguity around allocations and outstanding balances.
