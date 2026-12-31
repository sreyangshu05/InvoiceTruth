# P19-031 to P19-036 — Payment Collection & Financial Operations

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompts:** P19-031 to P19-036  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/payment_service.py`

## P19-031 — Payment Provider Adapter Architecture

| Capability | Status | Details |
|------------|--------|---------|
| Provider abstraction | ✅ | Adapter pattern via IntegrationHub |
| Razorpay | ✅ | Test mode supported |
| Cashfree | ✅ | Test mode supported |
| Stripe | ✅ | Test mode supported |
| PayPal | ✅ | Test mode supported |
| Checkout | ✅ | Provider-hosted checkout |
| Authorization | ✅ | Payment attempt lifecycle |
| Capture | ✅ | Authorized → captured |
| Recurring payments | ✅ | Where authorized + regulated |
| Refunds | ✅ | Full/partial via provider |
| Payment status | ✅ | Attempt status tracking |
| Webhooks | ✅ | Signature-verified endpoints |
| Reconciliation | ✅ | `get_reconciliation_report()` |

## Provider Configuration

All providers disabled by default (free tier / test mode). Configure via environment variables:
- `INVOICETRUTH_INTEGRATION_RAZORPAY_ENABLED`
- `INVOICETRUTH_INTEGRATION_STRIPE_ENABLED`
- `INVOICETRUTH_INTEGRATION_CASHFREE_ENABLED`
- `INVOICETRUTH_INTEGRATION_PAYPAL_ENABLED`

**No live provider credentials configured.** Test/sandbox modes only.

## P19-032 — Customer Checkout & Payment Collection

| Capability | Status | Details |
|------------|--------|---------|
| Initial subscription payment | ✅ | `create_payment_intent()` |
| Renewal payment | ✅ | `process_renewal()` |
| Invoice payment | ✅ | Payment intent linked to invoice |
| One-time charge | ✅ | Payment intent without subscription |
| Payment confirmation | ✅ | Webhook `payment.captured` |
| Payment failure | ✅ | Webhook `payment.failed` |
| Payment cancellation | ✅ | Attempt status = cancelled |
| Provider-hosted checkout | ✅ | Tokenized payment methods |
| No raw card/CVV storage | ✅ | Only `provider_payment_method_id` |

## P19-033 — Recurring Payment & Renewal Engine

| Capability | Status | Details |
|------------|--------|---------|
| Renewal scheduling | ✅ | `schedule_renewal()` |
| Billing period calculation | ✅ | `_calculate_period_end()` |
| Payment authorization | ✅ | Via payment intent |
| Provider recurring-payment | ✅ | Where supported |
| Customer consent | ✅ | Subscription creation = consent |
| Retry policies | ✅ | Dunning policy |
| Renewal confirmation | ✅ | Webhook handling |
| Renewal failure | ✅ | Failed → dunning |

**No hidden or unauthorized recurring charges.** All renewals require valid payment authorization.

## P19-034 — Payment Webhook & Transaction Processing

| Capability | Status | Details |
|------------|--------|---------|
| Signature verification | ✅ | HMAC-SHA256 per provider |
| Event normalization | ✅ | `_parse_webhook_event()` |
| Idempotency | ✅ | `BillingWebhookEvent` table |
| Replay protection | ✅ | Duplicate event_id rejected |
| Event ordering | ✅ | Sequential processing |
| State transitions | ✅ | initiated → pending → authorized → captured → settled |
| Transaction references | ✅ | `provider_payment_id`, `provider_transaction_id` |
| Reconciliation | ✅ | `get_reconciliation_report()` |

## Payment States Distinguished

`initiated` → `pending` → `authorized` → `captured` → `processing` → `settled` → {`failed`, `refunded`, `reversed`, `cancelled`, `disputed`}

**No paid subscription activated based solely on an unverified browser redirect.**

## P19-035 — Refund, Credit Note & Billing Adjustment

| Capability | Status | Details |
|------------|--------|---------|
| Full refunds | ✅ | `create_refund()` up to payment amount |
| Partial refunds | ✅ | Multiple refunds tracked |
| Credits | ✅ | Credit notes |
| Billing adjustments | ✅ | `BillingAdjustment` entity |
| Failed refund attempts | ✅ | Refund status = failed |
| Refund status tracking | ✅ | pending/processing/succeeded/failed/cancelled |
| Adjustment approval | ✅ | `approval_by`, `approval_at` |
| Original records preserved | ✅ | Invoices/payments never modified |

**Adjustments cannot be performed by unauthorized users** — requires `financial.adjust` capability.

## P19-036 — Billing Ledger & Reconciliation

| Capability | Status | Details |
|------------|--------|---------|
| Invoices issued | ✅ | `entry_type = invoice_issued` |
| Payments received | ✅ | `entry_type = payment_received` |
| Credits | ✅ | `entry_type = credit_note_issued` |
| Refunds | ✅ | `entry_type = refund_issued` |
| Adjustments | ✅ | `entry_type = adjustment` |
| Outstanding receivables | ✅ | `Invoice.amount_due` |
| Provider references | ✅ | `provider_payment_id` on attempts |
| Accounting-safe relationships | ✅ | `reference_type` + `reference_id` |

## Critical Boundaries

- **Collected cash ≠ recognized revenue** — tracked separately
- **PayMatch ≠ InvoiceTruth ledger** — PayMatch reconciles customer's own transactions; InvoiceTruth Billing is the SaaS system of record
- **Never conflate** the two systems' financial records

## API Endpoints

- `POST/GET /api/v1/billing/payment-methods`
- `POST /api/v1/billing/payments/intent`
- `POST /api/v1/billing/payments/{id}/process`
- `POST /api/v1/billing/payments/{id}/refund`
- `GET /api/v1/billing/payments/{id}`
- `GET /api/v1/billing/admin/ledger`
- `GET /api/v1/billing/admin/reconciliation`
- `POST /api/v1/webhooks/billing/{provider}`
