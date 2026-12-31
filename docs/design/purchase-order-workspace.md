# InvoiceTruth Purchase Order Workspace

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-024 - PurchaseVerify Procurement Interface  
**Status:** Proposed screen specification; procurement policy and API contracts remain authoritative  
**Date:** 2026-12-01  
**Release Scope:** **V1 Active** (Purchasing module)  

---

## 1. Scope, Lifecycle States & Access Rules

This specification covers the full Purchase Order lifecycle inside **PurchaseVerify**: listing/importing, creation, canonical inspection, editing and versioned amendments, submission/approval, and longitudinal purchase history.

- **PO Lifecycle States (Explicit Commands — No Generic Status Patch):**
  - `Draft` → `Pending Approval` (via `POST .../submissions`) → `Approved / Open` → `Partially Fulfilled` (partial delivery and/or partial invoicing) → `Fulfilled / Closed` (only when `Accepted Delivered == Ordered` and `Net Invoiced == Settled` or explicitly force-closed short with reason) | `Cancelled` | `Superseded` (by newer revision).
- **Partial Purchases & Amendments (`BR-08`, `screen-specifications.md` §4):**
  - Editing a `Draft` PO updates the draft directly (`PATCH .../purchase-orders/{id}` with `If-Match`).
  - Modifying an already `Approved / Open` or `Partially Fulfilled` PO creates an **explicit Versioned Amendment (`Rev 2`, `Rev 3`...)** requiring an amendment reason, preserving `Rev 1` immutably, checking whether linked deliveries/invoices already exceed reduced quantities, and re-triggering approval if policy thresholds are crossed.
  - Closed or cancelled POs cannot be silently edited; users receive an explicit warning and must either clone to a new PO or trigger an authorized reopen/amendment command if policy permits.
- **Role & Field Masking (`BR-13`):**
  - `Procurement`, `Bookkeeper`, `Finance Manager`, `Accountant/CA`, `Owner`: Access scoped by `procurement.manage` / `financial.read`.
  - `Receiver`: Excluded from `PUR-*` routes by default; when blind-receiving against an open PO in `DEL-*`, unit prices, discounts, tax, and monetary totals are omitted server-side.

---

## 2. Screen Inventory (PO Workspace)

| Screen ID | Screen Name | Route / Placement | Template / Components | Primary Capabilities |
|---|---|---|---|---|
| **PUR-02** | **Purchase Order List / Import** | `/t/:tenantSlug/purchase-orders` | `T-List` + `PC-06` | Search, filter by fulfillment/state/blanket, import PDF/CSV, launch creation |
| **PUR-02A** | **Purchase Order Creation** | `/t/:tenantSlug/purchase-orders/new` | `T-Form` + `PC-08` (if quotes) | Create standard or blanket PO manually, via PDF extraction, or CSV batch import |
| **PUR-04** | **Purchase Order Detail** | `/t/:tenantSlug/purchase-orders/:purchaseOrderId` | `T-Record` + `PC-01`, `PC-06`, `PC-09` | Inspect line items, partial fulfillment ledger, evidence chain, linked invoices/deliveries |
| **PUR-04E** | **Purchase Order Editing & Amendment** | `/t/:tenantSlug/purchase-orders/:purchaseOrderId/edit` | `T-Form` + `PC-07` | Edit draft or author versioned amendment (`Rev N+1`) with diff preview & `If-Match` |
| **PUR-05** | **Purchase Approval** | `/t/:tenantSlug/purchase-orders/:purchaseOrderId?tab=approval` & `/t/:tenantSlug/approvals/:approvalId` | `PC-07` + `PC-08` + Approval Gate | Review submission/amendment against budget/quote/SoD rules and approve/reject |
| **PUR-06** | **Purchase History** | `/t/:tenantSlug/purchase-orders/:purchaseOrderId?tab=history` | `PC-07` + Audit Timeline | Inspect revision diffs, cumulative fulfillment events, invoice/payment links, audit trail |

---

## 3. Detailed Screen Specifications

### 3.1 PUR-02 — Purchase Order List (`/t/:tenantSlug/purchase-orders`)

- **Objective:** Give procurement and finance users immediate visibility into open commitments, partial fulfillment progress, unbilled deliveries, and amendment revisions.
- **Wireframe Layout:**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders Pvt Ltd] > Purchasing > Purchase Orders  [Import] [+ New PO]|
+----------------------------------------------------------------------------------+
| [Search PO#, supplier, item...] [State v] [Fulfillment v] [Type: All/Blanket v]  |
+----------------------------------------------------------------------------------+
| PO Ref / Rev | Supplier        | Date       | Fulfillment      | Total*   | State|
|--------------+-----------------+------------+------------------+----------+------|
| PO-445 Rev 2 | Sharma & Sons   | 2026-11-10 | Del: 60% Inv: 60%| ₹1,18,000| Part.|
|  [Blanket]   |                 |            | 120/200 units    |          | [Open|
|--------------+-----------------+------------+------------------+----------+------|
| PO-510 Rev 1 | CleanCo Supplies| 2026-11-18 | Del: 0% Inv: 100%| ₹5,600   | Disc.|
|              |                 |            | [!] Variance     |          | [Open|
+----------------------------------------------------------------------------------+
* Total column omitted server-side if role lacks price/financial visibility.
```

- **Key Columns:** PO Ref + Revision badge (`Rev 2`), `Blanket/Standing` tag (if multi-delivery), Supplier link (`SUP-02`), Order Date & Expected Delivery Date, Partial Fulfillment indicator (`Delivered %` / `Invoiced %`), Currency & Total (`*`), Lifecycle State (`Draft`, `Pending Approval`, `Open`, `Partially Fulfilled`, `Discrepant`, `Closed`, `Cancelled`).
- **Import Flow (`[Import PDF/CSV]`):** Staged drawer/route supporting CSV batch import (template download → column map → duplicate PO# & missing-supplier preview → atomic/row-validated commit) or single PO PDF upload (routes through `DocumentHub` + `OCR` prefill).
- **States:** Loading skeleton; Empty state (`[+ Create first PO]` or `[Import POs]`); Partial-import result summary (`accepted/rejected counts`); Error preserving search/filters.

---

### 3.2 PUR-02A — Purchase Order Creation (`/t/:tenantSlug/purchase-orders/new`)

- **Objective:** Create an authoritative PO baseline (`PurchaseOrder` + `PurchaseOrderItem[]`) with exact quantities, UOMs, agreed prices, discounts, and expected tax rates.
- **Creation Modes:**
  1. **Manual Entry** (default form).
  2. **From Uploaded PO PDF** (pre-fills extracted fields side-by-side with source PDF; user reviews before committing).
  3. **From Approved Supplier Quotation** *(conditional — shown only when Quotation Review is active and supplier has an active non-expired quote; displays `PC-08` drift check)*.
- **Form Sections:**
  1. **Header & Scope:** Supplier Selector (searchable by name, alias, Tax ID; inline `[+ Quick-add Supplier]` if missing), Optional Business Entity/Branch (`BusinessEntity`), PO Reference Number (unique per tenant), Order Type (`Standard` vs. `Blanket / Standing PO`), Match Policy (`2-Way` vs. `3-Way`, defaulted from Industry Preset), Order Date, Expected Delivery Date, Currency (locked to tenant base currency in V1), Payment Terms.
  2. **Line Items (`PurchaseOrderItem[]`):**
     - Line #, Item Code/SKU *(optional)*, Description *(required)*, **Ordered Quantity** *(exact decimal > 0)*, **UOM** *(explicit required selector: `pcs`, `kg`, `box`, `hrs`, etc.)*, **Unit Price** *(exact decimal ≥ 0)*, **Line Discount** (`%` or fixed amount), **Expected Tax Rate / Code** (`CGST+SGST 18%`, `IGST 12%`, `VAT 20%`, etc.), **Line Net / Gross Preview** (advisory browser calculation; server recomputes authoritatively on submit).
     - Validation: Empty line-item list is blocked as invalid/incomplete — never saved as a `₹0.00` valid PO.
  3. **Header Discounts & Charges:** Optional header trade discount, agreed freight/packing allowance (so legitimate shipping charges don't trigger false discrepancies later).
  4. **Summary & Actions:** `[Save as Draft]`, `[Submit for Approval]` (if workflow requires approval) or `[Issue / Mark Open]` (if user has direct issue capability), `[Cancel]`.
- **Duplicate PO# Guard:** Checks `PO Ref` uniqueness per tenant; if duplicate exists, asks whether user meant to open/amend the existing PO rather than silently overwriting.

---

### 3.3 PUR-04 — Purchase Order Detail (`/t/:tenantSlug/purchase-orders/:purchaseOrderId`)

- **Objective:** Provide a complete command center for inspecting a single PO, its cumulative partial deliveries/invoices, linked evidence chain, discrepancies, and amendment revisions.
- **Wireframe Layout:**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders] > Purchasing > Purchase Orders > PO-445 (Rev 2)            |
| PO-445 [Rev 2] [Partially Fulfilled] [3-Way Required]   [Compare Inv] [Amend]    |
| Supplier: Sharma & Sons Pvt. Ltd. (SUP-0042) | Terms: Net 30 | Branch: Mumbai HQ |
+----------------------------------------------------------------------------------+
| EVIDENCE CHAIN (PC-09):                                                          |
| [Quote QT-12 (Opt)] -> [PO-445 Rev 2] -> [2 Deliveries/GRNs] -> [2 Invoices]     |
+----------------------------------------------------------------------------------+
| PARTIAL FULFILLMENT LEDGER (PC-06):                                              |
| Delivered/Accepted: 120 / 200 units (60%) | Remaining Delivery: 80 units         |
| Invoiced-to-Date:   120 / 200 units (60%) | Invoiced Amt: ₹1,41,600 / ₹2,36,000  |
+----------------------------------------------------------------------------------+
| Tabs: [Line Items & Fulfillment] [Linked Invoices (2)] [Deliveries (2)] [History]|
+----------------------------------------------------------------------------------+
| Line | Item          | Ordered | Deliv/GRN | Invoiced | Remaining | Unit Price*  |
|------+---------------+---------+-----------+----------+-----------+--------------|
| 1    | Widget A      | 200 pcs | 120 pcs   | 120 pcs  | 80 pcs    | ₹1,000.00    |
|      |               |         | GRN-110   | INV-301  |           | Disc: 5%     |
|      |               |         | GRN-118   | INV-315  |           | Tax: 18% GST |
+----------------------------------------------------------------------------------+
| HEADER TOTALS*: Subtotal ₹2,00,000 | Discount -₹10,000 | Tax ₹34,200 | ₹2,24,200 |
+----------------------------------------------------------------------------------+
```

- **Key Capabilities on Detail Screen:**
  - **Line-Level Partial Tracking:** Shows exact `Ordered`, `Delivered/GRN`, `Invoiced-to-Date`, and `Remaining` quantities per line item with explicit UOM.
  - **Linked Invoices Tab:** Lists every `PurchaseInvoice` (including partial bills and Credit/Debit notes) referencing this PO, showing which PO revision (`Rev 1` vs. `Rev 2`) each invoice matched against and launching **Purchase Invoice Comparison** directly.
  - **Linked Deliveries Tab:** Lists every `DeliveryRecord` and `GoodsReceipt` linked to this PO with accepted vs. rejected/returned quantities and photo evidence preview links.
  - **Quick Actions (Capability-Gated):** `[Upload / Link Invoice]`, `[Record Delivery Evidence]`, `[Amend PO (Rev 3)]`, `[Submit for Approval]`, `[Close Short / Cancel]` (requires reason + confirmation dialog).

---

### 3.4 PUR-04E — Purchase Order Editing & Versioned Amendments (`/t/:tenantSlug/purchase-orders/:purchaseOrderId/edit`)

- **Objective:** Allow authorized users to correct draft POs or issue auditable revisions (`Rev 2`, `Rev 3`) to active POs when quantities, prices, discounts, or delivery terms change mid-lifecycle.
- **Two Distinct Modes (Never Conflated):**
  1. **Draft Edit (`status == Draft`):** Edits existing draft in place via `PATCH /purchase-orders/{id}` with `If-Match`.
  2. **Versioned Amendment (`status == Approved / Open / Partially Fulfilled`):**
     - Banner explicitly informs user: *"This PO is already active (`Rev 1`). Saving changes will create `Rev 2` while preserving `Rev 1` in Purchase History."*
     - **Impact Safety Guards:**
       - Cannot reduce `Ordered Qty` below `Already Accepted GRN Qty` or `Already Invoiced Qty` without an explicit discrepancy/return acknowledgment.
       - Displays live **Amendment Diff Preview (`PC-07`)** before confirmation (showing old vs. new qty, unit price, discount, tax, and total delta).
       - Requires a **Mandatory Amendment Reason** (e.g., *"Supplier confirmed revised steel rate per email dated Nov 24"*).
       - If the amendment increases total PO value beyond the original approval threshold, automatically transitions `Rev 2` to `Pending Approval` (`PUR-05`) before invoices can auto-match against the new rates.
- **Concurrency Conflict (`412 Precondition Failed`):** Shows `"Another user updated this PO while you were editing"` with side-by-side comparison and safe reload.

---

### 3.5 PUR-05 — Purchase Approval (`/t/:tenantSlug/approvals/:approvalId` & PO Approval Panel)

- **Objective:** Enable Finance Managers, Owners, or authorized Procurement Leads to approve/reject new POs or PO Amendments with full Segregation of Duties (SoD) and variance context.
- **Backend Binding:** Triggered by `POST /purchase-orders/{id}/submissions` and decided via `POST /approval-requests/{approvalId}/decisions` (`Idempotency-Key` + `If-Match` target revision).
- **Information Shown to Approver:**
  - PO Identity, Revision (`Rev 1` or `Rev 2`), Supplier Profile link (`SUP-02`), Business Entity, and Total Committed Value (`Subtotal`, `Discounts`, `Tax`, `Grand Total`).
  - **If Amendment (`Rev 2`):** Inline `PC-07` Diff Viewer showing exact delta (`+₹18,000` due to price/qty changes) and amendment reason.
  - **If Quote Linked:** Inline `PC-08` Quotation comparison showing whether PO prices align with the supplier quote.
  - **Policy & SoD Status:** Shows which approval rule triggered (`"Amount > ₹1,00,000"` or `"PO Amendment > 5%"`), current stage/quorum, and whether the current viewer is eligible (if viewer created/amended the PO and SoD applies, approval button is omitted/blocked with text: *"Segregation of Duties: Preparer cannot approve their own PO"*).
- **Actions:** `[Approve]` (optional comment), `[Reject]` (mandatory reason), `[Request Changes]` (returns to Draft/Revision).

---

### 3.6 PUR-06 — Purchase History (`/t/:tenantSlug/purchase-orders/:purchaseOrderId?tab=history`)

- **Objective:** Provide a complete, chronological, tamper-evident timeline of everything that happened to a purchase order from creation through fulfillment, amendments, comparisons, and settlement evidence.
- **Timeline & Revision Views:**
  1. **Revision Selector & Diff (`PC-07`):** Switch between `Rev 1`, `Rev 2`, `Rev 3` snapshots or compare any two revisions side-by-side.
  2. **Chronological Activity Stream (`AuditEvent`):**
     - PO Created / Imported (`User`, `Timestamp`, `Source CSV/PDF`)
     - Submitted & Approved (`Approver`, `Policy Version`, `Decision`)
     - Amended (`Rev 1 → Rev 2`, `Delta`, `Reason`)
     - Partial Delivery / GRN Recorded (`GRN-110: 60 pcs accepted`, `Receiver`)
     - Return Recorded (`RET-04: 5 pcs damaged`)
     - Purchase Invoice Linked & Compared (`INV-301`, `Price Variance Flagged` / `3-Way Verified`)
     - Credit / Debit Note Applied (`CN-09: -₹5,000`)
     - Payment Allocation / Settlement Evidence Recorded (`PAY-209`, `Bank Row Linked`)
- **Immutability Rule:** History entries are read-only and append-only; links open target records with preserved organizational and PO breadcrumb context.

---

## 4. Acceptance Criteria Verification (PO Workspace)

1. Users can browse, filter, import, create, inspect, edit/amend, approve, and audit POs across single and partial/blanket lifecycles.
2. Partial deliveries and split invoices update cumulative fulfillment progress (`Ordered / Delivered / Accepted / Invoiced / Remaining`) accurately without premature PO closure (`BR-08`).
3. Active PO edits produce versioned amendments (`Rev 2+`) with side-by-side diffs (`PC-07`), mandatory reasons, SoD-checked re-approval, and `If-Match` optimistic locking.
4. Restricted roles never see masked pricing fields, and all links preserve active `Organization` and `BusinessEntity` context.
