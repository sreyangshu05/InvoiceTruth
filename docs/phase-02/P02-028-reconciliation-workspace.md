# P02-028 — Reconciliation Workspace Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-028  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Reconciliation Workspace Overview

P02-028 defines the reconciliation workspace UI design for InvoiceTruth — the interface for matching purchase orders, invoices, delivery proofs, and bank transactions.

---

## 2. Workspace Layout

| Section | Position | Size | Description |
|---------|----------|------|-------------|
| Filter bar | Top | Full width | Filter by status, date, amount |
| Match list | Left | 60% width | List of potential matches |
| Match detail | Right | 40% width | Side-by-side document comparison |
| Action bar | Bottom | Full width | Accept, reject, flag actions |

---

## 3. Match List Columns

| Column | Format | Example |
|--------|--------|---------|
| PO number | Text | PO-2026-045 |
| Invoice number | Text | INV-2026-001 |
| Delivery number | Text | DEL-2026-012 |
| Amount | Currency | $1,250.00 |
| Match confidence | Badge | 94% |
| Status | Badge | Matched / Partial / Unmatched |
| Action | Button | Review |

---

## 4. Match Detail View

| Document | Left Panel | Right Panel |
|----------|-----------|-------------|
| Purchase Order | PO details, items, amounts | — |
| Invoice | — | Invoice details, items, amounts |
| Delivery Proof | — | Delivery details, items, quantities |
| Bank Statement | — | Bank transaction, date, amount |

---

## 5. Match Confidence Badges

| Range | Color | Label | Auto-action |
|-------|-------|-------|-------------|
| 95-100% | Green | High confidence | Auto-match suggested |
| 80-94% | Blue | Medium confidence | Review recommended |
| 50-79% | Yellow | Low confidence | Manual review required |
| 0-49% | Red | Very low confidence | Manual match required |

---

## 6. Reconciliation Actions

| Action | Icon | Availability | Description |
|--------|------|--------------|-------------|
| Accept match | Check-2 | High/Medium confidence | Confirm and create match |
| Reject match | X | All statuses | Mark as not matching |
| Partial match | Minus | All statuses | Match partial amounts |
| Flag for review | Alert-circle | All statuses | Flag for manual review |
| Create match | Plus | Unmatched | Create new match manually |
| Split match | Scissors | Matched | Split match into multiple |

---

## 7. Side-by-Side Comparison

| Field | PO | Invoice | Delivery | Bank |
|-------|-----|---------|----------|------|
| Document # | PO-2026-045 | INV-2026-001 | DEL-2026-012 | TXN-2026-088 |
| Vendor | Acme Corp | Acme Corp | Acme Corp | Acme Corp |
| Date | Dec 1, 2026 | Dec 10, 2026 | Dec 12, 2026 | Dec 15, 2026 |
| Amount | $1,250.00 | $1,250.00 | $1,250.00 | $1,250.00 |
| Status | Highlight | Highlight | Highlight | Highlight |

**Highlighting:** Matching values shown in green, mismatches in red.

---

## 8. Exception Handling

| Exception Type | Icon | Description | Action |
|----------------|------|-------------|--------|
| Amount mismatch | Alert-circle | PO amount ≠ Invoice amount | Adjust or reject |
| Missing delivery | Alert-circle | No delivery proof for invoice | Request delivery |
| Duplicate invoice | Alert-circle | Same invoice number twice | Investigate |
| Missing PO | Alert-circle | Invoice without PO | Create PO or flag |

---

## 9. Bulk Reconciliation

| Action | Description | Selection |
|--------|-------------|-----------|
| Accept all high confidence | Auto-accept all 95%+ matches | All high confidence |
| Reject all low confidence | Auto-reject all <50% matches | All low confidence |
| Flag all medium | Flag all 50-94% for review | All medium confidence |

---

## 10. Database Implementation Plan

No database changes required for reconciliation workspace design.

---

## 11. API Implementation Plan

No API changes required for reconciliation workspace design.

---

## 12. Non-negotiable constraints

1. All reconciliation data scoped to current organization
2. All actions respect RBAC capabilities
3. Match confidence calculated server-side (never trusted from frontend)
4. All match decisions auditable
5. PayMatch reconciliation data separate from InvoiceTruth billing records

---

## 13. Immediate Next Steps

1. Implement match list component
2. Create side-by-side comparison view
3. Add match confidence badges
4. Implement reconciliation actions
5. Add exception handling UI
6. Implement bulk reconciliation
7. Obtain design sign-off on reconciliation workspace