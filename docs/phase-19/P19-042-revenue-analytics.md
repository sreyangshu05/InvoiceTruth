# P19-042 — Revenue Analytics & Subscription Intelligence

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-042  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/revenue_analytics_service.py`

## Implemented Functionality

| Metric | Status | Details |
|--------|--------|---------|
| MRR | ✅ | `RevenueSnapshot.mrr` |
| ARR | ✅ | `RevenueSnapshot.arr` |
| New subscriptions | ✅ | `RevenueSnapshot.new_subscriptions` |
| Active subscriptions | ✅ | `RevenueSnapshot.active_subscriptions` |
| Trial conversions | ✅ | MRR movement type = reactivation/new_business |
| Churn | ✅ | `ChurnEvent` entity |
| Expansion revenue | ✅ | MRR movement type = expansion |
| Contraction revenue | ✅ | MRR movement type = contraction |
| ARPA | ✅ | `RevenueSnapshot.arpa` |
| LTV estimates | ✅ | `RevenueSnapshot.ltv_estimate` |
| Payment recovery | ✅ | `RevenueSnapshot.recovered_mrr` |
| Outstanding receivables | ✅ | `RevenueSnapshot.outstanding_receivables` |

## Metric Definitions

- **Booked subscription value** — Total contract value of active subscriptions
- **Invoiced amounts** — Total of issued invoices
- **Collected cash** — Total of settled payments
- **Recognized revenue** — Revenue recognized over service period

**Estimates are clearly identified as estimates, not audited financial results.** LTV is marked as `ltv_estimate`.

## Revenue Categories

| Category | MRR Movement Type |
|----------|-------------------|
| New business | `new_business` |
| Expansion (upgrade) | `expansion` |
| Contraction (downgrade) | `contraction` |
| Churn | `churn` |
| Reactivation | `reactivation` |
| Proration | `proration` |

## Churn Tracking

| Field | Purpose |
|-------|---------|
| churn_type | voluntary / involuntary / downgrade / non_renewal |
| mrr_lost | MRR lost |
| reason | Optional reason |
| feedback | Optional customer feedback |
| win_back_attempted | Whether win-back was tried |
| win_back_successful | Whether win-back succeeded |

## API Endpoints

- `GET /api/v1/billing/analytics/revenue`
- `GET /api/v1/billing/analytics/mrr/movements`
- `GET /api/v1/billing/analytics/churn/events`
- `GET /api/v1/billing/analytics/cohorts`
- `GET /api/v1/billing/analytics/ltv/estimate`
