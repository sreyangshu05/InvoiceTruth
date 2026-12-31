# P19-012 — Subscription Lifecycle State Machine

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-012  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/subscription_service.py`, `domain/models.py`

## Subscription States

| State | Description |
|-------|-------------|
| `incomplete` | Created, awaiting payment |
| `trialing` | Free trial active |
| `active` | Normal operation |
| `past_due` | Payment failed, in grace period |
| `paused` | Temporarily paused by admin/customer |
| `pending_cancellation` | Scheduled to cancel at period end |
| `cancelled` | Cancelled immediately |
| `expired` | Trial ended without conversion |
| `suspended` | Administratively suspended |

## Valid Transitions

| From → To | Trigger |
|-----------|---------|
| incomplete → trialing | `start_trial()` |
| incomplete → active | `activate_subscription()` after payment |
| trialing → active | `convert_trial()` / `activate_subscription()` |
| trialing → expired | `end_trial()` without payment |
| active → past_due | Payment failure webhook |
| active → pending_cancellation | `cancel_subscription(immediate=False)` |
| active → cancelled | `cancel_subscription(immediate=True)` |
| active → paused | `pause_subscription()` |
| paused → active | `resume_subscription()` |
| pending_cancellation → active | `reactivate_subscription()` |
| cancelled → active | `reactivate_subscription()` (within 30 days) |
| expired → active | `reactivate_subscription()` |

## Audit

Every transition is recorded in `subscription_history` with from/to status, plan/price changes, quantity changes, proration amounts, and reason. Payment failure is **distinct** from administrative suspension.

## API Endpoints

- `POST /api/v1/billing/subscriptions/{id}/cancel`
- `POST /api/v1/billing/subscriptions/{id}/reactivate`
- `POST /api/v1/billing/subscriptions/{id}/pause`
- `POST /api/v1/billing/subscriptions/{id}/resume`
- `GET /api/v1/billing/subscriptions/{id}/history`
