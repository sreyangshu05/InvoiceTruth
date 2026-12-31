# P02-019 — Billing Dashboard UI Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-019  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Billing Dashboard Overview

P02-019 defines the billing dashboard UI design for InvoiceTruth — the primary interface for subscription, invoice, and payment management.

---

## 2. Billing Dashboard Layout

| Section | Position | Size | Description |
|---------|----------|------|-------------|
| Billing overview | Top row | Full width | Current plan, next billing date, amount due |
| Invoice status | Middle-left | 2/3 width | Recent invoices with status |
| Payment methods | Middle-right | 1/3 width | Active payment methods |
| Billing history | Bottom | Full width | Past invoices and payments |

---

## 3. Billing Overview Cards

| Card | Metric | Format | Example |
|------|--------|--------|---------|
| Current plan | Plan name | Text | Starter Plan |
| Next billing date | Date | Text | Jan 15, 2027 |
| Amount due | Currency | $1,799.00 | ₹1,799.00 |
| Billing interval | Interval | Text | Monthly |
| Payment status | Status | Badge | Active / Past due |
| Auto-renew | Toggle | On/Off | On |

---

## 4. Invoice List

| Column | Format | Example |
|--------|--------|---------|
| Invoice number | Text | INV-2026-001 |
| Date | Date | Dec 15, 2026 |
| Amount | Currency | $1,799.00 |
| Status | Badge | Paid / Overdue / Draft |
| Due date | Date | Dec 30, 2026 |
| Action | Button | Pay / Download / Void |

---

## 5. Payment Methods

| Field | Format | Example |
|-------|--------|---------|
| Card type | Icon + Text | Visa •••• 4242 |
| Expiry | Text | 12/27 |
| Status | Badge | Active / Expired |
| Default | Badge | Default |
| Action | Button | Edit / Remove / Set default |

---

## 6. Subscription Management

| Field | Format | Example |
|-------|--------|---------|
| Plan name | Text | Starter Plan |
| Price | Currency | $1,799.00/month |
| Seats | Number | 3 / 3 seats |
| Renewal | Date | Jan 15, 2027 |
| Action | Button | Upgrade / Downgrade / Cancel |

---

## 7. Billing Actions

| Action | Icon | Description | Capability |
|--------|------|-------------|------------|
| Pay invoice | Payment | Pay an outstanding invoice | payment.manage |
| Download invoice | Download | Download invoice PDF | financial.read |
| Add payment method | Credit-card | Add a new payment method | payment.manage |
| Upgrade plan | Upgrade | Upgrade to higher plan | financial.adjust |
| Cancel subscription | Trash-2 | Cancel subscription | financial.adjust |
| Update billing info | Settings | Update billing account | financial.adjust |

---

## 8. Role-Based Visibility

| Section | Owner | Admin | Member | Viewer | Billing Manager | Auditor |
|---------|-------|-------|--------|--------|-----------------|---------|
| Billing overview | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Invoice list | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Payment methods | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ |
| Subscription management | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ |
| Billing history | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |

---

## 9. Database Implementation Plan

No database changes required for billing dashboard UI design.

---

## 10. API Implementation Plan

No API changes required for billing dashboard UI design.

---

## 11. Non-negotiable constraints

1. All monetary values use decimal-safe formatting
2. All currency values use ISO 4217 codes
3. All data scoped to current organization
4. All actions respect RBAC capabilities
5. Invoice immutability respected (no editing issued invoices)

---

## 12. Immediate Next Steps

1. Implement billing dashboard layout
2. Create billing overview card components
3. Implement invoice list component
4. Add payment methods component
5. Implement subscription management
6. Add role-based visibility
7. Obtain design sign-off on billing dashboard UI