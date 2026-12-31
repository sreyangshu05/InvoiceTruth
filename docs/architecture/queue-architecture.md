# InvoiceTruth Queue Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-019 - Background Jobs & Event Processing Architecture  
**Status:** Proposed target pattern; managed provider not selected  
**Date:** 2026-11-30

## 1. Decision

Use a **managed cloud queue with dead-letter support**, durable PostgreSQL job state, a transactional outbox and idempotent Python consumers. The queue is a delivery/dispatch mechanism, not the source of truth for job state or financial records. The API and workers are separate processes of the modular monolith; logical queues and worker pools isolate latency and resource profiles without introducing microservices.

Select SQS, Azure Service Bus or Google Cloud Pub/Sub only after cloud/deployment and data-residency decisions (`D-02`, `D-07`). Do not deploy Redis/BullMQ or a self-managed RabbitMQ broker for V1. Revisit only when provider-specific capability, cost, workload or customer deployment requirements justify the operational trade-off.

## 2. Technology comparison

| Option | Strengths | Trade-offs and risks | InvoiceTruth fit |
|---|---|---|---|
| **Managed cloud queue** (SQS, Azure Service Bus, Pub/Sub) | Managed durability, scaling, redelivery and operational controls; DLQ and cloud IAM patterns; avoids broker-cluster operations. | Vendor-specific delivery, ordering, visibility/acknowledgement, quotas and DLQ semantics; cloud choice and region remain open. Database/queue still need outbox coordination. | **Recommended.** Matches selected stack; integrate through a small adapter and test the selected provider's exact semantics before provisioning. |
| **RabbitMQ** | Mature routing, exchanges, acknowledgements, dead-letter patterns and broad ecosystem; can be self-managed or managed. | Broker operations, patching, clustering, monitoring, capacity and regional failover add burden. Routing/retry configuration can become difficult to reason about. | Credible alternative if deployment requires broker portability or advanced routing, but no current V1 need offsets operational cost. |
| **Redis-backed queue / BullMQ** | Developer-friendly job scheduling, delayed jobs, rate limits and familiar TypeScript ecosystem; useful for applications already operating Redis. | Redis persistence/failover and queue semantics need explicit configuration; adds a stateful service. BullMQ is Node/TypeScript-oriented while selected API/workers are Python; cross-language integration would add complexity. Redis is not durable financial state. | **Not selected.** No Redis cache is planned for V1, and stack is Python. Reassess only if the product introduces a Node service or measured queue features justify the dependency. |
| **Celery + RabbitMQ/Redis** | Python-native task ecosystem, routing, retries and worker pools; broad support. | Requires operating the broker and configuring durable acknowledgement/retry semantics; Celery result backend should not replace domain/job state. Redis broker still adds a stateful service. | Technically viable if the team explicitly chooses self-managed infrastructure; not simpler than managed queue for the current cloud SaaS decision. |
| **Direct database polling only** | Minimal infrastructure and simple local development. | Polling/locking contention, poor burst behavior and limited independent scaling; can turn the primary database into a broker. | Use PostgreSQL for durable job/outbox/inbox state and scheduler due records, not as the only high-volume dispatch transport. A low-volume development adapter may poll while preserving production contracts. |
| **Workflow engine (e.g. Temporal)** | Durable long-running orchestration, timers, retries, signals and workflow history. | New runtime/model/operations and migration complexity; does not remove domain idempotency or financial authorization requirements. | Defer. Existing workflows can use persisted `WorkflowExecution`, queue jobs and explicit state transitions; revisit if long-lived compensation/saga needs prove too complex. |

## 3. Logical topology

The following are logical lanes, not a requirement for separate broker clusters. Use separate queues/topics or weighted consumers only where the selected service supports them and measured isolation needs justify them.

| Lane | Workload | Worker profile |
|---|---|---|
| `document-safety` | File signature checks, malware scan, safe-to-process gating | I/O-bound, strict object access, high priority |
| `document-processing` | Classification, text extraction, OCR, line extraction | CPU/I/O mix; independently scaled; provider quotas and page-cost limits |
| `entity-matching` | Entity resolution and duplicate candidates | CPU/database-bound; tenant-fair concurrency |
| `reconciliation` | Bank imports, matching sessions, deterministic reconciliation | Database-bound; transactional batch size, version checks and idempotency |
| `integrations` | Accounting/provider sync, callbacks, checkpoint recovery | Provider-specific concurrency/rate limits and secret references |
| `notifications` | Email/in-app delivery and scheduled reminder dispatch | I/O-bound; provider idempotency and bounce handling |
| `reports-exports` | Report rendering and evidence/audit exports | Memory/disk bounded; private temporary outputs and authorization recheck |
| `retention-maintenance` | Archival, retention checks, integrity sweeps and cleanup | Low-priority, cancellable and policy revalidated before mutation |

The target provider may not implement all these lane names as first-class queue features. Keep the application contract logical and map it to provider queues/subscriptions/consumer groups without assuming identical ordering, delay or redelivery behavior.

## 4. Durable job state and dispatch

### Transactional acceptance

For any API/domain request that schedules work:

1. Authenticate and authorize; resolve tenant/entity from trusted server context.
2. Validate target ownership, request schema, quota and idempotency key.
3. In one PostgreSQL transaction, persist the accepted domain/job state, the outbox message, and any mandatory audit record.
4. Commit before the API returns `202 Accepted`.
5. An outbox relay publishes the message and marks the outbox delivery state. If it crashes between publish and marking, it may publish again; the consumer inbox makes redelivery safe.

Never write a queue message first and then hope the database commit succeeds. Never return success for an uncommitted enqueue intent.

### Consumer flow

1. Receive a message with ack/visibility behavior appropriate to the provider.
2. Validate schema version, event/job ID, tenant context, payload size and allowed operation.
3. Create or inspect a unique inbox/dedup record.
4. Acquire a bounded lease and mark durable job state `running`.
5. Load the referenced source resource through the owning module under tenant authorization; check expected version and policy.
6. Execute idempotently; commit domain mutation, audit, consumer outcome and any next outbox event atomically when possible.
7. Acknowledge only after the durable outcome is recorded. On crash/timeout the broker may redeliver; handler returns the recorded outcome instead of reapplying effects.

Job payloads carry stable identifiers, schema version, operation, tenant/entity scope, correlation/causation IDs, target version, and idempotency key. Do not embed document bytes, OCR text, bank statements, passwords or credentials. Queue IDs and payload tenant IDs are validated against persisted records and are not user authorization.

## 5. Retry, visibility timeout and dead-letter policy

- The worker must complete or extend its lease/visibility timeout before provider-specific limits; long jobs heartbeat and checkpoint safe progress.
- A transient failure uses exponential backoff with jitter and honors provider `Retry-After`. A separate delayed retry queue/table may be used if the chosen broker has no reliable scheduling feature.
- Do not use immediate hot-loop retries. Circuit-break an unhealthy external provider and defer work without consuming all workers.
- Nonretryable errors move directly to explicit failed/review status. Retry only transient infrastructure/provider errors.
- The target behavior is a bounded retry count followed by DLQ, safe error classification, alert and audited replay. P00-013 wording conflicts between “3 retries” and “3 attempts”; this policy must be configured by a single clarified count before production. Track initial attempt and retry count separately.
- For database failures, rely on transaction rollback and broker redelivery; do not mark a job successful before commit.
- For timeouts with an unknown external side-effect result, set `outcome_unknown`, query provider state or reconcile a stable external ID before another call.
- DLQ retention must be long enough for operational response but bounded by data-retention policy; use references rather than raw payloads and delete/redact according to `D-10` and provider terms.
- Redrive requires a named role, reason, target version confirmation, and audit event. It can never bypass approval or tenant checks.

## 6. Idempotency and effect safety

The broker guarantees neither uniqueness nor order. Use:

- Unique outbox event ID and consumer inbox key `(consumer_name, event_id)`.
- Unique logical job effect key `(tenant_id, operation_type, target_id, target_version, action_key)`.
- Source object checksum and immutable `DocumentVersion` for file ingestion deduplication.
- Provider/tenant/external record mapping keys for integration imports.
- Domain constraints and stable idempotency keys for allocations, approvals, exports, notifications and other repeatable operations.
- Optimistic version checks or row locks for concurrent writes; stale inputs produce a conflict/recompute state.

For a financial mutation, the domain transaction must include: reauthorization/current-state validation; amount/currency/state invariants; unique effect protection; business mutation; audit append; event/outbox write. Consumer acknowledgment comes afterward. External provider actions require a provider idempotency key or a reconciliation-based unknown-outcome flow. “Exactly once” may be asserted only for the committed domain effect protected by those constraints, never for transport or external delivery.

## 7. Ordering, concurrency, fairness and tenant isolation

- No global FIFO or exactly ordered delivery is assumed. Use per-aggregate sequence/version where event order matters; consumers reject stale versions or reload current authoritative state.
- Serialize only operations that require it (same invoice/payment/approval target); independent tenants/targets proceed concurrently.
- Set bounded worker concurrency, prefetch, batch size and memory/time budgets per lane. Do not run CPU-heavy OCR in API request workers.
- Apply per-provider throttles, per-tenant fair scheduling and tenant quotas to prevent noisy neighbors.
- Queue consumers revalidate active tenant/membership/connection/consent before accessing a protected resource. RLS/tenant-aware repositories and object authorization remain active.
- Tenant-specific queue names are not required for isolation; scope is enforced in payload validation, database RLS, repository checks, object keys and authorization policy.
- Cross-tenant IDs, stale queue messages, revoked connectors, and replayed webhooks are rejected or quarantined with safe diagnostics and audit.

## 8. Scheduling, cancellation and retention

Scheduled reminders, archival and exports are generated from durable due records or a managed scheduler that emits a deduplicated job. Do not rely on an in-memory timer or a queue message as the only record that work is due.

Before dispatch, re-evaluate the schedule version, current target state, due time in the tenant's configured timezone, membership/consent and retention/legal hold. Reschedule/cancel with a new version rather than deleting audit history. Cancellation stops only work that has not crossed an irreversible boundary; committed effects remain and require an explicit compensating command from the owning module.

Define separate retention for completed job metadata, outbox/inbox dedup records, DLQ references, temporary exports and provider payloads. Retention for financial evidence/audit is governed by domain policy and must not be shortened by queue cleanup.

## 9. Provider selection and verification gates

After cloud and region decisions, benchmark the selected queue for durability, DLQ/replay, throughput, burst scaling, latency, message size, visibility/lease behavior, delayed retry, IAM, encryption, regional availability, quotas and cost. Validate outbox crash windows and duplicate deliveries with fault injection. Verify:

- queue publish failure after database commit;
- duplicate/out-of-order messages and worker termination before/after commit;
- provider timeout where remote side effect may already have succeeded;
- retry exhaustion, DLQ replay, cancellation and schema-version mismatch;
- tenant isolation, revoked consent and stale target version;
- 120 documents/minute and 2,000 bank rows/second proposed workload targets, while preserving interactive API latency and manual fallback.

## 10. Related documents

- [Background Processing](./background-processing.md)
- [Event Catalogue](./event-catalogue.md)
- [Final Technology Stack](./final-technology-stack.md)
- [Technology Comparison](./technology-comparison.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [Tenant Isolation Strategy](./tenant-isolation-strategy.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
