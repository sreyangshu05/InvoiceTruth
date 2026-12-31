# P02-022 — Payment UI Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-022  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Payment UI Overview

P02-022 defines the payment UI design for InvoiceTruth — the interface for payment method management, checkout, and payment processing.

---

## 2. Payment Method Management

### 2.1 Payment Method List

| Field | Format | Example |
|-------|--------|---------|
| Card type | Icon + Text | Visa •••• 4242 |
| Expiry | Text | 12/27 |
| Holder | Text | John Doe |
| Status | Badge | Active / Expired |
| Default | Badge | Default |
| Actions | Button group | Edit / Remove / Set default |

### 2.2 Add Payment Method Form

| Field | Type | Validation |
|-------|------|------------|
| Card number | Card input | Required, valid format |
| Expiry date | Date input | Required, future date |
| CVV | CVV input | Required, 3-4 digits |
| Cardholder name | Text input | Required |
| Billing address | Address input | Optional |
| Save as default | Checkbox | Optional |

**Security:** No raw card numbers or CVV stored. Tokenized via payment provider.

---

## 3. Checkout Flow

### 3.1 Checkout Modal

| Step | Screen | Description |
|------|--------|-------------|
| 1 | Payment method | Select saved card or add new |
| 2 | Amount summary | Subtotal, tax, total breakdown |
| 3 | Confirm | Review and authorize payment |
| 4 | Processing | Payment in progress |
| 5 | Success | Payment confirmed, receipt shown |

### 3.2 Amount Summary

| Component | Format | Example |
|-----------|--------|---------|
| Subtotal | Currency | $1,799.00 |
| Tax | Currency | $323.82 |
| Total | Currency | $2,122.82 |
| Currency | Text | USD / INR |

---

## 4. Payment Status States

| Status | Color | Icon | Message |
|--------|-------|------|---------|
| Pending | Blue | Clock icon | Payment processing... |
| Authorized | Blue | Lock icon | Payment authorized |
| Captured | Green | Check icon | Payment completed |
| Failed | Red | Alert icon | Payment failed |
| Refunded | Green | Refresh icon | Refunded |
| Voided | Gray | X icon | Authorization voided |

---

## 5. Payment Failure Handling

| Scenario | UI Treatment | User Action |
|----------|--------------|-------------|
| Card declined | Error banner, red border | Try different card |
| Insufficient funds | Error banner, red banner | Contact bank |
| Network error | Retry button | Retry payment |
| Provider down | Error banner, support info | Contact support |
| Expired card | Error banner, update card | Add new card |

---

## 6. Payment History Table

| Column | Format | Example |
|--------|--------|---------|
| Date | Date | Dec 15, 2026 |
| Description | Text | Invoice INV-2026-001 |
| Amount | Currency | $2,122.82 |
| Status | Badge | Paid / Failed / Refunded |
| Method | Text | Visa •••• 4242 |
| Transaction ID | Text | ch_3Qx... |
| Receipt | Button | Download |

---

## 7. Refund Request UI

| Field | Format | Example |
|-------|--------|---------|
| Original payment | Text | Payment on Dec 15 |
| Refund amount | Currency | $2,122.82 |
| Reason | Dropdown | Duplicate, Overcharge, Cancellation |
| Explanation | Text area | Optional details |
| Submit | Button | Submit for approval |

---

## 8. Database Implementation Plan

No database changes required for payment UI design.

---

## 9. API Implementation Plan

No API changes required for payment UI design.

---

## 10. Non-negotiable constraints

1. No raw card numbers or CVV stored — tokenized only
2. All monetary values use decimal-safe formatting
3. All currency values use ISO 4217 codes
4. Payment processing requires valid authorization
5. Webhook signature verification required for payment status updates

---

## 11. Immediate Next Steps

1. Implement payment method list component
2. Create add payment method form
3. Implement checkout modal flow
4. Add payment status indicators
5. Implement payment failure handling
6. Create refund request UI
7. Obtain design sign-off on payment UI