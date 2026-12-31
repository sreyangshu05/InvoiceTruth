# InvoiceTruth PurchaseVerify Procurement Interface

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-024 - PurchaseVerify Procurement Interface  
**Status:** Proposed module and screen specification; product/API contracts remain authoritative  
**Date:** 2026-12-01  
**Release Scope:** **V1 Active** (Quotation review conditional on feature enablement)  

---

## 1. Module Overview & Information Architecture

**PurchaseVerify** is InvoiceTruth's procurement verification workspace under `/t/:tenantSlug/purchasing*`, `/purchase-orders*`, and `/invoices*`. Its central job is to let procurement officers, bookkeepers, finance managers, accountants, and owners answer: *"Does the supplier's invoice match our Purchase Order (including partial purchases and amendments) and verified delivery records?"*

```text
Purchasing (/t/:tenantSlug/purchasing)  [PUR-01: Purchase Overview]
├── Suppliers (/t/:tenantSlug/suppliers*)               -> [supplier-management.md]
├── Purchase Orders (/t/:tenantSlug/purchase-orders*)   -> [purchase-order-workspace.md]
│   ├── /new                                            -> [PUR-02A: PO Creation]
│   └── /:purchaseOrderId[/edit | ?tab=history|approval]-> [PUR-04, PUR-04E, PUR-05, PUR-06]
├── Purchase Invoices (/t/:tenantSlug/invoices*)        -> [PUR-03: Invoice List]
│   └── /:invoiceId[?view=compare]                      -> [PUR-04 / PUR-04C: Invoice Comparison]
└── Quotations (Conditional — if supported/enabled)     -> [PUR-07: Supplier Quotation Review]
```

**Organizational & Evidence Guardrails:**
- **No State Conflation:** `Matched` ≠ `Verified` ≠ `Approved` ≠ `Settled` (`status-colour-map.md`). PurchaseVerify verifies PO-to-Invoice-to-Delivery alignment and surfaces payment readiness; it never executes payments.
- **Role & Field Masking (`BR-13`):** `Procurement` sees quantities, POs, supplier terms, and line-item pricing within procurement scope; `Receiver` is excluded from Purchasing prices/invoices/totals; `Financial Totals` and `Payment Readiness` respect `financial.read`.
- **Source Provenance:** Every compared invoice or PO preserves a 1-click link back to its immutable `Document` / `DocumentVersion` in the Document Viewer without mutating supplier-printed source values.

---

## 2. Screen Specifications

### 2.1 PUR-01 — Purchase Overview (`/t/:tenantSlug/purchasing`)

- **Objective:** Shallow `T-ModuleLanding` entry point surfacing actionable purchasing queues, open PO commitments, invoice-to-PO inconsistencies, and quick intake actions without duplicating full reporting dashboards.
- **Wireframe Layout:**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders Pvt Ltd] > Purchasing     [Upload Invoice] [Import/New PO]  |
+----------------------------------------------------------------------------------+
| SUMMARY METRICS (As of 2026-12-01 13:45 IST • Authoritative)*                    |
| Open / Partial POs: 14 | Unmatched Invoices: 5 | Price/Qty Variances: 3 | Pend: 2|
+----------------------------------------------------------------------------------+
| NEEDS ATTENTION (Top Purchasing Inconsistencies)                                 |
| - INV-301 vs PO-445 (Rev 2): Unit price +₹20/unit (+₹2,360 incl tax)  [Compare]  |
| - INV-412 vs PO-510: Extra line "Packing ₹500" + qty +10 pcs          [Compare]  |
| - PO-488 (Rev 2): Amendment pending Finance Manager approval          [Review]   |
+----------------------------------------------------------------------------------+
| QUICK ACCESS CARDS                                                               |
| [Suppliers (42)]    [Purchase Orders (38)]    [Purchase Invoices (64)]           |
| [Quotation Review (Conditional — shown only if enabled)]                         |
+----------------------------------------------------------------------------------+
* Monetary figures & invoice totals omitted server-side if role lacks financial.read.
```

- **States:** Loading skeletons per card/list; Empty onboarding state (`"No purchase orders or supplier invoices yet"` with `[+ Add supplier]`, `[Import/New PO]`, `[Upload invoice]`); Capability-filtered cards (cards/links for unauthorized or disabled features like Quotations are omitted).
- **Responsive:** 4-column metric strip (`≥1440px`) → 2×2 grid (`481–1199px`) → stacked labeled cards (`≤480px`).

---

### 2.2 PUR-03 — Purchase Invoice List (`/t/:tenantSlug/invoices`)

- **Objective:** Searchable, filterable directory of normalized `PurchaseInvoice` records (Invoices, Credit Notes, Debit Notes) showing PO linkage, comparison status, adjustments, and net amount due.
- **Columns:** Invoice # & Kind (`Invoice`, `Credit Note`, `Debit Note`), Supplier (`SUP-02` link), Linked PO Ref + Revision (`PO-445 Rev 2` or `Non-PO`), Invoice Date / Due Date, Gross Amount & Net Due (`*`, exact decimal + currency), Match & Comparison Status (`3-Way Verified`, `Price/Qty Variance`, `Tax Mismatch`, `Missing Delivery`, `Unmatched`), Approval/Settlement Badges, Action (`[Compare]` / `[Open]`).
- **Filters:** Kind, Comparison State (`Has Variance`, `Unmatched`, `Verified`), Non-PO Only, Supplier, Date Range, Business Entity.

---

### 2.3 PUR-04C — Purchase Invoice Comparison (`/t/:tenantSlug/invoices/:invoiceId?view=compare`)

- **Objective:** Dedicated high-clarity comparison workspace enabling users to inspect **Ordered Quantity, Invoiced Quantity, Unit Price, Tax, Discounts, and Total Amount** side-by-side across PO (including partial fulfillments and amendments), Delivery/GRN evidence, and Supplier Invoice — and immediately pinpoint inconsistencies.
- **Wireframe Layout:**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders] > Purchasing > Invoices > INV-301 > Comparison             |
| INV-301 vs. PO-445 (Rev 2)                  [View Source PDF] [Flag Discrepancy] |
| Supplier: Sharma & Sons Pvt. Ltd. | Match Policy: 3-Way | Currency: INR (₹)      |
+----------------------------------------------------------------------------------+
| EVIDENCE RAIL (PC-09): [PO-445 Rev 2] -> [GRN-110: 60 pcs] -> [INV-301: 60 pcs]  |
| [i] Partial PO: 60 of 200 ordered pcs billed here (80 pcs prior; 60 pcs open)    |
| [!] PO Revision Note: Invoice cites PO-445; PO was amended to Rev 2 [View Diff]  |
+----------------------------------------------------------------------------------+
| LINE-BY-LINE COMPARISON (PC-01)   Filter: [All (3)] [Variances Only (2)] [Extras]|
| Line | Item          | Ordered | Deliv/GRN| Invoiced | Unit Price| Disc  | Tax   | Total     |
|------+---------------+---------+----------+----------+-----------+-------+-------+-----------|
| 1    | Widget A      | 200 pcs | 60 pcs   | 60 pcs   | PO: ₹500  | PO:5% | PO:18%| PO:₹28,500|
|      |               | (60 rem)| GRN-110  | (Partial)| Inv:₹520  | Inv:0%| Inv:18%| Inv:₹31,200|
|      |               |         | [OK]     | [OK]     | [+₹20/u!] | [-5%!]| [OK]  | [+₹2,700!]|
|------+---------------+---------+----------+----------+-----------+-------+-------+-----------|
| 2    | Packing Fee   | —       | —        | 1 lot    | PO: —     | —     | PO: — | PO: —     |
|      | [Extra Line!] |         |          |          | Inv: ₹500 |       | 18%   | Inv: ₹590 |
+----------------------------------------------------------------------------------+
| HEADER TOTALS COMPARISON (PC-03)                 | TAX BREAKDOWN (PC-04)         |
| PO Proportional (60u): ₹33,630                   | CGST 9%: Exp ₹2,808 vs ₹2,979 |
| Invoice (Printed):     ₹37,406  [+₹3,776 Var!]   | SGST 9%: Exp ₹2,808 vs ₹2,979 |
| Invoice (Calculated):  ₹37,406  [Arithmetic OK]  | Base mismatch due to line/disc|
+----------------------------------------------------------------------------------+
| ACTIONS: [Confirm Match*] [Create Discrepancy / Query Supplier] [Correct OCR]    |
+----------------------------------------------------------------------------------+
```

- **Detailed Comparison Rules:**
  1. **Ordered Quantity vs. Invoiced Quantity (`PC-01` + `PC-06`):**
     - For **1:1 POs**, compares `PO Ordered Qty` directly against `Invoice Qty` (plus `Accepted GRN Qty` in 3-way mode).
     - For **Partial Purchases**, shows `Ordered Total (200)`, `Previously Invoiced (80)`, `Current Invoice (60)`, and `Remaining Unbilled (60)`. Only flags overbilling when `Previously Invoiced + Current Invoice > Ordered Qty` (or `Current > Accepted GRN Qty` under 3-way rules).
     - **UOM Mismatch:** Blocks numeric delta if units conflict (`box` vs. `pcs`) without an approved conversion factor.
  2. **Unit Price:** Displays PO unit rate vs. Invoice unit rate with signed `VariancePill` (`PC-02`) and policy tolerance status (`Within ±1%` vs. `Exceeds Tolerance`).
  3. **Discounts (`PC-05`):** Compares line-level and header discounts separately (`PO 5% trade discount` vs. `Invoice 0%`), flagging missed discounts explicitly.
  4. **Tax (`PC-04`):** Compares component-by-component (`CGST/SGST/IGST` or `VAT/Sales Tax`) across `Rate %`, `Taxable Base`, `Inclusive/Exclusive` treatment, and `Tax Amount`.
  5. **Total Amount (`PC-03`):** Shows **PO Expected Total** (full or proportional to partial qty), **Invoice Printed Total**, and **Invoice Recalculated Total** — separating supplier arithmetic errors from price/discount variances.
  6. **PO Amendment Context (`PC-07`):** If the PO has multiple revisions (`Rev 1`, `Rev 2`), defaults to the active approved revision, clearly notifies if the invoice references an older revision number (`PO-445` vs. `PO-445 Rev 2`), and lets the user toggle `Compare against Rev 1` vs. `Compare against Rev 2` without altering data.
  7. **Side-by-Side Source Document Drawer:** Clicking `[View Source PDF]` opens the immutable `Document` in a 55/45 desktop split (or tabbed mobile view) with bounding-box highlights so the user can tell immediately whether a variance is an **OCR extraction error** (`→ Correct OCR` creating `Extraction v2`) or a **real supplier overcharge** (`→ Create Discrepancy / Resolution Proposal`).
- **Actions & Guardrails:**
  - `[Confirm Clean Match]` is enabled only when no unresolved `zero_tolerance` or `exceeds_tolerance` discrepancies remain (or after an authorized policy waiver).
  - `[Create Discrepancy / Query Supplier]` routes directly into `EXC-02` / `POST .../discrepancies/{id}/resolution-proposals` with pre-populated variance breakdown.
  - `[Apply Credit/Debit Adjustment]` links an existing `Credit Note` / `Debit Note` (`InvoiceAdjustment`) without overwriting original invoice amounts.

---

### 2.4 PUR-07 — Supplier Quotation Review *(Conditional — If Supported)*

- **Availability Guardrail:** Supplier Quotation Review is rendered **only** if quotation management is enabled by product policy and backend contracts (`Quotation` / `Document.document_type = quotation`). When unsupported, quotation menu items, tabs, and actions remain hidden and no placeholder mock data is shown.
- **When Supported — Screen Purpose & Placement:** Accessible from `PUR-01` (`Quotations`) or from a linked `PurchaseOrder` (`PC-08` `QuotationToPoComparisonStrip`) at `/t/:tenantSlug/quotations/:quotationId`.
- **Content & Comparison Checks:**
  1. **Quotation Metadata:** Quote #, Supplier (`SUP-02`), Issue Date, **Validity Expiry Date** (`Valid` vs. `Expired` badge), Quoted Currency, Payment/Delivery Terms, Source PDF Preview (`BP-09`).
  2. **Quote-to-PO Comparison (`PC-08`):** Compares Quoted Qty/MOQ, Quoted Unit Price, Quoted Discount, Quoted Tax, and Total against the drafted/issued Purchase Order, highlighting rate creep, expired-quote usage, or changed payment terms.
  3. **Multi-Quote Side-by-Side (Optional):** Compare up to 3 supplier quotations for the same requisition/item list on unit price, discount, tax, delivery lead time, and total landed cost.
  4. **Primary Action:** `[Draft PO from Approved Quote]` (pre-fills `PUR-02A` with quote reference link; never auto-issues a PO without user review/approval).

---

## 3. Complete Screen-to-Requirement & Role Coverage

| Screen ID | Screen Name | Covered Requirements (`P00-012`) | Primary Roles | Key Masking / Safety Rule |
|---|---|---|---|---|
| **PUR-01** | Purchase Overview | `FR-PRC-01..05`, `FR-GOV-05` | Owner, Finance, Bookkeeper, CA, Procurement | Monetary counts omitted if `financial.read` absent; Quotations hidden if disabled |
| **PUR-02** | PO List / Import | `FR-PRC-02` | Procurement, Bookkeeper, Finance, Owner | Total column masked if no price permission |
| **PUR-02A** | PO Creation | `FR-PRC-02`, `FR-DOC-04` | Procurement, Bookkeeper, Finance, Owner | Requires ≥1 valid line item with UOM; duplicate PO# guard |
| **PUR-03** | Purchase Invoice List | `FR-PRC-03` | Owner, Finance, Bookkeeper, CA | Requires `financial.read` |
| **PUR-04** | PO Detail | `FR-PRC-02`, `FR-DLV-03/05` | Procurement, Bookkeeper, Finance, Owner | Cumulative partial delivery/invoice progress (`BR-08`) |
| **PUR-04E** | PO Edit & Amendment | `FR-PRC-02` | Procurement, Finance, Owner | Active PO edits create `Rev N+1` + diff + re-approval; `If-Match` check |
| **PUR-04C** | Purchase Invoice Comparison | `FR-PRC-05`, `FR-DLV-05`, `FR-INT-03` | Bookkeeper, Procurement, Finance, Owner, CA | 6-dimension diff; arithmetic check; OCR-vs-discrepancy distinction |
| **PUR-05** | Purchase Approval | `FR-GOV-01` | Finance, Owner, Eligible Procurement Lead | Enforces SoD (`BR-07`) & `Idempotency-Key` |
| **PUR-06** | Purchase History | `FR-GOV-02` | All `PUR` roles + time-bound Auditor | Append-only revisions & `AuditEvent` timeline |
| **PUR-07** | Supplier Quotation Review | `P00-001` §6 *(Conditional)* | Procurement, Finance, Owner | Rendered **only** when Quotation feature/API is enabled |

---

## 4. Acceptance Criteria Verification (PurchaseVerify)

1. **All 9 Requested Screens Designed:** Purchase Overview (`PUR-01`), PO List (`PUR-02`), PO Creation (`PUR-02A`), PO Detail (`PUR-04`), PO Editing & Amendments (`PUR-04E`), Purchase Invoice Comparison (`PUR-04C`), Conditional Supplier Quotation Review (`PUR-07`), Purchase Approval (`PUR-05`), and Purchase History (`PUR-06`).
2. **All 6 Comparison Dimensions Explicit:** Ordered quantity, Invoiced quantity (plus Delivered/Accepted GRN qty), Unit price, Tax components/rates, Discounts (line & header), and Total amount (PO vs. Invoice Printed vs. Recalculated) are compared side-by-side with exact decimals, UOM checks, and non-color-only variance indicators.
3. **Partial Purchases & Amendments Supported End-to-End:** Partial deliveries/invoices track cumulative progress without premature closure or false overbilling errors, while PO amendments preserve immutable prior revisions, show revision diffs, warn on superseded PO refs, and trigger re-approval when thresholds are exceeded.
4. **Clear Inconsistency Identification:** Every mismatch (price variance, quantity overbill, missing agreed discount, tax rate/base mismatch, unapproved extra charges, arithmetic error, UOM mismatch, expired quote) surfaces an explicit signed variance, tolerance policy basis, and direct path to either OCR correction or discrepancy investigation.
