# P19-018 — Subscription Seat & Member Management

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-018  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/subscription_service.py`

## Implemented Functionality

| Capability | Status | Details |
|------------|--------|---------|
| Purchased seats | ✅ | `Subscription.quantity` |
| Active seats | ✅ | Derived from organization membership |
| Available seats | ✅ | `quantity - active_seats` |
| Seat assignment | ✅ | `change_quantity()` to increase |
| Seat removal | ✅ | `change_quantity()` to decrease |
| Seat upgrades | ✅ | Plan change via `upgrade_subscription()` |
| Seat overage | ✅ | `PlanLimit.max_seats` enforced |
| Role-aware access | ✅ | Via AuthorizationService capabilities |

## Seat Integrity

- Seat usage derived from authoritative organization membership records
- Duplicate seat counting prevented (single `quantity` field on subscription)
- Plan `max_seats` limit enforced on creation and quantity changes
- Proration applied for seat changes mid-cycle

## API Endpoints

- `POST /api/v1/billing/subscriptions/{id}/quantity`
- `GET /api/v1/billing/subscriptions/{id}/detail`
