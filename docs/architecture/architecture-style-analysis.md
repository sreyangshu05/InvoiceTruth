# InvoiceTruth Architecture Style Analysis

**Phase:** 01 - System Architecture  
**Prompt:** P01-002 - Architecture Style Evaluation  
**Status:** Recommendation for review; not an approved architecture  
**Date:** 2026-11-30

## 1. Executive recommendation

Use a **modular monolith for the business application, with a durable asynchronous worker tier**. The API and domain modules share one codebase and transactional PostgreSQL database. OCR, file parsing, bank CSV imports, and other long-running tasks run in separate worker processes/containers that consume managed queues and can scale independently from the API.

This is deliberately not a microservice-per-domain design and not a fully event-sourced or event-driven system. Synchronous business operations remain ordinary in-process calls and database transactions. A managed queue is used at boundaries where work is slow, bursty, retryable, or dependent on an external provider.

The OCR/document-processing workers **should operate independently of the main API runtime** for resource, scaling, and failure isolation. Initially they should remain part of the same application codebase and domain model, rather than becoming separately owned microservices.

## 2. Context and constraints

The [Phase 00 PRD](../InvoiceTruth_PRD_v1.0.md) describes a multi-tenant financial evidence product with immutable source documents, extraction and correction history, entity resolution, deterministic reconciliation, approvals, and audit exports. The [NFR specification](../P00-013-Non-Functional-Requirements-Specification.md) contains proposed targets that require validation:

- 500 concurrent active users and a 3x peak burst.
- At least 120 documents/minute and 2,000 bank rows/second in asynchronous processing.
- Single-page extraction p95 <= 15 seconds, subject to provider validation.
- Core API read p95 <= 300 ms and write p95 <= 500 ms.
- At-least-once background delivery, idempotent processing, and DLQ after three retries.
- Strict tenant isolation, append-only audit events, immutable source files, and decimal arithmetic.

These are architectural inputs, not verified capacity. The product also has coupled financial invariants: a match links documents and entities; discrepancies lead to review/approval; corrections must preserve the original evidence and audit history. Splitting these workflows across independently owned services too early would turn local ACID transactions into distributed consistency problems.

The Phase 00 PRD is pending decision sign-off. Geography, deployment model, OCR strategy, and residency remain open (D-01, D-02, D-05, D-07). This recommendation therefore selects an architecture shape, not a cloud provider or production topology.

## 3. Architecture styles compared

| Style | Operational complexity | Development cost | Deployment complexity | Independent scaling | InvoiceTruth fit |
|---|---|---|---|---|---|
| Traditional monolith | Low initially; can grow as internal coupling grows | Low initial cost; changes become harder if boundaries are unclear | Low: one application deployment | Limited at application level; background work can still be queued | Viable for a prototype, but does not sufficiently emphasize domain boundaries and worker isolation |
| **Modular monolith** | **Low-to-moderate**; one business application plus managed data/queue | **Moderate, controlled**; requires module discipline but avoids distributed-system overhead | **Low-to-moderate**; API and worker processes deploy separately from a shared codebase | API and worker pools can scale independently; individual business modules do not scale independently | **Best initial fit** for coupled workflows, a small product team, and distinct compute-heavy processing |
| Microservices | High: service discovery, observability, security, on-call, data ownership, and failure management | High: contracts, integration tests, and distributed transactions add ongoing work | High: many pipelines, versions, rollouts, and compatibility requirements | High where a service has a real independent resource or ownership profile | Not justified for every domain at V1; retain as a later option for measured bottlenecks or clear team boundaries |
| Event-driven architecture | Moderate-to-high: delivery semantics, schemas, replay, ordering, and DLQs need governance | Moderate-to-high: async flows and eventual consistency are harder to reason about | Moderate-to-high: broker, consumers, schema changes, and replay operations | Strong for asynchronous consumers and burst absorption | Use selectively for ingestion/extraction and other long-running tasks, not as the only communication model |
| Service-oriented architecture (SOA) | Moderate-to-high, especially with central governance/ESB | Moderate-to-high; service contracts and integration governance add effort | Moderate-to-high; shared middleware can become a central dependency | Good for enterprise integration with many independently managed systems | Too broad for the current V1; use explicit API/adapter boundaries without introducing an ESB or SOA governance program |

### Interpretation

- A modular monolith is a monolith in **domain ownership and codebase**, not a requirement that every process be deployed as one binary.
- Event-driven communication is a **selective interaction pattern**. It can coexist with a modular monolith; using a queue does not make every module a microservice.
- SOA and microservices both promote service boundaries. Microservices emphasize independently deployable services with their own data/operational autonomy; SOA often emphasizes enterprise-wide reusable services and shared integration governance. Neither is automatically better for a single product team.

## 4. Proposed domain boundaries

Keep the following business capabilities as modules with explicit public interfaces and owned invariants. They may share one database, but a module should not reach into another module's internal tables or bypass its rules.

| Module | Owns | Important dependency |
|---|---|---|
| Tenant, identity mapping, and authorization | Tenant memberships, role/permission decisions, server-side field masking | Every request and worker operation must resolve an authorized tenant context |
| Intake and evidence | Upload lifecycle, file validation, SHA-256, immutable original reference, document status | Starts extraction only after a durable, validated evidence record exists |
| Classification and extraction | File/page interpretation, OCR adapters, extraction versions, confidence and provenance | Produces candidate fields for review; does not decide financial truth |
| Master entities and aliases | Tenant-scoped supplier/customer identities, aliases, identifiers | Supplies canonical entities to matching; merge operations are audited |
| Reconciliation | Deterministic PO/delivery/invoice/bank matching, tolerances, allocations, match evidence | Uses canonical entities and reviewed extraction data; monetary changes remain transactional |
| Discrepancy and approval workflow | Exceptions, review actions, waiver/approval state and separation of duties | Consumes reconciliation results; all state changes create audit records |
| Audit and export | Append-only activity evidence, audit package generation, portable export | Audit event is committed with the business state transition it describes |
| External integrations | Future email/accounting/bank adapters and their provider-specific mapping | Invokes domain interfaces; provider outages must not corrupt core records |

These are logical boundaries, not a mandate to create eight deployments. Cross-cutting concerns such as tenant identity, correlation IDs, schema migrations, and transaction handling need shared conventions.

## 5. Coupling and workload analysis

### Tightly coupled transactional operations

Keep these operations within the modular application and, where possible, one PostgreSQL transaction:

- Creating document metadata/job state after an upload is validated and its evidence reference is durable.
- Recording a reviewed extraction version and its actor, timestamp, and before/after differences.
- Creating or changing a reconciliation result, allocation, discrepancy, or approval state.
- Appending the audit record for a business state change.
- Enforcing tenant, role, and blind-receiving rules before returning data.

The original file remains in object storage; a database transaction cannot atomically commit an object write and relational rows. Use a staged upload/finalization state machine and compensating cleanup/reconciliation for incomplete uploads rather than pretending object storage and PostgreSQL share a transaction.

### Independently scalable or failure-prone workloads

| Workload | Why isolate it from API capacity | Initial isolation |
|---|---|---|
| OCR and image/PDF processing | CPU/GPU, memory, provider latency, variable page counts, and third-party outages | Separate worker deployment and queue; bounded concurrency and provider circuit breaker |
| File scanning, parsing, and normalization | Untrusted files and bursty CPU work should not consume interactive request capacity | Worker process; resource limits and file validation |
| Bank CSV/OFX import | Batch parsing can be CPU/memory intensive and produces many rows | Async worker; batch checkpoints and idempotent row import |
| Entity resolution and matching | Throughput may rise with tenant volume; deterministic work should not block API requests | Start in worker pool; separate queue/worker pool only if profiling shows different scaling needs |
| Audit ZIP generation and bulk exports | Large reads, compression, and object transfer can be slow | Async export job; short-lived, authorized download link |
| API/web requests | Interactive latency and availability should be protected from worker backlogs | Stateless API deployment, independently scaled on request/CPU/connection metrics |

OCR is the strongest candidate for a different resource profile, but that alone does not require an independent service boundary. A separately deployed worker pool using the same domain library and versioned job contract gives resource and failure isolation without adding service-to-service database ownership or a second API contract.

## 6. Communication mechanisms

| Interaction | Mechanism | Reason and rules |
|---|---|---|
| Browser to application | HTTPS REST/JSON API with OpenAPI contract; scoped signed upload/download URLs for large files | Synchronous validation and clear user feedback; never send document bytes through general JSON endpoints when direct object upload is supported |
| Module to module inside API | In-process application/service interface and typed domain commands/results | Keeps coupled invariants understandable and allows one ACID transaction; no loopback HTTP between modules |
| API to background processing | Durable managed queue + database outbox or equivalent dispatch pattern | Buffers bursts and isolates latency; deliver at least once, expect duplicates, use idempotency keys and bounded retries |
| Worker to business state | Domain application service/repository within the same codebase and tenant context | Prevents worker-specific paths from bypassing authorization, audit, or domain rules |
| Worker to OCR/accounting provider | Adapter over HTTPS with timeout, circuit breaker, bounded retry, and provider correlation | Contains provider-specific behavior and keeps outages out of the API request path |
| Internal asynchronous notifications | Versioned domain event/job envelope on managed queue where a consumer is genuinely asynchronous | Include event ID, schema version, tenant ID, aggregate/document ID, correlation ID, and timestamp; do not put raw files, PII, or financial amounts in queue payloads |

Queue messages are references and instructions, not authoritative financial records. Consumers re-load and authorize tenant-scoped state before processing. Persist processing attempts and outcomes; send terminal failures to a monitored DLQ with a controlled replay procedure.

## 7. Event-driven design boundaries

Use asynchronous messages for events/commands such as:

- `DocumentReadyForExtraction`
- `ExtractionCompleted` or `ExtractionNeedsReview`
- `BankImportRequested` / `BankImportCompleted`
- `ReconciliationRequested` / `ReconciliationCompleted`
- `AuditExportRequested` / `AuditExportReady`

The names and schemas should be finalized during detailed design. Keep synchronous operations for user-facing reads and short state transitions. Do not publish a generic event for every internal method call.

For each asynchronous workflow:

1. Commit the business state and an outbox record together.
2. Dispatch the outbox item to the managed queue.
3. Use a stable idempotency key and persisted workflow state in consumers.
4. Acknowledge only after the outcome is durable.
5. Apply bounded retry/backoff, DLQ capture, and safe replay.
6. Trace `correlation_id` across API, queue, worker, and provider without exposing document data in telemetry.

For multi-step extraction/reconciliation, use a persisted document/workflow state machine. Do not require distributed transactions across OCR vendors, queues, object storage, and PostgreSQL. Reprocessing creates a new extraction version; it does not mutate the source evidence or silently overwrite an approved match.

## 8. Deployment topology at launch

```text
Static Web Client
       |
       | HTTPS / OIDC
       v
Stateless API replicas ----------- Managed PostgreSQL
       |                               | RLS / audit / job state
       | durable dispatch              |
       +---- Outbox -> Managed Queue --+
                              |
                 +------------+-------------+
                 |                          |
           OCR / file workers        Import / match / export workers
                 |                          |
                 +------ object storage ----+
```

Initial deployable units:

1. Static web application/CDN.
2. API deployment.
3. Worker deployment(s) from the same application repository and domain packages. OCR/file processing can have a dedicated queue and resource profile.
4. Managed PostgreSQL, object storage, queue/DLQ, identity, and telemetry services selected after cloud/residency decisions.

API and worker releases may be independently rolled out, but job schemas and domain packages must remain backward compatible during deployment. Use expand-and-contract database migrations and support a safe overlap window for old/new worker versions.

## 9. Conditions for architectural evolution

Do not split a module based on anticipated scale alone. Gather telemetry and extract only when the benefit is measurable and exceeds the distributed-systems cost.

### First evolution steps

1. Increase API replicas or worker concurrency using queue age, CPU, memory, and latency measurements.
2. Give OCR, matching/import, and export separate queues/worker pools if they compete for resources or require different scaling limits.
3. Add database indexes, partitioning, read replicas, or a dedicated search system only after query/throughput measurements show the need.
4. Isolate an adapter as a service if provider-specific runtime, security, or release requirements demand it.

### Service-extraction criteria

Extract a bounded context into a microservice only when all or most of the following are true:

- Its resource profile or availability SLO differs materially and cannot be met with a separate worker pool.
- It has a stable domain/API contract and data ownership that do not require frequent cross-module ACID transactions.
- Independent deployability materially improves delivery or limits blast radius.
- A team can own its on-call, security, deployment, data migration, and operational documentation.
- Metrics demonstrate the current deployment boundary is a real bottleneck, not a hypothetical one.
- The cost of asynchronous consistency and duplicate/retry handling is accepted and tested.

Potential future extraction candidates are OCR/document processing (if it gains separate model-serving hardware or provider governance), search/indexing (if PostgreSQL search misses the validated SLO), and external connectors (if many independent integrations need isolation). Reconciliation, approvals, and audit are strongly coupled to financial invariants; keep them together until a stable boundary is demonstrated.

## 10. Decision gates and validation

Before production, validate proposed NFRs with load/fault tests: 500 concurrent users and peak burst, 120 documents/minute, 2,000 bank rows/second, API latency, and OCR p95. Test provider outage behavior, duplicate queue delivery, worker crash/replay, upload finalization failure, tenant isolation, audit atomicity, and database failover.

Revisit this decision if:

- Worker backlog causes missed product processing targets despite independent pools and tuning.
- API latency is affected by document-processing resource use.
- A module repeatedly needs independent deployment, ownership, or compliance controls.
- Database lock/contention or query growth requires explicit data ownership changes.
- Teams or operational responsibilities grow enough to own services end to end.

Until then, a modular monolith with isolated asynchronous workers is the least complex architecture that meets the product's known needs.

## 11. Related documents

- [System Architecture Decision](./system-architecture-decision.md)
- [Technology Stack Analysis](./technology-stack-analysis.md)
- [Final Technology Stack Recommendation](./final-technology-stack.md)
- [Technology Comparison](./technology-comparison.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth Open Decisions](../InvoiceTruth_Open_Decisions.md)

