# P19-006 — SaaS Product & Plan Management Engine

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-006  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/product_service.py`

## Implemented Functionality

| Capability | Status | Details |
|------------|--------|---------|
| Create products | ✅ | `ProductService.create_product()` |
| Create plans | ✅ | `ProductService.create_plan()` |
| Update plan descriptions | ✅ | `ProductService.update_plan()` |
| Activate/deactivate plans | ✅ | `ProductService.activate_plan()` / `archive_plan()` |
| Define plan features | ✅ | `PlanFeature` rows + `Plan.features` JSONB |
| Define plan limits | ✅ | `PlanLimit` rows + `Plan.limits` JSONB |
| Plan versioning | ✅ | `Plan.version` + `parent_plan_id` lineage |
| Public and private plans | ✅ | `Plan.is_public` flag |
| Custom enterprise plans | ✅ | `is_public = false` with negotiated prices |
| Historical plan versions | ✅ | Old versions preserved via `version` field |

## Domain Models

- `Product` — saas / usage / feature / addon types
- `Plan` — interval (day/week/month/year/custom), trial_days, features, limits, version
- `PlanFeature` — feature_key, name, limit_value, limit_unit
- `PlanLimit` — limit_key, limit_value, soft_limit, hard_limit, overage_price

## API Endpoints

- `POST/GET /api/v1/billing/products`
- `POST/GET /api/v1/billing/plans`
- `GET /api/v1/billing/plans/{plan_id}`
- `POST /api/v1/billing/plans/{plan_id}/activate`
- `POST /api/v1/billing/plans/{plan_id}/archive`
- `POST/GET /api/v1/billing/plans/{plan_id}/features`
- `POST/GET /api/v1/billing/plans/{plan_id}/limits`

## Notes

- Historical plan versions are preserved when plans/prices change — existing subscriptions keep their `price_version`.
- No hardcoded prices or limits — all configuration-driven.
