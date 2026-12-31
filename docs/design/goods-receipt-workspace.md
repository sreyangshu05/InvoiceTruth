# InvoiceTruth Goods Receipt, Partial Delivery & Returns Workspace

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-025 - DeliveryProof Verification Interface  
**Status:** Proposed screen specification; backend domain ownership and RBAC remain authoritative  
**Date:** 2026-12-01  
**Release Scope:** **V1 Active** (Delivery & Goods Receipt)  

---

## 1. Domain Model & Integrity Rules

Per [Entity Relationship Model](../architecture/entity-relationship-model.md) §4 and [API Endpoint Catalogue](../architecture/api-endpoint-catalogue.md) §4:

- **`DeliveryRecord` ≠ `GoodsReceipt` ≠ `ReturnRecord`:**
  - `DeliveryRecord` (`POST .../deliveries`) captures the external shipment/challan observation and uploaded `DeliveryEvidence`.
  - `GoodsReceipt` (`POST .../deliveries/{deliveryId}/goods-receipts`) captures the internal warehouse/store **accepted quantity** (`GoodsReceiptItem`) after physical counting/inspection.
  - `ReturnRecord` (`POST .../deliveries/{deliveryId}/returns`) records rejected, damaged, or returned items as a new immutable event — it **never** alters prior delivered or accepted quantities.
- **Blind-Receiving Privacy (`BR-13`):** When operated by a `Receiver` (`ROLE-07`), API DTOs and screens **strictly omit** unit prices, supplier rates, discounts, invoice totals, and bank balances.
- **No Unfounded Physical Claims:** Recording a `GoodsReceipt` attributes the count to a specific human actor (`accepted_by`, `timestamp`); uploading a photograph alone never generates or marks a `GoodsReceipt` as verified.

---

## 2. Screen Inventory (Goods Receipt & Partial/Return Flows)

| Screen ID | Screen Name | Candidate Route / Placement | Primary Roles | Backend Command |
|---|---|---|---|---|
| **DEL-04G** | **Goods Receipt Entry** | `/t/:tenantSlug/deliveries/:deliveryId/receipts/new` *(or contextual step from `DEL-03`)* | `Receiver` (if granted `delivery.manage`), `Procurement`, `Bookkeeper`, `Finance` | `POST /deliveries/{deliveryId}/goods-receipts` |
| **DEL-05** | **Partial Delivery Workspace** | `/t/:tenantSlug/deliveries/:deliveryId?tab=partial` *(and PO partial view)* | `Procurement`, `Bookkeeper`, `Finance`, `Owner`, `Receiver` (masked) | `GET /deliveries`, `GET /purchase-orders/{id}` |
| **DEL-06** | **Returned Goods Entry & History** | `/t/:tenantSlug/deliveries/:deliveryId/returns/new` & `?tab=returns` | `Receiver`, `Procurement`, `Bookkeeper`, `Finance` | `POST /deliveries/{deliveryId}/returns` |

---

## 3. Detailed Screen Specifications

### 3.1 DEL-04G — Goods Receipt Entry (`/t/:tenantSlug/deliveries/:deliveryId/receipts/new`)

- **Objective:** Enable warehouse/store staff or procurement operators to record exact accepted quantities against a delivery event (and linked PO lines where available) while inspecting uploaded challan evidence side-by-side.
- **Wireframe Layout (Desktop Split / Mobile Stepwise):**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders] > Deliveries > DEL-104 > Record Goods Receipt              |
| Linked PO: PO-445 (Rev 2) | Supplier: Sharma & Sons | Branch: Bhiwandi Warehouse |
| [i] Blind Receiving Active: Pricing & invoice totals hidden for your role.       |
+----------------------------------------------------------------------------------+
| LEFT: SOURCE CHALLAN (DE-04)        | RIGHT: RECEIPT COUNT ENTRY                 |
| [challan_20nov.jpg] (Rotate/Zoom)   | Receipt Date: [2026-12-01]                 |
| Uploaded: 2026-12-01 11:15 IST      | Inspected By: Ramesh (Current User)        |
| Channel: Mobile Camera              |--------------------------------------------|
| [!] Photo is documentary evidence   | Line 1: Widget A (UOM: pcs)                |
|     only — verify physical count.   |   Ordered: 200 | Prior Accepted: 0         |
|                                     |   Challan Stated: 120 | Remaining Open: 200|
|                                     |   Accepted Qty*: [ 115 ] pcs               |
|                                     |   Damaged/Short Note: [5 boxes crushed]    |
|                                     |   [ ] Log 5 pcs as Returned Goods (DEL-06) |
+-------------------------------------+--------------------------------------------+
| [Cancel]                                          [Save Draft] [Confirm Receipt] |
+----------------------------------------------------------------------------------+
```

- **Key Fields & Validations:**
  - **Receipt Date & Location:** Defaults to today in tenant timezone; branch/warehouse scope validated against user's `BusinessEntity` membership.
  - **Per-Line Inputs:**
    - `Accepted Quantity` (exact decimal `≥ 0`, explicit `UOM` matching `DeliveryItem` / `PurchaseOrderItem`).
    - `Condition / Inspection Note` (required if `Accepted < Challan Stated` or `Accepted < Remaining PO`).
    - Optional checkbox: *"Create Return Record for rejected/damaged difference"* (chains cleanly into `DEL-06` without conflating receipt with return).
  - **Safety Guards:**
    - If `Accepted Qty + Prior Accepted Qty > PO Ordered Qty`, display warning: *"Exceeds PO Ordered Quantity by +X units — confirm over-delivery or verify UOM."*
    - If `UOM` on challan differs from `PO UOM`, block silent subtraction and require explicit UOM confirmation.
    - Idempotent submit (`Idempotency-Key`) prevents duplicate GRNs on flaky warehouse Wi-Fi; transient offline failure retains local draft safely.
- **Responsive (`≤ 768px`):** Two tabs (`[1. Challan Photo]` | `[2. Enter Counts]`) or collapsible photo header above single-column line cards (`≥ 44px` numeric inputs + stepper/keyboard friendly).

---

### 3.2 DEL-05 — Partial Delivery Workspace

- **Objective:** Give Procurement, Bookkeepers, and Owners crystal-clear visibility across split deliveries against Standard or Blanket POs — showing exactly which shipments arrived, which have documentary evidence, which have GRNs, and what remains open.
- **Layout & Components:** Uses `DE-05` `PartialDeliveryTimelineBar` + `DE-01` `DeliveryQuantityComparisonMatrix`.
- **Example Cumulative Ledger View:**

```text
PO-445 (Blanket / Split Shipment) — Ordered: 200 pcs Widget A
-------------------------------------------------------------------------------------
Event      | Date       | Evidence Source & Time      | Deliv | Accept | Return | Gap
-----------+------------+-----------------------------+-------+--------+--------+----
DEL-101    | 2026-11-15 | Mobile Cam (15 Nov 10:12)   | 80    | 80     | 0      | 0
DEL-104    | 2026-11-28 | Email PDF  (28 Nov 16:40)   | 120   | 115    | 5      | 0
-----------+------------+-----------------------------+-------+--------+--------+----
CUMULATIVE |            | 2 Evidenced Deliveries      | 200   | 195    | 5      | 0
-------------------------------------------------------------------------------------
Summary: Ordered 200 | Accepted Net 195 | Returned 5 | Remaining to Deliver: 5 pcs*
         Invoiced to Date: 200 pcs (INV-301: 80, INV-315: 120) -> 5 pcs Overbilled!
```

- **Key Rules:**
  - **Net Accepted vs. Returned Clarity:** Shows `Accepted = 195` and `Returned = 5` explicitly; if supplier invoiced `200`, flags `5 pcs unresolved / awaiting credit note` (`DEL-07`).
  - **Missing-Evidence Shipment:** If a delivery event (`DEL-102`) was logged manually without a challan/POD document, displays `"Receipt recorded — No supporting delivery document uploaded"` with `[Upload Evidence]` CTA.
  - **Short-Close Option (Authorized Roles Only):** Allows `Procurement` / `Owner` to mark remaining `5 pcs` as `Short-Closed (No further delivery expected)` with mandatory reason so the PO doesn't linger open indefinitely (`BR-08`).

---

### 3.3 DEL-06 — Returned Goods Entry & History

- **Objective:** Record rejected, damaged, or post-receipt returned items cleanly, preserving return evidence and surfacing expected supplier credit adjustments.
- **Creation Flow (`POST .../deliveries/{deliveryId}/returns`):**
  1. **Origin Context:** Displays originating `DeliveryRecord`, linked `GoodsReceipt` (if accepted prior to return), and `PO` line items.
  2. **Return Lines:** Select item(s), enter `Returned Quantity` (exact decimal `> 0`, cannot exceed `Delivered Qty` or `Accepted Qty` depending on whether rejected at gate vs. post-receipt), `Return Reason` (`Damaged in Transit`, `Quality Defect`, `Wrong Item`, `Excess Quantity`), and `Return Reference / Debit Advice #`.
  3. **Return Evidence Attachment:** Upload photo of damaged goods or signed return gate-pass (`Document.document_type = return_evidence`), stamped with source channel, timestamp, and `SHA-256`.
  4. **Financial Follow-Up Indicator (`financial.read` roles only):**
     - If supplier already invoiced the full quantity, automatically creates/links an `Awaiting Supplier Credit Note` indicator (`InvoiceAdjustment` pending) so finance never forgets to deduct the returned value before payment (`F-018`).
     - `Receiver` roles see quantity/return confirmation only — zero credit-note currency amounts.
- **Failure & Recovery:** Returning more than delivered/accepted is blocked inline (`422` validation); network failure preserves entered line counts and uploaded photo draft for safe retry.

---

## 4. Acceptance Criteria Verification (Goods Receipt Workspace)

1. `DeliveryRecord` (reported), `GoodsReceipt` (accepted), and `ReturnRecord` (returned) are captured through dedicated flows without mutating prior facts.
2. Partial deliveries accumulate transparently across shipments, distinguishing evidenced vs. un-evidenced quantities and exposing remaining open PO balances.
3. Blind-receiving (`BR-13`) strictly strips unit prices, totals, and credit-note monetary amounts from `Receiver` payloads and UI.
4. Returned goods preserve photo/document timestamps and link cleanly to expected supplier credit adjustments for authorized finance roles.
