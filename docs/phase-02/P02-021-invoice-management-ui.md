# P02-021 — Invoice Management UI Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-021  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Invoice Management Overview

P02-021 defines the invoice management UI design for InvoiceTruth — the interface for viewing, downloading, paying, and managing invoices.

---

## 2. Invoice List View

| Column | Format | Example | Sortable |
|--------|--------|---------|----------|
| Invoice # | Text | INV-2026-001 | ✅ |
| Date | Date | Dec 15, 2026 | ✅ |
| Customer | Text | Acme Corp | ✅ |
| Amount | Currency | $1,799.00 | ✅ |
| Tax | Currency | $323.82 | ✅ |
| Total | Currency | $2,122.82 | ✅ |
| Status | Badge | Paid / Overdue / Draft | ✅ |
| Due date | Date | Dec 30, 2026 | ✅ |
| Actions | Button group | Pay / Download | ❌ |

---

## 3. Invoice Detail View

| Section | Fields | Example |
|---------|--------|---------|
| Header | Invoice #, date, due date, status | INV-2026-001, Dec 15, Dec 30, Paid |
| From | InvoiceTruth billing details | InvoiceTruth Inc., GSTIN: 22AAAAA0000A1Z5 |
| To | Customer billing details | Acme Corp, GSTIN: 29BBBBB0000B2Z6 |
| Line items | Description, quantity, unit price, tax, total | See below |
| Summary | Subtotal, tax, total | $1,799.00, $323.82, $2,122.82 |
| Payment | Method, date, transaction ID | Credit card, Dec 15, ch_3Qx... |
| Notes | Terms, conditions | Net 15 |

---

## 4. Line Item Table

| Column | Format | Example |
|--------|--------|---------|
| Description | Text | Starter Plan - Monthly |
| Quantity | Number | 1 |
| Unit price | Currency | $1,799.00 |
| Tax rate | Percentage | 18% |
| Tax amount | Currency | $323.82 |
| Total | Currency | $2,122.82 |

---

## 5. Invoice Status Badges

| Status | Color | Icon | Action Available |
|--------|-------|------|------------------|
| Draft | Gray | Edit icon | Edit, Send, Void |
| Sent | Blue | Send icon | Remind, Void |
| Paid | Green | Check icon | Download, Refund |
| Overdue | Orange | Alert icon | Pay, Remind |
| Void | Red | X icon | None |
| Partially paid | Yellow | Partial icon | Pay remaining |

---

## 6. Invoice Actions

| Action | Icon | Capability | Availability |
|--------|------|------------|--------------|
| Pay invoice | Payment | payment.manage | Draft, Sent, Overdue |
| Download PDF | Download | financial.read | All statuses |
| Send reminder | Mail | financial.manage | Sent, Overdue |
| Void invoice | Trash-2 | financial.adjust | Draft, Sent |
| Create credit note | File-text | financial.adjust | Paid, Partially paid |
| Duplicate invoice | Copy | financial.manage | All statuses |

---

## 7. Invoice Filtering

| Filter | Type | Options |
|--------|------|---------|
| Status | Multi-select | Draft, Sent, Paid, Overdue, Void |
| Date range | Date picker | Custom range |
| Amount range | Number range | Min, max |
| Customer | Search | Customer name |
| Invoice number | Search | Invoice number |

---

## 8. Invoice Search

| Scope | Placeholder | Results |
|-------|-------------|---------|
| All invoices | "Search invoices..." | Invoice number, customer, amount |
| Status filter | Combined with status | Filtered results |

---

## 9. Payment Integration

| Element | Description | State |
|---------|-------------|-------|
| Pay now button | Primary CTA | Default, Loading, Disabled |
| Payment method selector | Dropdown | Saved cards, Add new |
| Amount due | Currency display | Read-only |
| Payment summary | Breakdown | Subtotal, tax, total |
| Confirm payment | Modal | Review before payment |

---

## 10. Database Implementation Plan

No database changes required for invoice management UI design.

---

## 11. API Implementation Plan

No API changes required for invoice management UI design.

---

## 12. Non-negotiable constraints

1. All monetary values use decimal-safe formatting
2. All currency values use ISO 4217 codes
3. Invoice immutability respected (no editing issued invoices)
4. All actions respect RBAC capabilities
5. Payment processing requires valid authorization

---

## 13. Immediate Next Steps

1. Implement invoice list view
2. Create invoice detail component
3. Add invoice status badges
4. Implement invoice actions
5. Add filtering and search
6. Integrate payment flow
7. Obtain design sign-off on invoice management UI