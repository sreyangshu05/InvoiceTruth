# Billing Operations Runbook

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Document:** `docs/phase-19/operations-runbook.md`

## Overview

Operations guide for InvoiceTruth Billing & Subscription Management. Free-tier deployment: test mode providers, Postgres database, filesystem storage, local PDF generation.

## Configuration

### Environment Variables (Free Tier)

| Variable | Default | Description |
|----------|---------|-------------|
| `INVOICETRUTH_ENVIRONMENT` | development | deployment environment |
| `INVOICETRUTH_DATABASE_URL` | required | PostgreSQL connection |
| `INVOICETRUTH_INTEGRATION_RAZORPAY_ENABLED` | false | Razorpay test mode |
| `INVOICETRUTH_INTEGRATION_RAZORPAY_ENVIRONMENT` | test | test/production |
| `INVOICETRUTH_INTEGRATION_STRIPE_ENABLED` | false | Stripe test mode |
| `INVOICETRUTH_INTEGRATION_CASHFREE_ENABLED` | false | Cashfree test mode |
| `INVOICETRUTH_INTEGRATION_PAYPAL_ENABLED` | false | PayPal test mode |
| `INVOICETRUTH_QUEUE_ADAPTER` | postgres | Postgres job queue |

## Database Migrations

```bash
# Run migrations
cd backend
python scripts/db-migrate.py

# Reset database (development only)
python scripts/db-reset.py

# Seed database
python scripts/db-seed.py
```

## Service Operations

### Start API
```bash
cd backend
python -m invoicetruth.api.app
```

### Check Health
```bash
curl http://127.0.0.1:8000/healthz
```

## Common Tasks

### Create a Plan
```bash
curl -X POST /api/v1/billing/plans \
  -H "Authorization: Bearer <token>" \
  -d '{"name": "Starter Monthly", "interval": "month", "price": 999}'
```

### Create a Subscription
```bash
curl -X POST /api/v1/billing/subscriptions \
  -H "Authorization: Bearer <token>" \
  -d '{"billing_account_id": "...", "plan_id": "...", "price_id": "...", "quantity": 1}'
```

### Process a Payment
```bash
curl -X POST /api/v1/billing/payments/intent \
  -H "Authorization: Bearer <token>" \
  -d '{"billing_account_id": "...", "amount": "999.00", "currency": "INR"}'
```

### Generate Invoice PDF
```bash
curl -X GET /api/v1/billing/invoices/{id}/pdf \
  -H "Authorization: Bearer <token>" \
  --output invoice.pdf
```

### Handle Payment Failure (Dunning)
1. Webhook `payment.failed` received
2. Signature verified
3. Subscription set to `past_due`
4. Dunning event scheduled per policy
5. Customer notified (Phase 18 integration pending)

### Refund a Payment
```bash
curl -X POST /api/v1/billing/payments/{attempt_id}/refund \
  -H "Authorization: Bearer <token>" \
  -d '{"amount": "500.00", "reason": "customer_request"}'
```

### View Billing Ledger
```bash
curl -X GET /api/v1/billing/admin/ledger \
  -H "Authorization: Bearer <token>"
```

## Troubleshooting

| Issue | Likely Cause | Resolution |
|-------|-------------|------------|
| Webhook returns 401 | Invalid signature | Check webhook secret config |
| Payment fails | No provider configured | Enable provider in settings |
| Invoice PDF missing | Generation failed | Check reportlab installation |
| Quota exceeded | Limit reached | Check entitlement status |
| Tenant isolation violation | Missing org context | Verify authentication |

## Security

- All providers disabled by default — enable only after testing
- Webhook signatures must be verified before processing
- No raw card data stored — tokenized methods only
- Capability-based access control on all endpoints

## Backup & Recovery

- Billing ledger is append-only — never delete
- Subscription history is immutable — never delete
- Database backups should include all billing tables
- Point-in-time recovery recommended for financial data
