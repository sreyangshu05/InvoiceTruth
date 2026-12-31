# P13-018 — Dispute Performance & Optimization

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-018  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Performance Assessment

InvoiceTruth foundation layer supports:

- Background job infrastructure for dispute workers
- Database indexes on tenant-scoped queries
- Row-level locking for concurrent updates
- Caching infrastructure (from Phase 01)

**Gap:** No dispute-specific performance optimization exists. Phase 13-018 must define performance targets and optimization strategies.

---

## 2. Performance Targets

| Metric | Target | Measurement |
|--------|--------|-------------|
| Dispute case creation | < 200ms | Per case |
| Dispute case list (100 items) | < 300ms | Per page load |
| Investigation start | < 100ms | Per investigation |
| Resolution submission | < 200ms | Per resolution |
| Escalation processing | < 100ms | Per escalation |
| SLA calculation | < 50ms | Per dispute |
| Report generation (monthly) | < 30 seconds | Per report |
| API response (p95) | < 500ms | Per endpoint |
| Evidence upload | < 5 seconds | Per file (up to 25MB) |

---

## 3. Performance Bottlenecks

| Bottleneck | Impact | Mitigation |
|------------|--------|------------|
| Large dispute lists | Slow page loads | Pagination, lazy loading |
| Complex SLA calculations | Slow status checks | Pre-computed SLA status |
| Evidence file uploads | Slow I/O | Async processing, chunked upload |
| Report generation | Slow aggregation | Pre-computed snapshots |
| Concurrent dispute updates | Race conditions | Row-level locking |
| Cross-entity disputes | Slow multi-org queries | Entity-scoped indexes |

---

## 4. Optimization Strategies

### 4.1 Query Optimization

| Strategy | Description |
|----------|-------------|
| Composite indexes | Index on (organization_id, status, priority) |
| Covering indexes | Include frequently accessed columns |
| Pagination | Limit results per page (default 20) |
| Query optimization | Use EXPLAIN ANALYZE for slow queries |

### 4.2 Caching Optimization

| Strategy | Description |
|----------|-------------|
| SLA status cache | Cache SLA status for 5 minutes |
| Dispute count cache | Cache dispute counts per status |
| User permission cache | Cache user permissions for 10 minutes |
| Template cache | Cache communication templates |

### 4.3 Worker Optimization

| Strategy | Description |
|----------|-------------|
| Worker concurrency | Multiple workers for dispute jobs |
| Job prioritization | High-priority disputes first |
| Retry logic | Exponential backoff for failed jobs |
| Dead letter queue | Failed jobs after max retries |
| Job batching | Group similar jobs together |

---

## 5. Database Implementation Plan

### 5.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_performance_metrics` | Performance metric snapshots |

### 5.2 Performance Metric Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `metric_name` | String(100) | Metric name |
| `metric_value` | Numeric(19,4) | Metric value |
| `unit` | String(20) | ms, seconds, count, percentage |
| `recorded_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

### 5.3 Indexes / Constraints

- Index on `(organization_id, metric_name, recorded_at)` for metric queries
- Foreign key: `organization_id` → `organizations.id`

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/disputes/performance/metrics` | Get performance metrics | dispute.read |
| GET | `/api/v1/disputes/performance/case-times` | Get case processing times | dispute.read |
| GET | `/api/v1/disputes/performance/sla-times` | Get SLA compliance times | dispute.read |
| POST | `/api/v1/disputes/performance/benchmark` | Run performance benchmark | dispute.read |
| GET | `/api/v1/disputes/performance/health` | Performance health check | dispute.read |

### 10.2 Authorization

All endpoints require authenticated session + organization context + `dispute.read` or `audit.read` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P13-001 | Blueprint | Blueprint documented |
| P13-002 | Domain model | Domain models defined |
| P13-003 | Exception detection | Exception detection implemented |
| P13-004 | Dispute creation | Dispute creation implemented |
| P13-005 | Investigation workflow | Investigation workflow implemented |
| P13-006 | Resolution management | Resolution implemented |
| P13-007 | Escalation management | Escalation implemented |
| P13-008 | SLA tracking | SLA tracking implemented |
| P13-009 | Evidence management | Evidence management implemented |
| P13-010 | Communication management | Communication implemented |
| P13-011 | Approval workflow | Approval workflow implemented |
| P13-012 | Dispute reporting | Reports generated |
| P13-013 | Dispute security | Security hardened |
| P13-014 | Dispute testing | Full test suite |
| P13-015 | Dispute API | APIs documented |
| P13-016 | Dispute schema | Schema migrated |
| P13-017 | Multi-tenant | Tenant isolation verified |
| **P13-018** | Performance optimization | Performance targets met; optimization implemented |
| P13-019 | Integration | Integration with reconciliation verified |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)` for metrics
2. All performance targets must be measurable and auditable
3. Performance optimization must not compromise dispute accuracy
4. Reconciliation and PayMatch dispute records must never be conflated
5. Tenant isolation on all performance queries
6. Row-level locking on concurrent dispute updates

---

## 9. Immediate Next Steps

1. Review performance targets with stakeholders
2. Implement performance metrics collection
3. Add dispute query optimization (indexes, pagination)
4. Create worker concurrency controls
5. Implement performance monitoring dashboards
6. Add performance regression testing
7. Obtain sign-off on performance design