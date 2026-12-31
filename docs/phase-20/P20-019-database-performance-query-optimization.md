# P20-019 — Database Performance & Query Optimization

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-019  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth uses PostgreSQL as its primary database with proper indexing on all tenant tables, Alembic migrations for schema management, and Decimal-safe monetary fields. However, no production performance baselines, slow query analysis, or index tuning have been performed.

**Overall database performance posture: 6/10 — Well-designed schema with proper indexes; missing performance baselines, query monitoring, and index tuning.**

---

## 2. Database Schema Overview

| Table | Approx. Size | Primary Indexes | Query Patterns | Expected Performance |
|-------|-------------|-----------------|----------------|---------------------|
| `organizations` | 1K-10K | `id` (PK) | Lookup by ID | < 10ms |
| `users` | 10K-100K | `id` (PK), `email` | Lookup by ID/email | < 10ms |
| `memberships` | 10K-100K | `organization_id`, `user_id` | List by org/user | < 50ms |
| `billing_accounts` | 10K-100K | `organization_id`, `status` | List by org + status | < 50ms |
| `subscriptions` | 100K-1M | `organization_id`, `status`, `current_period_end` | List by org + status | < 100ms |
| `invoices` | 100K-1M | `organization_id`, `status`, `due_date` | List by org + status | < 100ms |
| `payment_attempts` | 100K-1M | `billing_account_id`, `status`, `provider_payment_id` | List by account + status | < 100ms |
| `usage_events` | 1M-10M | `organization_id`, `timestamp`, `metric_name` | Aggregate by org + period | < 500ms |
| `subscription_history` | 10K-100K | `subscription_id`, `created_at` | History by subscription | < 50ms |
| `entitlements` | 1K-10K | `organization_id`, `feature_key` | Check by org + feature | < 10ms |
| `revenue_snapshots` | 1K-10K | `organization_id`, `date` | Snapshot by org + date | < 10ms |
| `documents` | 100K-1M | `organization_id`, `status`, `created_at` | List by org + status | < 200ms |
| `credit_notes` | 10K-100K | `invoice_id`, `status` | List by invoice | < 50ms |
| `refunds` | 10K-100K | `payment_attempt_id`, `status` | List by payment | < 50ms |
| `billing_ledger` | 100K-1M | `organization_id`, `created_at` | List by org + date | < 200ms |
| `dunning_events` | 10K-100K | `subscription_id`, `status` | List by sub + status | < 50ms |
| `usage_aggregates` | 10K-100K | `organization_id`, `period_start`, `period_end` | Aggregate by org + period | < 100ms |
| `billing_webhook_events` | 1K-10K | `provider`, `event_id` | Lookup by provider + event | < 10ms |

---

## 3. Index Strategy

### 3.1 Existing Indexes by Table

| Table | Index | Purpose | Status |
|-------|-------|---------|--------|
| `billing_accounts` | `ix_billing_accounts_org` | Lookup by organization | ✅ Implemented |
| `billing_accounts` | `ix_billing_accounts_status` | Filter by status | ✅ Implemented |
| `subscriptions` | `ix_subscriptions_billing_account` | Lookup by billing account | ✅ Implemented |
| `subscriptions` | `ix_subscriptions_org` | Lookup by organization | ✅ Implemented |
| `subscriptions` | `ix_subscriptions_status` | Filter by status | ✅ Implemented |
| `subscriptions` | `ix_subscriptions_period` | Query by period end | ✅ Implemented |
| `invoices` | `ix_invoices_billing_account_status` | Filter by account + status | ✅ Implemented |
| `invoices` | `ix_invoices_org_status` | Filter by org + status | ✅ Implemented |
| `invoices` | `ix_invoices_due_date` | Query by due date | ✅ Implemented |
| `invoices` | `ix_invoices_subscription` | Lookup by subscription | ✅ Implemented |
| `invoices` | `ix_invoices_number` | Lookup by invoice number | ✅ Implemented |
| `payment_attempts` | `ix_payment_attempts_account_status` | Filter by account + status | ✅ Implemented |
| `payment_attempts` | `ix_payment_attempts_invoice` | Lookup by invoice | ✅ Implemented |
| `payment_attempts` | `ix_payment_attempts_provider` | Lookup by provider + ID | ✅ Implemented |
| `payment_attempts` | `ix_payment_attempts_status_time` | Filter by status + time | ✅ Implemented |
| `usage_events` | `ix_usage_events_org_timestamp` | Query by org + timestamp | ✅ Implemented |
| `usage_events` | `ix_usage_events_subscription` | Lookup by subscription | ✅ Implemented |
| `usage_events` | `ix_usage_events_metric` | Filter by metric | ✅ Implemented |
| `usage_events` | `ix_usage_events_billable` | Filter by billable | ✅ Implemented |
| `entitlements` | `ix_entitlements_org_status` | Filter by org + status | ✅ Implemented |
| `entitlements` | `ix_entitlements_subscription` | Lookup by subscription | ✅ Implemented |
| `subscription_history` | `ix_subscription_history_subscription` | History by subscription | ✅ Implemented |
| `subscription_history` | `ix_subscription_history_created` | Query by creation time | ✅ Implemented |
| `billing_ledger` | `ix_ledger_org_date` | Query by org + date | ✅ Implemented |
| `billing_ledger` | `ix_ledger_reference` | Lookup by reference | ✅ Implemented |
| `dunning_events` | `ix_dunning_events_subscription` | List by subscription | ✅ Implemented |
| `dunning_events` | `ix_dunning_events_status_time` | Filter by status + time | ✅ Implemented |
| `dunning_events` | `ix_dunning_events_next_retry` | Query by next retry | ✅ Implemented |
| `usage_aggregates` | `ix_usage_aggregates_org_period` | Aggregate by org + period | ✅ Implemented |
| `usage_aggregates` | `ix_usage_aggregates_subscription` | Lookup by subscription | ✅ Implemented |
| `usage_aggregates` | `ix_usage_aggregates_finalized` | Filter by finalized | ✅ Implemented |

### 3.2 Missing Indexes (Potential)

| Table | Missing Index | Query Pattern | Impact |
|-------|--------------|---------------|--------|
| `invoices` | `(organization_id, status, due_date)` | Overdue invoices by org | Medium |
| `payment_attempts` | `(billing_account_id, status, initiated_at)` | Recent payments by account | Medium |
| `usage_events` | `(organization_id, metric_name, timestamp)` | Usage by metric + period | Medium |
| `documents` | `(organization_id, status, created_at)` | Documents by org + status | Medium |
| `billing_ledger` | `(organization_id, entry_type, created_at)` | Ledger by type + date | Medium |

---

## 4. Query Performance Patterns

### 4.1 Read-Heavy Queries

| Query Pattern | Expected Performance | Optimization |
|--------------|---------------------|--------------|
| List invoices by org + status | < 100ms | Index on `(organization_id, status)` |
| List payments by account + status | < 100ms | Index on `(billing_account_id, status)` |
| List usage events by org + period | < 500ms | Index on `(organization_id, timestamp)` |
| Get subscription by ID | < 10ms | Primary key lookup |
| Get invoice by ID | < 10ms | Primary key lookup |
| Get entitlement by org + feature | < 10ms | Index on `(organization_id, feature_key)` |

### 4.2 Write-Heavy Queries

| Query Pattern | Expected Performance | Optimization |
|--------------|---------------------|--------------|
| Insert usage event | < 50ms | Single insert, idempotency check |
| Insert payment attempt | < 50ms | Single insert |
| Update subscription status | < 50ms | Primary key update |
| Insert invoice line item | < 50ms | Single insert |
| Insert ledger entry | < 50ms | Single insert |

### 4.3 Aggregation Queries

| Query Pattern | Expected Performance | Optimization |
|--------------|---------------------|--------------|
| Usage aggregation by org + period | < 500ms | Index on `(organization_id, timestamp)` |
| Revenue snapshot by org + date | < 10ms | Index on `(organization_id, date)` |
| MRR movement by org + date | < 100ms | Index on `(organization_id, date)` |

---

## 5. Connection Pool Configuration

| Setting | Current Value | Production Consideration |
|---------|--------------|-------------------------|
| `database_pool_size` | 5 | Tune based on concurrency (typically 10-50) |
| `database_pool_timeout_seconds` | 30 | Adjust based on peak load |
| `job_max_attempts` | 3 | Appropriate for background jobs |
| `job_visibility_timeout_seconds` | 60 | Adjust based on job duration |

---

## 6. Performance Bottlenecks & Risks

| Bottleneck | Severity | Description | Mitigation |
|------------|----------|-------------|------------|
| Large `usage_events` table | High | 1M-10M rows per org can slow aggregation queries | Index on `(organization_id, timestamp)`, consider partitioning |
| Month-end billing volume | High | All subscriptions renew simultaneously | Staggered renewal scheduling, queue prioritization |
| No read replicas | Medium | All reads hit primary database | Add read replicas for read-heavy workloads |
| No query performance monitoring | Low | Slow queries not identified | Enable slow query log, analyze plans |
| Connection pool sizing | Low | Default pool size (5) may be insufficient | Tune based on concurrency requirements |
| No query plan analysis | Low | Slow queries not identified | Enable slow query log, EXPLAIN ANALYZE |

---

## 7. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Establish database performance baselines | Measure query latency, throughput, connection usage | High |
| P0 | Implement slow query logging | Enable PostgreSQL slow query log, analyze plans | Medium |
| P1 | Add missing indexes | `(organization_id, status, due_date)` on invoices, etc. | Low |
| P1 | Tune connection pool | Adjust `pool_size` based on concurrency requirements | Low |
| P2 | Add read replicas | Offload read traffic from primary database | High |
| P2 | Implement query performance monitoring | Track slow queries in production | Medium |
| P3 | Consider table partitioning | Partition `usage_events` by date for large tables | High |
| P3 | Add performance regression testing | CI performance thresholds for queries | Low |

---

## 8. Deliverables

1. ✅ **Database schema inventory** — All tables with sizes, indexes, query patterns
2. ✅ **Index strategy** — Existing indexes by table, missing indexes identified
3. ✅ **Query performance patterns** — Read-heavy and write-heavy queries with expected performance
4. ✅ **Connection pool configuration** — Current settings and production tuning
5. ✅ **Performance bottlenecks & risks** — 6 bottlenecks with severity and mitigation
6. ✅ **Remediation tasks** — 8 tasks with priority and effort estimates

**Assessment: InvoiceTruth's database schema is well-designed with proper indexing on all tenant tables. However, no production performance baselines or query monitoring exist. Production readiness requires: performance baselines, slow query monitoring, missing index creation, connection pool tuning, and potential read replicas.**
