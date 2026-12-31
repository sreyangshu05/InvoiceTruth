# InvoiceTruth Observability Foundation

**Prompt:** P03-020 — Logging, Error Reporting & Observability Foundation  
**Assessment date:** 2026-12-01  
**Status:** **Proposed engineering guidance — no runtime observability foundation implemented**

## 1. Purpose and approval status

This document translates the Phase 01 observability recommendations into implementation requirements for a future approved application. It is not a claim that logging, error reporting, health checks, dashboards, telemetry export or alerting are operational.

The proposed direction is structured JSON logs, OpenTelemetry instrumentation, correlated metrics/traces, role-specific health signals and a regionally compliant managed or cloud-native telemetry backend. The backend/vendor, cloud, region, retention, processor terms and concrete libraries/configuration are not approved or provisioned. The stack is a recommendation, and [P00-018](../P00-018-Risk-Feasibility-Assessment.md) still prohibits coding and provisioning until its six blocking decisions and two pilot validation gates are resolved. No application source/configuration, error utility, health utility, collector, credentials, dashboards or tests are added by this prompt.

Operational telemetry is diagnostic data, not a financial or business record. The Audit module remains the authoritative source for actor-attributed consequential business events; do not reconstruct audit history from logs.

## 2. Signal and service conventions

### Structured logs

When implementation is authorized, emit JSON records to standard output or the approved collector, using an allowlist and stable types. Use UTC RFC 3339 timestamps. Include only fields needed for safe diagnosis:

| Field | Convention |
|---|---|
| `timestamp`, `severity` | UTC time; `DEBUG`, `INFO`, `WARN`, `ERROR` or `FATAL`. Production `DEBUG` is normally disabled or narrowly sampled. |
| `service.name`, `service.version`, `deployment.environment`, `cloud.region` | Approved, bounded service/deployment identifiers; never customer-controlled values. |
| `trace_id`, `span_id`, `correlation_id`, `request_id` | Server-generated or validated diagnostic identifiers. None is a credential or authorization grant. |
| `tenant_id`, `actor_ref`, `resource_ref` | Add only from trusted, resolved context and only where needed; restrict access and retention. Prefer pseudonymous references; do not use as metric labels by default. |
| `operation`, `route_template`, `http_method`, `status_code`, `duration_ms` | Stable, bounded route/operation names; no raw query string or request body. |
| `job_type`, `job_id`, `attempt_number`, `queue_name`, `outcome` | Bounded job type and opaque internal references; never raw job payload. |
| `dependency`, `dependency_operation`, `error_class`, `error_code`, `retryable` | Safe dependency/error classification; exclude provider response text and credentials. |
| `message` | Short, static/template-safe operational summary; do not interpolate untrusted or sensitive data. |

Use the common field policy in the [Logging Policy](../architecture/logging-policy.md). Do not serialize request/response objects, ORM records, headers, environment maps, SQL parameter values, exception locals, full stack details, provider payloads or unredacted exception messages.

### Severity and outcome classification

- **DEBUG:** Development diagnostics without sensitive data; disabled or sampled in production.
- **INFO:** Lifecycle milestones, accepted requests and successful request/job summaries.
- **WARN:** Recoverable condition, retry, throttling, degradation or approaching limit.
- **ERROR:** Failed operation requiring attention, exhausted retries, dependency failure, DLQ or unexpected exception.
- **FATAL:** Process cannot continue safely; terminate/restart and alert according to impact.

Do not classify expected business results—unmatched records, discrepancies, low-confidence OCR, review-required state, validation failures or ordinary authorization denials—as application failures. Track domain outcomes through their domain state and bounded aggregate metrics. Do not emit one log entry per financial line item.

## 3. Correlation and service identity

- Generate a correlation ID at the trusted API boundary when one is absent; validate any accepted propagated context. Generate/associate request and trace identifiers at the server. Do not trust an inbound identifier to authorize a caller or resource.
- Propagate W3C Trace Context where supported across API requests, transactional outbox, queue envelopes, worker attempts and external calls. Preserve a safe parent correlation and provider request reference when a boundary cannot carry trace context.
- Ensure retries and replayed jobs retain causation/trace linkage while each attempt remains distinguishable. Queue messages carry only identifiers and minimum operational metadata, not document bytes, credentials or unnecessary personal/financial data.
- Identify each service/process by approved service name, version/release, environment and region. API and each worker pool must be distinguishable in telemetry; no customer or tenant value may become service identity.
- Resolve tenant context on the server. A trusted `tenant_id` may be included in restricted log/trace context only when needed. Never derive it solely from a client header, route parameter or queue message.

**Open conformance issue:** [NFR-OBS-01](../P00-013-Non-Functional-Requirements-Specification.md) says every API request and asynchronous document job carries both `correlation_id` and `tenant_id` across JSON logs, latency/error metrics and traces. The proposed [Observability Architecture](../architecture/observability-architecture.md) says tenant ID is restricted operational context, not a default high-cardinality metric label, and calls for confirming the NFR interpretation. Resolve this explicitly with product, privacy and observability owners before instrumentation. Until then, do not silently add tenant IDs as metric dimensions; keep any tenant context restricted and out of public/broadly accessible dashboards.

## 4. Errors and exception reporting

Use one framework-level error boundary per application/API to translate expected domain and validation failures and unexpected exceptions into a stable public contract. Framework choice and implementation are not established. The proposed API format is `application/problem+json` based on RFC 9457, with stable machine-readable error codes and a safe correlation/trace reference; see [API Error Standard](../architecture/api-error-standard.md).

At the boundary:

1. Preserve expected status and safe error code; do not turn failures into `200` or successful-looking results.
2. Return concise, safe client details. Never expose stack traces, SQL, provider messages, secret values, document content, cross-tenant resource details or internal topology.
3. Capture sanitized exception type/class, stable fingerprint, code, stack location, release, route/job type and trace ID in restricted internal error reporting.
4. Redact before logs, traces and error-monitoring capture. Disable request-body, header, variable/local and sensitive SQL capture by default.
5. Classify dependency failures/retryability safely, preserve causal exception internally where appropriate, and surface terminal worker failures in durable job state/monitoring rather than silently swallowing them.
6. Keep business audit events separate; if a consequential business action requires an audit append and it fails, follow the domain transaction's fail-closed policy rather than treating an operational log as a substitute.

Error-monitoring vendor, source-context behavior, access roles, region and retention require approval. Do not enable automatic source/local-variable capture until demonstrated not to collect secrets or financial/document data.

## 5. Health and dependency monitoring

Expose deployment-appropriate health information; endpoint paths and response schemas are implementation decisions. Distinguish:

- **Liveness:** The process/event loop is functioning. Fail only when the process itself is irrecoverable and should be restarted.
- **Readiness:** This service role can safely accept its work. API readiness depends on required transactional database state; a worker's readiness depends on its assigned queue and required state store.
- **Dependency/degraded status:** Optional or external components (OCR, accounting APIs, email, storage, projections) are slow or unavailable. Show separately from process liveness and core API readiness where safe.
- **Worker health:** Heartbeats, active/healthy consumer count, lease age, retry/exhaustion, oldest queued job, queue age, DLQ age and completion state. Broker acknowledgement alone does not demonstrate completed work.
- **Database health:** Connection/query success, pool wait/saturation, query/transaction latency, lock/deadlock and storage/managed-service signals. Never include SQL parameters, connection strings or credentials in probes/logs.

An optional OCR/provider outage must not make a healthy API process appear dead when safe upload/manual review remains available. A database outage must prevent transactional readiness. Queue backlog degrades freshness; it is not a completed job. Public health responses must not reveal internal dependency details, tenant identifiers, exception messages or secrets.

## 6. Performance and production monitoring

Use OpenTelemetry metrics/traces with bounded, non-sensitive dimensions: service, environment, route template, method, status class, job type, worker pool, dependency class and outcome class. Use duration histograms (seconds), rates, saturation, freshness/age and error counts. Avoid labels for tenant/user/document/invoice IDs, email, tax ID, amounts, bank narration or arbitrary provider error text. Tenant-specific troubleshooting must use restricted trace/log correlation or an approved controlled diagnostic workflow.

Instrument at minimum:

- API request rate, p50/p95/p99 latency, status/error rate, in-flight work and dependency duration.
- Database availability, pool wait, query latency class, lock/deadlock and saturation.
- Queue/outbox age, depth, publish/ack/redelivery, worker heartbeats, retry and DLQ.
- Document processing stage duration/outcomes, scanner status, OCR provider latency/error and manual-review routing.
- Integration sync freshness, provider throttling/failure and webhook validation outcomes.
- Authentication/authorization security outcomes without credentials or raw personal identifiers.
- Audit append/integrity errors, object checksum/quarantine and report/export outcomes.
- Telemetry collector export/drop/lag and redaction rejection.

Thresholds in [Monitoring Metrics](../architecture/monitoring-metrics.md) and [Alerting Strategy](../architecture/alerting-strategy.md) are proposals, not measured SLAs or approved production alerts. Calibrate them against baseline/load/pilot evidence, name an owner/runbook, route actionable alerts, and avoid paging for valid business-review outcomes.

Production observability requires approved region/residency and subprocessors, encryption in transit/at rest, least-privilege SSO/MFA access, audited searches/exports, separated operations and audit access, retention/deletion policy, secured collector credentials, restricted egress, useful dashboards and incident/runbook ownership. Retention and vendor selection remain open under `D-02` and `D-07`.

## 7. Sensitive-data redaction requirements

Never log or export to metrics, traces, error monitoring, alerts or health responses:

- Passwords, OTP/MFA/recovery/reset material, session cookies, authorization headers, access/refresh/API tokens, secrets, private keys or connection strings.
- Full payment-card/bank credentials, signed URLs, upload/download capabilities or webhook secrets.
- Original documents, PDFs/images, email content, attachments, OCR/extraction text, line-item descriptions or full webhook/provider payloads.
- Unnecessary personal data, tax identifiers, email/phone/contact data, full financial amounts, bank narratives or cross-tenant resource details.
- Raw SQL parameter values, full request/response bodies, environment dumps, exception locals or unredacted provider error bodies.

Use explicit field allowlists, not denylist-only filtering. Sanitize at the application boundary and again before telemetry export. Restrict any tenant/actor/resource references to approved operational access and retention. A redaction failure must fail closed for the affected signal and raise an operational/security event that does not repeat the leaked value. Follow [Secrets Management](../security/secrets-management.md) and [Logging Policy](../architecture/logging-policy.md).

## 8. Required validation before production

After implementation is authorized, create automated checks that demonstrate:

1. Representative application and worker records serialize as valid JSON with required service/version/environment, timestamp, severity and correlation fields.
2. Missing correlation context is generated at the trusted boundary, propagated across a synthetic API-to-queue-to-worker flow, and malformed/untrusted context is safely handled.
3. Central error handling returns the documented problem contract, stable status/code and correlation reference; unexpected errors do not return stack/SQL/provider details.
4. Redaction tests inject synthetic sentinel passwords, tokens, cookies, bank-like values and document/OCR text through exceptions, headers, payloads and nested fields, then assert no sentinel appears in logs, traces, errors or responses.
5. Liveness and readiness distinguish process health from required DB/queue failure and optional provider degradation; no endpoint leaks internal details.
6. Worker heartbeat, stale job/queue age, retry exhaustion and DLQ signals are observable; expected review outcomes do not count as system failures.
7. DB availability/latency monitoring excludes bound values and credentials.
8. Performance metrics use bounded labels and do not create tenant/user/document cardinality.
9. Collector/error-monitoring outage does not silently drop audit events or block safe business writes; redaction failure behavior is verified.
10. Trace-completeness validation covers the NFR-OBS-01 journey (`API upload → Queue → OCR → Match`) with synthetic data, after the tenant-context/metric-label interpretation is resolved.

Production-readiness also requires alert routing/runbooks and a controlled failure exercise for API/DB/queue/worker/provider/telemetry outages. Do not claim a signal is captured merely because an instrumentation library is configured; verify emitted data and access/redaction behavior.

## 9. Current implementation and validation status

| Acceptance area | Status |
|---|---|
| Structured logging and severity conventions | **Documented as proposed requirements**; no logger or configuration exists. |
| Correlation and service identification | **Documented**; no middleware, propagation or service instrumentation exists. |
| Central error reporting | **Documented** against the proposed RFC 9457 contract; no API/error handler or reporting provider exists. |
| Liveness/readiness, worker and DB monitoring | **Documented**; no application, worker, database or health endpoint exists. |
| Sensitive-data redaction | **Documented**; no telemetry pipeline or automated redaction test exists. |
| Production monitoring | **Documented as requirements**; vendor, region, retention, dashboards and alert routes are unselected/unconfigured. |
| Runtime validation | **Not run**; repository has no executable application or observability infrastructure. |

The acceptance criterion “applications and supporting services have consistent, secure observability foundations” is **not met as an implementation**. This document is the design handoff only. The P00-018 implementation/provisioning hold remains active.

## 10. Conditions to proceed

1. Close the P00-018 strategic decisions and both pilot validation gates; obtain recorded Phase 01/02 approvals.
2. Approve deployment, regions/residency, telemetry provider/subprocessors, retention, access and operational ownership.
3. Resolve the NFR-OBS-01 tenant-context versus metric-cardinality interpretation and approve a trace/correlation contract.
4. Approve the application runtime, OpenTelemetry instrumentation/export approach, service naming, API error contract and test environments.
5. Implement structured logs, request/job propagation, safe error boundaries, role-specific health and dependency metrics; add redaction and trace-completeness tests before enabling production export.
6. Calibrate thresholds, create runbooks/alert routes, and exercise outage/redaction scenarios before production.

## Related documents

- [Observability Architecture](../architecture/observability-architecture.md)
- [Logging Policy](../architecture/logging-policy.md)
- [Monitoring Metrics](../architecture/monitoring-metrics.md)
- [Alerting Strategy](../architecture/alerting-strategy.md)
- [API Error Standard](../architecture/api-error-standard.md)
- [Background Processing Architecture](../architecture/background-processing.md)
- [Secrets Management](../security/secrets-management.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
- [Foundation Readiness](./foundation-readiness.md)
