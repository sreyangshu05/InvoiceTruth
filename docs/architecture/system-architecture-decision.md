# InvoiceTruth System Architecture Decision

**Decision ID:** ADR-P01-002  
**Title:** Modular Monolith with Independently Scaled Asynchronous Workers  
**Status:** Proposed for approval  
**Date:** 2026-11-30

## Context

InvoiceTruth must preserve financial evidence and tenant boundaries while supporting document ingestion, OCR/extraction, entity resolution, purchase/delivery/invoice matching, bank imports, discrepancy approvals, and audit exports. Several of these workflows are transactional and closely related. OCR and bulk processing, by contrast, are resource-intensive, bursty, and dependent on external services.

The Phase 00 PRD sets proposed targets of 500 concurrent active users, 120 documents/minute, 2,000 bank rows/second, API read/write p95 of 300/500 ms, and async single-page extraction p95 of 15 seconds. These values require validation. The PRD also requires at-least-once job delivery with idempotency and a DLQ, strict tenant isolation, immutable originals, and atomic financial updates.

The Phase 00 PRD is pending sign-off; D-01 (geography), D-02 (deployment model), D-05 (OCR strategy), and D-07 (data residency) are unresolved. This decision describes the application architecture and does not choose a cloud vendor, region, or OCR provider.

## Decision

Adopt a **modular monolith for business domains with a durable asynchronous worker tier**:

- Keep business modules in one application codebase with explicit interfaces and dependency direction.
- Keep tenant/access, evidence, entities, reconciliation, discrepancy/approval, and audit boundaries in the same transactional business application for V1.
- Deploy the API as stateless replicas and deploy background workers separately so they can be independently scaled and resource-limited.
- Use a managed queue and DLQ for long-running, retryable work; persist job/workflow state and use idempotent handlers.
- Keep OCR and file-processing workers logically independent from interactive API request handling, but do not make each worker/domain a separate microservice by default.
- Use synchronous in-process calls and PostgreSQL transactions for short, tightly coupled business operations. Use events/commands only at asynchronous boundaries.
- Treat provider adapters as replaceable integration boundaries; do not let provider payloads become core domain contracts.

This is **not** a decision to implement full event sourcing, an enterprise service bus, a microservice for each domain, or Kubernetes.

## Consequences

### Benefits

- Financial state changes and related audit events can remain atomic in PostgreSQL.
- Worker CPU/GPU and provider latency cannot consume the API's interactive request capacity.
- OCR and other queue-backed workloads absorb month-end bursts and can scale independently.
- A single codebase and shared domain types reduce contract drift and simplify a small team's development and local testing.
- The queue, adapter, and module boundaries provide a path to later service extraction if measurements justify it.

### Costs and trade-offs

- Modules share a release train and database; strict dependency rules and table ownership conventions are necessary to prevent a "big ball of mud."
- API and worker deployments are separate operational units even though they share a codebase.
- At-least-once queue delivery requires idempotency, job-state persistence, retries, DLQ monitoring, and replay tooling.
- Some modules cannot be scaled independently until they are assigned separate worker pools or extracted.
- A shared relational database can eventually become a scaling or ownership constraint; database partitioning and service extraction are later options, not assumed V1 work.

## Boundaries and interaction rules

| Boundary | Rule |
|---|---|
| Module boundary | Each module owns its invariants and write paths. Other modules use a public application interface, not internal tables or private functions. |
| Transaction boundary | Short, coupled operations (for example, reconciliation state plus audit entry) are committed in one database transaction. |
| Async boundary | Long-running extraction, import, matching batches, and exports use durable queue messages and persisted workflow state. |
| Tenant boundary | API and worker resolve tenant context from trusted persisted/authenticated state. Every database, object-store, queue, and search access is tenant-scoped and tested. |
| Evidence boundary | Queue payloads carry identifiers/references, not raw files or unnecessary PII. Original bytes remain immutable and are checked with SHA-256. |
| Provider boundary | OCR/email/accounting providers are called through adapters with timeouts, circuit breakers, bounded retries, and recorded provider/model version. |
| Compatibility boundary | Version job/event envelopes. During deployment overlap, consumers must tolerate supported previous message versions and replay safely. |

## Initial domain modules

1. Tenant and authorization.
2. Intake and immutable evidence.
3. Classification and extraction.
4. Master entities and aliases.
5. Reconciliation and allocations.
6. Discrepancy and approval workflow.
7. Audit and export.
8. External integration adapters.

These are logical modules, not eight services. Audit writes should be part of the business transaction; any later audit export/indexing can be asynchronous.

## Initial deployment units

- Static web client.
- Stateless API service.
- Worker service(s) from the same codebase. Initially separate OCR/file-processing from API; split OCR and matching/import/export pools only where measured resource or throughput needs warrant it.
- Managed PostgreSQL, object storage, queue/DLQ, identity, and telemetry services, chosen after geography, deployment, OCR, and residency decisions.

## Rejected alternatives

| Alternative | Reason not selected now |
|---|---|
| Unstructured single monolith | Simple deployment, but weak internal boundaries make financial domain rules, tenant authorization, and future worker separation harder to maintain. A monolithic deployment could still be used for a prototype, but the code should follow modular boundaries from the start. |
| Microservice per domain | Creates distributed transactions, independent data ownership, API/version management, more deployments, and operational load before there is evidence of independent team or scaling needs. |
| Fully event-driven/event-sourced system | Event queues are useful for background work, but requiring asynchronous events for every interaction makes consistency, debugging, ordering, replay, and user feedback unnecessarily complex. Event sourcing is not needed to meet the append-only audit requirement. |
| Enterprise SOA/ESB | Central integration governance and a service bus are disproportionate to the current product scope. Explicit REST APIs and adapters cover known external boundaries. |
| OCR inside API request process | Risks timeouts, memory/CPU contention, provider outages, and failure to meet interactive API p95. |
| OCR as a separately owned microservice on day one | Resource isolation is needed; separate organizational ownership and service-level data/API autonomy are not yet justified. A separately deployed worker pool provides the needed isolation with less complexity. |

## Evolution policy

First scale API replicas and worker concurrency. Next, split worker pools by resource profile or queue age (for example OCR versus matching) while retaining the shared codebase. Add a dedicated search index, database partitioning, or service only after repeatable benchmarks identify a limit.

Extract a module into a service only when:

- A measured availability, throughput, or resource requirement cannot be met with process/worker-pool isolation.
- The module has a stable contract and can own its data without frequent cross-module ACID writes.
- Independent deployment or failure containment produces a clear business benefit.
- A team can own its security, deployment, on-call, migrations, and operational cost.
- The organization accepts eventual consistency, message versioning, and distributed failure handling for that boundary.

OCR/document processing is the leading future extraction candidate if model serving, hardware, provider controls, or release cadence diverge substantially. Reconciliation, approvals, and audit remain together unless evidence demonstrates a safe boundary.

## Validation and review

Before production approval, load-test the proposed NFR targets and run fault scenarios for OCR outage, queue redelivery, worker termination, DLQ replay, partial upload, and database failover. Confirm that upload and manual review continue during OCR outages and that duplicate jobs never duplicate evidence, allocations, approvals, or audit effects. Revisit this ADR if validation or production telemetry contradicts its assumptions.

## Related documents

- [Architecture Style Analysis](./architecture-style-analysis.md)
- [Technology Stack Analysis](./technology-stack-analysis.md)
- [Final Technology Stack Recommendation](./final-technology-stack.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth Open Decisions](../InvoiceTruth_Open_Decisions.md)

