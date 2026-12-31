# P14-013 — Real-Time vs Batch Reporting

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-013  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Reporting Mode Assessment

InvoiceTruth foundation layer supports:

- Background job infrastructure from Phase 01
- Real-time API responses from Phase 01
- Report models from P14-002
- Report builder from P14-006

**Gap:** No distinction between real-time and batch reporting modes exists. Phase 14-013 must define both reporting modes.

---

## 2. Reporting Modes Overview

| Mode | Description | Use Case | Latency |
|------|-------------|----------|---------|
| Real-time | Generate report on demand | Dashboard views, ad-hoc queries | < 2 seconds |
| Batch | Pre-compute and store reports | Scheduled reports, large exports | < 5 minutes |
| Hybrid | Combine real-time and batch | Complex reports with cached data | < 10 seconds |

---

## 3. Real-Time Reporting

### 3.1 Characteristics

| Aspect | Description |
|--------|-------------|
| Data freshness | Real-time (up to the second) |
| Query type | On-demand, ad-hoc |
| Performance | Must be fast (< 2 seconds) |
| Caching | Short-term cache (30 seconds) |
| Use case | Dashboard views, drill-down analysis |

### 3.2 Implementation

```
1. User requests report
2. System queries live data
3. System computes results
4. System returns results immediately
5. Results cached for short period
```

### 3.3 Performance Targets

| Metric | Target |
|--------|--------|
| Query response time | < 2 seconds |
| Concurrent users | 50+ |
| Cache hit rate | > 80% |

---

## 4. Batch Reporting

### 4.1 Characteristics

| Aspect | Description |
|--------|-------------|
| Data freshness | As of last batch run |
| Query type | Scheduled, predefined |
| Performance | Can be slower (minutes acceptable) |
| Caching | Long-term cache (24 hours) |
| Use case | Scheduled reports, large exports, nightly processes |

### 4.2 Implementation

```
1. Scheduler triggers report at scheduled time
2. System queries data warehouse/snapshot
3. System generates report in requested format
4. System stores report in object storage
5. System notifies user via email/in-app
6. User downloads report
```

### 4.3 Performance Targets

| Metric | Target |
|--------|--------|
| Report generation time | < 5 minutes |
| Concurrent reports | 20+ |
| Storage retention | 30 days |

---

## 5. Hybrid Reporting

### 5.1 Characteristics

| Aspect | Description |
|--------|-------------|
| Data freshness | Near real-time (within minutes) |
| Query type | Complex reports with cached aggregates |
| Performance | Balanced (< 10 seconds) |
| Caching | Multi-tier (short + long term) |
| Use case | Complex financial reports, executive dashboards |

### 5.2 Implementation

```
1. User requests report
2. System checks cache for pre-computed data
3. If cache miss, compute from batch data
4. System merges real-time deltas
5. System returns combined results
6. Results cached for medium period (5 minutes)
```

---

## 6. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_report_cache` | Cached report data |
| `financial_report_snapshots` | Pre-computed report snapshots |

### 8.2 Report Cache Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `report_type` | String(50) | Report type |
| `query_hash` | String(100) | Hash of query parameters |
| `result_data` | JSONB | Cached result data |
| `expires_at` | DateTime(timezone=True) | Cache expiration |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 8.3 Indexes / Constraints

- Index on `(organization_id, report_type, query_hash)` for cache lookups
- Index on `expires_at` for cache expiration
- Foreign key: `organization_id` → `organizations.id`

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/financial/reports/real-time` | Get real-time report | financial.read |
| POST | `/api/v1/financial/reports/batch` | Submit batch report job | financial.read |
| GET | `/api/v1/financial/reports/batch/{id}` | Get batch report status | financial.read |
| GET | `/api/v1/financial/reports/hybrid` | Get hybrid report | financial.read |
| POST | `/api/v1/financial/reports/cache/invalidate` | Invalidate cache | financial.configure |
| GET | `/api/v1/financial/reports/cache/stats` | Get cache statistics | financial.read |

### 10.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` or `financial.configure` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P14-001 | Blueprint | Blueprint documented |
| P14-002 | Domain model | Domain models defined |
| P14-003 | Revenue analytics | Revenue analytics implemented |
| P14-004 | Cash flow visibility | Cash flow implemented |
| P14-005 | KPI dashboards | KPI dashboards implemented |
| P14-006 | Custom report builder | Report builder implemented |
| P14-007 | Scheduled reports | Scheduled reports implemented |
| P14-008 | Data export | Export implemented |
| P14-009 | Vendor/customer analytics | Analytics implemented |
| P14-010 | Tax reporting | Tax reports implemented |
| P14-011 | Compliance reporting | Compliance reports implemented |
| P14-012 | Multi-currency reporting | Multi-currency implemented |
| **P14-013** | Real-time vs batch reporting | Both modes implemented; performance targets met |
| P14-014 | Data retention | Retention implemented |
| P14-015 | Financial security | Security hardened |
| P14-016 | Financial testing | Full test suite |
| P14-017 | Financial API | APIs documented |
| P14-018 | Financial schema | Schema migrated |
| P14-019 | Multi-tenant | Tenant isolation verified |
| P14-020 | Performance | Performance optimized |
| P14-021 | Integration | Integration with BusinessPulse verified |
| P14-022 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)`
2. All report data scoped to current organization
3. All reporting respects RBAC capabilities
4. Real-time reports must be computed server-side
5. Reconciliation and PayMatch report data must never be conflated
6. All report generation must be auditable
7. Cache must be invalidated when underlying data changes

---

## 9. Immediate Next Steps

1. Review reporting mode requirements with stakeholders
2. Implement real-time reporting engine
3. Create batch reporting system
4. Add hybrid reporting logic
5. Implement caching layer
6. Create performance monitoring
7. Obtain sign-off on reporting mode design