# InvoiceTruth Document-Processing Foundation

**Prompt:** P03-015 — Document Processing Service Foundation  
**Assessment date:** 2026-12-01  
**Status:** **BLOCKED — no processing runtime or service created**

## 1. Decision: worker boundary, not a separate service

The Phase 01 recommendation is to isolate CPU-, memory-, and provider-intensive document processing from interactive API request handling, but **not** to create a separately owned document-processing microservice for V1.

[ADR-P01-002](../architecture/system-architecture-decision.md) and [High-Level System Architecture](../architecture/high-level-architecture.md) describe classification/OCR workers as separate processes/deployments from the API while remaining in the same application/domain codebase. [Architecture Style Analysis](../architecture/architecture-style-analysis.md) rejects a separately owned OCR microservice on day one: a separate worker pool provides the needed resource and failure isolation without adding an independent service contract and operational boundary.

These are recommendations, not approved decisions: ADR-P01-002 remains **Proposed for approval**, and [P00-018](../P00-018-Risk-Feasibility-Assessment.md) still prohibits coding and infrastructure provisioning pending `D-01`, `D-02`, `D-04`, `D-05`, `D-07`, and `D-16`, plus the OCR/customer validation gates. Therefore:

- Do **not** create a second independently owned service for this prompt.
- Do **not** create a placeholder worker package or framework-specific files.
- After approval, implement processing as a separately runnable worker process/pool within the approved backend codebase, using the same domain/application interfaces and versioned async contracts.
- Reconsider service extraction only if benchmarks, provider governance, specialized hardware, release cadence or operating ownership demonstrate that a worker process/pool is insufficient.

## 2. Current repository and implementation state

Repository inspection found no application source, service/worker directory, backend dependency manifest or lockfile, service configuration, queue, database, health endpoint, container definition, or test harness. No processing runtime or dependencies were installed. No service was started and no startup, health, configuration or communication test was possible.

The Python/FastAPI runtime and versions remain unapproved. The OCR architecture is provider-neutral and asynchronous, but provider/model, locale support, data-processing terms and cost/accuracy thresholds depend on `D-05`, `D-07` and the real-corpus benchmark. This foundation must not choose a parser/OCR package, provider, queue or service image.

## 3. Conditional boundary and responsibilities

When approved, keep these responsibilities separated by interfaces while sharing the application codebase:

| Boundary | Responsibility |
|---|---|
| Intake/evidence module | Validate and register accepted immutable source/version, checksum, tenant/entity scope and processing eligibility. Unsafe, unscanned, quarantined or deleted files must not reach parsing/OCR. |
| Processing orchestrator/worker adapter | Consume a durable reference, resolve the authoritative persisted job, verify trusted tenant scope and exact document version, dispatch eligible stages, persist attempt/status and produce explicit retry/review/failure outcomes. |
| Parsers/OCR adapters | Extract native PDF text or call an approved OCR/document-AI provider; normalize provider-specific output into versioned candidate data. Do not decide supplier identity, accounting correctness or reconciliation outcomes. |
| Extraction/validation use cases | Map evidence to approved typed schemas, preserve raw source values and evidence coordinates, validate types/arithmetic without rounding or silently repairing financial data, and route ambiguity to review. |
| Entity resolution/reconciliation modules | Consume accepted/authorized candidate outputs through their own public interfaces. They own identity resolution and all financial/business decisions. |
| Storage and database ports | Resolve authorized object references and persist versioned results/job outcomes; processing workers do not bypass module ownership or make original evidence mutable. |

Never let an OCR result directly post an invoice/payment, allocate funds, approve a waiver, assert delivery or mark settlement. Machine output remains a candidate; review and domain validation are separate stages.

## 4. Runtime, configuration and startup requirements

No runtime, package manager, provider SDK, model package or configuration variable is approved for the processing worker. Do not add a `pyproject.toml`, lockfile, service entry point, container image, `.env` key or default configuration until those choices are ratified.

After approval, the worker must:

- Use the approved Python/runtime and pinned dependencies shared with the backend application where appropriate.
- Load a role-specific, typed configuration at startup; fail explicitly on missing/invalid settings and never dump the environment or secrets.
- Obtain queue, database, object-store and provider credentials only through approved secret/workload identity mechanisms. Keep credentials out of queue payloads and logs.
- Validate provider allowlist, region/privacy terms, resource limits, file/page/expanded-size limits, timeouts, concurrency and retry policy before accepting work.
- Start only after required dependencies are configured; distinguish liveness from readiness for its assigned role.
- Stop consuming new work during shutdown, finish or safely release active leases within a bounded deadline, close clients and preserve durable job outcomes.
- Fail closed if malware scan/safety validation is incomplete or provider privacy/residency requirements are not satisfied. Provider outage must preserve the immutable source and expose queued/manual-review status.

Exact variable names, defaults, resource budgets, provider endpoints and readiness dependencies are blocked on the approved runtime, deployment and provider decisions.

## 5. Internal communication and processing interface

The proposal uses in-process typed application/module interfaces for business operations and a managed durable queue for long-running work. It does **not** require a second HTTP service or loopback API for V1 document processing.

After the queue/provider contract is approved:

- Enqueue a reference-only command after a validated document version and durable job/outbox state exist.
- Include stable job/event IDs, schema version, exact document/version reference, tenant/entity scope reference, correlation/causation IDs, expected version and idempotency key.
- Treat tenant/document IDs in the message as references only; reload authoritative state and authorize before storage or domain access.
- Do not place bytes, extracted text, full financial payloads, passwords, bearer tokens or object-store credentials in the message.
- A conceptual internal processing operation takes an authorized immutable document-version reference plus a versioned processing profile and returns an explicit attempt/result reference and state. Its exact type/schema remains to be ratified with the backend and API/job contracts.
- Persist versioned extraction candidates, provenance, confidence and validation/review outcomes. Use the owning module's command for any accepted business-state change.

The [Document Intelligence Pipeline](../architecture/document-intelligence-pipeline.md), [OCR Architecture](../architecture/ocr-architecture.md), and [Background Processing Architecture](../architecture/background-processing.md) define the proposed processing stages and message/job safeguards.

If future evidence justifies a separately owned service, first approve a stable internal contract, service identity, data ownership, API/authentication, deployment/residency, independent observability/on-call, schema compatibility and failure/retry behavior. Do not introduce service-to-service HTTP merely to make process separation appear to be a service boundary.

## 6. Logging, health and observability

The proposed [Logging Policy](../architecture/logging-policy.md) uses structured JSON, safe correlation/job IDs and allowlisted fields. The proposed [Observability Architecture](../architecture/observability-architecture.md) tracks queue age, worker heartbeat, retries/DLQ, stage durations and provider outcomes.

When implemented:

- Emit one structured start/completion/failure record per job attempt with safe job type, opaque job ID, attempt number, correlation ID, duration and bounded error class.
- Propagate trace/correlation context across API/outbox/queue/worker/provider where supported.
- Never log documents, page images, OCR text, bank narration, amounts, tax IDs, request/queue bodies, signed URLs, provider response text, secrets or SQL parameter values.
- Keep operational logs/metrics/traces separate from append-only business audit records.
- Liveness reports whether the process can continue; it must not fail just because optional OCR is unavailable.
- Readiness reports whether that worker role can safely consume its assigned work and persist outcomes. Required database/queue/storage failure prevents readiness; OCR provider degradation should remain visible without falsely marking accepted work complete.
- Health interfaces must not expose internal dependency details or tenant records publicly.

No logger, telemetry exporter, health endpoint, alert or operational dashboard exists in the repository; none was configured or tested.

## 7. Isolation and test strategy

Processing tests must use an isolated test database/queue or approved test doubles, synthetic files only, and a distinct test identity. Never access a production bucket, provider credential, tenant, document or database from a local test.

After foundation approval, validate:

1. Startup rejects missing/invalid role configuration and secrets are not printed.
2. Readiness is false when required queue/database dependencies are unavailable; liveness remains independent of optional OCR provider availability.
3. Internal/queue communication validates schema version, job ownership, tenant scope and exact immutable document version.
4. Malformed, encrypted, unsupported, oversized, unscanned, quarantined or checksum-mismatched content is blocked before parser/OCR.
5. Worker resource limits and sandbox/egress policy prevent untrusted document content from reaching unrelated services.
6. Duplicate delivery, worker crash/restart, timeout, provider throttling, retry exhaustion and DLQ/replay do not duplicate results or financial effects.
7. Extraction results preserve source/evidence/provenance and route uncertainty to review; no worker directly mutates authoritative financial state.
8. Telemetry redaction, correlation propagation, tenant isolation and graceful shutdown behave as designed.

Do not add a non-functional health response or fake provider adapter solely to obtain a passing smoke test.

## 8. Validation and acceptance status

| Requirement | Result |
|---|---|
| Approved document-processing architecture confirmed | **No** — ADR-P01-002, high-level architecture, OCR and pipeline documents are proposals. |
| Separate processing service required? | **No separate microservice recommended for V1.** Separately deployed worker process/pool in shared application codebase is the proposed boundary. |
| Processing service/runtime/configuration created | **No** — coding is gated; runtime and providers are unapproved. |
| Structured logging and health checks | **Not implemented or run** — no worker code or operational dependencies. |
| Internal communication and processing interfaces | **Not implemented** — no application or approved queue contract. |
| Isolated processing tests | **Not run** — no test harness, queue/database or approved service identity. |
| Startup/configuration/health/communication validation | **Not run** — no runnable process exists. |

The acceptance criterion “the approved document-processing foundation exists and runs independently where applicable” is **not met**. The defensible current result is an architecture finding and implementation hold, not a running service.

## 9. Conditions to proceed

1. Satisfy and record P00-018's strategic decisions and OCR/customer validation gates.
2. Ratify ADR-P01-002 and the backend runtime/toolchain.
3. Confirm a worker process/pool in the shared codebase; create a separately owned service only with new evidence and explicit approval.
4. Approve queue, database, object storage, provider/region, secrets, sandbox, retention and telemetry contracts.
5. Establish the authorized application structure, locked dependencies and isolated synthetic test services.
6. Implement and verify the worker lifecycle and minimal non-business diagnostic job using the selected durable path.

## Related documents

- [System Architecture Decision](../architecture/system-architecture-decision.md)
- [Architecture Style Analysis](../architecture/architecture-style-analysis.md)
- [High-Level System Architecture](../architecture/high-level-architecture.md)
- [OCR Architecture](../architecture/ocr-architecture.md)
- [Document Intelligence Pipeline](../architecture/document-intelligence-pipeline.md)
- [Document Security Model](../architecture/document-security-model.md)
- [Queue Architecture](../architecture/queue-architecture.md)
- [Background Processing Architecture](../architecture/background-processing.md)
- [Logging Policy](../architecture/logging-policy.md)
- [Observability Architecture](../architecture/observability-architecture.md)
- [Toolchain](./toolchain.md)
- [Background Processing Foundation](./background-processing.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
