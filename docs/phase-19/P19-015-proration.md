# P19-015 — Proration & Mid-Cycle Billing Calculation

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-015  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/subscription_service.py`

## Implemented Functionality

| Capability | Status | Details |
|------------|--------|---------|
| Plan upgrades | ✅ | Proration charge for difference |
| Plan downgrades | ✅ | Proration credit for unused portion |
| Seat additions | ✅ | `change_quantity()` with proration |
| Seat removals | ✅ | `change_quantity()` with credit |
| Billing interval changes | ✅ | Period end recalculated |
| Partial billing periods | ✅ | Seconds-based ratio calculation |
| Credits | ✅ | Credit notes via InvoiceService |
| Additional charges | ✅ | Proration invoices |

## Arithmetic

All calculations use `Decimal` with `ROUND_HALF_UP` quantization to 2 decimal places. No floating-point.

## Auditability

Proration inputs (old price, new price, period dates, quantities) and results (charge/credit amounts) are preserved in `subscription_history.proration_amount` and `subscription_history.proration_credit`.

## Boundary Testing

- Leap years: Handled via `calendar.monthrange` logic in `_calculate_period_end`
- Timezone transitions: All datetimes are UTC-aware (`DateTime(timezone=True)`)
- Month-end dates: Day clamped to valid days in target month

## API Endpoints

- `POST /api/v1/billing/subscriptions/{id}/upgrade` (includes proration)
- `POST /api/v1/billing/subscriptions/{id}/downgrade` (includes proration)
- `POST /api/v1/billing/subscriptions/{id}/quantity` (includes proration)
