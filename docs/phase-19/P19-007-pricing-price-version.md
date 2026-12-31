# P19-007 — Pricing & Price Version Management

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-007  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/product_service.py` (PricingService class)

## Implemented Functionality

| Capability | Status | Details |
|------------|--------|---------|
| Monthly prices | ✅ | `Price.billing_interval = month` |
| Annual prices | ✅ | `Price.billing_interval = year` |
| Currency-specific prices | ✅ | `Price.currency` (ISO 4217, `^[A-Z]{3}$`) |
| Per-seat prices | ✅ | `Price.billing_scheme = per_seat` |
| Tiered prices | ✅ | `Price.billing_scheme = tiered`, `Price.tiers` JSONB |
| Usage-based prices | ✅ | `Price.type = usage`, `Price.usage_type` |
| Fixed subscription prices | ✅ | `Price.billing_scheme = flat` |
| Negotiated enterprise prices | ✅ | Private plans + custom prices |
| Price versioning | ✅ | `Price.version`, `Price.Version` history table |
| Effective date | ✅ | `Price.effective_from`, `Price.effective_to` |
| Tax treatment | ✅ | `Price.tax_behavior` (exclusive/inclusive/unspecified) |
| Status | ✅ | `Price.status` (draft/active/inactive/archived) |

## Price Model Attributes

| Attribute | Purpose |
|-----------|---------|
| currency | ISO 4217 code |
| amount | Decimal (`Numeric(19, 4)`) |
| billing_interval | day/week/month/year |
| interval_count | Multiplier |
| type | recurring/usage/one_time/custom |
| billing_scheme | per_unit/per_seat/tiered/volume/graduated/flat/custom |
| tiers | JSONB tier definitions |
| usage_type | licensed/metered |
| included_units | Included allowance |
| overage_price | Overage rate |
| tax_behavior | exclusive/inclusive/unspecified |
| effective_from / effective_to | Version validity window |
| version | Price version number |
| status | draft/active/inactive/archived |

## Key Rule

**Existing active subscriptions are never silently re-priced.** They retain their `price_version`. Price changes create a new version; the old version is preserved in `PriceVersion` for audit.

## API Endpoints

- `POST/GET /api/v1/billing/prices`
- `GET /api/v1/billing/prices/{price_id}`
- `POST /api/v1/billing/prices/{price_id}/activate`
- `POST /api/v1/billing/prices/{price_id}/archive`
- `POST /api/v1/billing/prices/{price_id}/tiers`
- `GET /api/v1/billing/prices/{price_id}/versions`
