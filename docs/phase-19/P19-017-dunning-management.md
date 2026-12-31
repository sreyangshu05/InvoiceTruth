# P19-017 — Payment Failure & Dunning Management

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-017  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/subscription_service.py` (DunningService)

## Implemented Functionality

| Capability | Status | Details |
|------------|--------|---------|
| Failed payment detection | ✅ | Webhook `payment.failed` sets status = failed |
| Retry scheduling | ✅ | `DunningPolicy.retry_schedule` JSONB |
| Retry limits | ✅ | `DunningPolicy.max_retries` |
| Grace periods | ✅ | `DunningPolicy.grace_period_days` |
| Customer reminders | ✅ | Dunning events with notification templates |
| Payment method update requests | ✅ | Via payment method management API |
| Past-due state | ✅ | Subscription status = `past_due` |
| Recovery confirmation | ✅ | Dunning event → `resolved` on payment |
| Escalation to restricted access | ✅ | `escalation_action` (suspend/cancel/notify_admin) |

## Dunning Policy

| Attribute | Default |
|-----------|---------|
| grace_period_days | 7 |
| max_retries | 3 |
| retry_schedule | Day 1, 3, 7, 14 |
| escalation_action | suspend |
| escalation_after_retries | 3 |
| notify_customer | true |
| notify_admin | true |

## Safety

**Customers are never suspended based on an unverified webhook or temporary provider outage.** Webhook signatures are verified before any state change. Dunning is configurable per organization.

## API Endpoints

- `POST /api/v1/billing/dunning/policies`
- `GET /api/v1/billing/dunning/policies`
- `POST /api/v1/billing/dunning/schedule`
