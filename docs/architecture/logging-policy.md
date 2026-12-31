# InvoiceTruth Logging Policy

**Phase:** 01 - System Architecture  
**Prompt:** P01-021 - Logging, Monitoring & Observability Architecture  
**Status:** Proposed policy for review  
**Date:** 2026-11-30

## 1. Purpose and separation

Operational logs explain runtime behavior, errors and dependency outcomes. They are not a replacement for business audit events. Never log passwords, access tokens, private documents or unnecessary sensitive financial information. The Audit module owns append-only records for financial, approval, tenant, evidence and administrative actions; if a required audit append fails, the consequential database command fails or rolls back. Operational log loss must not silently erase the business audit trail, and log retention must not be used as evidence retention.

Logs are structured JSON, emitted to standard output or the approved collector, correlated with metrics/traces, scrubbed before export and stored only in the approved region/backend.

## 2. Structured log schema

Use a stable, typed field schema. Add only fields required for diagnosis:

| Field | Policy |
|---|---|
| `timestamp` | UTC RFC 3339 timestamp from synchronized service clock. |
| `severity` | Standard level: `DEBUG`, `INFO`, `WARN`, `ERROR`, `FATAL`; production DEBUG is normally disabled or sampled. |
| `service.name`, `service.version`, `deployment.environment`, `cloud.region` | Approved service/deployment identifiers; no customer-provided value. |
| `trace_id`, `span_id`, `correlation_id`, `request_id` | Server-generated or validated correlation identifiers; never bearer credentials. |
| `tenant_id` | Include only when resolved by trusted server context; restrict access and do not use as a high-cardinality metric label. |
| `actor_ref` | Pseudonymous internal user/service reference only when needed and access-controlled; avoid email, username or contact details. |
| `operation`, `route_template`, `http_method`, `status_code`, `duration_ms` | Stable route templates and bounded result/status fields; never log full query strings or request bodies by default. |
| `job_type`, `job_id`, `attempt_number`, `queue_name`, `outcome` | Opaque internal references and bounded job categories; no raw job payload. |
| `dependency`, `dependency_operation`, `error_class`, `error_code`, `retryable` | Safe dependency/error classification; provider response text and credentials are excluded. |
| `resource_type`, `resource_ref` | Opaque ID only when required; do not use invoice/document IDs as metric labels. |
| `message` | Short, static/template-safe operational summary; do not interpolate untrusted or sensitive values. |

Use an allowlist for fields. Do not log full request/response objects, ORM records, exception locals, serialized context, HTTP headers, environment variables, SQL parameter values or provider payloads.

## 3. Prohibited and restricted content

### Never log

- Passwords, password-reset material, OTPs, MFA/recovery codes, raw invitation tokens.
- Access/refresh/API tokens, session cookies, `Authorization`/`Cookie` headers, webhook secrets, private keys, signed URLs or upload capabilities.
- Original documents, PDFs, images, email bodies/attachments, OCR/extraction text, bank statements, line-item descriptions or full webhook payloads.
- Bank account/card credentials, full account identifiers, tax IDs, private contact information, raw bank narration, financial amounts or currency-sensitive values.
- Unredacted SQL, stack traces returned to clients, cross-tenant resource details or raw provider error text.

### Restricted diagnostic fields

Tenant ID, actor reference, resource reference, authentication outcome and authorization denial may be logged only when needed for security/operations, within restricted access controls, retention limits and approved region. Use nonreversible/pseudonymous references in broader analytics. Never expose a trace/log lookup as an authorization bypass.

## 4. Levels and event practices

- **DEBUG:** Development/diagnostic detail without sensitive values. Disabled or narrowly sampled in production.
- **INFO:** Lifecycle milestones, accepted operation, state-independent service start/stop, successful job completion summary. Avoid per-row/per-page noise.
- **WARN:** Recoverable condition, retry scheduled, provider throttling, stale projection, input routed for review, or approaching resource limit.
- **ERROR:** Failed operation requiring attention, exhausted retries, dependency failure, DLQ, integrity issue or unexpected exception. Include safe error class and correlation.
- **FATAL:** Process cannot continue safely; trigger termination/restart and page according to severity.

Log one structured completion/failure record per request/job attempt, not one log per business line item. Use counters/histograms for repetitive events. Redact exceptions at the boundary before logs, traces and error-monitoring capture.

Never log a normal “unmatched”, “probable match”, “needs human review”, “OCR low confidence” or “discrepancy found” outcome as an application error. It is a domain result, tracked in the appropriate state/event and aggregate metrics.

## 5. Error monitoring and correlation

Error-monitoring tools receive sanitized exception type, stack location, release, route/job type and trace ID. Before enabling source context or stack-local capture, verify that it cannot collect request bodies, variables, document bytes, OCR values, credentials or sensitive SQL parameters. Group errors by stable fingerprint, not tenant-specific content.

API and worker errors should link to a trace by `trace_id`; trace spans should include operation and dependency names, timings, status and safe error class only. Queue propagation preserves trace/correlation context while respecting message size and privacy constraints. External calls record provider request IDs only when safe and non-secret.

## 6. Access, retention, and operations

- Separate production log access from application user access and audit-log access.
- Grant operations/security staff least-privilege, time-bounded access; audit searches, exports and configuration changes.
- Restrict tenant-specific diagnostics to support workflows that are approved, reason-bound and tenant-scoped.
- Set log/trace retention by data class, operational need, jurisdiction and provider contract. Keep high-volume debug traces short; exact retention remains dependent on `D-07` and legal review.
- Encrypt in transit/at rest, secure collector credentials, and restrict collector egress to approved endpoints.
- Test redaction using synthetic secrets, mock bank values, document text and authorization headers before production; block releases when prohibited fields reach telemetry.
- Do not delete or rewrite business Audit events to meet operational log retention limits.

## 7. Related documents

- [Observability Architecture](./observability-architecture.md)
- [Monitoring Metrics](./monitoring-metrics.md)
- [Alerting Strategy](./alerting-strategy.md)
- [API Error Standard](./api-error-standard.md)
- [Authentication Architecture](./authentication-architecture.md)
- [Entity Catalogue](./entity-catalogue.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
