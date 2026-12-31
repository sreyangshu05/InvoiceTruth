# InvoiceTruth Bank Transaction & Payment Components

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-026 - PayMatch Payment Reconciliation Interface  
**Status:** Proposed component specification; financial policy and API contracts remain authoritative  
**Date:** 2026-12-01  

---

## 1. Purpose and Financial Integrity Guardrails

These shared components power **PayMatch** across Bank Transaction Import, Transaction List/Detail, Payment List/Detail/Recording, Payment Allocation, and Payment Discrepancy screens. They align strictly with [Financial Data Model](../architecture/financial-data-model.md), [Financial Data Components](./financial-data-components.md) §5 & §7, and [Status Colour Map](./status-colour-map.md).

Mandatory domain guardrails:
1. **`BankTransaction` ≠ `Payment` ≠ `PaymentAllocation`:**
   - `BankTransaction` is an immutable imported bank-statement row.
   - `Payment` is the normalized financial cash event (which may link to 0, 1, or more `BankTransaction` rows, or exist from a receipt/voucher before bank import).
   - `PaymentAllocation` is the explicit, append-only application of `Payment` value to one or more `PurchaseInvoice` liabilities (`apply` or `reverse`).
2. **Six Distinct Payment State Labels (Never Conflated):** Components must explicitly distinguish **Recorded payment**, **Payment pending**, **Payment matched**, **Payment partially allocated**, **Payment confirmed**, and **Payment reversed**.
3. **No Payment Execution:** InvoiceTruth records and reconciles payment evidence; it never initiates bank transfers, holds funds, or connects directly to bank credentials (`BR-14`).
4. **Exact Decimals & Explicit Direction:** All amounts use exact decimal strings with explicit `ISO currency` and explicit `Debit / Credit` (or `Outbound / Inbound`) direction. Never sum incompatible currencies.
5. **Strict RBAC (`BR-13`):** All payment and bank components require `financial.read` (and `payment.manage` / `allocation.manage` for mutations). Completely unavailable to `Receiver` and default `Procurement` roles.

---

## 2. Component Inventory

| Component ID | Component Name | Primary Purpose | Where Used |
|---|---|---|---|
| **BT-01** | `PaymentStateBadgeGroup` | Renders distinct non-color-only pills across the 6 payment states (Recording, Confirmation, Allocation, Reversal) | All PayMatch screens |
| **BT-02** | `BankTransactionRowCard` | Displays raw bank row fields: `Transaction Date`, `Value Date`, `Direction`, `Amount`, `Currency`, `Raw Narration`, `Running Balance`, and `Ref/UTR` | `PAY-03`, `PAY-04`, Allocation |
| **BT-03** | `PaymentReferenceTokenStrip` | Extracts and displays normalized `PaymentReference` tokens (`UPI VPA`, `12-digit UTR`, `NEFT/IMPS/ACH`, `Cheque #`) alongside raw text | `PAY-04`, `PAY-04P`, `PAY-07` |
| **BT-04** | `PaymentAllocationSummaryBar` | Shows `Payment Total`, `Allocated Amount`, `Reversed Amount`, and `Remaining Unallocated Credit` with `asOf` freshness | `PAY-04P`, `PAY-05*`, `PAY-06` |
| **BT-05** | `SettlementEvidenceCard` | Links and previews settlement proof (`BankTransaction` row + statement batch, uploaded UPI/NEFT receipt `Document`, or cheque clearing note) | `PAY-04P`, `PAY-04`, `PAY-07` |
| **BT-06** | `BankContinuityBanner` | Flags running-balance discontinuities (`Row[i-1].Balance + Credit - Debit != Row[i].Balance`, `BR-11`) and overlapping duplicate rows | `PAY-02`, `PAY-03`, `PAY-07` |
| **BT-07** | `BankCsvColumnMapper` | Interactive column mapping (`Date`, `Value Date`, `Narration`, `Ref`, `Debit`, `Credit`, `Amount+Sign`, `Balance`) with saved bank template | `PAY-02` |
| **BT-08** | `PaymentReversalHistoryList` | Chronological append-only ledger of `apply` and `reverse` allocations plus `Payment` refunds/reversals | `PAY-04P`, `PAY-05*` |

---

## 3. Detailed Component Specifications

### BT-01 — `PaymentStateBadgeGroup`
- **Purpose:** Guarantee users never confuse recording a payment, matching a candidate, allocating across invoices, confirming via bank settlement, or reversing an event.
- **Props:** `lifecycleState` (`recorded` | `pending_clearing` | `confirmed_by_bank` | `reversed` | `partially_reversed`), `matchState` (`unmatched` | `candidate_matched` | `matched`), `allocationState` (`unallocated` | `partially_allocated` | `fully_allocated`).
- **Exact Definitions & Copy:**

| State Label | Tone (`Status Colour Map`) | Exact Meaning & Required Subtext |
|---|---|---|
| **Recorded payment** | Neutral | Normalized `Payment` event logged (e.g., voucher/receipt); **no bank confirmation** yet. |
| **Payment pending** | Warning / Review | Payment instrument issued but awaiting clearing/bank posting (e.g., unpresented cheque). |
| **Payment matched** | Information | Candidate or accepted link to invoice(s) or bank row exists; does **not** by itself confirm bank settlement or post allocation. |
| **Payment partially allocated** | Warning / Review | `0 < Net Allocated < Payment Amount`; shows exact remaining unallocated balance (`"₹42,000 remaining unallocated"`). |
| **Payment confirmed** | Verified (Scoped) | Authoritative `BankTransaction` / bank settlement evidence confirms funds moved (`Settled`). |
| **Payment reversed** | Neutral / Warning | Reversed or refunded by a linked reversal `Payment` or `allocation_kind = 'reverse'` event; original record remains visible for audit. |

- **Accessibility:** Always displays text labels; screen readers read all three axes concisely (`"Confirmed by bank, Partially allocated, ₹42,000 remaining"`).

---

### BT-02 — `BankTransactionRowCard`
- **Purpose:** Present immutable bank statement row facts (`BankTransaction`) cleanly without conflating raw bank text with normalized accounting categories.
- **Fields Displayed:**
  - **Transaction Date** & **Value Date** *(explicitly shown when supplied by statement; `"Not provided"` if absent — never substituted silently)*.
  - **Posted Date** *(if distinct from Transaction Date)*.
  - **Direction & Amount:** Explicit `Debit (Money Out)` or `Credit (Money In)` badge + right-aligned tabular decimal amount + explicit currency code (`INR ₹1,18,000.00`).
  - **Running Balance:** Statement balance after row (when provided).
  - **Raw Bank Narration:** Full unedited bank string in monospace/selectable text so users can inspect cryptic abbreviations.
  - **Transaction Reference:** Extracted UTR / Cheque / Trace ID (`BT-03`).
  - **Provenance:** Source statement batch (`PAY-03`), row number (`Row #42`), and `Linked Payment` status (`Unlinked` vs. `Linked to PAY-209`).

---

### BT-03 — `PaymentReferenceTokenStrip`
- **Purpose:** Surface parsed reference tokens from cryptic bank narrations or payment screenshots to explain *why* a counterparty or invoice match was suggested.
- **Props:** `rawNarration`, `tokens[]` (`{ kind: 'utr' | 'upi_vpa' | 'neft' | 'imps' | 'rtgs' | 'ach' | 'cheque' | 'invoice_hint' | 'party_hint', value, source }`), `resolvedCounterparty?`.
- **Example:** `Raw: "UPI/432918821044/sharmasons@okicici/INV301"` → Chips: `[Method: UPI]`, `[UTR: 432918821044]`, `[VPA: sharmasons@okicici -> Sharma & Sons]`, `[Hint: INV301]`.
- **Rule:** Hints are clearly marked as **extracted clues**, never treated as authoritative settlement or allocation without confirmation/policy rules.

---

### BT-04 — `PaymentAllocationSummaryBar`
- **Purpose:** Provide an unambiguous, exact-decimal math breakdown on every payment and allocation workspace (`financial-data-model.md` §4).
- **Displayed Figures (Tabular Numerals, Explicit Currency):**
  1. `Payment Amount` (`₹1,50,000.00`)
  2. `Net Valid Allocations` (`₹1,08,000.00` — showing `Gross Applied ₹1,20,000 − Reversed ₹12,000` if reversals exist)
  3. `Refunds Against Unapplied Credit` *(if > 0)*
  4. **`Remaining Unallocated Amount`** (`₹42,000.00` — prominently highlighted)
  5. `As-Of / Authoritative State` (`Authoritative server projection` vs. `Preview — unsaved draft`)
- **Draft Preview Rule:** When user is editing allocation amounts in `PAY-05*`, display `"Preview Remaining"` clearly separated from `"Current Authoritative Remaining"`, and recompute on the server upon submission.

---

### BT-05 — `SettlementEvidenceCard`
- **Purpose:** Show exact documentary proof of payment settlement or payment initiation.
- **Evidence Types Supported:**
  - **Bank Statement Row (`BankTransaction`):** Statement file name, import batch ID, row #, transaction/value dates, UTR/Ref, `SHA-256` of statement file, and `[View Source Statement Row]`.
  - **Uploaded Payment Receipt / Screenshot (`Document`):** UPI/NEFT confirmation screenshot, supplier payment receipt, or signed voucher (`SHA-256`, upload timestamp, uploader, `[Preview Image/PDF]`).
  - **Payment Method Metadata:** Explicit method (`NEFT`, `RTGS`, `IMPS`, `UPI`, `ACH`, `Wire`, `Cheque`, `Card`, `Cash`) and cheque clearing status (`Issued / Pending Clearing` vs. `Cleared on Bank Row #...`).
- **Guardrail:** If only a manual voucher or screenshot exists (no `BankTransaction` linked), status reads `"Payment evidence recorded — awaiting bank statement confirmation"`, **not** `"Confirmed / Settled"`.

---

### BT-06 — `BankContinuityBanner`
- **Purpose:** Surface `BR-11` balance-continuity breaks and duplicate-row warnings during CSV/OFX/PDF import and transaction inspection.
- **Props:** `continuityBreaks[]` (`{ rowNumber, expectedBalance, actualBalance, difference, currency }`), `duplicateRowsSkippedCount`, `unsupportedCurrencyRowsCount`.
- **Behavior:**
  - Highlights exact row numbers where `Row[i-1].Balance + Credit - Debit !== Row[i].Balance` (e.g., *"Row #18 balance break of ₹12,500.00 — check for missing or misparsed statement lines"*).
  - Never silently inserts synthetic balancing rows. Routes broken batches to `Needs Review` / `PAY-07`.

---

### BT-07 — `BankCsvColumnMapper`
- **Purpose:** Enable zero-code import of any bank's CSV/OFX export by mapping columns once and saving a reusable bank-format template per organization.
- **Required Mapping Slots:** `Transaction Date` *(required)*, `Value Date` *(optional)*, `Narration / Description` *(required)*, `Reference / UTR / Cheque #` *(optional)*, `Amount Mode` (`Separate Debit & Credit columns` OR `Single Signed Amount` OR `Amount + Dr/Cr Indicator column`), `Currency` *(defaults to Org Base Currency if absent)*, `Running Balance` *(optional — enables `BR-11` continuity check)*, `Date Format` (`DD/MM/YYYY`, `MM/DD/YYYY`, `YYYY-MM-DD`).
- **Live Preview:** Displays the first 5 parsed rows showing interpreted `Debit/Credit` direction and exact decimals *before* confirming import.

---

### BT-08 — `PaymentReversalHistoryList`
- **Purpose:** Provide an immutable audit log of all allocations, reversals, and linked refund payments so users can trace how a payment's remaining balance changed over time.
- **Columns:** `Event Timestamp`, `Event Kind` (`Applied to Invoice`, `Allocation Reversed`, `Payment Refunded / Reversed`), `Target Ref` (`INV-301` or `PAY-215`), `Amount & Currency`, `Actor`, `Mandatory Reason`, and `Reference to Original Allocation` (when reversed).

---

## 4. Accessibility & Precision Rules

- **Numeric Alignment & Screen Readers:** All amounts use `tabular-nums`, right alignment in tables, explicit sign/direction text (`Debit`, `Credit`, `Applied`, `Reversed`), and never truncate currency codes or decimals.
- **Keyboard & Non-Color Cues:** All 6 payment states, balance breaks, and unallocated warnings pair text labels and icons with semantic colors; keyboard users can tab through allocations and inspect source narration tokens without hover-only tooltips.

---

## 5. Related Documents

- [PayMatch Design Overview](./paymatch-design.md)
- [Payment Allocation Workspace](./payment-allocation-workspace.md)
- [Financial Data Components](./financial-data-components.md)
- [Status Colour Map](./status-colour-map.md)
- [Financial Data Model](../architecture/financial-data-model.md)
