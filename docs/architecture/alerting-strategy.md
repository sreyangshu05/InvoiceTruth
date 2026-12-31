# InvoiceTruth Alerting Strategy

**Phase:** 01 - System Architecture  
**Prompt:** P01-021 - Logging, Monitoring & Observability Architecture  
**Status:** Proposed response policy for review  
**Date:** 2026-11-30

## 1. Alert design

Alerts should identify a user/business impact, provide safe diagnostic context, name an owner and link to a runbook. Prefer sustained SLO burn, queue age, unavailable dependency and integrity signals over isolated single-request thresholds. Deduplicate related symptoms and group by service/dependency; do not page for expected domain outcomes.

Thresholds marked **proposed** require baseline/load-test calibration and on-call approval. P00 targets remain proposed requirements, not measured production guarantees.

## 2. Severity and response

| Severity | Meaning | Response |
|---|---|---|
| **SEV-1 / page now** | Confirmed or likely data confidentiality/integrity breach, cross-tenant access, financial double-effect, audit integrity failure, broad core outage, or sustained loss of durable writes/jobs | Immediate on-call and security/incident commander as applicable; contain first, preserve evidence, invoke incident and customer communication process. |
| **SEV-2 / urgent page** | Major user-facing degradation, database saturation/failover, critical queue stopped/backlog breach, widespread document-processing outage or provider impact with no usable fallback | Page service owner; acknowledge promptly, mitigate and update incident status. |
| **SEV-3 / ticket or business notification** | A tenant-specific integration needs reauthorization, one failed export, a terminal notification bounce, bounded DLQ item with safe fallback, or a non-urgent SLO trend | Create actionable ticket or notify the authorized tenant admin; no broad page unless impact expands. |
| **Informational** | Normal review-required, unmatched, discrepant, low-confidence OCR, routine retry or expected 4xx | Dashboard/event only; no alert unless a separate service-health threshold is crossed. |

## 3. Initial alert rules

| Alert | Trigger (initial policy) | Severity / owner | First response |
|---|---|---|---|
| Core API unavailable | Synthetic core endpoint fails from two approved probe locations for 2 consecutive checks, or sustained 5xx >= 1% for 5 minutes | SEV-1/2, API on-call | Check deploy, API/DB readiness, ingress and dependency status; preserve write safety. |
| API latency/error SLO burn | Core API p95 > 300 ms for 15 minutes, p99 > 800 ms for 10 minutes, or 24h 5xx >= 0.1% | SEV-2 if sustained user impact; API owner | Inspect route-level spans, pool wait, query classes and upstream errors. |
| Database unavailable/saturated | Failed transactional probes, pool exhaustion, managed DB failover, connection/CPU > 90% for 10 minutes, or lock contention blocking writes | SEV-1/2, database owner | Stop nonessential/bulk work, inspect failover/locks, keep consequential writes fail-closed. |
| Audit append/integrity failure | Required audit write fails with protected command, audit integrity mismatch or missing mandatory audit link | SEV-1, security/audit owner | Confirm protected transaction rolled back; preserve diagnostics and investigate before replay. |
| Outbox/queue stalled | Oldest undispatched outbox > 5 minutes; P1 queue oldest > 15 minutes; zero healthy consumers > 5 minutes | SEV-2, worker/platform owner | Check broker, relay, credentials, worker deployment and provider circuit; confirm job state before redrive. |
| DLQ/integrity job | Any security/integrity-sensitive job in DLQ; ordinary unowned DLQ item older than 15 minutes | SEV-1 for integrity/security; SEV-3/2 for ordinary backlog | Classify safely; correct root cause; replay only with approved role/reason and idempotency intact. |
| OCR/provider degradation | OCR p95 > 15 seconds sustained, provider errors/timeouts >= 5% for 10 minutes, or OCR circuit open > 5 minutes | SEV-2 if broad; otherwise SEV-3/tenant status | Keep uploads/manual review available; inspect approved region/quota/provider status and cost; do not switch provider without approval. |
| Document safety failure | Scanner unavailable, scan backlog exceeds limit, or unclean file is promoted past quarantine | SEV-1 for fail-open; SEV-2 for outage | Block unsafe promotion/OCR, keep items quarantined, recover scanner pool and audit affected versions. |
| Reconciliation worker failure | Operational terminal failures exceed proposed 0.5%, repeated sessions stuck > 15 minutes for normal-sized jobs, or duplicate effect protection fails | SEV-2; SEV-1 on duplicate financial effect | Separate infrastructure failures from review/variance outcomes; halt unsafe redrive and verify domain constraints/audit. |
| Integration degradation | >= 10% transient failures across active syncs over 15 minutes, provider circuit open or webhooks delayed > 5 minutes | SEV-2 broad platform impact; otherwise SEV-3 | Verify provider status, throttle/`Retry-After`, credentials/consent and cursor. Notify tenant admin when reauthorization is required. |
| Authentication attack/control failure | Credential/OTP spray pattern, abnormal MFA recovery, session revocation failure, privileged access anomaly or tenant-context error | SEV-1/2, security on-call | Apply rate limits/containment, verify session and policy state, preserve security audit trail; never include credential in alert. |
| Object/audit integrity issue | Checksum mismatch, private object exposure, cross-tenant object access, restore resurrects deleted content | SEV-1, security/storage owner | Block access/processing, preserve immutable evidence, assess tenant impact and initiate incident response. |
| Telemetry blind spot | Collector drop/export failure > 1% for 10 minutes, no expected heartbeat, or redaction test failure | SEV-2 for broad loss; SEV-1 if sensitive data leaks | Restore signal pipeline; fail closed on redaction leak; use independent synthetic/managed health until recovered. |

## 4. Alert routing and operational hygiene

- Route alerts to service owners: API, database, document/OCR, queue/worker, integrations, identity/security, evidence/audit, platform/telemetry.
- Use separate security incident routing for confidentiality, tenant isolation, credential exposure and audit integrity events.
- Tenant-specific connection failures go to authorized tenant administrators without exposing secrets or another tenant's health.
- Include alert name, severity, trigger window, affected service/region, safe correlation/trace link, runbook, current fallback and first responder action. Exclude document names, amounts, tokens and raw provider payloads.
- Deduplicate by service/dependency and suppress downstream symptom storms during a confirmed root incident; retain counts for impact analysis.
- Define maintenance windows and deploy annotations. Do not silence security, data-integrity or cross-tenant alerts during maintenance.
- Repeated alerts with no action are tuned, not permanently muted. Review paging burden, false positives and missed incidents monthly during pilot/production readiness.

## 5. Runbook minimums

Every paging alert links to a versioned runbook containing:

1. What the signal measures and what normal/expected outcomes look like.
2. Severity and customer impact criteria; safe fallback/manual process.
3. Dashboard/query links and privacy-safe diagnostic steps.
4. Containment steps and changes that must not be made (e.g. do not replay financial jobs blindly).
5. Recovery procedure, idempotency/authorization checks and verification criteria.
6. Escalation contacts, tenant/customer communication owner and incident record requirements.

High-risk controls have explicit verification: financial job replay is reconciled against committed allocations/approvals; OCR recovery checks queued documents progress without duplicate extraction side effects; integration recovery resumes from cursor without duplicate records; audit recovery confirms required event and transaction integrity.

## 6. Readiness tests

Before production, exercise alerts and responders with:

- API 5xx/latency fault and synthetic outage.
- PostgreSQL unavailable, pool saturation, lock contention and failover.
- Outbox relay stopped, queue unavailable, worker crash, lease expiry, duplicate delivery, retry exhaustion and DLQ replay.
- OCR/API outage, quota response and recovery while uploads/manual review remain available.
- Integration token expiry/revocation, 429/5xx, invalid webhook signature, duplicate/replayed event and checkpoint recovery.
- Authentication spray/MFA/session-revocation signals using synthetic identities.
- Audit append failure and integrity mismatch; verify sensitive command fails closed.
- Telemetry collector outage and redaction injection using synthetic sensitive values.

Measure time to detect, acknowledge, mitigate and verify. Update thresholds from load-test and pilot baselines without weakening privacy or financial controls.

## 7. Related documents

- [Observability Architecture](./observability-architecture.md)
- [Logging Policy](./logging-policy.md)
- [Monitoring Metrics](./monitoring-metrics.md)
- [Queue Architecture](./queue-architecture.md)
- [Authentication Architecture](./authentication-architecture.md)
- [Document Security Model](./document-security-model.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
