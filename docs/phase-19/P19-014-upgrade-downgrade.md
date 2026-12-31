# P19-014 — Subscription Upgrade & Downgrade Engine

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-014  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/subscription_service.py`

## Implemented Functionality

| Capability | Status | Details |
|------------|--------|---------|
| Immediate upgrade | ✅ | `upgrade_subscription(immediate=True)` |
| Scheduled upgrade | ✅ | `upgrade_subscription(immediate=False)` |
| Immediate downgrade | ✅ | `downgrade_subscription(immediate=True)` |
| Scheduled downgrade | ✅ | `downgrade_subscription(immediate=False)` |
| Price differences | ✅ | Proration charge/credit calculated |
| Entitlement changes | ✅ | New plan limits applied |
| Usage-limit changes | ✅ | New plan limits applied |
| Billing-cycle alignment | ✅ | Period end recalculated |

## Proration Rules

- Upgrades: immediate proration charge for difference
- Downgrades: end-of-period by default, credit for unused portion
- Calculation inputs, price versions, and results preserved in `subscription_history` for audit

## Confirmation

Consequential commercial changes require explicit `immediate` flag — defaults to `False` for downgrades (safer).

## API Endpoints

- `POST /api/v1/billing/subscriptions/{id}/upgrade`
- `POST /api/v1/billing/subscriptions/{id}/downgrade`
