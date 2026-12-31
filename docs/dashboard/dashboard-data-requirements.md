# InvoiceTruth Dashboard Data Requirements

**Prompt:** P05-010 — Dashboard Information Architecture & Business Overview Design  
**Phase:** 05 — Core Application Shell, Navigation & Dashboard Foundation  
**Status:** Historical requirements inventory; current implementation is in the [Phase 05 dashboard validation](./phase-05-dashboard-validation.md)
**Date:** 2026-12-29

## 1. Data Sources

The dashboard consumes data from the following backend sources:

| Data Source | Endpoint | Status | Notes |
|---|---|---|---|
| User profile | GET /api/v1/users/me | Implemented | Current user identity |
| Organization memberships | GET /api/v1/organizations/users/me/memberships | Implemented | User's org memberships |
| Organization details | GET /api/v1/organizations/{id} | Implemented | Org metadata |
| Dashboard summary | `GET /api/v1/organizations/{id}/dashboard/summary` | Implemented with capability-gated source metrics | Returns unavailable fields as null; document and payment measures use their authoritative tenant-scoped records |
| Activity feed | `GET /api/v1/organizations/{id}/dashboard/activity` | Implemented for available audit sources | DocumentHub events require `document.read`; identity/workflow audit events require `audit.read`; UTC period and active tenant are enforced |
| Reconciliation data | Implemented | Available | Tenant-scoped PayMatch summary and trend measures |
| Workspace search | `GET /api/v1/search` | Implemented for available record sources | Documents, entities, purchase orders/invoices, obligations, payments, and assigned tasks with per-domain capability checks |
| Documents Received dashboard measure | `GET /api/v1/organizations/{id}/dashboard/metrics/documents-received` | Implemented | Requires `document.read` and an explicit inclusive UTC date range; no default period is assumed |
| Documents Awaiting Processing measure | `GET /api/v1/organizations/{id}/dashboard/metrics/documents-awaiting-processing` | Implemented | As-of snapshot of active-tenant uploaded or pending processing documents; requires `document.read` |
| Payment data | Implemented | Available | PayMatch source APIs provide obligations, payment totals, reconciliation measures, and daily payment trend values |

## 2. Development Data Strategy

Dashboard values continue to avoid mock data, hardcoded statistics, and development fixtures.

- Dashboard components fetch real data from existing backend APIs where available:
  - `GET /api/v1/users/me` — current user profile
  - `GET /api/v1/organizations/users/me/memberships` — user's organization memberships
  - `GET /api/v1/organizations/slug/{slug}` — organization details by slug
- Metrics without an authoritative backend source or required capability display a clear unavailable state instead of fabricated values.
- No `DevelopmentNotice` component or mock fixture data is used.
- No values are fabricated, hardcoded, or presented as real business data.

## 3. Data Requirements by Widget

### 3.1 KPI Cards

| Widget | Required Fields | Source |
|---|---|---|
| Documents Received | count, period, freshness | Tenant-scoped document metric API (implemented; explicit UTC period required) |
| Documents Awaiting Processing | count, as_of | Tenant-scoped snapshot API (implemented; requires `document.read`) |
| Reconciliation Progress | matched, total, percentage, cohort | Tenant-scoped PayMatch aggregates (implemented) |
| Outstanding Amounts | amount, currency, as_of | Tenant-scoped obligations (implemented) |
| Pending Approvals | count, period | Capability-gated WorkflowFlow source where available |

### 3.2 Activity Feed

| Widget | Required Fields | Source |
|---|---|---|
| Recent Activity | events[], event time, minimized actor, authorized destination | Document, identity, and workflow audit sources are implemented; additional domains remain source/policy gated |

### 3.3 Charts

| Widget | Required Fields | Source |
|---|---|---|
| Reconciliation Status | states[], denominator | Backend (pending) |
| Financial Trend | points[], currency, period | Backend (pending) |

## 4. Organization Scoping

Every dashboard request MUST:

- Use verified organization context from the session.
- Filter data by the active organization ID.
- Never request or display another organization's records.
- Revalidate permissions on every refresh.

## 5. Error Handling

| Scenario | Behavior |
|---|---|
| API unavailable | Show ErrorState with retry action |
| Partial data | Label as partial, show what's missing |
| Stale data | Show last successful update timestamp |
| Permission changed | Clear unauthorized values, re-query scope |
| Empty result | Show EmptyState with relevant next action |

## 6. Related Documents

- [Dashboard Information Architecture](./dashboard-information-architecture.md)
- [Dashboard Metric Definitions](./dashboard-metric-definitions.md)
- [Dashboard API Contracts](./dashboard-api-contracts.md)
- [Application Shell Architecture](./application-shell-architecture.md)
