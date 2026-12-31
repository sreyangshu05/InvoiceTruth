# P02-020 — Subscription Management UI Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-020  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Subscription Management Overview

P02-020 defines the subscription management UI design for InvoiceTruth — the interface for creating, upgrading, downgrading, cancelling, and managing subscriptions.

---

## 2. Subscription Detail View

| Field | Format | Example | Editable |
|-------|--------|---------|----------|
| Plan name | Text | Starter Plan | No |
| Plan description | Text | Up to 500 documents/month | No |
| Price | Currency | $1,799.00/month | No |
| Billing interval | Text | Monthly | No |
| Status | Badge | Active / Trialing / Past due | No |
| Next billing date | Date | Jan 15, 2027 | No |
| Seats | Number | 3 / 3 | Yes (upgrade) |
| Auto-renew | Toggle | On | Yes |
| Payment method | Card info | Visa •••• 4242 | Yes |
| Coupon code | Text | SAVE20 | Yes (apply) |

---

## 3. Plan Comparison Table

| Feature | Free | Starter | Professional | Business | Enterprise |
|---------|------|---------|--------------|----------|------------|
| Price | $0/mo | $1,799/mo | $3,500/mo | $11,999/mo | Custom |
| Documents/month | 100 | 500 | 2,000 | 5,000 | Unlimited |
| Users | 1 | 3 | 5 | 20 | Custom |
| OCR pages | 50 | 250 | 1,000 | 2,500 | Unlimited |
| API requests | 100 | 1,000 | 5,000 | 20,000 | Unlimited |
| Custom domains | ❌ | ❌ | ✅ | ✅ | ✅ |
| Priority support | ❌ | ❌ | ❌ | ✅ | ✅ |
| Dedicated CSM | ❌ | ❌ | ❌ | ❌ | ✅ |

---

## 4. Upgrade/Downgrade Flow

| Step | Screen | Action |
|------|--------|--------|
| 1 | Subscription detail | Click "Change plan" |
| 2 | Plan selection | Select new plan from comparison |
| 3 | Proration preview | See prorated amount and new total |
| 4 | Confirm | Review changes and confirm |
| 5 | Success | Subscription updated, confirmation shown |

---

## 5. Proration Calculation Display

| Component | Format | Example |
|-----------|--------|---------|
| Current plan unused | Currency | -$449.75 |
| New plan prorated | Currency | +$899.50 |
| Total adjustment | Currency | +$449.75 |
| Next invoice amount | Currency | $2,248.75 |
| Effective date | Date | Immediately |

---

## 6. Cancellation Flow

| Step | Screen | Action |
|------|--------|--------|
| 1 | Subscription detail | Click "Cancel subscription" |
| 2 | Cancellation reason | Select reason from dropdown |
| 3 | Retention offer | Optional discount to stay |
| 4 | Confirm | Review cancellation details |
| 5 | Confirmation | Subscription cancelled, access until period end |

---

## 7. Trial Management

| Field | Format | Example |
|-------|--------|---------|
| Trial started | Date | Dec 1, 2026 |
| Trial ends | Date | Dec 15, 2026 |
| Days remaining | Number | 14 days |
| Convert to paid | Button | "Start subscription" |
| Trial features | List | All Professional features |

---

## 8. Reactivation Flow

| Step | Screen | Action |
|------|--------|--------|
| 1 | Subscription detail | Click "Reactivate" |
| 2 | Plan confirmation | Review plan and pricing |
| 3 | Payment method | Select or add payment method |
| 4 | Confirm | Review and confirm reactivation |
| 5 | Success | Subscription active immediately |

---

## 9. Database Implementation Plan

No database changes required for subscription management UI design.

---

## 10. API Implementation Plan

No API changes required for subscription management UI design.

---

## 11. Non-negotiable constraints

1. All monetary values use decimal-safe formatting
2. All currency values use ISO 4217 codes
3. All changes respect RBAC capabilities
4. Proration calculations must be exact (no floating-point)
5. Trial conversion requires successful payment (no auto-charge without authorization)

---

## 12. Immediate Next Steps

1. Implement subscription detail view
2. Create plan comparison component
3. Implement upgrade/downgrade flow
4. Add proration calculation display
5. Implement cancellation flow
6. Add trial management UI
7. Obtain design sign-off on subscription management