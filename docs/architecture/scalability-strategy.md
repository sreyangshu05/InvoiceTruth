# InvoiceTruth Scalability Strategy

**Phase:** 01 - System Architecture  
**Prompt:** P01-023 - Scalability, Reliability & Disaster Recovery  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Objectives and design constraints

Scale the interactive product and asynchronous document-processing workloads independently, preserve tenant isolation and financial correctness, and defer specialized infrastructure until load tests show it is needed. The starting point remains the modular application, managed PostgreSQL, private object storage, managed queue, and separately deployed worker processes described in the [high-level architecture](./high-level-architecture.md), [database architecture](./database-architecture.md), and [background processing architecture](./background-processing.md).

The estimates and limits in this document are planning assumptions, not customer commitments or cloud-sizing guarantees. Geography, deployment model, OCR provider, residency, retention, and validated pilot volumes remain open decisions; see [open decisions](../InvoiceTruth_Open_Decisions.md).

## 2. Workload characteristics and bottlenecks

| Workload | Shape and resource profile | Likely bottlenecks | Isolation / scaling response |
|---|---|---|---|
| Interactive API and web sessions | Bursty, latency-sensitive, mostly short database transactions; upload bytes bypass API through scoped object-storage upload where possible. | Database connection pool, slow tenant-scoped queries, API CPU/memory, identity-provider latency. | Stateless API replicas behind managed ingress; bound request and DB-pool concurrency; optimize SQL before adding data tiers. |
| Upload validation and malware scanning | I/O-heavy, bursty on user/batch intake; synchronous acceptance work must be bounded. | Scanner throughput, object-store operations, archive expansion, intake spikes. | Quarantine first; bounded scan workers, file/ZIP limits, per-tenant intake quota, explicit pending status. |
| OCR, classification, extraction and previews | CPU/memory and provider-latency intensive; page count and file complexity dominate cost and duration. | OCR provider quota/latency, large PDFs, worker memory, GPU temptation, per-page cost. | Separate worker pool and queue lane; cap pages/file size/concurrency; scale on oldest-job age and provider quota, not API demand. |
| Bank imports and reconciliation | Bulk parsing followed by database-bound, tenant-scoped matching and transactional updates. | Large transactions, indexes, lock contention, hot invoices/payments, database I/O. | Stream/parse in bounded batches; checkpoint imports; isolate reconciliation workers; serialize only conflicting aggregates. |
| Reports and evidence exports | Read-, memory-, and object-storage-intensive; large tenant exports can be long-running. | Primary DB read pressure, memory/disk use, object download/upload throughput. | Async jobs, bounded snapshots/batches, low-priority worker pool, temporary artifact quotas and expiry. |
| Integrations and notifications | Network-bound, provider quotas and availability vary. | `429` responses, remote outages, credential expiry, webhook bursts. | Provider-specific concurrency/rate limits, circuit breakers, retry-after handling, separate worker capacity. |
| Audit, workflow and financial writes | Lower-volume, correctness-critical, transactional. | Lock contention, long transactions, poor indexes, contention on shared tenant rows. | Keep transactions short; use idempotency, constraints, optimistic versions/targeted locks. Do not trade correctness for stale cache reads. |

Primary launch bottlenecks to measure are database query/pool saturation, OCR provider quotas and cost, worker queue age, large-tenant query skew, object-storage throughput, and noisy-neighbor consumption. Do not infer that a single busy worker class requires a microservice or a separate database.

## 3. Application and worker scaling

### Interactive application

- Keep API instances stateless; store durable sessions/auth state according to the selected identity design, not in process memory.
- Start with a small, autoscaled API deployment in one approved region. Scale horizontally on request concurrency/latency and CPU/memory, with conservative minimum capacity and a maximum that does not overwhelm PostgreSQL.
- Use bounded connection pools and a global database connection budget across API, workers, migrations and monitoring. Scale app replicas only when there is database capacity for their pools.
- Vertical scaling (larger app instances) is a reasonable first response to sustained CPU or memory pressure when a measured single-instance bottleneck exists. Horizontal scaling is preferred for availability and independent throughput, not as a substitute for query tuning.
- Enforce edge and application limits for request size, concurrency, pagination, expensive search/report queries, and unauthenticated traffic.

### Document and domain workers

- Keep OCR/document workers separate from API processes and independently deployable/scalable. Use separate process profiles and resource limits for scanning, OCR, reconciliation, integrations, and exports.
- Scale each pool on oldest queued-job age, arrival/completion rate, processing duration, saturation, provider quotas and cost budgets. Queue depth alone is insufficient.
- Maintain bounded prefetch, per-tenant fairness, per-provider concurrency, job time/memory limits, cancellation checkpoints, and capacity reserved for interactive-priority work.
- Add workers only while provider limits, database write capacity, storage throughput and tenant quotas allow. Backpressure or defer work rather than creating an unbounded retry/concurrency storm.
- Use CPU-only OCR as the initial baseline unless representative benchmarks demonstrate a justified and economical accelerator need.

See [queue architecture](./queue-architecture.md) and [monitoring metrics](./monitoring-metrics.md) for job semantics and proposed alerts.

## 4. Database and storage scaling

### PostgreSQL

1. Begin with one managed primary in the approved region, managed high availability, tenant-aware indexes/RLS, bounded connection pooling, and representative query/load testing.
2. Optimize query plans, indexes, pagination, batch sizes and transaction length before increasing instance size.
3. Vertically scale the primary when sustained CPU, I/O, memory, or connection pressure remains after query fixes; validate failover and cost at the new tier.
4. Add a read replica only when read contention demonstrably harms primary write SLOs and the reads can tolerate measured replica lag. Never use a replica for authorization, read-after-write confirmation, allocation/approval correctness, or current financial balances.
5. Consider partitioning large append-heavy tables only after measured table size and query/maintenance patterns justify it. Tenant sharding, database-per-tenant, or cells are later-stage options requiring routing, migration, restore, and support plans.

The primary remains the system of record. MongoDB, Redis as a database, a dedicated search cluster, and a distributed SQL system are not launch requirements.

### Object storage

- Scale originals, previews and exports through managed object storage; use lifecycle tiers only after retrieval latency, retention, legal hold and recovery implications are approved.
- Track bytes and object counts by tenant and storage class; retain immutable originals according to policy, and expire derived/temp outputs according to their shorter lifecycle.
- Use regional replication only after residency, provider terms and cost decisions. Database replicas/backups do not protect object bytes.
- Keep large-file transfer off API instances and cap page count, decompression expansion and export size. Verify checksums on promotion and recovery.

## 5. Tenant-level limits and fairness

The platform must support configurable quotas and observable usage. The following are **initial product/operational proposals**, not locked entitlements; validate with pilots and pricing before enforcing customer-facing plan limits.

| Resource | Proposed initial guardrail | Enforcement and response |
|---|---:|---|
| Original file | 25 MB per file | Matches the proposed document intake limit; reject oversized input explicitly. |
| ZIP transport | 250 MB and at most 100 files; 250 MB expanded total | Validate before processing; reject nested archives and expansion-limit violations. |
| Concurrent document-processing jobs | 2 per tenant initially | Fair queue scheduling; additional jobs wait visibly rather than consuming all workers. |
| Bank import | 100,000 rows per import as an initial ceiling | Stream in bounded batches; larger historical onboarding needs an explicitly scheduled bulk-import path. This ceiling requires benchmark validation. |
| Active report/export jobs | 2 per tenant initially | Queue additional requests; expire temporary outputs and enforce a configurable archive size cap. |
| API request rate | Route-class and identity-aware policy; no universal numeric limit until traffic baseline | Apply burst and sustained limits at edge/API; provide `429` and retry guidance; separate internal callbacks and uploads. |
| Storage and monthly processing | Plan-configurable budgets set after pilot economics | Warn at configurable thresholds; throttle or block new noncritical processing before exhausting shared capacity; preserve read/export and data portability paths. |

Quota enforcement is tenant-aware, atomic enough for the defined limit, and not dependent on a client-supplied tenant ID. Platform security, malware response, deletion, recovery and legal holds are never disabled because a tenant exhausted a commercial quota. Quota exhaustion produces a visible reason and support/recovery path, not silent data loss.

## 6. Horizontal isolation and evolution triggers

Use the least complex step that resolves measured pressure:

1. Optimize code, SQL, indexes, batch size and object-transfer path.
2. Adjust API/worker replica count or instance size within tested connection and provider budgets.
3. Separate a saturated worker lane or add a read replica for explicitly stale-tolerant reads.
4. Use per-tenant fair scheduling, configurable limits, and dedicated worker capacity for contractual isolation needs.
5. Evaluate cell-based tenancy or dedicated database/storage for a tenant whose volume, residency, or contractual isolation cannot be met in the shared deployment.
6. Adopt a separate service or specialized search/data store only when an independently owned workload and operating model justify the additional failure modes.

Triggers for review include sustained SLO breach despite tuning, repeated noisy-neighbor impact, inability to meet validated throughput at acceptable cost, database restore/maintenance windows exceeding recovery objectives, provider quotas that cannot be increased, or a customer/regulatory requirement for dedicated isolation. Any move requires migration/rollback, tenant routing, observability, security and restore tests.

## 7. Capacity review and references

Capacity assumptions, formulas, traffic envelopes, load tests and scale decision gates are maintained in [capacity planning](./capacity-planning.md). Recovery and availability targets are described in [reliability strategy](./reliability-strategy.md) and [disaster recovery plan](./disaster-recovery-plan.md).

