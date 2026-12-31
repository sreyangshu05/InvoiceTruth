# InvoiceTruth Background Processing Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-019 - Background Jobs & Event Processing Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Decision summary

Use durable asynchronous jobs on a managed cloud queue with a dead-letter queue (DLQ), backed by PostgreSQL job state and a transactional outbox. API, scheduler and domain modules run in the modular-monolith codebase; separately deployed Python worker processes perform CPU-, I/O- or latency-intensive work and can scale independently. Queue delivery is **at least once**. Every consumer must be idempotent and all consequential financial state changes must be protected by database constraints, version checks and a single owning-module transaction.

Do not select BullMQ/Redis or operate RabbitMQ for V1. Select the managed queue only after `D-02` (deployment model) and `D-07` (data residency) are resolved. Redis is not a job or financial system of record. Events describe committed facts; job commands request work. Neither broker delivery nor event arrival itself constitutes a financial decision.

## 2. Processing scope and per-operation behavior

| Asynchronous operation | Trigger and worker responsibility | Success result | Failure, retry and recovery |
|---|---|---|---|
| OCR processing | Clean, authorized `DocumentVersion` accepted for extraction; worker reads the immutable object and calls the approved OCR adapter. | New versioned `ExtractionResult` with provider/model provenance, status and confidence; emits `ExtractionCompleted` or `ExtractionNeedsReview`. | Retry transient provider/network/timeouts only. Invalid/corrupt/encrypted input and schema/permission errors are terminal or review-required. Preserve original upload; manual review and authorized reprocess remain available. |
| Document classification | Safe document or upload accepted; worker classifies type and records source/version provenance. | `DocumentClassified` with proposed document type and evidence references. | Transient parser/provider errors retry; ambiguous or unsupported types route to review. Never discard or overwrite source classification history. |
| Field and line extraction | Classification/OCR result ready; worker normalizes candidate header, tax, line and reference fields. | Extraction candidate persisted; owning domain validates before accepting values. | Invalid arithmetic/schema/low confidence routes to human review. Reprocessing creates another attempt; never silently replace a corrected or accepted financial value. |
| Duplicate detection | Document accepted or reconciliation candidates change; worker computes deterministic hashes/keys and explainable similarity candidates. | Duplicate candidate and provenance emitted; confirmation remains an authorized human/domain decision. | Retry transient index/database failures. Preserve candidates and inputs; replay is idempotent. Do not merge records or suppress an invoice solely on name similarity. |
| Entity matching | A party/reference needs resolution; worker creates tenant-scoped candidates using identifiers, aliases and relevant evidence. | `EntityResolutionCompleted` or `EntityResolutionAmbiguous`, with scoring components and provenance. | Ambiguous matches go to review. No automatic cross-tenant lookup, entity merge or identity overwrite; merge is a separately authorized operation. |
| Reconciliation | Approved source records change or an authorized request starts a session; worker evaluates versioned rules and deterministic evidence. | Session/candidate decisions are persisted with evidence references; emits `MatchCompleted`, `VarianceDetected`, `DuplicateCandidateDetected` or `ReconciliationNeedsReview`. | Retry infrastructure failures against the same immutable input/rule version. Stale source versions require a new evaluation, not blind continuation. Financial allocation, approval, delivery verification and settlement are never implied by retry or match. |
| Report generation | Authorized report request or scheduled report becomes due; worker reads a tenant-scoped, permission-filtered snapshot/read model. | Versioned report result/status (`ReportGenerated`) with bounded download access. | Retry transient query/storage errors. Authorization is checked again at creation and retrieval; expired or revoked scope blocks access. |
| Integration synchronization | Authorized user/system requests a sync or a provider callback indicates a change; adapter fetches source records and uses versioned mappings. | Cursor/checkpoint advances only after durable outcome; emits `IntegrationSyncCompleted` and record-level outcomes. | Respect provider throttling/`Retry-After`, back off transient failures, stop on revoked consent/invalid scope and request reauthorization. Resume from a checkpoint; deduplicate external IDs and event IDs. |
| Email notifications | A committed domain/workflow fact creates a notification intent; delivery worker sends the minimum required message. | `NotificationDelivered` or provider-accepted status is recorded. | Retry transient transport errors with a stable provider idempotency key where supported. Terminal bounce/invalid address is visible; delivery/read never changes business approval state. |
| Scheduled reminders | A durable due-time record or approved workflow timer becomes due; scheduler enqueues a tenant-scoped reminder intent. | Notification intent is created once for the specific target, schedule version and due period. | Scheduler scans resume after outage; uniqueness key prevents duplicate reminders. Recheck current status, consent, membership and timezone at dispatch; cancel if no longer applicable. |
| Document archival | Retention policy and document age make an authorized object eligible; archival worker changes storage tier or marks retention action through the owning module. | `EvidenceRetentionChanged` with object version, policy and audit reference; source remains traceable. | Retry transient storage calls. Recheck legal hold, retention, tenant region and policy before action. Never delete or overwrite the original as an implicit retry; deletion requires a separate approved lifecycle command. |
| Data export | An authorized export request creates a bounded job; worker assembles permitted evidence and audit material. | Export becomes ready with manifest/checksums and a short-lived authorized download path. | Retry transient read/storage failures. Partial outputs are private and not marked ready; replay is idempotent and temporary artifacts are expired safely. Recheck authorization before link issuance/download. |

All jobs resolve the tenant and entity scope from trusted persisted command/outbox context and re-authorize before accessing protected records. A queue message is never sufficient authorization.

## 3. Job lifecycle

Persist job state before publication. Recommended states:

`accepted` → `outbox_pending` → `queued` → `running` → `succeeded`

Nonterminal/error transitions:

- `running` → `retry_scheduled` → `queued` for eligible transient errors.
- `running` → `review_required` for valid input that needs a person or business decision.
- `running` → `failed_terminal` for non-retryable errors.
- Exhausted retries → `dead_lettered`, with safe error class, attempt history and recovery instructions.
- Authorized cancellation before irreversible work → `cancelled`; a running operation records a cancellation request and checks at safe boundaries.
- `outcome_unknown` is used when an external side effect may have occurred but its response was lost. Reconcile provider status before replay; never assume failure and repeat a consequential action.

Job history records immutable job ID, tenant/entity scope, operation type, correlation/causation IDs, requested actor/system identity, input resource IDs and versions, policy/model/mapping version, attempt count, lease/heartbeat, timestamps, status, safe failure class and replay lineage. Avoid duplicating full document contents or financial payloads into job records.

## 4. Delivery guarantees and financial idempotency

### Queue and consumer guarantee

The queue may redeliver after timeout, worker termination, acknowledgement loss or operator replay. Exactly-once broker delivery is not assumed. The desired guarantee is **at-least-once delivery with an effectively-once domain effect**:

1. Assign each logical operation a stable idempotency key derived from tenant, operation, target resource/version and intended action; never from an untrusted client tenant value.
2. Persist an inbox/consumer-dedup record with a unique key for `(consumer, event_id)` and a job-effect record unique on the logical operation key.
3. Before mutation, load the owning record under tenant scope and compare expected version, status and policy version.
4. Apply the domain mutation, append the required audit event, record the idempotent outcome, and write follow-on outbox records in one database transaction where possible.
5. On duplicate delivery, return the recorded outcome without repeating the mutation or external side effect.
6. For external APIs, pass a stable provider idempotency key if supported. If the provider cannot prove whether an operation succeeded, set `outcome_unknown` and reconcile before replay.

`PaymentAllocation`, approval decisions, invoice adjustments, evidence-retention changes and other consequential mutations are not performed as arbitrary queue-handler writes. They go through the owning module's command with authorization, uniqueness/amount constraints, optimistic version check or row locking, and audit append. OCR, entity similarity and reconciliation candidate generation do not themselves settle money, approve a waiver, or assert physical receipt.

## 5. Retry and failure policy

- Retry only transient network failures, provider `429`/selected `5xx`, temporary database/storage unavailability, worker interruption and lease expiry.
- Do not retry invalid input, malware rejection, authorization/tenant mismatch, revoked consent, permanent provider `4xx`, unsupported schema, deterministic business-rule rejection or a human decision.
- Use exponential backoff with full jitter, honoring provider `Retry-After`, with a configurable cap (proposed initial cap: 15 minutes). Avoid synchronized retry storms.
- The project NFR proposes a three-retry/attempt DLQ threshold but uses both “after 3 retries” and “3 attempts” wording. **Resolve whether the configured count means three total attempts or three retries after the initial attempt before production.** Until that decision, make the attempt limit configurable and report both `attempt_number` and `retry_count` unambiguously.
- DLQ entries retain original job/event reference, error class, attempt history, safe diagnostic/correlation IDs and required operator action. They do not contain raw secrets, documents or full financial payloads.
- Replay requires a permitted operator action, reason and audit record. Replay creates a linked attempt using the same logical idempotency key unless a corrected input/version or explicit new operation is supplied.
- A DLQ replay must not bypass domain authorization, input validation, current-version checks, provider consent or financial approval policy.

## 6. Queue priorities, concurrency and worker isolation

Priorities are for latency/service class, not financial importance:

| Class | Example work | Scheduling rule |
|---|---|---|
| P0 - Control/recovery | Security-sensitive cleanup, required integrity failures, operational recovery | Small reserved capacity; never used to bypass review/approval gates. |
| P1 - Interactive | Upload safety scan, classification/extraction required for an active review, user-requested reconciliation | Keep latency bounded; apply per-tenant fair scheduling and concurrency caps. |
| P2 - Routine | Integration sync, reports, ordinary notification delivery, scheduled reminders | Normal throughput; provider-specific concurrency/rate limits. |
| P3 - Bulk/maintenance | Historical imports, archival, integrity sweeps, large exports | Opportunistic capacity, cancellable at safe boundaries, cannot starve P1. |

Provider capability and broker implementation may not provide native priority support; implement separate logical queues or weighted consumers rather than depending on unsupported priority semantics. Establish per-tenant quotas, bounded prefetch, maximum in-flight jobs, queue-age limits and backpressure. Large imports must yield to interactive work.

Workers are separate processes from the web API, with workload-specific concurrency, CPU/memory/time limits and least-privilege access:

- Document/OCR workers can access only authorized document references and approved processing credentials.
- Reconciliation workers use domain commands and read interfaces, not direct cross-module table writes.
- Integration workers receive provider-scoped secret references; raw secrets are fetched only at call time.
- Notification workers cannot approve or mutate business records.
- Export workers require the same tenant/resource authorization and masking rules as synchronous API reads.
- No queue message contains document bytes, passwords, bearer tokens or unnecessary PII.

## 7. Scaling, monitoring and recovery

Scale worker pools independently from API replicas based on queue depth, oldest-message age, processing latency, provider quotas and resource saturation. Preserve the proposed P00 target of at least 120 documents/minute and 2,000 bank CSV rows/second as load-test targets, not vendor guarantees. OCR provider rate limits and data residency may cap throughput.

Monitor:

- Enqueued/started/completed/failed/retried/DLQ counts by job type and safe failure class.
- Queue depth, oldest age, outbox lag, redelivery rate, lease expiry and worker heartbeat.
- End-to-end age/latency percentiles, throughput and resource utilization.
- Per-tenant fairness, concurrent jobs and quota rejections without sensitive/high-cardinality labels.
- Provider latency, throttle/error class, retry-after duration, cost/page count and circuit-breaker state.
- Replay count/result, `outcome_unknown` age, idempotency conflicts and duplicate suppression.

Recovery procedures include worker restart, lease expiry reclaim, queue redelivery, outbox republish, provider reconnect, DLQ review/replay and rebuild of derived read models. Verify durable job state against queue state after recovery; a broker message missing or duplicated must not corrupt domain state. The API continues to accept safe uploads if OCR/provider processing is unavailable, with a visible queued/manual-review state and alerting.

## 8. Related documents

- [Queue Architecture](./queue-architecture.md)
- [Event Catalogue](./event-catalogue.md)
- [High-Level Architecture](./high-level-architecture.md)
- [Final Technology Stack](./final-technology-stack.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Workflow Engine](./workflow-engine.md)
- [API Architecture](./api-architecture.md)
- [Entity Catalogue](./entity-catalogue.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
