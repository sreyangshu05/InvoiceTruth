# InvoiceTruth Payment Allocation Workspace

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-026 - PayMatch Payment Reconciliation Interface  
**Status:** Proposed screen specification; financial model and API contracts remain authoritative  
**Date:** 2026-12-01  
**Release Scope:** **V1 Active** (AP Payment Allocation; AR/O2C allocation gated to V1.5)  

---

## 1. Domain Contracts & Mathematical Precision

This workspace implements [Financial Data Components](./financial-data-components.md) §5 and [Financial Data Model](../architecture/financial-data-model.md) §4:

- **Backend Endpoints:**
  - `POST /organizations/{organizationId}/payments/{paymentId}/allocations` (`CreateAllocationRequest` + `Idempotency-Key`)
  - `POST /organizations/{organizationId}/payments/{paymentId}/allocation-reversals` (`ReverseAllocationRequest`)
- **Authoritative Balance Formulas (Exact Decimal, Single Currency in V1):**
  - `net_amount_due = invoice_gross + increase_adjustments - decrease_adjustments` *(e.g., Credit Notes, TDS/Withholding, Early-Pay Discounts)*
  - `invoice_outstanding = max(net_amount_due - sum(valid allocations), 0)`
  - `unapplied_payment_credit = payment_amount - net_valid_allocations - refunds_on_unapplied_credit`
- **Hard Rules:**
  1. **No Over-Allocation:** `sum(proposed allocations) <= remaining_allocatable_payment`, and per-invoice `proposed_allocation <= invoice_outstanding` (unless policy explicitly creates an unapplied supplier-credit event).
  2. **No Cross-Currency Allocation in V1:** Payment currency and eligible Invoice currency must match identically; currency-mismatched invoices are disabled with explanation.
  3. **Append-Only Reversals:** Mistakes are corrected via `allocation-reversals` (`allocation_kind = 'reverse'` referencing the original `PaymentAllocation.id`), never by editing or deleting posted rows.
  4. **Authoritative Revalidation:** Browser totals are advisory previews; server recomputes balances transactionally with row locking (`Idempotency-Key` prevents double submission).

---

## 2. Screen Inventory (Allocation & Unallocated Flows)

| Screen ID | Screen Name | Route / Placement | Primary Roles | Focus |
|---|---|---|---|---|
| **PAY-05** | **Invoice Allocation** | `/t/:tenantSlug/payments/:paymentId/allocate` | `Bookkeeper`, `Finance Mgr`, `Accountant/CA`, `Owner` | Core allocation workspace + reversal modal/drawer |
| **PAY-05P** | **Partial Payment Allocation** | Mode within `PAY-05` (split/installment & TDS/discount context) | Same | Applying partial amount; tracking remaining invoice & payment balances |
| **PAY-05M** | **Multiple Invoice Allocation** | Mode within `PAY-05` (1 lump-sum payment → N open invoices) | Same | Combination suggestions + multi-row exact decimal allocation |
| **PAY-06** | **Unallocated Payment Queue** | `/t/:tenantSlug/payments/unallocated` *(or `/payments?allocation=unallocated`)* | Same | Action queue of advances & partially allocated payments (`unapplied > 0`) |

---

## 3. Detailed Screen Specifications

### 3.1 PAY-05 — Invoice Allocation (`/t/:tenantSlug/payments/:paymentId/allocate`)

- **Objective:** Enable authorized finance users to apply a recorded or bank-confirmed `Payment` to one or more eligible invoices for the resolved counterparty (`BusinessPartnerRole`), or reverse a prior allocation cleanly.
- **Wireframe Layout:**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders] > Payments > PAY-209 > Allocate to Invoices                |
| Payment PAY-209 | Ref: NEFT-20261128 | Method: NEFT | Counterparty: Sharma & Sons|
| Tx Date: 2026-11-28 | Value Date: 2026-11-28 | State: [Confirmed] [Partial Alloc]|
+----------------------------------------------------------------------------------+
| PAYMENT ALLOCATION SUMMARY (BT-04 — Currency: INR)                               |
| Payment Total: ₹1,50,000.00 | Already Allocated: ₹50,000.00 | Remaining: ₹1,00,000|
| Draft Allocation Total: ₹1,00,000.00 -> Preview Remaining Unallocated: ₹0.00     |
+----------------------------------------------------------------------------------+
| [Suggestion Banner] 2 open invoices sum to exactly ₹1,00,000.00  [Auto-Fill]     |
+----------------------------------------------------------------------------------+
| ELIGIBLE OPEN INVOICES (Counterparty: Sharma & Sons • Currency: INR)             |
| [x] INV-301 | Date: 18 Nov | Net Due: ₹60,000 | Paid: ₹0   | Open: ₹60,000       |
|             | Alloc Input: [ 60,000.00 ] INR  [Fill Full]  | Post-Alloc: ₹0.00   |
| [x] INV-305 | Date: 22 Nov | Net Due: ₹55,000 | Paid: ₹15k | Open: ₹40,000       |
|             | Alloc Input: [ 40,000.00 ] INR  [Fill Full]  | Post-Alloc: ₹0.00   |
| [ ] INV-312 | Date: 26 Nov | Net Due: ₹25,000 | Paid: ₹0   | Open: ₹25,000       |
+----------------------------------------------------------------------------------+
| EXISTING ALLOCATIONS & REVERSALS (BT-08):                                        |
| - 2026-11-28: Applied ₹50,000.00 to INV-290 by Meera Joshi  [Reverse Allocation] |
+----------------------------------------------------------------------------------+
| [Cancel]                              [Save Draft] [Confirm Allocation (₹1,00,000)]|
+----------------------------------------------------------------------------------+
```

- **Key Contextual Elements:**
  - **Source Payment & Settlement Strip (`BT-02` + `BT-05`):** Displays Transaction Reference (`NEFT/UTR`), Transaction Date, Value Date, Payment Method, Counterparty, Currency, and Settlement Evidence link (`Bank Row #42` or `Uploaded Receipt`) right beside the candidate invoices.
  - **Invoice Eligibility & Readiness Warning:** If an eligible invoice has an unresolved `Critical Duplicate` or `Pending Discrepancy`, display an inline warning pill (`"[!] Price Variance Open — Review before finalizing"`). Do not hide the discrepancy!
  - **Reversal Flow (`[Reverse Allocation]`):** Opens focused confirmation dialog (`400px–560px`) naming the exact target (`INV-290`), original allocation ID, maximum reversible net amount, mandatory reversal reason, and `Idempotency-Key`. Creates a new `allocation_kind = 'reverse'` event (`BT-08`), restoring `₹50,000.00` to both `invoice_outstanding` and `unapplied_payment_credit`.

---

### 3.2 PAY-05P — Partial Payment Allocation

- **Objective:** Make partial settlements (installments, advance drawdowns, and TDS/early-pay discount shortfalls) completely unambiguous so neither the payment nor the invoice appears "broken."
- **Two Partial Scenarios Handled Explicitly:**
  1. **Partial Invoice Settlement (`Allocated < Invoice Net Due`):**
     - Example: Invoice `INV-400` has `Net Due: ₹1,00,000.00`; Payment `PAY-220` allocates `₹60,000.00`.
     - **Immediate Clarity:** Invoice row shows `Post-Allocation Balance: ₹40,000.00 Remaining (Partially Settled / Partially Allocated)` — never marked `"Paid"`.
  2. **Partial Payment Consumption (`Allocated < Payment Total`):**
     - Example: Advance Payment `PAY-205` of `₹2,00,000.00` allocates `₹60,000.00` to `INV-401`.
     - **Immediate Clarity:** Payment header transitions to **`Payment partially allocated`** (`BT-01`) with `₹1,40,000.00 Remaining Unallocated Credit` kept in `PAY-06` for future invoices.
  3. **Legitimate Shortfall Context (TDS / Withholding / Early-Pay Discount):**
     - If an invoice is `₹1,00,000.00` gross and bank debit is `₹98,000.00` (e.g., `2% TDS ₹2,000`), user sees:
       - `Gross: ₹1,00,000.00` | `Approved Adjustments (TDS 2%): -₹2,000.00` | `Net Due: ₹98,000.00` → Allocating `₹98,000.00` settles `Net Due` to `₹0.00` cleanly!
       - If no TDS/discount `InvoiceAdjustment` has been recorded yet, shows inline prompt: *"₹2,000.00 remaining after ₹98,000 allocation — [Leave ₹2,000 Open as Partial] or [Record TDS/Discount Adjustment]"* (subject to `financial.adjust` permission & policy).

---

### 3.3 PAY-05M — Multiple Invoice Allocation (1 Payment → N Invoices)

- **Objective:** Allocate a single lump-sum transfer (e.g., `₹3,50,000.00` settling 3–10 bills) accurately with zero manual spreadsheet math.
- **Interaction & Assistive Features:**
  - **Combination-Sum Hint:** When unallocated payment amount matches an exact sum of 2–5 open invoices for that counterparty (or matches invoice numbers hinted in `BT-03` narration tokens), surfaces a non-intrusive banner: *"Suggested split: 3 invoices total exactly ₹3,50,000.00 — [Preview Split]"*. User must explicitly confirm before submitting.
  - **Keyboard-First Multi-Row Entry:** Tabbing across checked rows allows typing exact decimal amounts; `[Distribute Oldest First (FIFO)]` helper fills open invoices chronologically up to `remaining_allocatable_payment` as an editable draft.
  - **Real-Time Validation Guards:**
    - If `sum(row inputs) > remaining_allocatable_payment`, disable submit button and display inline summary error: *"Total proposed (₹3,60,000.00) exceeds remaining payment (₹3,50,000.00) by ₹10,000.00."*
    - Negative or zero row values rejected inline.
- **Atomic Submission & Stale-Conflict Recovery:**
  - Sends one atomic `POST /payments/{paymentId}/allocations` batch request with `Idempotency-Key`.
  - **Stale Balance Conflict (`409`/`412`):** If another bookkeeper partially allocated one of those invoices concurrently, server aborts atomically, refreshes authoritative invoice balances, highlights changed rows, and asks user to review and resubmit.

---

### 3.4 PAY-06 — Unallocated Payment Queue (`/t/:tenantSlug/payments/unallocated`)

- **Objective:** Ensure advance payments, on-account supplier credits, and partially allocated payments (`unapplied_payment_credit > 0`) are never forgotten.
- **Table / Card Columns:**
  - Payment Ref & UTR (`PAY-205` / `NEFT-9910`)
  - Counterparty (or `Unresolved Counterparty` if imported from bank without entity match!)
  - Tx Date / Value Date & Payment Method
  - **Payment State (`BT-01`):** `Recorded payment` / `Payment confirmed` + `Unallocated` or `Payment partially allocated`
  - **Total Amount**, **Already Allocated**, and **Remaining Unallocated Amount** (exact decimal + currency)
  - **Candidate Open Invoices Count:** e.g., `"3 open invoices for Sharma & Sons"`
  - **Age Since Payment Date:** `"18 days unallocated"`
  - **Primary Action:** `[Allocate Now]` (opens `PAY-05`), `[Resolve Counterparty]` (if entity unlinked), or `[Log Refund]` (if supplier refunded unused advance).
- **Filters:** Counterparty, State (`Confirmed by Bank` vs. `Recorded Only`), Age (`>7d`, `>30d`), Method, Currency.

---

## 4. Acceptance Criteria Verification (Allocation Workspace)

1. **Zero Ambiguity on Amounts:** Every allocation view shows exact-decimal **Payment Total**, **Allocated Amount**, **Reversed Amount**, **Remaining Unallocated Payment Credit**, and per-invoice **Net Due / Remaining Outstanding Balance**.
2. **All Three Allocation Modes Supported:** Standard 1:1 (`PAY-05`), Partial Payment with TDS/adjustment clarity (`PAY-05P`), and Multiple Invoice 1:N Splits (`PAY-05M`), backed by atomic server validation and `Idempotency-Key`.
3. **Unallocated Visibility & Auditability:** `PAY-06` surfaces every unapplied advance or partial remainder, and `BT-08` preserves an append-only ledger of all `apply` and `reverse` allocation events.
