# InvoiceTruth Reconciliation Comparison Layout

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-027 - Unified Reconciliation Workspace Design  
**Status:** Proposed comparison specification  
**Date:** 2026-12-01

## 1. Layout goal

Align related source records so a reviewer can see what agrees, what differs, which rule was applied, and where each fact came from. The comparison view is evidence-first and does not calculate authoritative financial outcomes in the browser.

## 2. Evidence relationship map

Place the invoice (or other selected reconciliation anchor) at the center of the relationship group. Connect it to PO/revision, supplier, delivery/receipt sources, payment/bank sources, and discrepancies. When reviewing a non-invoice path, replace the anchor with the selected typed record and preserve the same labeled relationship pattern.

Each node includes:

- Record kind and safe business reference.
- Source/version and relevant source date.
- Relationship outcome and short reason.
- Current record status only when authorized.
- Accessible action to inspect the record or source.

Line labels distinguish **candidate**, **confirmed record relationship**, **accepted receipt**, and **posted allocation**. A candidate connector is not drawn as if it were confirmed. Use alternative glyphs/line styles and labels for exact, partial, probable, unmatched, conflict and review states; do not imply that a decorative diagram is proof.

## 3. Comparison matrix

Use aligned columns for the selected source records. A practical wide-screen layout is:

| Dimension | Invoice | PO / revision | Delivery / receipt | Payment / bank | Result and explanation |
|---|---|---|---|---|---|
| Identity/reference | Supplier, invoice number, PO reference | Supplier, PO number/revision | PO/challan/GRN and party | Payment/UTR/account scope | Entity and record match results; candidates/conflicts |
| Amount | Source and normalized totals | Ordered/approved amount | Optional accepted value only if policy defines it | Payment amount, allocations, remainder | Signed variance, currency, rule/tolerance |
| Quantity | Billed quantity by stable line | Ordered quantity by line/UOM | Delivered, accepted, returned, remaining | Not applicable unless allocation quantity exists | Per-line variance and receipt evidence |
| Tax | Source code/rate/base/amount | PO tax terms where present | Only where receipt evidence carries it | Not implied by payment | Component-level result and tax-policy version |
| Date | Invoice/due dates | PO dates | Source receipt dates | Transaction/posted/value dates | Date semantics, window and result |
| Evidence/review | Source version/page/field | PO revision/source | Receipt records and acceptance | Bank row/payment source | Missing evidence, confidence, discrepancy |

Column availability depends on the selected relationship and permissions. Do not fill non-applicable fields with zero or blank-as-equal; label **Not applicable**, **Not provided**, **Not evaluated**, or **Unavailable** according to the actual data state.

### Comparison row anatomy

Each row presents:

1. Comparison label, such as **Billed quantity vs accepted quantity**.
2. Source values with field names, source record/version and unit/currency.
3. Normalized values and conversion/mapping basis, if any.
4. Signed difference using a named basis (for example `invoice - accepted receipt`).
5. Rule outcome, configured tolerance and policy version where used.
6. Explanation and evidence links for positive, missing, or contradictory signals.
7. A review affordance when the data is editable through an authorized owning workflow.

Exact decimal strings and explicit ISO currency codes are retained. The UI may format values for reading but must not round-trip formatted strings as authoritative input. Do not compare unlike currencies or units without an approved explicit conversion; V1 FX is out of scope.

## 4. Financial and operational comparisons

### Amount

Show source invoice subtotal, discount, tax, gross/source total, normalized amount and any policy-calculated amount as separate rows. Compare like-for-like measure and currency only. Show the exact signed delta and whether it is a known variance, estimated impact, potential exposure, not quantifiable or not applicable. A tolerance is visible with its pinned policy and may apply only to an approved comparison type. Never hide a variance in a tooltip or use a rounding tolerance to clear a payment shortfall.

### Quantity

Show ordered, delivered-to-date, accepted-to-date, returned/rejected, invoiced-to-date and remaining quantity per stable PO/invoice line. Include UOM and approved conversion basis. Preserve each partial receipt as its own evidence contribution. Highlight billed quantity above accepted delivered quantity as a zero-tolerance discrepancy per the proposed business rules. A document link does not set delivered or accepted quantity.

### Tax

Compare jurisdiction, source/normalized code, rate, taxable base, inclusive/exclusive basis and component amount at header and line levels when available. Unknown code or ambiguous treatment is **Requires review**, not zero or “matched.” Keep source, mapped and calculated values separate and link to calculation policy.

### Date

Name every date type and source. Compare invoice date to PO date, receipt date to its source, or payment transaction/posted/value date only under the relevant pinned rule. Display date window and its purpose; do not present candidate-generation proximity as proof.

### Payment

Show payment reference, direction, source account/rail scope where authorized, amount/currency, bank date types, posted allocations, unapplied amount and invoice balance. Distinguish:

- Payment candidate from confirmed relationship.
- Confirmed relationship from a posted Payment-module allocation.
- Allocation from derived settlement.

A matching reference or exact amount alone does not establish that funds cleared or the invoice is settled.

## 5. Confidence and explanation panel

Show one explanation for each typed relationship, not a single generic “AI match” score:

- Match type and score band.
- Calibrated confidence only when validated for that match type/population; otherwise an explicitly uncalibrated ranking.
- Top-candidate margin/competing alternatives where available.
- Positive evidence with exact source links.
- Missing evidence and contradictory signals.
- Hard-constraint vetoes and rule/model/calibration version.

Do not imply confidence equals financial correctness. A high score cannot waive a hard conflict, make missing evidence present, authorize an action, or substitute for source review. Display thresholds only when approved for the active policy; no universal numeric threshold is defined by this design.

## 6. Preview and linked evidence behavior

Selecting a value opens its source record and page/region in the evidence pane. Preserve the active comparison row and scroll position when switching sources. Show source identity and version in the preview header. If page coordinates are unavailable, open the document without a fabricated highlight and explain that no location was returned. If content is restricted, quarantined, scan-unknown, or integrity-failed, deny preview safely and do not leak the existence/content of inaccessible records.

## 7. Responsive behavior

- **Wide desktop:** all relevant record columns plus result/explanation column; allow horizontal comparison scroll only when headers/row labels remain pinned and keyboard access works.
- **Tablet:** selected anchor plus one counterpart at a time; relationship strip selects PO, delivery, or payment comparison without losing the anchor.
- **Mobile:** each comparison becomes a labeled card with source value, normalized value, variance, result, and evidence link. Use a selector to switch counterpart records. Never collapse two currencies or UOMs into an unlabeled number.
- Screen readers receive row/cell headers, full status text, source identity and variance basis. Focus returns to the originating comparison row after preview or detail navigation.

## 8. Related specifications

- [Unified Reconciliation Workspace](./unified-reconciliation-workspace.md)
- [Reconciliation Interaction Specification](./reconciliation-interaction-spec.md)
- [Financial Data Components](./financial-data-components.md)
- [Reconciliation Rules](../architecture/reconciliation-rules.md)
- [Reconciliation Examples](../architecture/reconciliation-examples.md)
- [Money and Currency Policy](../architecture/money-and-currency-policy.md)
