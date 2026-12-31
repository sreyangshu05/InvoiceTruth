# InvoiceTruth Performance Strategy

**Phase:** 01 - System Architecture  
**Prompt:** P01-020 - Caching & Performance Architecture  
**Status:** Proposed strategy for review  
**Date:** 2026-11-30

## 1. Performance principles

1. Meet response-time targets by shaping queries and workload boundaries before adding caches or specialized databases.
2. Keep PostgreSQL the authoritative system for tenant, financial, reconciliation, approval and audit state.
3. Keep uploads, OCR, imports, reconciliation, reports and exports asynchronous; API requests durably accept work and return a status resource.
4. Apply tenant/entity authorization and field masking before counts, filtering, pagination, sorting or aggregates.
5. Optimize from representative production-like measurements, including Row-Level Security (RLS), authorization filters, skewed tenant sizes and month-end bursts.
6. Preserve correctness and explicit freshness even when a read model or cache improves latency.

## 2. Targets and measurable budgets

| Measurement | Existing target | Test/interpretation |
|---|---|---|
| Core API reads/writes | `p95 <= 300 ms`, `p99 <= 800 ms` under normal load (`NFR-PRF-01`) | Excludes file upload and async OCR; measure endpoint class and tenant/role/query shape. |
| API state-changing writes | Separate related performance table proposes `p95 <= 500 ms` | Transaction includes domain state and mandatory audit. Validate against NFR-PRF-01's combined read/write target and use the stricter agreed endpoint-specific SLO. |
| Document search | `p95 <= 1,000 ms` at 50,000 documents per tenant (`NFR-PRF-02`) | Seed real document/metadata distributions; include facets, RLS, entity scope, filter/sort and counts. |
| Single-page document extraction | Async `p95 <= 15 seconds` (`NFR-PRF-03`, provider-dependent) | Measure accepted/queued through extraction-ready state; report OCR-provider wait separately from queue wait and worker time. |
| Peak uploads and concurrency | 500 concurrent active users and 200 concurrent uploads/minute proposed (`NFR-SCL-01`) | Load test burst, throttling and object-store upload flow separately from API metadata requests. |
| Background throughput | 120 documents/minute and 2,000 bank CSV rows/second proposed (`NFR-SCL-02`) | Queue drain benchmark with realistic OCR latency, database contention and fair scheduling. |
| Month-end scenario | 500 PDFs bulk upload, API ack `p95 <= 500 ms`, extracted within 10 minutes in QAS-01 | End-to-end test includes queue backlog and recovery; no dropped original files. |

These are proposed requirements, not measured guarantees. Reconcile the API read/write target discrepancy before adopting endpoint SLOs. Performance test reports should show both target and measured p50/p95/p99, load profile, data volume, region, cache state, worker configuration and resource saturation.

## 3. Query and data-access optimization

### PostgreSQL-first

- Use tenant-aware repository methods and RLS; include `tenant_id` and `business_entity_id` predicates in query shape and tenant-leading indexes where useful.
- Index real filter/order/join patterns: `(tenant_id, status, created_at)`, `(tenant_id, supplier_id, document_date)`, and evidence-chain foreign keys, after validating with workload data.
- Use selective partial indexes for active/unmatched work; use B-tree for IDs/dates/status and existing PostgreSQL full-text/trigram search for document metadata.
- Avoid broad JSONB GIN indexes. Promote frequently filtered/aggregated values to typed columns; retain provider/OCR payloads as versioned data where appropriate.
- Use keyset/cursor pagination with deterministic tie-breaker, bounded page size and allowlisted sort/filter fields. Avoid large offsets and unbounded result sets.
- Select only required columns; batch related reads to avoid N+1 queries; preaggregate safely; inspect joins, sort spills and row estimates.
- Run `EXPLAIN (ANALYZE, BUFFERS)` on representative distributions with production-like RLS and authorization filters. Check both large and small tenants and sparse/common values.
- Keep transactions short. Never hold a database transaction while uploading files, calling OCR/provider APIs, rendering large exports or waiting on a user.
- Use bounded batches for imports, backfills and cleanup; manage locks and statement timeouts; observe connection-pool saturation before scaling replicas.

### Read models and replicas

Start with primary PostgreSQL queries and rebuildable reporting projections/materialized views. A read model is derived and can lag; carry projection version/`as_of` freshness and rebuild from committed domain events. It must not be used for authorization or current financial truth.

Do not launch with a read replica. Consider it only after query/index/projection tuning and evidence that sustained read load harms primary write SLOs. A replica may be asynchronous; use it only for declared eventually consistent reports, measure replication lag and route freshness-sensitive reads to primary.

## 4. Workload isolation and capacity

- Separate stateless API processes from Python worker pools. Scale OCR, classification, entity resolution, reconciliation, integrations and report/export work independently.
- Apply queue concurrency limits, per-provider rate limits, per-tenant fair scheduling, bounded prefetch and backpressure. Heavy tenants must not starve interactive review jobs.
- Keep CPU-heavy document parsing and OCR outside request threads. Use memory and duration limits for PDFs, image conversion, exports and batch imports.
- Control database pool sizes across API/worker replicas; database max connections is a shared budget, not a per-process target.
- Use object storage for original files and direct scoped upload/download flows; do not proxy large file bytes through application memory.
- Track document/page/row processing cost per tenant and constrain expensive OCR/VLM paths according to approved product quotas.
- Preserve manual review and upload acceptance during provider outages; show queue state rather than blocking users on remote dependencies.

## 5. Caching as a conditional optimization

Caching is not the first-line performance strategy. Apply the decision and data matrix in [Caching Architecture](./caching-architecture.md):

- V1 has no general-purpose application cache and no Redis cache.
- Static immutable assets may use CDN caching.
- Low-risk reference metadata or operational dashboard summaries are cache candidates only when a benchmark proves value and the owner defines staleness/invalidation.
- Current financial values, authorization, reconciliation outcomes, audit facts, job state, private documents, and masked user data require authoritative reads.
- Any cache must be tenant/entity/visibility scoped, have an explicit consistency contract and fail safely to origin.

## 6. Rate control and admission

Rate control protects correctness and availability; it is not data caching:

- Enforce layered quotas by IP, authenticated actor, tenant, provider connection and endpoint cost class at API edge/application and worker dispatch.
- Use stricter configurable controls for login/recovery, invitations, upload initiation, expensive search, OCR reprocessing, reconciliation, imports, exports and integration sync.
- Bound in-flight expensive operations per tenant; return `429` plus `Retry-After` for client quotas and `202`/status for accepted queued work.
- Enforce per-provider request concurrency and quotas; respect provider `Retry-After` to avoid retry amplification.
- Apply queue backpressure when worker, database or provider capacity is exhausted; retain durable job acceptance only if storage/queue state is safely committed.
- Prefer managed gateway limits or process-local conservative limits initially. If distributed rate control is needed, a managed Redis/token-bucket backend may be considered, but it does not grant authorization or replace durable job state.
- Define failure behavior before enabling a distributed limiter. If its backend is unavailable, retain edge protection and conservative local limits; protect authentication and expensive endpoints rather than silently opening unlimited traffic.
- Do not publish unvalidated numeric limits as product promises; tune from load tests and abuse analysis.

## 7. Measurement, profiling and regression control

Instrument requests and jobs with correlation IDs and privacy-safe tenant context. Measure:

- API latency/error rate by route class and status; database query duration, pool wait, lock wait and transaction duration.
- Search latency and result-count/facet cost at seeded 50k-document tenant size.
- Queue age, worker utilization, job attempt/retry count, OCR provider wait, extraction time and DLQ age.
- Cache hit/miss/invalidation only if a cache exists; dashboard projection freshness if using read models.
- Rate limit decisions, quota rejection, tenant fairness and provider throttle responses.
- Memory/CPU, object transfer size, database I/O and cloud cost per document/tenant.

Never log PII, document contents, bank narration, financial amounts, tokens or secrets. Use low-cardinality metric labels; avoid tenant IDs as metric labels. Use sampled traces with redaction.

The performance test loop is: establish a repeatable baseline → profile the slow query/stage → make one targeted change → re-run correctness/isolation tests and the same workload → compare p95/p99, saturation and cost → retain or revert the optimization. A cache hit ratio alone is not evidence that correctness or user latency improved.

## 8. Related documents

- [Caching Architecture](./caching-architecture.md)
- [Cache Invalidation Policy](./cache-invalidation-policy.md)
- [Database Architecture](./database-architecture.md)
- [Queue Architecture](./queue-architecture.md)
- [Tenant Isolation Strategy](./tenant-isolation-strategy.md)
- [API Architecture](./api-architecture.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
