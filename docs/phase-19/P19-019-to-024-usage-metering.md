# P19-019 to P19-024 — Usage Metering & Billable Resource Management

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompts:** P19-019 to P19-024  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/usage_metering_service.py`

## Measurable InvoiceTruth Activities

| Metric | Unit | Billable | Source |
|--------|------|----------|--------|
| Documents uploaded | count | Yes | documenthub |
| Documents stored | GB | Yes | documenthub |
| OCR pages processed | pages | Yes | truthocr |
| OCR jobs completed | count | Yes | truthocr |
| Reconciliation operations | count | Yes | paymatch integration |
| API requests | count | Yes | API gateway |
| Active users | count | Yes | identity |
| Integration synchronizations | count | Yes | integrationhub |
| Storage consumed | GB | Yes | object storage |
| Advanced reporting operations | count | Yes | analytics |

## Usage Event Model

| Field | Purpose |
|-------|---------|
| organization_id | Tenant ownership |
| subscription_id | Linked subscription |
| event_type | Type of event |
| metric_name | documents / ocr_pages / api_calls / etc. |
| quantity | Decimal amount |
| unit | Unit of measure |
| idempotency_key | Duplicate prevention |
| source_module | Originating module |
| correlation_id | Request trace |
| timestamp | Event timestamp (preserved) |
| received_at | When received |
| billable | Whether billable |
| price_id | Linked price for usage billing |

## Implemented Functionality

| Capability | P19 | Status | Details |
|------------|-----|--------|---------|
| Usage event collection | P19-020 | ✅ | `record_usage_event()` with idempotency, schema validation, tenant context |
| Usage aggregation | P19-021 | ✅ | `aggregate_usage()` daily/monthly/billing-period |
| Quota enforcement | P19-022 | ✅ | `enforce_quota()` with row-level locking |
| Usage forecasting | P19-023 | ✅ | `forecast_usage()` linear prediction |
| Threshold alerts | P19-023 | ✅ | `check_threshold_alerts()` at 50/75/90/100% |
| Usage correction | P19-024 | ✅ | `correct_usage()` with compensating records |
| Usage dispute | P19-024 | ✅ | `dispute_usage()` / `resolve_usage()` |

## Key Rules

- **No billing for attempted events** — only successful, `billable=True` events are aggregated
- **No frontend-trusted usage** — all events recorded via internal authenticated sources
- **Idempotency** — `idempotency_key` prevents double-counting
- **Never silently modify history** — corrections stored in `UsageEvent.meta_data`
- **Late-arriving events** — supported via timestamp-based aggregation

## API Endpoints

- `POST /api/v1/billing/usage/events`
- `POST /api/v1/billing/usage/events/batch`
- `GET /api/v1/billing/usage/events`
- `POST /api/v1/billing/usage/aggregates/finalize`
- `GET /api/v1/billing/usage/aggregates`
- `GET /api/v1/billing/usage/summary`
- `GET /api/v1/billing/usage/quota/status`
- `POST /api/v1/billing/usage/quota/check`
- `POST /api/v1/billing/usage/quota/consume`
- `POST /api/v1/billing/usage/quota/enforce`
- `POST /api/v1/billing/usage/quota/release`
- `GET /api/v1/billing/usage/forecast/{metric_name}`
- `GET /api/v1/billing/usage/alerts`
- `POST /api/v1/billing/usage/events/{id}/correct`
- `POST /api/v1/billing/usage/events/{id}/dispute`
- `POST /api/v1/billing/usage/events/{id}/resolve`
