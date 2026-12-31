# InvoiceTruth Delivery Evidence Components

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-025 - DeliveryProof Verification Interface  
**Status:** Proposed component specification; domain/RBAC policies remain authoritative  
**Date:** 2026-12-01  

---

## 1. Purpose and Epistemic Guardrails

These shared UI components support **DeliveryProof** across Delivery Overview, Delivery List, Delivery Detail, Goods Receipt Entry, Partial Delivery, Returned Goods, and Delivery Discrepancy Investigation. They conform to [Financial Data Components](./financial-data-components.md) §6–§7, [Status Colour Map](./status-colour-map.md), and the [Entity Relationship Model](../architecture/entity-relationship-model.md).

Mandatory design guardrails:
1. **Photographs Are Documentary Evidence — Not Proof of Physical Reality:** Uploading a delivery challan photo, signed slip, or crate picture records **when** an image was submitted, **who** submitted it, and **which** file bytes exist (`SHA-256`). Components **never** display copy or green `"Physically Verified"` badges claiming a photo proves goods actually arrived in full or are authentic.
2. **Separate Delivery Observation vs. Goods Receipt vs. Returns:** `DeliveryRecord` (reported delivered qty), `GoodsReceipt` (inspected/accepted qty), and `ReturnRecord` (damaged/returned qty) remain distinct facts and never overwrite one another.
3. **Evidence Coverage Clarity (Acceptance Criteria):** Users must immediately distinguish which quantities have supporting documentary evidence + human receipt confirmation vs. which quantities remain **unresolved** (missing evidence, uninspected, disputed, or UOM-mismatched).
4. **Receiver Blind-Receiving Masking (`BR-13`):** Unit prices, discounts, tax rates, invoice totals, and bank balances are omitted server-side from all component DTOs rendered for `Receiver` roles.

---

## 2. Component Inventory

| Component ID | Component Name | Primary Purpose | Where Used |
|---|---|---|---|
| **DE-01** | `DeliveryQuantityComparisonMatrix` | Visual & tabular comparison of **Ordered, Invoiced, Received (Delivered & Accepted), Returned, and Remaining/Unresolved** quantities | `DEL-03`, Quantity Comparison, Partial Delivery |
| **DE-02** | `EvidenceProvenanceBadgeStrip` | Displays **evidence source**, **evidence timestamps**, uploader, file hash, and documentary-only honesty label | `DEL-03`, Document Preview |
| **DE-03** | `VerificationStatusAxisPanel` | Separates 4 distinct states: *Evidence Capture*, *Goods Receipt*, *Quantity Match*, and *Manual Review* | `DEL-00`, `DEL-03`, `DEL-07` |
| **DE-04** | `DeliveryDocumentViewerPanel` | Read-only immutable image/PDF viewer (zoom, rotate, multi-page, quarantine state) paired with count fields | Document Preview, `DEL-03` |
| **DE-05** | `PartialDeliveryTimelineBar` | Cumulative multi-shipment & return progress strip against a PO (`Ordered → Delivered → Accepted → Returned → Remaining`) | Partial Delivery, `DEL-03`, `PUR-04` |
| **DE-06** | `DeliveryInvestigationActionBar` | Manual review & investigation controls (`Record Receipt`, `Log Return`, `Request Evidence`, `Flag Discrepancy`, `Waive w/ Reason`) | `DEL-03`, `DEL-07` |

---

## 3. Detailed Component Specifications

### DE-01 — `DeliveryQuantityComparisonMatrix`
- **Purpose:** Visually expose line-by-line quantity coverage across the entire delivery lifecycle so users know exactly what is verified by evidence, what was returned, and what remains unresolved.
- **Props:** `poRef?`, `lines[]` (`{ lineNo, itemCode?, description, uom, orderedQty?, invoicedQty?, deliveredReportedQty?, acceptedReceiptQty?, returnedQty?, remainingToDeliverQty?, unresolvedGapQty?, evidenceCoverage: 'evidenced_and_receipted' | 'evidence_only_unreceipted' | 'receipt_without_doc' | 'no_evidence' | 'uom_mismatch', linkedEvidenceRefs[], linkedReturnRefs[] }`), `maskPrices` (`boolean`).
- **Visual & Tabular Structure (Per Line Item):**
  - **1. Ordered Qty:** Authoritative PO line quantity + UOM (or `"No PO — Standalone"` if non-PO purchase).
  - **2. Invoiced Qty:** Total billed across linked `PurchaseInvoiceItem` rows (omits prices/totals when `maskPrices === true`, showing qty + UOM only if role permits, or omitted for pure `Receiver`).
  - **3. Received Qty (Two Distinct Sub-Values):**
    - *Reported Delivered (`DeliveryItem`):* Quantity stated on carrier challan/uploaded evidence (`100 pcs`).
    - *Accepted Receipt (`GoodsReceiptItem`):* Quantity physically inspected and accepted (`95 pcs`).
  - **4. Returned Qty (`ReturnRecord`):** Quantity rejected/returned (`5 pcs — Damaged`).
  - **5. Remaining / Unresolved Qty (Two Explicit Badges):**
    - *Remaining Open on PO:* `Ordered − Accepted` (e.g., `20 pcs pending next shipment`).
    - *Unresolved Verification Gap:* Any discrepancy between `Invoiced` vs. `Accepted` or `Invoiced` with **no supporting delivery evidence** (`"20 pcs invoiced without delivery evidence"`).
- **Visual Evidence Coverage Indicator:**
  - Horizontal segmented bar per line showing proportional coverage (`Accepted + Evidenced` [solid verified pattern + check], `Returned` [striped/neutral pattern], `Unresolved / Missing Evidence` [warning pattern + `?`]) — **never relying on color alone**.
- **UOM Guardrail:** If `PO UOM !== Delivery UOM` or `Invoice UOM`, halts numeric subtraction, shows `"UOM Conflict (Box vs. Pcs)"`, and flags the full line as `Unresolved — Manual Review Required`.
- **Responsive (`≤ 768px`):** Stacks each line into a labeled 5-row metric card (`Ordered`, `Invoiced`, `Received [Delivered / Accepted]`, `Returned`, `Remaining & Unresolved`) preserving UOM and evidence links.

---

### DE-02 — `EvidenceProvenanceBadgeStrip`
- **Purpose:** Make the origin, age, and limitations of every piece of delivery evidence unmistakable.
- **Props:** `documentId`, `documentVersionId`, `evidenceRole` (`challan_photo` | `packing_slip` | `courier_pod` | `crate_photo` | `return_slip`), `sourceChannel` (`mobile_camera` | `web_upload` | `email_forward` | `whatsapp_exported_upload`), `capturedAtClient?`, `ingestedAtServerUtc`, `uploadedByActor`, `sha256Short`, `deviceExifNote?`.
- **Required Elements:**
  - **Evidence Source:** Explicit channel pill (`Mobile Camera Capture`, `Email Forward`, `Web Upload`).
  - **Evidence Timestamps:** Both `Uploaded (Server UTC + Tenant Local)` and, when present, `Captured / Document Date`. If client EXIF timestamp is missing or differs >24h from server upload, surface neutral note: *"Captured timestamp unverified; server receipt time recorded."*
  - **Immutable Identity:** Document version (`v1`), short checksum (`SHA-256: a81f…`), and uploader snapshot.
  - **Mandatory Epistemic Notice:** Concise helper text: *"Documentary evidence only — confirms upload of this file, not physical completeness or authenticity."*

---

### DE-03 — `VerificationStatusAxisPanel`
- **Purpose:** Prevent conflating photo upload with physical receipt or reconciliation approval (`status-colour-map.md` §2).
- **Four Separate Status Axes Displayed:**
  1. **Evidence Capture State:** `No Document` | `Evidence Uploaded` | `OCR Extracted` | `Extraction Failed` | `Quarantined`
  2. **Goods Receipt State:** `Pending Inspection` | `Partially Accepted` | `Receipt Recorded` | `Rejected / Returned`
  3. **Quantity Alignment State:** `Uncompared` | `Aligned to PO/Invoice` | `Short Delivery` | `Over-Delivery` | `UOM Conflict`
  4. **Manual Review State:** `Not Reviewed` | `Pending Review` | `Reviewed — Confirmed` | `Disputed / Escalated`
- **Rule:** Never collapse these 4 axes into a single `"Verified"` pill without specifying *what* passed which check.

---

### DE-04 — `DeliveryDocumentViewerPanel`
- **Purpose:** Inspect uploaded delivery challans, handwritten slips, courier PODs, and damage photos alongside extracted/counted quantities.
- **Props:** `documentId`, `sourceUrl` (short-lived signed authorization), `mimeType`, `pageCount`, `currentPage`, `zoom`, `rotation`, `ocrOverlayFields[]`, `securityState` (`ready` | `scanning` | `quarantined` | `denied`), `onDownloadAuthorized`.
- **Behavior:**
  - Supports 90° rotate (critical for sideways phone photos), pinch/button zoom, and multi-page switching.
  - If `securityState === 'quarantined'`, blocks image rendering completely and displays safe recovery action.
  - Source bytes are strictly read-only; corrections to extracted challan numbers/quantities create new attributed versions (`ExtractionResult` / `GoodsReceipt`) without altering the photo.

---

### DE-05 — `PartialDeliveryTimelineBar`
- **Purpose:** Show cumulative delivery progress across multiple shipments against a single PO (or Blanket PO) while keeping each event immutable.
- **Props:** `poRef`, `orderedQty`, `uom`, `deliveries[]` (`{ deliveryId, date, deliveredQty, acceptedQty, returnedQty, evidenceCount, state }`).
- **Behavior:**
  - Lists each shipment chronologically (`DEL-101: +60 pcs accepted`, `DEL-108: +40 pcs accepted, 5 returned`) summing to cumulative totals.
  - Highlights any shipment that lacks an attached challan/POD (`[Missing Evidence]`) even if quantities were entered manually.

---

### DE-06 — `DeliveryInvestigationActionBar`
- **Purpose:** Provide capability-gated, auditable manual review and discrepancy investigation actions.
- **Actions (Strictly Server-Authorized):**
  - `[Record Goods Receipt]` (`delivery.manage` — opens `DEL-04G` Goods Receipt Entry)
  - `[Log Returned / Damaged Goods]` (`delivery.manage` — opens `DEL-06`)
  - `[Upload Additional Evidence]` (`delivery.capture` — adds photo/PDF to `DeliveryEvidence`)
  - `[Mark Manual Review Complete]` (records attributed human verification note + timestamp; never alters source quantities)
  - `[Request Evidence from Supplier / Team]` (triggers tracked investigation prompt without requiring external login)
  - `[Flag Delivery Discrepancy]` (creates/opens `Discrepancy` case `EXC-02` / `DEL-07`)

---

## 4. Accessibility & Responsive Standards

- **Mobile-First Capture & Inspection:** Touch targets `≥ 44px`; camera/gallery controls separated cleanly from destructive cancel actions; offline-safe draft preservation during warehouse dead zones.
- **Non-Color Indicators:** All coverage bars, short-delivery deltas (`-15 pcs`), and unresolved gaps combine text labels, patterns/icons, and ARIA descriptions (`"Line 1 Widget A: 100 ordered, 100 invoiced, 80 received, 5 returned, 25 unresolved gap"`).

---

## 5. Related Documents

- [DeliveryProof Design Overview](./deliveryproof-design.md)
- [Goods Receipt Workspace](./goods-receipt-workspace.md)
- [Financial Data Components](./financial-data-components.md)
- [Status Colour Map](./status-colour-map.md)
- [Entity Relationship Model](../architecture/entity-relationship-model.md)
