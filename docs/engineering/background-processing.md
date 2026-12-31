# InvoiceTruth Background Processing Foundation

**Prompt:** P03-014 — Background Processing Infrastructure Foundation  
**Assessment date:** 2026-12-01  
**Status:** **BLOCKED — queue and worker infrastructure not configured**

## 1. Decision and approval status

Phase 01 proposes separate Python worker processes within the modular-monolith codebase, using a managed cloud queue with dead-letter support, PostgreSQL durable job state, a transactional outbox, and at-least-once delivery with idempotent consumers. The managed queue provider depends on deployment and data-residency decisions. The architecture explicitly does not select Redis/BullMQ or self-managed RabbitMQ for V1.

The [Queue Architecture](../architecture/queue-architecture.md) and [Background Processing Architecture](../architecture/background-processing.md) are **proposed for review**, not approved implementations. Python/FastAPI, database/migration tooling and runtime package management also remain unapproved. [P00-018](../P00-018-Risk-Feasibility-Assessment.md) still prohibits coding and infrastructure provisioning pending its six strategic decisions (`D-01`, `D-02`, `D-04`, `D-05`, `D-07`, and `D-16`) and two pilot validation gates.

Repository inspection found no worker source, queue configuration, job contract/schema, scheduler, broker/local emulator, database job/outbox schema, dependency manifest, or executable tests. No worker foundation or non-business demonstration job was created or run. This document records conditional conventions only; it does not claim that asynchronous processing is operational.

## 2. Boundaries and worker conventions

After approvals:

- Keep API, scheduler, and worker entry points in the approved application structure, with workers as separate processes that use the same domain/application interfaces as the API.
- Keep HTTP request handlers short. Persist the accepted operation and durable dispatch intent before returning an asynchronous acceptance response.
- Put business behavior in the owning module's application use case, not in queue adapter callbacks. Queue consumers are transport adapters and do not write another module's private tables.
- Use separate worker pools/process roles when measured CPU, memory, latency, provider-rate, or security requirements justify them. Do not create a service/container per domain by default.
- Give each worker only the database, object-storage, provider, and queue permissions required for its job class. Revalidate tenant, entity, membership, consent, target version, and authorization from trusted persisted state before protected access.
- Do not run CPU-heavy document processing in API workers. Do not implement OCR, classification, entity resolution, reconciliation, integrations, or report business logic in this foundation prompt.
- Use bounded concurrency, memory/time limits, lease/heartbeat behavior and graceful shutdown. Stop accepting new work before shutdown; acknowledge only after a durable outcome is recorded.

## 3. Job naming and contract conventions

Treat names below as a proposal to ratify when the queue/provider and application contract are approved:

- Use a stable, lowercase, domain-qualified operation name with an explicit schema version, for example `document.classify.v1` or `report.generate.v1`.
- Distinguish **commands/jobs** (requests to perform work) from **events** (facts that have already committed). Do not use a successful queue delivery or event receipt as a business outcome.
- Use immutable opaque `jobId` and `eventId`; use a unique `idempotencyKey` for the logical effect, and a distinct attempt identifier/counter for each delivery attempt.
- Include a schema version and validate every payload against the expected version and size limits. Unknown or unsupported versions fail safely into an observable terminal/quarantine path; do not silently reinterpret them.
- Include only identifiers/references required to load authoritative data: operation, tenant/entity scope reference, target resource ID/version, correlation/causation IDs, requested actor or system provenance, enqueue time, and provider/model/mapping/policy version only when needed.
- A `tenantId` or entity ID in a message is a selector/reference, **not authorization**. Resolve it against the persisted job/outbox record and establish trusted tenant context before access.
- Do not include document bytes, OCR text, bank statements, passwords, bearer tokens, connection strings, secrets, or unnecessary personal/financial data in job messages. Store durable state and sensitive results behind authorized domain interfaces.
- Keep payloads compatible across rolling worker deployments. Use additive compatible changes within a version; incompatible meaning/schema changes use an explicitly versioned contract and migration window.

## 4. Durable acceptance, idempotency and concurrency

The proposed reliability model is at-least-once delivery. Exactly-once broker delivery is not assumed. After ratification, use the following end-to-end guarantee:

1. Authenticate and authorize; derive tenant/entity context from trusted identity and persisted membership, not the client job body.
2. Validate target ownership, schema, current state, quota and idempotency key.
3. In one PostgreSQL transaction, persist accepted job/domain state, outbox intent, and any required audit record.
4. Commit before acknowledging the API request as durably accepted.
5. Publish from an outbox relay. Duplicate publication is expected if the relay crashes between publish and marking delivery.
6. On consumption, validate message schema and correlate it to the persisted job/outbox record; deduplicate through a unique consumer inbox key and logical effect key.
7. Recheck current policy, authorization, consent and resource version. Call the owning module's command/query rather than directly mutating its state.
8. Commit domain effects, audit, consumer outcome and any next outbox event atomically where possible; acknowledge the queue only after the outcome is durable.
9. On redelivery, return the recorded outcome without repeating committed effects.

Use expected-version checks or locking for concurrent changes. Keep provider side effects outside database transactions. Use provider idempotency keys where supported; if a timeout leaves the remote outcome unknown, mark `outcome_unknown` and reconcile before replay. Do not treat OCR or matching output as a payment, delivery verification, approval or settlement.

## 5. Retry, terminal failure and dead-letter policy

Retry only transient infrastructure/provider failures such as temporary network errors, selected throttling/server responses, database/storage unavailability, worker interruption, or lease expiry. Do not retry malformed/unsupported input, authorization/tenant mismatch, malware rejection, revoked consent, permanent provider errors, deterministic domain rejection, or a required human decision.

For retryable work:

- Use bounded exponential backoff with jitter and honor provider `Retry-After`.
- Avoid hot-loop retry and provider retry storms; pause or circuit-break when a dependency is unhealthy.
- Record attempt number separately from retry count. A stale input/version generally requires a new evaluation, not blind continuation.
- Apply provider-appropriate lease/visibility timeouts and heartbeat/checkpoint long-running work at safe boundaries.

The Phase 01 proposal has an unresolved ambiguity: P00-013 is described as “3 retries” in one place and “3 attempts” in another. Until an owner resolves it, configure the count only after approval and report initial attempt and retry count unambiguously; do not claim a fixed retry threshold here.

The target architecture includes a DLQ, but provider and retention policy are not selected. When implemented, DLQ records should keep references, safe failure class, attempt history, timestamps and correlation IDs—not raw documents, secrets or full financial payloads. Alert on accumulation/age. Replay must require an authorized operator, reason, target-version check, current tenant/domain authorization and audit record. Replay must preserve idempotency unless a corrected input or explicit new operation has been approved. A DLQ or replay path must never bypass human approval or financial invariants.

## 6. Job lifecycle operations

The proposed durable job lifecycle is:

`accepted` → `outbox_pending` → `queued` → `running` → `succeeded`

Other explicit outcomes include `retry_scheduled`, `review_required`, `failed_terminal`, `dead_lettered`, `cancelled`, and `outcome_unknown`. State transitions must be persisted and observable; queue presence alone is not authoritative job state.

Future operator/developer tooling should support:

- Inspect one job by opaque ID with current state, age, attempt count, safe failure class and correlation ID, subject to access control.
- Pause/resume a worker pool or job class without silently losing accepted work.
- Identify queue age/depth, outbox lag, lease expiry, retry saturation and DLQ age.
- Reprocess only through an authorized, audited action with idempotency and target version preserved.
- Cancel only at safe boundaries; do not imply committed effects are undone.
- Reconcile durable database job state against broker delivery after outages or worker restarts.

Do not expose global job enumeration or tenant-sensitive payloads to ordinary users or logs.

## 7. Observability and correlation

Use structured, redacted operational telemetry with a stable job ID, attempt ID, job type, safe result/failure class, bounded duration, and request/correlation/causation IDs. Propagate correlation across API, outbox, queue, worker and approved provider adapters.

Monitor:

- Enqueued/started/succeeded/failed/retried/cancelled/DLQ counts by job class and safe failure class.
- Queue depth/oldest age, outbox publish lag, retry age, redelivery rate, lease expiry and worker heartbeat.
- End-to-end processing latency, throughput, bounded concurrency and resource saturation.
- Idempotency conflicts, duplicate suppression, stale-version rejections, `outcome_unknown` age and replay result.
- Provider throttle/error class and latency without logging provider request bodies or secrets.

Avoid high-cardinality tenant labels and do not log document contents, OCR text, bank narratives, financial amounts, tokens, credentials, raw queue payloads or signed URLs. Operational job telemetry is not a substitute for the business audit trail. Alert thresholds, retention and monitoring provider require approval.

## 8. Local development and lifecycle

The proposed production direction is a managed queue, not a local broker choice. `D-02` and `D-07` must be resolved before selecting a cloud queue; no local emulator has been approved. Redis is explicitly not the V1 queue/cache, and self-managed RabbitMQ is not selected. An in-process or database-polling development adapter may be evaluated only if it preserves durable acceptance, retries, correlation, idempotency and worker contracts; it must not be presented as production-equivalent without tests.

No commands are currently runnable. Once a provider and environment are approved, document exact commands for starting/stopping the local worker, observing status/logs, draining or pausing work, inspecting DLQ, and safely replaying/cancelling jobs. Keep local credentials separate from production and use synthetic job data only.

## 9. Demonstration job and validation plan

After the application/queue contract is approved, implement a minimal non-business diagnostic job (no customer data or provider calls) only as a test of the actual selected enqueue/worker/status path. The demonstration must:

1. Be submitted through the approved local/test interface with a generated job ID and correlation ID.
2. Be persisted and dispatched through the same durable acceptance boundary intended for production.
3. Be consumed by a real worker process under a restricted test identity.
4. Reach a durable completed status visible to authorized test tooling.
5. Demonstrate duplicate delivery produces one logical effect.
6. Demonstrate a transient failure retries with bounded delay and a terminal failure is visible (and reaches DLQ if supported).
7. Demonstrate worker restart/re-delivery does not lose or duplicate committed work.
8. Verify correlation propagation, safe logs, payload schema rejection and tenant scoping.

This demonstration has **not** been implemented or run. There is no queue, database, app, worker, test identity, or local test environment. No mock-only success is claimed.

## 10. Current acceptance and validation status

| Requirement | Status |
|---|---|
| Approved asynchronous architecture/provider | **No** — architecture proposes a managed queue; provider and local emulator remain unselected. |
| Worker foundation files | **Not created** — coding is gated and runtime/tooling is unapproved. |
| Queue configuration | **Not created** — provider and deployment/residency decisions are unresolved. |
| Job/retry/idempotency/failure conventions | **Documented as proposals** in this document and the Phase 01 source documents. |
| Dead-letter handling and observability | **Not configured** — no broker, durable job store, alerts or worker process. |
| Demonstration job submitted/processed/observed | **Not run** — no runnable application or queue infrastructure. |
| Controlled concurrency/restart/replay tests | **Not run** — no worker or test harness. |

The acceptance criterion “approved background-processing infrastructure is operational” is **not met**. Prerequisites are gate closure, approval of runtime and queue/local service strategy, database/job-state implementation, secrets/identity policy, and a runnable test harness.

## Related documents

- [Background Processing Architecture](../architecture/background-processing.md)
- [Queue Architecture](../architecture/queue-architecture.md)
- [Database Lifecycle](../database/database-lifecycle.md)
- [Database Development Setup](../database/development-setup.md)
- [Docker Development](./docker-development.md)
- [Backend Foundation](./backend-foundation.md)
- [Toolchain](./toolchain.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
