# InvoiceTruth Procurement Comparison Components

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-024 - PurchaseVerify Procurement Interface  
**Status:** Proposed component specification; finance/procurement policy and API contracts remain authoritative  
**Date:** 2026-12-01  

---

## 1. Purpose and Precision Guardrails

These shared components power **PurchaseVerify** across Purchase Order Detail, Purchase Invoice Comparison, Approval Review, and conditional Quotation Review. They build directly on [Financial Data Components](./financial-data-components.md) (especially §3 Amount breakdowns, §4 Tax breakdowns, §6 Quantity comparison, and §7 Reconciliation status axes) and [Status Colour Map](./status-colour-map.md).

Mandatory design guardrails:
1. **Six Explicit Comparison Dimensions:** Line-item and header comparisons must surface **Ordered Quantity**, **Invoiced Quantity**, **Unit Price**, **Tax**, **Discounts**, and **Total Amount** as distinct, auditable values — never collapsed into one opaque "match/mismatch" indicator.
2. **Exact Decimals & Explicit Units/Currency:** All quantities use exact decimal precision with explicit `UOM` (`pcs`, `kg`, `boxes`); incompatible UOMs block automated numeric comparison and show `"UOM Mismatch — Review"`. V1 enforces single-currency comparison (`PO currency == Invoice currency`); cross-currency comparison is rejected without silent FX conversion.
3. **Source vs. Normalized Separation:** Supplier-printed numbers (`source`) and system-recalculated totals (`normalized`) are always distinguishable. Arithmetic errors on an invoice are flagged explicitly rather than silently overwritten.
4. **Partial & Amendment Transparency:** Partial deliveries/invoices show cumulative progress (`to-date + current vs. ordered`), and PO revisions show *which* PO version (`Rev 1` vs. `Rev 2`) an invoice was compared against.
5. **Server-Side Financial Masking (`BR-13`):** Components omit Unit Price, Discounts, Tax, and Totals completely when rendered in price-masked roles (`Receiver` / blind-receiving views).

---

## 2. Component Inventory

| Component ID | Component Name | Primary Purpose | Where Used |
|---|---|---|---|
| **PC-01** | `ProcurementComparisonTable` | Side-by-side line-item table comparing Ordered Qty, Received/Accepted Qty, Invoiced Qty, Unit Price, Discount, Tax, and Line Total | `PUR-04`, Invoice Comparison |
| **PC-02** | `VariancePill` | Non-color-only variance indicator showing exact signed delta (`+₹20.00/unit`, `+5 pcs`) and policy tolerance status | `PC-01`, `PC-03`, Lists |
| **PC-03** | `HeaderTotalsComparisonCard` | Summary comparison of Subtotal, Discounts, Tax Components, Adjustments, and Grand Total (`PO` vs. `Invoice` vs. `Calculated`) | Invoice Comparison, Approval |
| **PC-04** | `TaxComponentComparisonGrid` | Line/header tax comparison (`Rate %`, `Taxable Base`, `Tax Amount`, `Inclusive/Exclusive` treatment) | Invoice Comparison |
| **PC-05** | `DiscountComparisonRow` | Explicit breakdown of line-level vs. header trade/early-pay discounts & allowances (`PO` vs. `Invoice`) | `PC-01`, `PC-03` |
| **PC-06** | `PartialFulfillmentProgressBar` | Visual + tabular progress for multi-delivery / multi-invoice POs (`Ordered` / `Delivered` / `Accepted` / `Invoiced` / `Remaining`) | `PUR-02`, `PUR-04`, History |
| **PC-07** | `PoAmendmentDiffViewer` | Revision-to-revision comparison (`Rev N-1` vs. `Rev N`) highlighting added/removed lines, qty/price edits, and actor/reason | `PUR-04` Edit & History |
| **PC-08** | `QuotationToPoComparisonStrip` | *(Conditional — when Quotations enabled)* Compares supplier quote rates, validity, and terms against drafted/issued PO | Quotation Review, PO Creation |
| **PC-09** | `ProcurementEvidenceChainRail` | Horizontal/vertical relationship rail (`Quote? → PO (Rev) → Delivery/GRN(s) → Invoice(s) → Credit/Debit Notes`) | `PUR-01`, `PUR-04`, Comparison |

---

## 3. Detailed Component Specifications

### PC-01 — `ProcurementComparisonTable`
- **Purpose:** Core line-by-line inspection grid allowing users to pinpoint *exactly which line item and which field* caused an inconsistency.
- **Props:** `poRevision`, `lines[]` (`{ lineNo, itemCode?, descriptionPo, descriptionInv, uomPo, uomInv, orderedQty, previouslyInvoicedQty, currentInvoicedQty, deliveredQty?, acceptedQty?, unitPricePo, unitPriceInv, discountPo, discountInv, taxRatePo, taxRateInv, taxAmountPo, taxAmountInv, lineTotalPo, lineTotalInv, varianceFlags[], toleranceRule }`), `currencyCode`, `maskPrices`, `onSelectLine`, `onProposeDiscrepancy`.
- **Columns (Desktop ≥ 1200px):**
  1. `Line # & Item` (PO description + matched Invoice line description; flags unmapped extra invoice lines such as *"Packing Charges"*).
  2. `Ordered Qty` (`PO` exact qty + `UOM`, plus `(Remaining: X)` if partial).
  3. `Received / GRN Qty` *(if 3-way enabled)* (`Delivered` vs. `Accepted` + link to `DeliveryRecord`/`GoodsReceipt`).
  4. `Invoiced Qty` (`Current Invoice` + `Prior Invoices` if split billing + `UOM`).
  5. `Unit Price` (`PO Rate` stacked above `Inv Rate` + `PC-02 VariancePill`).
  6. `Discount` (`PO Discount` vs. `Inv Discount`, e.g., `5% / -₹500` vs. `0%`).
  7. `Tax` (`PO Tax Rate & Amt` vs. `Inv Tax Rate & Amt`).
  8. `Line Total` (`PO Line Total` vs. `Inv Line Total` + net signed delta).
  9. `State & Action` (`Matched`, `Within Tolerance`, `Variance Detected`, `Unmatched Line`).
- **Inconsistency Highlighting Rules:**
  - Never use red/green alone. Every inconsistent cell renders a subtle warning/blocking border, bold tabular delta text, and a named badge (`Price +₹20/unit`, `Qty +10 pcs`, `Tax 18% vs 12%`, `Extra Line — Not on PO`).
  - **UOM Mismatch:** If `uomPo !== uomInv` without an explicit approved conversion factor, disable numeric delta calculation and display `"UOM Mismatch: Box vs. Pcs — Manual Review"`.
- **Responsive (`≤ 768px`):** Each line converts into an expandable comparison card with labeled rows (`Ordered Qty`, `Invoiced Qty`, `Unit Price`, `Discount`, `Tax`, `Total`) showing `PO` vs. `Invoice` side-by-side values and delta.

---

### PC-02 — `VariancePill`
- **Purpose:** Communicate exact discrepancy magnitude and whether it falls inside or outside the organization's configured policy tolerance.
- **Props:** `basisLabel` (e.g., `"Invoice − PO"`), `deltaValue`, `unitOrCurrency`, `percentDelta?`, `tolerancePolicy` (`{ allowedDelta, policyVersion }`), `status` (`within_tolerance` | `exceeds_tolerance` | `zero_tolerance_violation`).
- **Behavior:**
  - Displays signed value explicitly (e.g., `+₹2,000.00 (+4.0%)` or `+10 units`).
  - Quantity overbilling (`Invoiced > Ordered` or `Invoiced > Accepted`) always shows `zero_tolerance_violation` (`BR-04`) regardless of small monetary value.
  - Clicking/focusing reveals the exact tolerance rule (`"Org Policy v2: Price tolerance ±1.0% or ±₹50; actual +4.0% exceeds limit"`).

---

### PC-03 — `HeaderTotalsComparisonCard`
- **Purpose:** Reconcile document-level totals and expose hidden surcharges or invoice arithmetic errors (`F-007`, `DSC-04`).
- **Rows:**
  1. `Line Items Subtotal (Before Discount)` — `PO` | `Invoice (Printed)` | `Invoice (Recalculated from Lines)` | `Delta`
  2. `Total Discounts` (`PC-05`) — `PO` | `Invoice` | `Delta`
  3. `Taxable Subtotal` — `PO` | `Invoice` | `Delta`
  4. `Total Tax` (`PC-04`) — `PO` | `Invoice (Printed)` | `Invoice (Calculated)` | `Delta`
  5. `Freight / Packing / Non-PO Charges` — `PO` | `Invoice` | `Delta` *(highlights unapproved extras)*
  6. `Grand Total` — `PO` | `Invoice (Printed)` | `Net Variance`
- **Arithmetic Error Guard:** Whenever `Invoice (Printed) !== Invoice (Recalculated from Lines)`, display an explicit `Arithmetic Mismatch` callout separating OCR misread risk (`"Verify extraction"`) from supplier math error (`"Flag discrepancy"`).

---

### PC-04 — `TaxComponentComparisonGrid`
- **Purpose:** Compare tax breakdowns cleanly across GST (`CGST/SGST/IGST`), VAT, or Sales Tax components (`InvoiceTaxComponent`).
- **Props:** `expectedComponents[]`, `invoiceComponents[]`, `currencyCode`, `jurisdiction`, `policyVersion`.
- **Checks Surfaced:**
  - Rate mismatch (`12%` expected on PO vs. `18%` billed on Invoice).
  - Taxable base mismatch (e.g., tax applied before vs. after discount).
  - Treatment mismatch (`Tax Inclusive` vs. `Tax Exclusive`).
  - Unmapped/unknown tax code (`"Needs review"` — never silently defaulted to `0%`).

---

### PC-05 — `DiscountComparisonRow`
- **Purpose:** Ensure line-item trade discounts, volume rebates, and header allowances are compared symmetrically between PO and Invoice.
- **Data Shown:** `Discount Basis` (`%` or fixed amount), `Scope` (`Line #2` vs. `Header`), `PO Agreed Discount`, `Invoice Applied Discount`, `Payable Effect` (always explicit signed reduction, e.g., `-₹1,500.00`), and `Variance`.
- **Edge Case:** If PO specified a `5%` trade discount (`-₹2,500`) and Invoice omitted it (`₹0.00`), highlights `Missing Agreed Discount (+₹2,500 overcharge)`.

---

### PC-06 — `PartialFulfillmentProgressBar`
- **Purpose:** Prevent premature PO closure or false overbilling alarms during partial deliveries and split invoicing (`P00-002` §5, `BR-08`).
- **Props:** `orderedTotalQty`, `uom` *(or `"Mixed UOMs — view per line"`)*, `deliveredQty`, `acceptedGrnQty`, `invoicedToDateQty`, `orderedAmount`, `invoicedAmount`, `currencyCode`, `linkedDeliveries[]`, `linkedInvoices[]`.
- **Visual & Textual Output:**
  - Segmented multi-metric summary (not a single misleading progress bar):
    - `Delivered / Accepted:` `120 / 200 units (60%)` — `80 units remaining`
    - `Invoiced to Date:` `120 / 200 units (60%)` across `2 invoices (INV-301, INV-315)` — `₹1,68,000 / ₹2,80,000`
  - If an order has mixed UOMs across lines (e.g., Line 1 in `kg`, Line 2 in `boxes`), suppresses composite unit total and shows `Line-level fulfillment` + monetary fulfillment ratio only.

---

### PC-07 — `PoAmendmentDiffViewer`
- **Purpose:** Inspect changes between Purchase Order versions (`Rev 1 → Rev 2`) so users know whether an invoice discrepancy is a supplier overcharge or an outdated PO reference (`P00-002` §8.2 `PO-445` vs. `PO-445A`).
- **Props:** `baseRevision`, `targetRevision`, `changedBy`, `changedAt`, `amendmentReason`, `headerDiffs[]`, `lineDiffs[]` (`added` | `removed` | `modified` | `unchanged`).
- **Presentation:**
  - Displays strike-through old value → new value with explicit text markers (`[Added]`, `[Removed]`, `[Changed: Qty 100 → 120]`, `[Changed: Price ₹500 → ₹520]`).
  - Links directly from any invoice comparison that references a superseded PO revision (*"Invoice references PO-445 Rev 1; PO-445 Rev 2 is current — [Compare against Rev 2]"*).

---

### PC-08 — `QuotationToPoComparisonStrip` *(Conditional)*
- **Purpose:** When supplier quotation workflows are enabled for the tenant, compare the accepted/submitted Supplier Quotation against the drafted or issued PO.
- **Props:** `quotationRef`, `quotationDate`, `validUntil`, `status` (`valid` | `expired` | `superseded`), `quoteLines[]`, `poLines[]`, `currencyCode`.
- **Checks Surfaced:**
  - **Expired Quote Warning:** PO created after `validUntil` date.
  - **Rate / Discount Drift:** Quote unit price or discount differs from PO line.
  - **Minimum Order Qty (MOQ) / Terms Change:** Quote payment terms (`Advance 50%`) vs. PO (`Net 30`).
- **Gating:** Rendered only when quotation intake/records exist and the feature is enabled; never fabricated as empty mock rows.

---

### PC-09 — `ProcurementEvidenceChainRail`
- **Purpose:** Interactive linear evidence map showing every linked object around a purchase without losing the current page context.
- **Nodes:** `[Quotation (optional)] → [PO (Rev #)] → [Delivery Challan(s) / GRN(s)] → [Purchase Invoice(s)] → [Credit/Debit Notes] → [Payment / Bank Link]`.
- **Rules:**
  - Each node shows count, key ID, and distinct status label (`Verified`, `Partial`, `Missing Evidence`, `Discrepant`).
  - Clicking a node either switches tabs within the workspace or navigates with `?returnTo=` breadcrumb preservation.
  - Includes explicit legend: *"Linked evidence shows recorded relationships; settlement requires authoritative bank/payment evidence."*

---

## 4. Accessibility & Interaction Standards

- **Keyboard & Screen Readers:** All comparison tables use `<th scope="col">` and `<th scope="row">`; variance cells expose full accessible text (`"Unit Price: PO ₹500.00, Invoice ₹520.00, variance plus ₹20.00, exceeds tolerance"`).
- **Filter & Focus Stability:** Filtering comparison lines (`Show All`, `Variances Only`, `Unmatched Lines`) preserves scroll position and announces updated count via `aria-live="polite"`.
- **Responsive Design:** Desktop uses full 9-column comparison table; tablet (`481–1199px`) prioritizes Item, Ordered/Invoiced Qty, Unit Price, Tax/Discount summary, Total, and Variance with expandable row detail; mobile (`≤ 480px`) uses stacked line cards with clear `PO` vs. `Invoice` labeled pairs.

---

## 5. Related Documents

- [PurchaseVerify Design Overview](./purchaseverify-design.md)
- [Purchase Order Workspace](./purchase-order-workspace.md)
- [Financial Data Components](./financial-data-components.md)
- [Status Colour Map](./status-colour-map.md)
- [Financial Data Model](../architecture/financial-data-model.md)
