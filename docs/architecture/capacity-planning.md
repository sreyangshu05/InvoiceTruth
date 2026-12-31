# InvoiceTruth Capacity Planning

**Phase:** 01 - System Architecture  
**Prompt:** P01-023 - Scalability, Reliability & Disaster Recovery  
**Status:** Initial planning envelope; requires pilot measurements  
**Date:** 2026-11-30

## 1. Purpose and confidence

This plan defines a practical method to size InvoiceTruth without prematurely buying large instances or introducing distributed infrastructure. No production telemetry or validated pilot volume is available, so concrete traffic and storage values below are labeled as assumptions or existing test targets. Replace them with measured p50/p95/peak observations before committing service tiers, pricing limits or SLOs.

The product's own open-decision register identifies typical pilot volume and historical backfill as unresolved (`OQ-05`, `D-15`), and records fewer than 500 monthly transactions per SMB only as an unvalidated assumption (`A-02`). Treat this as a discovery hypothesis, not a capacity guarantee.

## 2. Workload envelope

| Dimension | Planning input | Confidence / action |
|---|---|---|
| Customer baseline | Pilot around 10-50 active tenants for initial load exercises | Planning-only sample size; replace with launch pipeline and onboarding profile. |
| Normal tenant activity | Exercise 50-500 documents/month/tenant and up to 500 reconcilable transactions/month/tenant as scenarios | Broad planning envelope; based on product assumptions, not measured percentiles. Test skewed tenants, not only average. |
| Upload bursts | Test a tenant submitting a day's/month's documents in a short session, plus synchronized multi-tenant onboarding/import bursts | Determine burst-to-daily ratio from pilot workflow; cap by upload and quota controls. |
| Document worker capacity | At least 120 documents/minute is a proposed Phase 00 load target | Clarify page count, format mix, OCR provider, quality criteria, queue wait and cost before interpreting target. |
| Bank import throughput | 2,000 CSV rows/second is a proposed Phase 00 target | Benchmark parse-only and full persisted reconciliation separately with representative statement shapes. |
| API latency | Core reads/writes p95 <= 300 ms and p99 <= 800 ms | Existing proposed NFR; measure under concurrent API, OCR, imports and exports. |
| Search | p95 <= 1 second for 50,000 documents per tenant | Existing proposed NFR; include RLS, entity filters, realistic distribution and result aggregation. |
| Retention | Unresolved; example 7-8 years is not a universal approved policy | Legal/Product decision needed before forecasting retained bytes or backup spend. |
| Geography and resilience topology | One approved region at initial design; multi-region not selected | Resolve deployment/residency decisions before regional capacity/cost plan. |

### Scenario matrix

Run each workload at three relative scales; use measured pilot distributions to replace the tenant/document factors.

| Test scenario | Tenant distribution | Load condition | Pass focus |
|---|---|---|---|
| Pilot steady state | 10-50 tenants, varied from low to high activity | Normal business-day API use; continuous background processing | API/database baseline, queue age, unit cost, tenant isolation. |
| Launch peak | 5x measured pilot peak arrival rate, with realistic large-tenant skew | Concurrent uploads, reconciliation and dashboard reads | Autoscaling response, backpressure, no cross-tenant unfairness, error-budget impact. |
| Bulk onboarding | One or more large imports, up to configured tenant limits | CSV/ZIP historical import and OCR in parallel with interactive use | Bounded memory/transactions, progress/checkpoint/recovery, P1 latency isolation. |
| Dependency degradation | Normal traffic with provider throttling, timeouts, or worker loss | OCR/integration failure while uploads/API remain active | Circuit breaking, durable backlog, controlled retries, safe recovery. |
| Recovery load | Restore plus a controlled queue backlog | Service restore and phased replay | RTO/RPO evidence, duplicate-effect prevention, database/provider saturation controls. |

## 3. Capacity estimation formulas

Use the following inputs per tenant and aggregate over active tenants; retain explicit peaks, not just averages.

### Documents and storage

Let:

- `D` = accepted documents per tenant per month.
- `B` = average original bytes per document, measured by file class.
- `R` = retention in months (policy decision).
- `M` = active tenants.
- `F` = derived-storage multiplier (previews/thumbnails/export copies, measured separately).

Approximate retained originals: `M × D × B × R`.  
Approximate total live object bytes: `original bytes × (1 + F)` plus temporary/quarantine and versioned copies.

Forecast storage by file class and region, include object-versioning/replication and backup/lifecycle costs, and separately model OCR page count. A document count alone cannot predict OCR cost or bytes. Retention and deletion rules may change these estimates substantially.

### Processing throughput

Let `A` = peak document arrival rate (documents/minute), `P` = mean pages/document, `T` = measured worker-seconds/page for each file/provider class, and `C` = usable concurrency per worker instance.

Required concurrent processing slots at steady state are approximately `A × P × T / 60`; add headroom only after measuring latency variance, provider quota and retry rate. Validate separately:

- queue wait versus processing time;
- scan, PDF text extraction, OCR, field extraction and persistence stages;
- page-count/format mix and provider throttles;
- retry/DLQ cost and manual-review fraction.

For bank imports, measure parsing rows/second, insert/upsert rows/second, matching rows/second, and transactional reconciliation throughput separately. Keep database writes in bounded batches and measure lock/IO impact.

### API and database

Estimate API concurrency using request arrival rate and observed request duration; cap connection pools so `API replicas × per-replica pool + worker pools + admin/migration reserve` stays below the tested database connection budget. This is a hard safety constraint when autoscaling.

Track high-percentile tenant size and skew. A few large tenants can dominate joins, exports and queue demand even when the average tenant is small. Benchmark with mixed tenant sizes and security filters active.

## 4. Initial infrastructure sizing approach

Do not prescribe fixed CPU/RAM/node counts before selecting the provider/region and running the representative test plan. Start with the smallest managed tiers that meet baseline durability, encryption, backup, high-availability and observability needs:

1. One region, managed application/API autoscaling with conservative min/max.
2. Separately scaled, bounded worker pools; OCR concurrency capped by measured provider limits and cost.
3. One managed PostgreSQL primary with HA/PITR, connection budget and tested storage headroom.
4. Managed object storage and queue, with private access, lifecycle and DLQ.
5. No Redis cache, search cluster, database shard, GPU fleet, or active-active region until measured thresholds justify it.

Provider/vendor choice and cloud costs are open. Cost review must include compute, managed database HA, object bytes/requests/egress, queue requests, OCR per page, backups/replication, logs/traces, support and recovery exercises.

## 5. Scale and capacity triggers

The following are initial review triggers, to be tuned after baseline:

| Signal | Trigger | First response |
|---|---|---|
| API latency/error budget | Core API p95/p99 outside approved target for 15 minutes or sustained SLO burn | Identify endpoint/query/dependency; tune query/pool; scale stateless API only within DB budget. |
| Database saturation | CPU, IO, connection/pool wait or storage >75% of tested safe capacity for sustained period; >90% is urgent | Tune queries and batch/worker pressure; then vertically scale primary if still justified. |
| Queue age | P1 age >5 minutes warning or >15 minutes page; routine thresholds per monitoring policy | Check arrival/completion rate and provider quotas; scale eligible worker pool or apply backpressure. |
| OCR cost/latency | Cost/page or end-to-end p95 breaches approved budget/target | Examine page mix/provider performance; cap/route only within approved policy; preserve manual review. |
| Tenant concentration | One tenant consumes >20% of shared worker or DB capacity for sustained periods (proposal) | Review tenant quota/fairness and workload scheduling; consider contracted dedicated capacity if justified. |
| Storage headroom | Forecasted capacity/lifecycle/retention cost exceeds budget or recovery window | Reforecast bytes/versions/retention and tiering; do not delete evidence to create capacity. |
| Recovery evidence | Restore exceeds target or cannot validate object/audit/financial consistency | Fix recovery design and increase tested capacity; do not advertise the objective as achieved. |

Percentages and time windows are operational starting points, not SLA terms. Align with [monitoring metrics](./monitoring-metrics.md) and [alerting strategy](./alerting-strategy.md).

## 6. Load-test and benchmark plan

Before launch and after material architecture/provider changes:

1. Build representative, synthetic tenant datasets including small, median, high-volume and highly skewed tenants; do not load real financial documents into unapproved test systems.
2. Exercise core UI/API reads/writes, 50,000-document search, concurrent upload, scan/OCR, bank CSV parsing, full reconciliation, export and permission checks.
3. Run all tests with tenant RLS, authorization, audit writes, realistic indexes and idempotency enabled.
4. Mix interactive traffic with document bursts, bulk import and report/export work; test queue backpressure and per-tenant fairness.
5. Simulate OCR throttling/outage, DB failover, object-storage errors, queue redelivery, worker termination, and autoscaling saturation.
6. Measure p50/p95/p99 latency, throughput, queue age, DB connections/CPU/IO, worker CPU/memory, provider pages/cost, object bytes/requests and recovery duration.
7. Record test code/version, data shape, provider tier/region, configuration, workload arrival profile, result, bottleneck and follow-up action. Run a focused regression after query, schema, provider or tier changes.

Do not count a test as passing if it meets throughput by dropping jobs, bypassing authorization/audit, serving stale financial state, suppressing errors, or exceeding the approved unit-cost ceiling.

## 7. Capacity governance

Product and Finance approve entitlement/usage budgets; Engineering owns workload model and performance tests; Platform Operations owns provider quotas, dashboards, limits and scale actions; Security/Privacy approves test-data and residency constraints. Review actual usage, forecast, queue lag, unit cost, tenant concentration and recovery-test results monthly during pilot, then at a defined production cadence.

Keep assumptions and open decisions current in [InvoiceTruth open decisions](../InvoiceTruth_Open_Decisions.md). Revisit the architecture only on evidence, not projected maximum scale alone.

