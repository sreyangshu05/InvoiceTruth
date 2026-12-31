# InvoiceTruth Dashboard API Contracts

**Prompt:** P05-011 — Dashboard API Contract & Data Integration Foundation  
**Phase:** 05 — Core Application Shell, Navigation & Dashboard Foundation  
**Status:** Original examples remain proposals; current implementation is recorded in section 5  
**Date:** 2026-12-06

## 1. Current Backend State

Identity and organization endpoints require a valid server session; a complete live browser OIDC flow remains unverified. The dashboard summary, document measures, payment/reconciliation/workflow aggregates, daily payment trend, and capability-gated activity feed are implemented. Notification list/actions are provided by the Notifications API; the dashboard does not fabricate data where an authoritative source is absent.

The repository contains route definitions for:

| Endpoint | Method | Status |
|---|---|---|
| GET /api/v1/users/me | Defined; denied without session | Current user profile |
| GET /api/v1/organizations/users/me/memberships | Defined; fail-closed | User's org memberships |
| GET /api/v1/organizations/{id} | Defined; fail-closed | Org details |
| GET /api/v1/organizations/{id}/dashboard/summary | Implemented; requires active tenant and `organization.read` | Available metrics are sourced from tenant records and gated by their domain capabilities; unsupported values are null |
| GET /api/v1/organizations/{id}/dashboard/metrics/documents-received | Implemented; explicit UTC date range and `document.read` | Tenant-scoped uploaded-document count |
| GET /api/v1/organizations/{id}/dashboard/metrics/documents-awaiting-processing | Implemented; as-of snapshot and `document.read` | Tenant-scoped uploaded/pending processing count |
| GET /api/v1/organizations/{id}/dashboard/activity | Implemented for successful DocumentHub events with `document.read`, plus identity/workflow audit events with `audit.read`; explicit UTC range | Tenant-scoped, minimized event list |

The three general-purpose routes below remain proposals and must not be treated as approved API requirements or implemented endpoints.

The implemented document-specific measure is separate from those proposal examples:

```text
GET /api/v1/organizations/{organization_id}/dashboard/metrics/documents-received
    ?period_start=YYYY-MM-DD&period_end=YYYY-MM-DD
```

Both dates are required and inclusive UTC calendar dates. The response contains the active organization ID, count, period boundaries, `time_zone: "UTC"`, and `as_of`. The server checks the active tenant and `document.read`, counts non-deleted records whose lifecycle indicates upload completion, and rejects an inverted date range. No default date window is assumed.

The approved Documents Awaiting Processing measure is an as-of snapshot:

```text
GET /api/v1/organizations/{organization_id}/dashboard/metrics/documents-awaiting-processing
```

The response contains the active organization ID, count, and `as_of`. The server requires `document.read` and counts non-deleted active-tenant documents when `processing_status` is `pending`, or when the document is uploaded and processing has not started (`processing_status` is null). Completed, failed, deleted and other lifecycle states are not reported as awaiting processing.

The dashboard also reads the document activity stream for the same selected period:

```text
GET /api/v1/organizations/{organization_id}/dashboard/activity
    ?period_start=YYYY-MM-DD&period_end=YYYY-MM-DD&limit=10
```

The server requires `document.read`, filters successful document audit events and their documents to the active tenant, and returns generic actor labels and document IDs without filenames, email addresses, audit reason codes or correlation IDs. The period uses inclusive UTC calendar dates; `limit` is bounded from 1 to 25.

## 2. Proposed Dashboard API Routes

### 2.1 GET /api/v1/dashboard/summary

Returns organization-scoped KPI summary data.

**Request:**
```
GET /api/v1/dashboard/summary
Authorization: Session cookie
```

**Response:**
```json
{
  "items": [
    {
      "label": "Documents Received",
      "value": "142",
      "currency": null,
      "status": "normal",
      "href": "/t/{orgSlug}/documents"
    },
    {
      "label": "Outstanding Payables",
      "value": "84500.00",
      "currency": "USD",
      "status": "warning",
      "href": "/t/{orgSlug}/payments"
    }
  ],
  "nextCursor": null,
  "hasMore": false
}
```

### 2.2 GET /api/v1/dashboard/activity

Returns organization-scoped recent activity feed.

**Request:**
```
GET /api/v1/dashboard/activity?cursor=...
```

**Response:**
```json
{
  "items": [
    {
      "id": "evt-001",
      "type": "document.uploaded",
      "actor": "user@example.com",
      "action": "Uploaded supplier invoice",
      "objectReference": "INV-1042",
      "timestamp": "2026-12-02T10:30:00Z"
    }
  ],
  "nextCursor": "cursor-123",
  "hasMore": true
}
```

### 2.3 GET /api/v1/dashboard/reconciliation

Returns organization-scoped reconciliation state breakdown.

**Request:**
```
GET /api/v1/dashboard/reconciliation
```

**Response:**
```json
{
  "cohortSize": 150,
  "states": [
    { "state": "candidate", "count": 45 },
    { "state": "matched", "count": 80 },
    { "state": "discrepant", "count": 15 },
    { "state": "resolved", "count": 10 }
  ],
  "asOf": "2026-12-02T10:00:00Z"
}
```

## 3. Organization Scoping Requirements

Every dashboard request must:

- Use verified organization context from the authenticated session.
- Filter all data by `organization_id` from the active membership.
- Return 403 if the user lacks an active membership in the requested organization.
- Never leak another organization's data in counts, amounts, or activity.

## 4. Field Visibility by Permission

| Field | Required Permission |
|---|---|
| Document counts | documents.read |
| Financial amounts | payments.read |
| Reconciliation states | documents.read |
| Approval counts | documents.read |

## 5. Implementation Status

| Component | Status |
|---|---|
| `GET /api/v1/organizations/{organization_id}/dashboard/summary` | Implemented; requires authenticated active tenant and `organization.read` capability |
| `GET /api/v1/organizations/{organization_id}/dashboard/metrics/documents-received` | Implemented; requires explicit UTC period, authenticated active tenant and `document.read` capability |
| `GET /api/v1/organizations/{organization_id}/dashboard/metrics/documents-awaiting-processing` | Implemented as an as-of snapshot; requires active tenant and `document.read` capability |
| `GET /api/v1/organizations/{organization_id}/dashboard/activity` | Implemented for DocumentHub events with `document.read` and identity/workflow audit events with `audit.read`; requires explicit UTC period |
| Summary response schema | Implemented in `api/routes/dashboard.py`; returns `status=unavailable`, `reason_code=dashboard_aggregates_not_implemented`, `metrics=null` |
| KPI/activity/reconciliation data | Not implemented; no business data sources exist |
| Tenant context enforcement | Uses authenticated session and `resolve_tenant_context`; SQLite API tests cover A allow/B deny |
| Documents Received measure | Counts completed-upload lifecycle records by `created_at` within the requested UTC period; SQLite tests cover date/state exclusion, tenant scoping, invalid period and active-tenant denial |
| Documents Awaiting Processing | Counts `processing_status=pending` or uploaded documents with no processing state; SQLite tests cover authorization, lifecycle exclusion, soft delete and tenant scope |
| Recent Activity | Returns successful DocumentHub events to `document.read` members and identity/workflow audit events to `audit.read` members. The response minimizes actor data and does not include raw audit payloads. |

## 6. Related Documents

- [Dashboard Information Architecture](./dashboard-information-architecture.md)
- [Dashboard Metric Definitions](./dashboard-metric-definitions.md)
- [Dashboard Data Requirements](./dashboard-data-requirements.md)
- [Tenant Context Resolution (P04-014)](../application-shell/tenant-context-resolution.md)
