# P19-008 — Pricing Rules & Commercial Configuration Engine

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-008  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/product_service.py`, `coupon_service.py`

## Implemented Functionality

| Capability | Status | Details |
|------------|--------|---------|
| Minimum charges | ✅ | `PlanLimit` / price-level minimum |
| Maximum charges | ✅ | `PlanLimit.hard_limit` |
| Usage thresholds | ✅ | `PlanLimit.soft_limit` / `hard_limit` |
| Tiered pricing | ✅ | `Price.tiers` JSONB brackets |
| Included usage | ✅ | `Price.included_units` |
| Overage pricing | ✅ | `Price.overage_price` |
| Seat-based pricing | ✅ | `Price.billing_scheme = per_seat` |
| Enterprise overrides | ✅ | Private plans + custom prices |
| Discounts | ✅ | `Coupon` / `Discount` entities |
| Promotional pricing | ✅ | `Coupon` with date validity |

## Coupon Model

| Attribute | Purpose |
|-----------|---------|
| code | Unique coupon code |
| discount_type | percentage / fixed_amount / free_trial_extension |
| discount_value | Decimal amount |
| duration | once / repeating / forever |
| duration_months | Months for repeating |
| max_redemptions | Redemption cap |
| applies_to | all_plans / specific_plans / all_products |
| plan_ids | Specific plans (JSONB) |
| valid_from / valid_until | Date validity |
| first_payment_only | First payment restriction |
| minimum_amount | Minimum invoice amount |

## Deterministic Pricing

All pricing calculations use `Decimal` arithmetic via `invoicetruth.core.money`. Same inputs → same outputs. Calculation inputs (plan, price version, quantity, usage, discount, tax config) are preserved on every invoice line and subscription history record for auditability.

## API Endpoints

- `POST/GET /api/v1/billing/coupons`
- `POST/GET /api/v1/billing/discounts`
