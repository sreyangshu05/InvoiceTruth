# PayMatch Deployment Guide

## Prerequisites

- PostgreSQL with migrations applied through `head` (includes `0021_paymatch`, `0022_paymatch_rls`, `0037_paymatch_owner_access`, `0038_paymatch_transaction_match_metadata`)
- Row-Level Security (`app.tenant_id`) enforced on application database connections
- API security baseline configured (`INVOICETRUTH_SESSION_SECRET`, `INVOICETRUTH_WEB_ORIGIN`, optional `INVOICETRUTH_ALLOWED_CLIENT_IPS`)

## Migrations

```powershell
backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
```

## Observability & Prometheus Metrics

PayMatch exposes Prometheus metrics via `prometheus_client` in [`backend/src/invoicetruth/paymatch/metrics.py`](../../backend/src/invoicetruth/paymatch/metrics.py) using `PAYMATCH_REGISTRY`, including:

- `paymatch_payments_created_total`
- `paymatch_payments_approved_total`
- `paymatch_payments_executed_total`
- `paymatch_payments_allocated_total`
- `paymatch_obligations_created_total`
- `paymatch_bank_statements_uploaded_total`
- `paymatch_bank_transactions_imported_total`
- `paymatch_reconciliation_sessions_run_total`
- `paymatch_reconciliation_matches_created_total`
- `paymatch_reconciliation_exceptions_created_total`
- `paymatch_settlements_verified_total`
- `paymatch_refunds_created_total`

## Frontend Workspaces

All PayMatch UI workspaces are located in [`apps/web/src/pages/paymatch/`](../../apps/web/src/pages/paymatch/) (11 files, including `PayMatchDashboardPage.tsx`, `PaymentManagementPage.tsx`, `PaymentObligationsPage.tsx`, `BankStatementReconciliationPage.tsx`, `MatchingInvestigationPage.tsx`, and `FinancialAccountsPage.tsx`).

## Rollout Verification

1. Verify `/healthz` responds `200`.
2. Run PayMatch verification tests: `backend\.venv\Scripts\python.exe -m pytest backend\tests\test_paymatch_*.py -q`.
3. Confirm `Content-Security-Policy` and CSRF headers are active on payment endpoints.
