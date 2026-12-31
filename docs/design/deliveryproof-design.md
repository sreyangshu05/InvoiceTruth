# InvoiceTruth DeliveryProof Verification Interface

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-025 - DeliveryProof Verification Interface  
**Status:** Proposed module and screen specification; domain/RBAC policies remain authoritative  
**Date:** 2026-12-01  
**Release Scope:** **V1 Active** (Deliveries module)  

---

## 1. Module Purpose & Epistemic Principles

**DeliveryProof** is InvoiceTruth's delivery evidence and goods-receipt verification workspace (`/t/:tenantSlug/deliveries*`). It bridges the "first-mile gap" (`P00-006` §5.1) where delivery challans, packing slips, and crate photos arrive at warehouses or retail counters via mobile cameras and paper slips while invoices and POs sit in accounting offices.

Core principles enforced across every DeliveryProof screen:
1. **Photographs ≠ Physical Proof:** A photo of a signed challan or shipment proves **that a document/image was uploaded at a recorded time by an identified actor** (`EvidenceProvenanceBadgeStrip`). It **never** proves physical completeness or authenticity on its own.
2. **Evidence Coverage Clarity (Acceptance Criteria):** Every quantity screen visually distinguishes **Evidenced & Receipted** quantities from **Evidence-Only (Uninspected)**, **Receipt-Without-Document**, and **Unresolved Gaps** across all five dimensions: **Ordered**, **Invoiced**, **Received**, **Returned**, and **Remaining**.
3. **Blind-Receiving Isolation (`BR-13`):** `Receiver` (`ROLE-07`) views never receive unit prices, invoice monetary totals, or bank data from the API. Invoice quantities (where exposed for count matching) omit all currency/rate columns.

```text
Deliveries (/t/:tenantSlug/deliveries)
├── Overview / Assigned Queue              -> [DEL-00: Delivery Overview & DEL-01: Delivery List]
├── /capture                               -> [DEL-02: Delivery Evidence Upload (Mobile/Desktop)]
└── /:deliveryId                           -> [DEL-03: Delivery Detail]
    ├── ?tab=comparison                    -> [DEL-03Q: 5-Quantity Comparison Inspector]
    ├── ?tab=preview                       -> [DEL-03P: Delivery Document Preview]
    ├── /receipts/new                      -> [DEL-04G: Goods Receipt Entry (goods-receipt-workspace.md)]
    ├── ?tab=partial                       -> [DEL-05: Partial Delivery Ledger (goods-receipt-workspace.md)]
    ├── /returns/new                       -> [DEL-06: Returned Goods (goods-receipt-workspace.md)]
    └── ?tab=discrepancy / /exceptions/:id -> [DEL-07: Delivery Discrepancy Investigation]
```

---

## 2. Screen Specifications

### 2.1 DEL-00 — Delivery Overview & DEL-01 — Delivery List (`/t/:tenantSlug/deliveries`)

- **Objective:** Give warehouse receivers a fast, distraction-free task queue (`Assigned`, `Capture Evidence`), while giving procurement and finance operators an immediate overview of missing delivery proof, uninspected uploads, partial deliveries, and quantity discrepancies.
- **Role-Aware Overview & List Layout:**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders] > Deliveries               [+ Upload Delivery Evidence]    |
+----------------------------------------------------------------------------------+
| SUMMARY STRIP (Capability-Scoped, As of 2026-12-01 13:50 IST)                    |
| Assigned Captures: 3 | Evidence Pending GRN: 4 | Missing Proof (Invoiced): 2     |
| Quantity Discrepancies: 2 | Partial POs Open: 5                                  |
+----------------------------------------------------------------------------------+
| Filter Tabs: [Assigned to Me] [Needs Receipt/Review] [Missing Proof] [All]       |
| [Search delivery ref, PO#, supplier, challan#...] [Branch v] [Status v]          |
+----------------------------------------------------------------------------------+
| Delivery | PO Ref  | Supplier     | Source & Time       | Evidence | Receipt | Qty Gap |
|----------+---------+--------------+---------------------+----------+---------+---------|
| DEL-104  | PO-445  | Sharma & Sons| Mobile Cam (11:15)  | Uploaded | Pending | 120 unv |
| DEL-101  | PO-445  | Sharma & Sons| Email PDF (15 Nov)  | Verified | Accepted| 0 gap   |
| (No Del) | PO-510  | CleanCo      | Invoice INV-412 only| MISSING  | None    | 20 unres|
+----------------------------------------------------------------------------------+
* Invoiced amounts/totals omitted for Receiver; only safe delivery/PO references shown.
```

- **Key States:**
  - *Assigned Queue Empty (Receiver):* Safe instructions + `[+ Capture Unassigned Delivery]` (if allowed) or supervisor contact path — never leaks company finance queues.
  - *Missing Delivery Proof Row:* Surfaces invoices (`INV-412`) that demand 3-way verification under org policy (`FR-ORG-02`) but have **zero** linked `DeliveryRecord` or `DeliveryEvidence`, providing a 1-click `[Upload Evidence]` action.
- **Responsive (`≤ 480px`):** Mobile-first action bar places `[Capture Delivery Photo]` prominently at top (`≥ 44px`), followed by clean card list showing `PO Ref`, `Supplier`, `Evidence Status`, `Receipt Status`, and `Unresolved Qty`.

---

### 2.2 DEL-02 — Delivery Evidence Upload (`/t/:tenantSlug/deliveries/capture`)

- **Objective:** Enable warehouse/store staff (`Receiver`) or office staff to submit delivery challans, packing slips, crate photos, or courier PODs in `≤ 3 taps` (`NFR-USB-01`) with reliable provenance metadata and low-bandwidth draft recovery.
- **Capture Workflow (`T-Capture`):**
  1. **Target Association (Optional / Pre-filled):** Select an assigned open PO (`PO-445 — Sharma & Sons`) or choose `"No PO / Unlinked Delivery"` (pre-tags branch/warehouse).
  2. **Camera / File Input:** Native mobile camera trigger (`capture="environment"`) + gallery/PDF picker (`JPEG`, `PNG`, `HEIC`, `PDF` up to `25 MB`). Supports multi-page capture (e.g., Page 1: signed challan, Page 2: crate condition).
  3. **Receiver-Safe Observation Fields:**
     - Evidence Type (`Delivery Challan`, `Packing Slip`, `Courier POD`, `Crate / Condition Photo`)
     - Challan / Waybill # *(optional if OCR will extract)*
     - Delivery Date/Time *(defaults to now; client capture timestamp stored alongside server receipt timestamp)*
     - Quick Condition Flag (`Intact`, `Short Delivery Suspected`, `Visible Damage`) + short note
  4. **Review & Submit:** Preview photo (`Rotate` / `Retake`), submit (`Idempotency-Key`, `SHA-256` computed).
- **Honest Success State:**
  - Displays: **"Delivery evidence uploaded (`DEL-104`, `SHA-256: a81f…`). Note: Uploading a photo records documentary evidence only — [Record Goods Receipt Count] or return to queue."**
  - Never says *"Delivery verified"* upon upload alone.
- **Failure & Offline Recovery:** Transient upload failure keeps the captured photo and metadata in safe local browser draft with `[Retry Upload]` and never duplicates submitted evidence on retry.

---

### 2.3 DEL-03 — Delivery Detail & DEL-03P — Document Preview (`/t/:tenantSlug/deliveries/:deliveryId`)

- **Objective:** Provide an end-to-end inspection record separating uploaded evidence files (`DeliveryEvidence`), reported quantities (`DeliveryItem`), accepted counts (`GoodsReceipt`), returns (`ReturnRecord`), and quantity comparison against PO/Invoice.
- **Wireframe Layout (`T-Record`):**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders] > Deliveries > DEL-104 (against PO-445 Rev 2)              |
| Supplier: Sharma & Sons Pvt. Ltd. | Branch: Bhiwandi | Challan #: CH-8841        |
+----------------------------------------------------------------------------------+
| EVIDENCE PROVENANCE (DE-02):                                                     |
| Source: Mobile Camera | Captured: 11:12 IST | Server Ingested: 11:15 IST         |
| Uploader: Ramesh K. | File: challan_20nov.jpg (v1, SHA-256: a81f…)               |
| [i] Documentary evidence only — confirms upload, not physical completeness.      |
+----------------------------------------------------------------------------------+
| VERIFICATION STATUS AXES (DE-03):                                                |
| Evidence: [OCR Extracted] | Receipt: [Pending Count] | Qty Match: [Uncompared]   |
| Manual Review: [Pending Review]                                                  |
+----------------------------------------------------------------------------------+
| Tabs: [Comparison (DE-01)] [Document Preview (DE-04)] [Receipts] [Returns] [Log] |
+----------------------------------------------------------------------------------+
| INVESTIGATION ACTIONS (DE-06):                                                   |
| [Record Goods Receipt] [Log Return] [Upload Photo] [Mark Reviewed] [Flag Discrep]|
+----------------------------------------------------------------------------------+
```

- **DEL-03P — Delivery Document Preview (`?tab=preview`):**
  - Renders `DE-04` `DeliveryDocumentViewerPanel` in split view: immutable challan/POD image or PDF on left (rotate/zoom/page controls) + extracted fields & provenance metadata (`Evidence Source`, `Captured Timestamp`, `Server Timestamp`, `Uploader`, `SHA-256`, `OCR Confidence`) on right.
  - Authorized users (`extraction.correct`) can fix misread challan numbers/quantities into `Extraction v2` (`BR-01`) without modifying the original image.
  - Quarantined/infected files block preview cleanly (`FR-DOC-02`).

---

### 2.4 DEL-03Q — Quantity Comparison (`?tab=comparison`)

- **Objective:** Visual and exact-decimal reconciliation across **Ordered**, **Invoiced**, **Received (Delivered & Accepted)**, **Returned**, and **Remaining / Unresolved** quantities — making evidence gaps unmistakable (`Acceptance Criteria`).
- **Layout (`DE-01` `DeliveryQuantityComparisonMatrix`):**

```text
Item: Widget A (UOM: pcs) — PO-445 (Rev 2)
+------------------+------------------+--------------------+------------------+-------------------+
| ORDERED (PO)     | INVOICED (Bills) | RECEIVED           | RETURNED         | REMAINING / GAP   |
|                  |                  | Deliv: 120 pcs     |                  | Open PO:  85 pcs  |
| 200 pcs          | 120 pcs          | Accept: 115 pcs    | 5 pcs (Damaged)  | Unresolved: 5 pcs |
|                  | (INV-301)        | (GRN-110)          | (RET-04)         | [Billed > Accept] |
+------------------+------------------+--------------------+------------------+-------------------+
Evidence Coverage: [████████████▓▓░░] 115 pcs Evidenced+Receipted | 5 Returned | 5 Unresolved Gap
Status: [!] 5 pcs billed on INV-301 were returned/damaged — Credit Note needed or dispute.
```

- **Key Clarity Guarantees:**
  - **Every column cites its exact source document ID and timestamp** (`PO-445`, `INV-301`, `DEL-104`, `GRN-110`, `RET-04`).
  - **Separates "Remaining Open on PO" from "Unresolved Verification Gap":**
    - *Remaining Open on PO (`85 pcs`)* = Expected future shipments on a partial PO (`Pending Delivery`).
    - *Unresolved Verification Gap (`5 pcs`)* = Quantity where Invoice/PO claims disagree with accepted receipt, OR where an invoice exists with **no delivery evidence** (`No Challan + No GRN`).
  - **Receiver Masking:** For `Receiver`, `Invoiced (Bills)` and monetary values are omitted; `Receiver` sees `Ordered`, `Delivered`, `Accepted`, `Returned`, and `Remaining Open to Deliver`.

---

### 2.5 DEL-07 — Delivery Discrepancy (`?tab=discrepancy` & `/t/:tenantSlug/exceptions/:exceptionId`)

- **Objective:** Manage manual review and formal investigation when delivery evidence or physical receipt disagrees with PO or Invoice records (`EXC-06`, `DSC-02`, `DSC-05`).
- **Discrepancy Categories Handled:**
  1. **Missing Delivery Evidence (`DSC-05`):** Invoice received under 3-way policy with no linked `DeliveryRecord` or `GoodsReceipt`.
  2. **Quantity Shortfall / Overbilling (`DSC-02`):** `Invoiced Qty > Accepted Receipt Qty` (`BR-04`).
  3. **Uninspected Evidence Warning:** Challan photo uploaded >48h ago, but `GoodsReceipt` count still missing.
  4. **Damaged / Returned Without Credit Note:** `ReturnRecord` logged (`5 pcs`), supplier invoice still bills full `120 pcs`.
  5. **Over-Delivery:** `Delivered/Accepted Qty > Ordered Qty`.
  6. **UOM Conflict:** Incompatible units (`Box` vs. `Pcs`) across PO, Challan, and Invoice.
- **Manual Review & Investigation Actions (`DE-06`):**
  - **Assign Owner:** Route to `Warehouse Receiver` (to count/upload photo), `Procurement` (to contact supplier), or `Bookkeeper` (to match credit note).
  - **Request Missing Evidence:** Sends structured internal task notification or drafts zero-login supplier query email (`UN-14`).
  - **Append Investigation Notes & Counter-Evidence:** Chronological `Investigation` timeline (`POST .../discrepancies/{id}/investigations`).
  - **Resolution Proposal (`POST .../discrepancies/{id}/resolution-proposals`):**
    - `Link Late Delivery / GRN` (resolves `Missing Evidence` once count recorded)
    - `Link Credit Note / Invoice Adjustment` (resolves `Returned Goods` gap)
    - `Accept / Waive Missing Documentary Proof` (requires authorized approver + mandatory reason + SoD check; logs explicitly that payment proceeded *without* full delivery proof — never falsely marks goods as physically verified).

---

## 3. Screen-to-Requirement & Role Matrix

| Screen ID | Screen Name | Covered Requirements (`P00-012`) | `Receiver` | `Procurement` | `Bookkeeper / Fin Mgr / Owner` | `Auditor` (Scoped) |
|---|---|---|---|---|---|---|
| **DEL-00/01** | Delivery Overview & List | `FR-DLV-01`, `FR-DLV-05` | Assigned, price-masked | Full scope, price-masked if no fin.read | Full | Read-only shared |
| **DEL-02** | Delivery Evidence Upload | `FR-DOC-01`, `FR-DLV-01` | Capture-only / Assigned | Upload | Upload | — |
| **DEL-03** | Delivery Detail | `FR-DLV-01`, `FR-PRC-04` | Price-masked | Full delivery + PO qty | Full | Read-only shared |
| **DEL-03P** | Document Preview | `FR-DOC-05`, `FR-DOC-06` | Preview safe docs | Preview + OCR fix (if granted) | Preview + OCR fix | Read-only shared |
| **DEL-03Q** | Quantity Comparison | `FR-DLV-05`, `FR-PRC-05` | Ordered/Deliv/Accept/Return (no Invoice totals) | Full qty comparison | Full qty + invoice link | Read-only shared |
| **DEL-04G** | Goods Receipt Entry | `FR-PRC-04` | Record receipt (if granted) | Record / Review | Record / Review | — |
| **DEL-05** | Partial Delivery | `FR-DLV-03` | Qty-only progress | Full cumulative ledger | Full | Read-only shared |
| **DEL-06** | Returned Goods | `FR-DLV-04` | Log return + photo (no credit $) | Log return + follow up | Log return + link Credit Note | Read-only shared |
| **DEL-07** | Delivery Discrepancy | `FR-INT-03`, `FR-INT-06` | Submit requested photo/note only | Investigate qty/supplier | Investigate + Waive/Approve (SoD) | Read-only log |

---

## 4. Acceptance Criteria Verification (DeliveryProof)

1. **All 10 Screens Specified:** Delivery Overview (`DEL-00`), Delivery List (`DEL-01`), Delivery Detail (`DEL-03`), Goods Receipt Entry (`DEL-04G`), Delivery Evidence Upload (`DEL-02`), Delivery Document Preview (`DEL-03P`), Quantity Comparison (`DEL-03Q`), Partial Delivery (`DEL-05`), Returned Goods (`DEL-06`), and Delivery Discrepancy (`DEL-07`).
2. **All 5 Quantities Visually Compared:** `Ordered`, `Invoiced`, `Received` (Reported Delivered + Inspected Accepted), `Returned`, and `Remaining / Unresolved` with segmented coverage bars and explicit UOM validation.
3. **Provenance & Honesty Enforced:** Every evidence item displays **Evidence Source**, **Captured & Server Timestamps**, `SHA-256`, **4 separate verification axes**, and explicit copy stating a photograph alone does not prove physical completeness or authenticity.
4. **Clear Resolution Status:** Users see at a glance which quantities are backed by both documentary evidence and human receipt vs. which remain unresolved (`Pending Receipt`, `Missing Evidence`, `Returned — Credit Pending`, or `Disputed`).
