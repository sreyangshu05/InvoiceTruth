# Billing API Reference (Phase 19)

Manual API reference supplementing `/api/openapi.json` for InvoiceTruth Billing routes (`backend/src/invoicetruth/billing/api/routes/`).

| Route Module | Domain |
| :--- | :--- |
| `products.py` | Product catalog management |
| `prices.py` | Pricing tiers & billing intervals |
| `addons.py` | Optional subscription add-ons |
| `coupons.py` / `discounts.py` | Promotional coupons & discounts |
| `subscriptions.py` | Tenant subscription lifecycle |
| `usage.py` | Usage metering & quota tracking |
| `invoices.py` | Invoice generation & PDF download (`render_invoice_pdf`) |
| `payments.py` | Payment attempts & settlement |
| `tax.py` | Tax calculation & GSTIN format validation |
| `webhooks.py` | Provider webhooks (`verify_billing_webhook` HMAC + replay guard) |
| `analytics.py` | Revenue & churn analytics |
| `admin.py` | Billing administration endpoints |

## Security & Entitlements

- All mutations require authenticated session + `X-CSRF-Token`.
- Provider webhooks are verified via HMAC-SHA256 and `PersistentWebhookIdempotencyStore`.
- Usage quotas are enforced via `enforce_usage_entitlement()` (returns HTTP `402 entitlement_quota_exceeded`).
