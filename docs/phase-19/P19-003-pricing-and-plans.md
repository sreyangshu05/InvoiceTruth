# P19-003 — SaaS Monetization Strategy & Plan Architecture

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-003  
**Status:** Complete  
**Source of truth:** `backend/src/invoicetruth/billing/service/product_service.py`, migrations `0030`–`0033`

---

## 1. Purpose

Define a **configurable pricing architecture** that allows commercial changes (plans, prices, discounts, taxes) without rewriting application logic. No subscription prices or usage limits are hardcoded anywhere in the application. All commercial terms are data-driven and versioned.

These plans and prices are **not approved commercial decisions** — they are a configurable framework. Commercial leadership must approve and load the actual plans/prices before production use.

## 2. Supported Subscription Models

| Model | Configurable? | Notes |
|-------|---------------|-------|
| Free plan | Yes | A plan with a `Price` of amount 0 |
| Trial plan | Yes | Plan with `trial_days > 0` |
| Starter plan | Yes | Standard paid plan |
| Professional plan | Yes | Standard paid plan |
| Business plan | Yes | Standard paid plan |
| Enterprise plan | Yes | Standard paid plan, possibly negotiated |
| Custom negotiated plans | Yes | Private plans (`is_public = false`) with negotiated prices |

## 3. Billing Intervals

| Interval | Supported | Configurable via |
|----------|-----------|------------------|
| Monthly | Yes | `Price.billing_interval = month` |
| Annual | Yes | `Price.billing_interval = year` |
| Per-seat | Yes | `Price.billing_scheme = per_seat` |
| Usage-based | Yes | `Price.type = usage`, `Price.usage_type = metered/licensed` |
| Tiered usage | Yes | `Price.billing_scheme = tiered`, `Price.tiers` |
| Hybrid subscription | Yes | Combination of recurring `Price` + usage `Price` items on one subscription |
| Enterprise contracts | Yes | Private plan + negotiated price + optional custom discount |

## 4. Price Model (Versioned)

Every price is a full configuration record:

| Attribute | Purpose |
|-----------|---------|
| `plan_id` | The plan this price belongs to |
| `currency` | ISO 4217 (e.g., INR, USD) |
| `amount` | Decimal amount (`Numeric(19, 4)`) |
| `billing_interval` | day/week/month/year |
| `interval_count` | Multiplier (e.g., 3 months) |
| `type` | recurring / usage / one_time / custom |
| `billing_scheme` | per_unit / per_seat / tiered / volume / graduated / flat / custom |
| `tiers` | JSONB tier definitions for tiered/volume/graduated |
| `usage_type` | licensed / metered |
| `usage_unit` | Unit of measure (e.g., pages, documents, GB) |
| `included_units` | Included allowance before overage |
| `overage_price` | Price per unit beyond included |
| `tax_behavior` | exclusive / inclusive / unspecified |
| `tax_code` | Tax classification code |
| `effective_from` | When this price becomes effective |
| `effective_to` | When this price stops being effective |
| `version` | Price version number |
| `status` | draft / active / inactive / archived |

**Versioning rule:** When a price changes, a new version is created and the old version is preserved (immutable `PriceVersion`). Existing active subscriptions keep their `price_version` and are never silently re-priced.

## 5. Pricing Rules & Commercial Configuration (P19-008)

| Rule | Supported | Configurable |
|------|-----------|--------------|
| Minimum charge | Yes | `PlanLimit` / price-level minimum |
| Maximum charge | Yes | `PlanLimit` hard limit |
| Usage thresholds | Yes | `PlanLimit.soft_limit` / `hard_limit` |
| Tiered pricing | Yes | `Price.tiers` JSONB |
| Included usage | Yes | `Price.included_units` |
| Overage pricing | Yes | `Price.overage_price` |
| Seat-based pricing | Yes | `Price.billing_scheme = per_seat` |
| Enterprise overrides | Yes | Private plan + custom price |
| Discounts | Yes | `Coupon` / `Discount` entities |
| Promotional pricing | Yes | `Coupon` with date validity |

All pricing calculations are **deterministic, reproducible, and auditable** — same inputs (plan, price version, quantity, usage, discount, tax config) always produce the same invoice totals. Calculation inputs and price versions are preserved on every invoice line and subscription history record.

## 6. Plan Architecture

| Aspect | Implementation |
|--------|---------------|
| Plan creation | `ProductService.create_product` / `create_plan` |
| Plan features/limits | `PlanFeature` / `PlanLimit` rows + JSONB `Plan.features`/`Plan.limits` |
| Plan versioning | `Plan.version` + `parent_plan_id` lineage |
| Public vs private | `Plan.is_public` |
| Custom enterprise plans | `is_public = false`, distributed only to target orgs |
| Activate/deactivate | `Plan.status` (draft/active/inactive/archived) |
| Historical preservation | Old plan versions preserved via `version` + `parent_plan_id` |

## 7. Currency Support

Prices are currency-specific. Supported currencies are data-driven (any ISO 4217 `String(3)`). Default billing currency per organization is stored on `BillingAccount.default_currency` (default INR for India-focused deployment). Multi-currency subscriptions are supported by creating the same plan with prices in different currencies.

**No hardcoded prices or currency assumptions in application logic.**

## 8. Tax Treatment

Each price carries `tax_behavior` (exclusive/inclusive/unspecified) and `tax_code`. Tax is calculated at invoice time via `TaxService` using the organization's `TaxConfiguration` (jurisdiction, GSTIN, place of supply, HSN/SAC, exemptions). India GST: CGST/SGST/IGST split determined by supplier vs. recipient state.

Tax rules are configurable — no hardcoded legal assumptions. GST configuration requires appropriate professional review before production.

## 9. Discounts & Coupons

| Entity | Capability |
|--------|------------|
| `Coupon` | Code-based promotion; percentage/fixed/free-trial-extension; once/repeating/forever duration; max redemptions; min amount; date validity; applies-to scope |
| `Discount` | Applied to a subscription; tracks remaining months for repeating discounts |

Discount application is deterministic and recorded on `InvoiceLine.discount_amount`/`discount_rate`.

## 10. Commercial Change Workflow

1. Commercial leadership approves new plan/price/discount.
2. Admin creates `Product` → `Plan` (draft) → `Price` (draft, versioned).
3. Plan activated (`status = active`), price activated.
4. New subscribers get the active price.
5. Existing subscribers keep their `price_version` until they change plans.
6. Old prices/versions are never deleted — they remain queryable for audit and for re-issuing historical invoices.

## 11. Files

- `backend/src/invoicetruth/billing/service/product_service.py` — `ProductService` + `PricingService`
- `backend/src/invoicetruth/billing/service/coupon_service.py` — `CouponService` + `DiscountService`
- `backend/src/invoicetruth/billing/service/pricing_service.py` — shim re-exporting `PricingService`
- `backend/src/invoicetruth/billing/domain/models.py` — `Product`, `Plan`, `PlanFeature`, `PlanLimit`, `Price`, `PriceTier`, `PriceVersion`, `Coupon`, `Discount`
- `backend/alembic/versions/0030_billing_core.py` — products/plans/prices schema
- `backend/alembic/versions/0033_dunning_analytics.py` — coupons/discounts/addons schema

## 12. Open Items

- Load actual commercial plans/prices (approved by commercial leadership) — not part of this phase's code.
- Build the admin pricing UI (P19-041) and public pricing page (P19-009).
- Add a formal `PriceChange`/scheduled-price table if future-dated price changes are required.
