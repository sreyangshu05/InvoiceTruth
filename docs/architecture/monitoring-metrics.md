# InvoiceTruth Monitoring Metrics

**Phase:** 01 - System Architecture  
**Prompt:** P01-021 - Logging, Monitoring & Observability Architecture  
**Status:** Proposed indicators and thresholds for review  
**Date:** 2026-11-30

## 1. Metric conventions

Use OpenTelemetry metrics with bounded labels: service, environment, route template, method, status class, job type, worker pool, dependency/provider class and outcome class. Do not label metrics with tenant ID, user ID, document ID, invoice ID, email, tax ID, amount or unbounded provider error text. Tenant-specific troubleshooting uses restricted trace/log correlation or an approved low-volume diagnostic query.

Counters are monotonic event totals; rates use a defined time window and exclude expected client/domain outcomes where specified. Histograms use seconds for duration and bytes for sizes. Every indicator has an owner, dashboard, alert rule or explicit no-alert reason.

## 2. Service-level and system health indicators

| Subsystem / metric | Measurement | Target / alert threshold | Interpretation |
|---|---|---|---|
| API latency `http.server.request.duration` | p50/p95/p99 by stable route template | `NFR-PRF-01`: p95 <= 300 ms, p99 <= 800 ms for core reads/writes. Alert when p95 exceeds 300 ms for 15 minutes or p99 exceeds 800 ms for 10 minutes (initial proposed windows). | Exclude upload-byte transfer and async OCR; identify endpoint/dependency contributors. |
| API errors `http.server.requests` | 5xx / total server requests over rolling window | NFR-REL-01: 5xx < 0.1% over rolling 24 hours. Page on >= 1% for 5 minutes or sustained SLO burn; investigate warning at >= 0.5% for 10 minutes (proposed). | Exclude expected 4xx authorization, validation and domain conflict from server-error numerator. |
| API saturation | In-flight requests, worker/event-loop utilization, thread/task saturation, connection-pool wait | Alert on sustained saturation > 80% for 10 minutes or rising queue wait (proposed). | Distinguish traffic growth from dependency/database delay. |
| Platform uptime | External synthetic success of core public API and safe sign-in path | NFR-AVL-01 proposed baseline: 99.9% monthly. Probe every 60 seconds from approved locations. | Report platform availability separately from optional provider availability. |
| PostgreSQL availability | Successful connection/query and managed-service health | NFR-AVL-02 proposed baseline: >= 99.95%. Page on failed core transactions across probes or managed failover. | Do not expose credentials or SQL parameters in probes/telemetry. |
| Database query latency | Query duration histogram by normalized query class; transaction and pool-wait time | Alert on p95 query > 250 ms for high-volume hot queries or pool wait p95 > 50 ms for 10 minutes (initial proposals; tune from baseline). | Use DB spans/query fingerprints; do not record bound values. |
| Database saturation/integrity | Connections/max, CPU/I/O, storage headroom, lock waits/deadlocks, failed commits | Warning at > 75% connection/CPU capacity for 10 minutes; page at > 90%, exhausted pool, persistent deadlocks or failed writes (proposed). | Capacity thresholds depend on selected managed tier. |
| Search | Search request p95, result/facet time, timeout/error count | NFR-PRF-02: p95 <= 1,000 ms on 50,000 documents/tenant test corpus. Alert on sustained p95 breach or timeout spike. | Validate with tenant/entity filters, RLS and aggregation enabled. |

## 3. Background jobs, documents, OCR and reconciliation

| Subsystem / metric | Measurement | Target / alert threshold | Interpretation |
|---|---|---|---|
| Queue backlog | Ready depth, oldest-message age, publish/ack rate by logical lane | Interactive P1 oldest age > 5 min warning, > 15 min page; routine P2 > 15 min warning, > 60 min page (initial proposals). | Capacity alert is based on age and priority, not raw depth alone. |
| Outbox and delivery | Oldest undispatched outbox age, publish failures, redelivery rate | Warning > 1 min; page > 5 min or persistent publish error (proposed). | A committed request must not be silently lost. |
| Worker health | Heartbeat age, active workers, lease expirations, job duration and concurrency | Page if a required worker pool has zero healthy consumers for > 5 min or stale lease/job exceeds operation limit (proposed). | Separate OCR, integration and export pools. |
| Job failures | Retryable/permanent failure, DLQ count and oldest age, replay success | NFR-REL-02 proposed permanent async job failure < 0.5%, excluding corrupt/encrypted inputs. Page on any integrity/security DLQ or unowned DLQ age > 15 min (proposed). | Do not classify valid review outcomes as failures. |
| Document processing | Accepted → clean scan → classified → extracted/review status counts and stage durations | Alert on unsafe scan not quarantined, scan queue age breach, stage failure burst, or missing terminal state beyond configured SLA. | Preserve explicit safe statuses; scanner/provider outage must not fail open. |
| OCR pipeline latency | Queue wait + worker time + provider time; end-to-end queued-to-extracted p95 | NFR-PRF-03 proposed: single-page PDF/image p95 <= 15 seconds, subject to provider validation. Warning at 12 sec p95 (proposed); alert at sustained 15 sec breach. | Attribute slow stage; stratify by approved file class/page count without exposing content. |
| OCR provider reliability/cost | Request success/error/throttle, circuit state, page count and cost per useful extraction | Proposed alert at >= 5% provider 5xx/timeouts for 10 minutes or open circuit > 5 minutes. Cost threshold is tenant/product budget, not invented globally. | Manual review remains available; never switch to an unapproved provider silently. |
| Entity resolution | Job failures, ambiguous candidate rate, merge commands, version conflicts | Alert on operational failure/stuck work; no-match/ambiguity is a business-review outcome, not a service error. | Monitor explainability and versioning, never auto-merge based on name similarity alone. |
| Reconciliation | Session accepted/completed/failed, processing duration, stale-input conflict, duplicate-effect prevention | Proposed: operational terminal failure < 0.5%; alert on session running > 15 minutes for normal-sized workload or repeated stale-version failures. Tune by batch size. | `VarianceDetected`, `DuplicateCandidateDetected`, unmatched and `ReconciliationNeedsReview` are expected domain results, not failures. |

## 4. Integrations, identity, audit and data protection

| Subsystem / metric | Measurement | Target / alert threshold | Interpretation |
|---|---|---|---|
| Integration availability | Per-provider connection state, last successful sync, cursor age, success/failure ratio, 429/5xx, circuit state | Alert tenant admin if credentials/consent expire or a scheduled connection misses its configured cadence. Operations warning at >= 10% transient failure over 15 minutes; page only for broad provider/platform outage (proposed). | No universal provider SLA; assess by provider, consent and sync cadence. |
| Webhooks | Accepted/invalid signature/replay/duplicate counts, delivery lag, processing failures | Security alert on invalid signature/replay burst; operational alert when authenticated-event lag exceeds 5 minutes for active connection (proposed). | Never log raw webhook body or signing secret. |
| Authentication | Login/OTP/step-up success and failure rate, session validation errors, recovery/invitation outcomes | Security alert for distributed password/OTP spraying, unusual failure bursts, unexpected MFA/recovery changes or session revocation failures. Thresholds tuned to false-positive baseline. | Aggregate by outcome/provider; no credential, email or OTP labels. |
| Authorization/isolation | 401/403/404 trends, policy-denial classes, cross-tenant probe/test failures | Page security on confirmed cross-tenant access, RLS bypass, unexpected privileged access or tenant-context loss. | Expected 403s are not API 5xx; do not leak resource existence. |
| Audit append/integrity | Audit append transaction failure, integrity-check mismatch, missing outbox/audit correlation | Page immediately on production audit append failure or verified integrity mismatch. Sensitive command must roll back/fail closed. | Audit events remain separate from operational logs. |
| Notifications | Queue age, send success/failure, bounce/complaint and retry rate | Warning on sustained delivery degradation; notify tenant admins on terminal delivery failures where actionable. | Delivery success does not imply user read/approval. |
| Export/report | Job age, completion/failure, artifact checksum, expiry cleanup | Page on unauthorized artifact exposure or checksum mismatch; alert on backlog/long-running export. | Export access must be reauthorized and short-lived. |
| Telemetry pipeline | Collector export errors, dropped spans/logs/metrics, ingestion lag, redaction rejection | Alert on sustained export failure or drop rate > 1% for 10 minutes (proposed). | Telemetry outage must not block core business writes; security redaction failures fail closed for affected signal. |

## 5. Health and synthetic checks

- **Liveness:** process responsiveness only; restart on a stuck/crashed process.
- **Readiness:** required database and assigned queue connectivity for that service role. Optional OCR/accounting-provider outages are degraded dependency state, not API process liveness failure.
- **Dependency health:** record per-provider health/circuit state and last success, without exposing secrets or tenant content.
- **Synthetic uptime:** probe TLS, safe API health and a non-destructive authenticated path every 60 seconds; do not create real invoices/payments or use a tenant's private data.
- **Worker health:** heartbeat plus a synthetic canary job on a safe test tenant/environment. A broker-accepted message alone does not prove worker completion.

## 6. Cardinality and privacy notes

`NFR-OBS-01` requires tenant/correlation context across API and asynchronous document-job telemetry. Carry `tenant_id` in restricted log/trace context and use exemplars/correlation links from aggregate metrics. Do not add tenant/user/document IDs as default metric labels because unbounded cardinality increases cost and can expose customer activity. If product acceptance requires per-tenant metric series, use a constrained, access-controlled top-N/on-demand view and explicitly approve cardinality/retention.

Do not label or bucket metrics by amount, bank narration, tax ID, invoice number, document text, email or provider error body. Suppress metric dimensions that could re-identify a user or reveal sensitive financial activity.

## 7. Related documents

- [Observability Architecture](./observability-architecture.md)
- [Logging Policy](./logging-policy.md)
- [Alerting Strategy](./alerting-strategy.md)
- [Performance Strategy](./performance-strategy.md)
- [Queue Architecture](./queue-architecture.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
