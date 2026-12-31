# InvoiceTruth Dashboard Metric Definitions

**Prompt:** P05-010 — Dashboard Information Architecture & Business Overview Design  
**Phase:** 05 — Core Application Shell, Navigation & Dashboard Foundation  
**Status:** Approved for implementation  
**Date:** 2026-12-02

## 1. Metric Definition Standards

Every dashboard metric must define:

| Field | Description |
|---|---|
| Name | Human-readable metric label |
| Formula | Exact calculation method |
| Source | Authoritative data source (table, API, job) |
| Permission Scope | Which roles can view this metric |
| Time Basis | What date field drives the metric |
| Freshness | How current the data is |
| Owner | Responsible party for metric accuracy |

## 2. Business Overview Metrics

### 2.1 Documents Received

| Field | Value |
|---|---|
| Name | Documents Received |
| Formula | Count of documents uploaded in the period |
| Source | Documents table |
| Permission | organization.read |
| Time Basis | upload_date |
| Freshness | Real-time on upload |
| Owner | Document ingestion |

### 2.2 Documents Awaiting Processing

| Field | Value |
|---|---|
| Name | Documents Awaiting Processing |
| Formula | Count of documents with status = 'pending' or 'uploaded' |
| Source | Documents table |
| Permission | documents.read |
| Time Basis | updated_at |
| Freshness | Real-time |
| Owner | Document processing |

**Implementation mapping:** The as-of snapshot counts non-deleted documents in the active tenant whose `processing_status` is `pending`, or whose lifecycle is `uploaded` and `processing_status` is null. The endpoint requires `document.read` and returns `as_of`. Completed, failed, deleted, and other lifecycle states are excluded. The schema does not provide a distinct `updated_at` freshness field for this count; the response timestamp is the query time.

### 2.3 Reconciliation Progress

| Field | Value |
|---|---|
| Name | Reconciliation Progress |
| Formula | (Matched records / Eligible cohort) × 100 |
| Source | Reconciliation records |
| Permission | documents.read |
| Time Basis | reconciliation_date |
| Freshness | After reconciliation job completes |
| Owner | Reconciliation engine |

**Note:** A percentage is allowed only when both numerator and denominator are authoritative and the cohort is complete.

**Implementation mapping:** The user selects inclusive `period_start` and `period_end` dates. They are interpreted as UTC calendar dates. The current document model's `created_at` is used as the upload timestamp; records in `uploaded`, `processing`, `processing_failed`, `ready`, or `archived` lifecycle states count, while soft-deleted and incomplete/failed uploads do not. No period is silently selected for the user.

## 3. Financial Overview Metrics

### 3.1 Invoice Amounts Recorded

| Field | Value |
|---|---|
| Name | Invoice Amounts Recorded |
| Formula | Sum of invoice total amounts for uploaded invoices |
| Source | Invoice records |
| Permission | documents.read |
| Currency | Grouped by ISO currency code |
| Time Basis | invoice_date |
| Freshness | Real-time on upload |
| Owner | Document ingestion |

### 3.2 Payments Recorded

| Field | Value |
|---|---|
| Name | Payments Recorded |
| Formula | Sum of matched payment amounts |
| Source | Payment records |
| Permission | payments.read |
| Currency | Grouped by ISO currency code |
| Time Basis | payment_date |
| Freshness | After bank import completes |
| Owner | Payment processing |

### 3.3 Outstanding Amounts

| Field | Value |
|---|---|
| Name | Outstanding Amounts |
| Formula | Sum of invoice totals minus matched payments |
| Source | Invoice and payment records |
| Permission | payments.read |
| Currency | Grouped by ISO currency code |
| Time Basis | As of snapshot |
| Freshness | After reconciliation completes |
| Owner | Reconciliation engine |

**Note:** Never sum across currencies. Group by ISO currency or require a currency filter.

## 4. Operational Overview Metrics

### 4.1 Pending Approvals

| Field | Value |
|---|---|
| Name | Pending Approvals |
| Formula | Count of approval-requested items awaiting decision |
| Source | Approval records |
| Permission | documents.read |
| Time Basis | requested_at |
| Freshness | Real-time |
| Owner | Approval workflow |

### 4.2 Delivery Evidence Awaiting Review

| Field | Value |
|---|---|
| Name | Delivery Evidence Awaiting Review |
| Formula | Count of delivery records with status = 'pending_review' |
| Source | Delivery records |
| Permission | documents.read |
| Time Basis | received_at |
| Freshness | Real-time |
| Owner | Delivery capture |

## 5. Anti-Misrepresentation Rules

1. **Missing data ≠ zero.** A missing, stale or partial measure is labeled, not rendered as zero.
2. **No cross-currency sums.** Never sum unlike currencies or infer FX.
3. **Match ≠ reconciliation.** A candidate match is not proof of reconciliation.
4. **Receivables unavailable.** AR/O2C is outside V1; omit the widget rather than show zero.
5. **Dashboard ≠ authorization.** A dashboard amount never authorizes payment.

## 6. Related Documents

- [Dashboard Information Architecture](./dashboard-information-architecture.md)
- [Dashboard Data Requirements](./dashboard-data-requirements.md)
- [Dashboard API Contracts](./dashboard-api-contracts.md)
- [Money and Currency Policy (architecture)](../architecture/money-and-currency-policy.md)
