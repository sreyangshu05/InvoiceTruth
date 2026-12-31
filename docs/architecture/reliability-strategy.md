# InvoiceTruth Reliability Strategy

**Phase:** 01 - System Architecture  
**Prompt:** P01-023 - Scalability, Reliability & Disaster Recovery  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Reliability objectives

Reliability means accepted evidence is not lost, financial state remains correct, failures are visible, and optional dependencies can fail without taking down unrelated capabilities. The architecture starts with a modular application, managed PostgreSQL/object storage/queue, and isolated worker pools; it does not presume multi-region active-active operation.

The following are proposed targets inherited from Phase 00 and supporting architecture, not yet contractual SLOs. Validate service tier, geography, deployment model, operational staffing and cost before commitment.

| Indicator | Proposed target | Scope / caveat |
|---|---:|---|
| Customer-facing platform availability | 99.9% monthly | Define exact measurement window, exclusions and maintenance policy before SLA. |
| Managed PostgreSQL availability | 99.95% monthly | Provider/tier and region not selected; validate failure-domain behavior. |
| Core API latency | p95 <= 300 ms; p99 <= 800 ms | Core API reads/writes; exclude upload byte transfer and asynchronous OCR. |
| Accepted upload durability | No success response until object durability and durable DB/outbox intent are confirmed | Reconcile object and metadata state on ambiguous failures. |
| Database recovery point | <= 15 minutes | Proposed backup/PITR objective, subject to provider and restore testing. |
| Service recovery time | <= 4 hours | Proposed objective for core service recovery; validate end-to-end including database, object references, keys and staff response. |
| Processing throughput | At least 120 documents/minute and 2,000 bank CSV rows/second as load-test targets | Proposed Phase 00 capacity targets, not a provider guarantee; reconcile conflicting test conditions and quality/cost. |

For each SLO, define a monitored indicator, an owner, an error budget, an alert route and a customer communication path before production.

## 2. Failure isolation

- **API vs. workers:** OCR, imports, reconciliation, reports and exports run in separate processes with independent concurrency, memory/CPU caps, queues and deploy/rollback controls. A worker crash must not exhaust API request threads.
- **Provider vs. core:** OCR, email, accounting and future bank connectors use timeouts, bounded retries, circuit breakers and provider-specific rate limits. Provider outage delays that feature; it does not silently switch to an unapproved provider.
- **Tenant vs. tenant:** tenant-scoped authorization/RLS/object keys, fair queue scheduling, per-tenant quotas, bounded queries and operational visibility limit noisy-neighbor impact. No per-tenant deployment is assumed by default.
- **Read vs. write:** dashboards/reports use bounded queries and rebuildable projections. Current balances, permissions, approvals, reconciliation outcomes and audit append use authoritative state.
- **Background work vs. database:** cap worker pools and database connections together; pause/defer low-priority bulk work under database saturation.
- **Release vs. data:** use compatible expand-and-contract migrations and staged rollout; application rollback must not require destructive schema reversal.
- **Region vs. region:** launch in one approved region. Cross-region recovery is not assumed until data-residency and replication rules are approved.

## 3. Graceful degradation

| Failure | Available behavior | Prohibited behavior / recovery |
|---|---|---|
| OCR/document-AI provider outage | Accept and durably retain clean uploads; show queued/degraded/manual-review status; continue supported manual entry and existing-document access. | Do not mark extraction complete, discard originals, or call an unapproved fallback. Resume/reprocess after provider health returns. |
| Queue or outbox relay outage | Commit accepted intent and outbox state transactionally; surface delayed processing; alert on outbox age. | Do not claim a job completed or enqueue only in memory. Resume relay and deduplicate deliveries. |
| Worker pool outage | API and safe reads remain available; affected jobs wait with visible status. | Do not run CPU-heavy extraction synchronously in API threads. Reclaim expired leases and resume idempotently. |
| Email intake outage | Direct web/mobile upload remains available; report email delivery/processing state where known. | Do not lose or misroute attachments; retry from durable provider delivery where supported. |
| Accounting/bank integration outage | Preserve last successful sync watermark with freshness indication; manual CSV/PDF flow remains available. | Do not present stale synchronized records as current or silently write partial/unverified updates. |
| Identity provider outage | Existing sessions follow configured expiration/revocation policy; expose an approved break-glass or local authentication route only if previously designed, secured and tested. | Never bypass authentication, share a platform account, or extend sessions silently. |
| PostgreSQL outage/failover | Return explicit retryable service errors for operations that cannot be committed; preserve already durable object data and reconcile uncertain uploads. | Do not return success-shaped responses, make untracked writes, or use stale replica state as authoritative. |
| Object storage outage | Existing metadata and safe non-document views may remain available; new upload/preview/export is explicitly unavailable or pending. | Do not dispatch OCR before object durability is confirmed or return an empty document as if successful. |
| KMS/secrets outage | Fail closed for operations that require protected keys/credentials; continue unaffected operations only if their security boundary remains valid. | Never fall back to plaintext or log secrets. |
| Telemetry outage | Core business writes may continue if audit/security controls are intact; buffer bounded operational telemetry and alert through an independent channel. | If mandatory audit append/integrity checks fail, consequential commands fail closed. |
| Regional cloud outage | Follow the approved recovery plan and communicate degraded/unavailable status. | Do not claim cross-region recovery until replication, residency, keys and restore procedures are tested. |

## 4. Resilience and correctness patterns

- Use timeouts at every network boundary; set them from measured operation budgets and provider behavior, not unlimited defaults.
- Retry only transient faults with exponential backoff and jitter; honor `Retry-After`, cap concurrency, and avoid retrying deterministic validation/authorization failures.
- Use idempotency keys, transactional outbox/inbox, database uniqueness constraints and optimistic version checks for effectively-once domain effects on at-least-once queues.
- Treat ambiguous external outcomes as `outcome_unknown`; query/reconcile provider state before replaying consequential actions.
- Keep database transactions short and avoid holding locks while calling external APIs or object storage.
- Make jobs checkpointable at safe boundaries; cancellation does not reverse committed financial effects.
- Run integrity checks for object checksums, tenant links, audit append chains, queue/job state and financial invariants.
- Use deployment health gates, canaries where supported, and rollback criteria tied to error rate, latency, worker health and data-integrity indicators.

See [background processing](./background-processing.md), [queue architecture](./queue-architecture.md), [observability architecture](./observability-architecture.md), and [security architecture](./security-architecture.md) for detailed controls.

## 5. Operational ownership and validation

| Activity | Accountable role | Minimum evidence |
|---|---|---|
| SLO definition and monthly review | Product/Engineering owner | SLO dashboard, error-budget review, incident and customer-impact summary. |
| Dependency health and queue recovery | On-call/platform operations | Dependency dashboard, worker/outbox/DLQ runbook, replay audit. |
| Financial correctness and audit integrity | Finance-domain/Engineering owner | Idempotency, concurrency and invariants tests; audit completeness checks. |
| Tenant isolation/noisy-neighbor controls | Security/Platform owner | Cross-tenant tests, quota tests, tenant-fairness load test and access review. |
| Backup/restore and regional recovery | Platform operations with data owner | Timed restore evidence, checksum and financial invariant validation, documented gaps. |
| Release rollback | Release owner | Tested application rollback and forward-compatible schema migration procedure. |

Before production, run load and fault-injection exercises for provider timeouts, queue duplication, worker termination around commit, database failover, object-store unavailability, key access loss, and restoration from backup. Record observed RTO/RPO rather than treating design targets as demonstrated.

