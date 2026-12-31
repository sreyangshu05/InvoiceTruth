# InvoiceTruth Observability Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-021 - Logging, Monitoring & Observability Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Objectives and principles

Production observability must detect user-visible failure, protect tenant data, explain latency and processing outcomes, and support recovery without becoming a second business record. Instrument the stateless API, PostgreSQL, managed queue, document/OCR workers, integration adapters, authentication, object storage and scheduled work.

Use OpenTelemetry instrumentation with a regional managed or cloud-native telemetry backend, consistent with the [technology decision](./final-technology-stack.md). Vendor, region, retention and processor terms remain subject to `D-02` and `D-07`. Do not send sensitive payloads to telemetry. Operational logs/metrics/traces are separate from immutable business audit events.

Principles:

- Correlate a user request through outbox, queue, workers and external calls using trace/correlation identifiers.
- Make critical subsystem health measurable and assign an owner and failure response.
- Retain enough safe diagnostics to explain errors; never log passwords, tokens, private documents, OCR content or unnecessary financial data.
- Measure authoritative performance and failures; do not infer product correctness from cache hit rates or successful queue acknowledgements.
- Monitor financial job execution failures separately from valid business outcomes such as unmatched or discrepant records.
- Alert on actionable symptoms with runbooks and severity; avoid paging for normal review-required outcomes.

## 2. Observability architecture

### Signal flow

1. API, domain modules, database clients, queue relays/consumers, OCR workers, integration adapters and auth flows emit structured logs, metrics and traces through OpenTelemetry instrumentation.
2. A collector/agent enriches with service, environment, release, region and approved resource attributes; it scrubs and filters sensitive fields before export.
3. Telemetry is exported only to the approved regional observability backend, with tenant residency, encryption, RBAC, retention and subprocessors approved.
4. A separate external synthetic monitor checks public availability and end-to-end user paths at the approved cadence.
5. Alert rules evaluate service SLOs, queue freshness, dependency health, security signals and audit integrity; actionable alerts route to the responsible on-call/runbook.
6. Business audit events remain in the append-only Audit module and authorized audit export path. They are not reconstructed from logs.

### Signal ownership

| Signal/store | Purpose | Authority and access |
|---|---|---|
| Operational logs and error monitoring | Safe diagnostic context for application, worker, dependency and security failures; error monitor receives sanitized exceptions only | Restricted operations/security access, redacted, policy-retained; not authoritative business history |
| Metrics | Aggregated rates, counts, latency, saturation and freshness | Operational service health; low-cardinality labels; tenant drill-down through controlled trace/log references |
| Distributed traces | Follow a request/job across API, DB, queue, worker and providers | Sampled/restricted diagnostic data; no document or financial payload |
| Business audit events | Actor-attributed record of consequential financial, tenant, approval, document and admin actions | Append-only audit-domain source of truth; role-authorized tenant/platform audit access |
| External uptime probes | Independent availability view of public endpoints and user-critical paths | Operations status only; probe identity must not grant business data access |

### Context propagation

Every API request and asynchronous document job carries a server-generated `correlation_id` and `tenant_id` as required by `NFR-OBS-01`. Propagate W3C Trace Context (`traceparent`/`tracestate`) where supported through application, queue and provider calls. If a third-party boundary cannot preserve trace context, record a safe parent correlation and provider request reference.

Treat tenant ID as restricted operational context rather than a metric label. Aggregate metric series by service, route template, job type, status class and dependency; use trace exemplars or access-controlled log/trace lookup for tenant-specific diagnosis. This preserves the NFR correlation requirement without unbounded tenant-cardinality metric series. Confirm this interpretation during observability acceptance because `NFR-OBS-01` does not distinguish telemetry context from metric labels.

## 3. Coverage by critical subsystem

| Subsystem | Minimum health indicators | Failure-detection mechanism |
|---|---|---|
| API/application | Request rate, p50/p95/p99 latency, 4xx/5xx ratio, saturation, dependency duration | APM dashboards, error monitor, synthetic authenticated-safe probes |
| PostgreSQL | Availability, connection/pool wait, query latency, lock/deadlock, CPU/I/O/storage, replication lag if later added | Database-native metrics plus application DB spans; alerts on saturation and failed writes |
| Queue/outbox/workers | Outbox age, queue depth/oldest age, ack/redelivery, active/heartbeat workers, retries, DLQ count/age, job duration | Queue and worker telemetry, watchdog for stuck jobs, DLQ alert and reconciliation of outbox/job state |
| Document/OCR | Accepted/scanned/quarantined counts, scan failures, extraction success/review/failure, provider latency, queue wait and end-to-end p95 | Per-stage metrics, circuit-breaker state, safe error logs and manual-review fallback |
| Entity/reconciliation | Run completion/failure, stale-version conflicts, processing duration, duplicate consumer suppressions, unresolved review volume | Job status and durable session outcomes; alert on operational failures/stuck runs, not valid no-match outcomes |
| Integrations | Connection health, last successful sync, cursor age, sync success/failure, throttling, webhook signature/replay failures, DLQ | Per-connection health state, provider error metrics and consent/reauthorization notifications |
| Authentication/authorization | Login/step-up outcomes, token/session validation errors, MFA/recovery events, suspicious denial patterns | Security event rules and auth service dashboards; never use credentials or raw identifiers as labels |
| Evidence/audit | Object checksum failures, scanner/quarantine backlog, audit append/integrity errors, export completion | Integrity checks, audit append transaction failure, storage event telemetry and high-severity alerts |
| Reporting/notifications | Projection freshness, export duration/failure, notification attempts/delivery/bounce | Job/notification state and user-visible retry/failure status |
| Public availability | API uptime, TLS/DNS reachability, sign-in-safe synthetic path | External synthetic probes from approved regions; separate application and provider-dependency status |

## 4. Health checks and degraded operation

Expose internal health information through deployment-specific health endpoints or service telemetry; exact endpoint paths are implementation choices. Separate:

- **Liveness:** Process/event loop is functioning; restart only when the process itself is irrecoverable.
- **Readiness:** Service can safely accept its role's work (for example API can reach required database state; worker can consume its assigned queue).
- **Dependency/degraded status:** OCR provider, accounting API, email, storage, queue or optional projection is slow/unavailable. Show this separately from core process liveness.

An OCR or accounting-provider outage must not make the API globally unhealthy when upload/manual review remains available. A database outage prevents transactional readiness. Queue backlog degrades processing freshness; it must not be reported as a successful completed job. Do not expose internal dependency details or tenant information through public health endpoints.

## 5. Privacy, security, and retention

Telemetry is sensitive operational data. Enforce regional processing/storage, encryption in transit/at rest, least-privilege access, SSO/MFA for operators, audited queries/exports, retention/deletion policy, and separation of production access from development. Vendor selection and retention depend on `D-07` and `NFR-PRV-02`.

Default labels must be low-cardinality and non-sensitive. Tenant identifiers and correlation IDs may appear in restricted structured logs/traces for troubleshooting; do not expose them in public dashboards, URLs or broadly accessible metric dimensions. Scrub provider error bodies, exception messages and SQL parameters before export.

## 6. Related documents

- [Logging Policy](./logging-policy.md)
- [Monitoring Metrics](./monitoring-metrics.md)
- [Alerting Strategy](./alerting-strategy.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Document Security Model](./document-security-model.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Queue Architecture](./queue-architecture.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
