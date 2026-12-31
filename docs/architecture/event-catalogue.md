# InvoiceTruth Event Catalogue

**Phase:** 01 - System Architecture  
**Prompt:** P01-019 - Background Jobs & Event Processing Architecture  
**Status:** Proposed shared event contracts for review  
**Date:** 2026-11-30

## 1. Contract principles

Events are versioned facts emitted only after the producer's state change commits. Commands and job requests ask an owning module or worker to perform work; they are not facts that the work succeeded. A queue message is a transport envelope for a command or event, not an authorization grant.

The modular monolith shares event contracts in a small internal contract package. Producers own their event meaning and schema; consumers own their inbox, retry and projection state. Consumers call the producer's public query/command interface and never write another module's private tables. Event delivery is at least once and ordering is not guaranteed unless an aggregate sequence is explicitly checked.

## 2. Envelope

Every event/job request uses a validated envelope with the following fields (provider-specific metadata may be added by adapters):

| Field | Requirement |
|---|---|
| `event_id` | Globally unique immutable ID; consumer deduplication key. |
| `event_type` | Stable, namespaced event/command name, e.g. `DocumentAccepted`; names are not reused with changed meaning. |
| `schema_version` | Positive integer for the payload contract; additive changes remain backward compatible. |
| `occurred_at` | UTC timestamp when the producer committed the fact or accepted the request. |
| `tenant_id` | Trusted scope reference resolved and verified against persisted records; never sufficient authorization by itself. |
| `business_entity_id` | Optional scoped entity reference where the operation is entity-specific. |
| `aggregate_type`, `aggregate_id`, `aggregate_version` | Required for ordered aggregate changes; consumers detect stale or missing versions. |
| `correlation_id`, `causation_id` | Trace an end-to-end operation and the command/event that caused it. |
| `actor_type`, `actor_id` | User, system, or provider identity reference, with least necessary audit context. |
| `idempotency_key` | Stable operation key for retried commands and consequential effects. |
| `payload` | Minimum necessary typed references, target versions and safe parameters; usually no document or financial payload. |

Do not include secrets, bearer tokens, raw bank credentials, full email bodies, original document bytes, unredacted OCR text or unnecessary PII. Consumers fetch authorized source data using IDs and tenant-scoped repositories.

## 3. Job requests and timer messages

The following messages create or resume asynchronous work. A message kind is explicit because a `...Requested` name can denote either a command or a committed request fact. Existing names from the [backend module boundaries](./backend-module-boundaries.md) are retained. Names marked **proposed** should be added to the shared contract set only after implementation design confirms their owner and semantics.

| Message | Kind | Owner | Consumer / job | Duplicate and terminal behavior |
|---|---|---|---|
| `EvidenceStoreRequested` | Command | Evidence | Object storage intake/verification | Same document-version and operation key returns existing stored outcome; checksum mismatch becomes explicit integrity failure. |
| `FileScanRequested` (**proposed**) | Command | Document Management | File safety worker | Deduplicate by immutable document version and scanner-policy version; unsafe result quarantines and is not retried as transient work. |
| `ExtractionRetryRequested` | Command | OCR Processing | OCR worker | Authorization and retry policy rechecked; same attempt key cannot create a duplicate extraction result. |
| `EntityResolutionRequested` | Command | Entity Resolution | Candidate generation worker | Deduplicate by tenant, entity type, source reference and normalization/model version; ambiguous output is reviewable, not auto-merged. |
| `BankImportRequested` | Command | Payment | Bank import/parser worker | Deduplicate by tenant, source file checksum, account alias and import scope; overlapping rows remain separately traceable and are deduplicated by business key. |
| `ReconciliationRequested` | Command | Reconciliation | UERE matching worker | Deduplicate by session request key and pinned input/rule versions; replay with changed data requires a new session/version. |
| `IntegrationSyncRequested` | Command | Integration | Provider-specific sync worker | Scoped to authorized connection, operation and cursor; expired/revoked consent stops processing. |
| `ReportGenerationRequested` (**proposed**) | Command | Reporting | Report worker | Deduplicate by request ID and snapshot/filter version; reauthorization required for result access. |
| `ExportRequested` | Committed request fact | Reporting | Evidence/data export worker | Deduplicate by authorized export request and scope version; incomplete output is never marked ready. |
| `NotificationDeliveryRequested` (**proposed**) | Command | Notification | Email/in-app delivery worker | Stable notification intent and provider idempotency key; retry cannot create a second approval or business action. |
| `AgingReminderDue` (**proposed**) | Timer message | Workflow/Scheduler | Reminder policy evaluation, then notification intent | Unique by tenant, workflow version, target and due period; recheck current state/timezone/recipient permission. |
| `EvidenceRetentionCheckRequested` (**proposed**) | Command | Evidence | Retention/archive worker | Unique by document version and policy version; recheck legal hold and retention before any tier/deletion change. |

The names and owners in this table distinguish requests from completion facts. The detailed operation list and fallback behavior are specified in [Background Processing](./background-processing.md).

## 4. Domain facts

The following committed facts are present in the backend module boundary design. They are illustrative core contracts, not an exhaustive implementation schema.

| Event | Producer | Typical consumers | Consumer action / invariant |
|---|---|---|---|
| `EvidenceStored` | Evidence | Document Management, OCR Processing | Continue only for the exact immutable version/checksum accepted by Evidence. |
| `FileScanCompleted`, `FileScanRejected` | Document Management / file safety boundary | Document Management, Processing | Only a clean accepted version can be classified or sent to external OCR; rejection remains quarantined. |
| `DocumentAccepted`, `DocumentReadyForExtraction`, `DocumentClassified`, `DocumentQuarantined`, `DocumentNeedsReview` | Document Management | Processing, Workflow, Reporting | `DocumentReadyForExtraction` triggers classification/OCR for its exact immutable version; a classification or review state is not a financial decision. |
| `ExtractionCompleted`, `ExtractionNeedsReview`, `ExtractionFailed`, `OcrProviderCircuitOpened` | OCR Processing | Document Management, Workflow, Reporting | Preserve attempt/model provenance; validation and human corrections remain with owning modules. |
| `EntityCreated`, `EntityAliasAdded`, `EntityResolutionCompleted`, `EntityResolutionAmbiguous`, `EntityMergeCompleted` | Entity Resolution | Procurement, Payment, Reconciliation, Reporting | Bind same-tenant references; merge requires separately authorized domain operation. |
| `PurchaseOrderRecorded`, `SupplierInvoiceRecorded`, `PurchaseOrderUpdated`, `InvoiceVoided` | Procurement | Reconciliation, Reporting, Workflow | Recompute affected candidates using current source versions; source financial values are not overwritten. |
| `DeliveryRecorded`, `DeliveryQuantityVerified`, `DeliveryDiscrepancyDetected` | Delivery | Reconciliation, Discrepancy, Workflow | These describe recorded evidence only; do not claim independent proof of physical delivery. |
| `BankImportCompleted`, `PaymentTransactionRecorded`, `StatementValidationFailed`, `PaymentReferenceUnresolved` | Payment | Reconciliation, Discrepancy, Reporting | Preserve immutable imported row and normalized payment identity; prevent duplicate allocations. |
| `MatchCompleted`, `VarianceDetected`, `DuplicateCandidateDetected`, `ReconciliationNeedsReview` | Reconciliation | Discrepancy, Workflow, Reporting, Notification | Outcomes include policy/input versions and evidence refs; none alone executes payment, approves a waiver, or proves settlement. |
| `ReconciliationCompleted` (**proposed session-level fact**) | Reconciliation | Workflow, Reporting, Notification | Emitted once after the session reaches a durable terminal outcome; distinct from candidate-level `MatchCompleted`. |
| `DiscrepancyOpened`, `DiscrepancyUpdated`, `DiscrepancyResolved`, `DuplicateConfirmed` | Discrepancy | Workflow, Reporting, Notification | Resolve/reopen actions remain authorized and append-only in audit history. |
| `ReviewTaskCreated`, `ApprovalRequested`, `ApprovalDecisionRecorded`, `WorkflowCompleted` | Workflow | Notification, Reporting, owning domain modules | Approval consumer rechecks current target state, policy and segregation of duties before the domain command. |
| `EvidenceIntegrityFailure`, `EvidenceRetentionChanged` | Evidence | Administration, Workflow, Reporting | Integrity failures page/alert; retention actions retain source and audit references. |
| `ReportGenerated`, `ExportReady` (**formalize producer lifecycle for ExportReady**) | Reporting | Workflow, Notification, API status/readers | `ReportGenerated` describes report generation; `ExportReady` describes an export artifact ready for authorized retrieval. Recheck access; a short-lived link is not a permanent entitlement. |
| `NotificationQueued`, `NotificationDelivered`, `NotificationDeliveryFailed`, `NotificationRead` | Notification | Workflow, Reporting | Delivery/read status is not approval, consent or business completion. |
| `ExternalRecordReceived`, `IntegrationSyncStarted`, `IntegrationSyncCompleted`, `IntegrationSyncFailed` | Integration | Domain modules, Workflow, Administration, Reporting | Provider data is staged, tenant-bound and idempotent before domain acceptance. |
| `AuditRecordAppended`, `AuditIntegrityCheckFailed` | Audit | Reporting, Administration | Audit append for a consequential mutation is committed atomically with that mutation; downstream event is not the audit write itself. |
| `OrganizationCreated`, `OrganizationUpdated`, `OrganizationSuspended`, `OrganizationActivated`, `MemberRemoved` | Organization / User Management | Identity, Integration, Workflow, Notification | Invalidate affected sessions/jobs; reauthorize before any queued tenant work continues. |

### Naming harmonization

The architecture drafts use both `ReconciliationCompleted` and `MatchCompleted`. Reserve `MatchCompleted` for a candidate/decision outcome and use `ReconciliationCompleted` as a proposed session-level completion fact after all session work has durably reached its terminal state. Likewise, use `ExportRequested`/`ExportReady` for the general export lifecycle, with export kind/scope in the typed payload; earlier draft names `AuditExportRequested`/`AuditExportReady` should not become duplicate event types. These proposed lifecycle names require shared-contract approval before implementation.

## 5. Schema evolution and consumer behavior

- Event contracts are immutable once published. Add optional fields compatibly; a semantic or breaking change creates a new schema version or event type.
- Consumers ignore unknown optional fields, reject unsupported major schema versions into a quarantined/DLQ state, and alert the owning team. Never discard an incompatible event silently.
- A consumer may receive duplicates or older aggregate versions. Deduplicate by `event_id`; compare aggregate version and reload authoritative state on gaps/stale sequence before mutating.
- Consumers persist their own inbox/checkpoint and output state. Replaying a historical event is a deliberate operation that preserves idempotency keys and records replay lineage.
- Domain events are emitted through a transactional outbox in the same commit as the state they describe. An outbox relay may publish more than once.
- Each consumer acknowledges only after its durable effect/outcome is recorded. If the consumer transaction fails, roll back and allow redelivery.
- Events that require user action create a review task/notification but do not grant authorization or automatically perform that action.

## 6. Security, tenancy and financial controls

Every handler validates event authenticity/provenance, tenant and connection references, resource ownership, current consent, active membership where a human actor is involved, source version, policy version and operation idempotency key. Database RLS and tenant-aware repositories are defense in depth; event fields do not replace authorization.

No producer/consumer may mutate another module's private data. A consumer requests a command through the owning module. Financial updates, approval decisions and allocations validate currency, exact decimal amount, current balance/status and concurrency inside the owner transaction, then atomically append audit and outbox records. Notifications, provider callbacks and matching candidates cannot change a financial truth by themselves.

## 7. Related documents

- [Background Processing](./background-processing.md)
- [Queue Architecture](./queue-architecture.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Workflow Engine](./workflow-engine.md)
- [Audit and Evidence Catalogue](./entity-catalogue.md)
- [Integration Architecture](./integration-architecture.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
