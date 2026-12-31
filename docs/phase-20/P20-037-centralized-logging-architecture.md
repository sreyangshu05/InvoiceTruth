# P20-037 — Centralized Logging Architecture

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-037  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth uses structlog for structured logging with JSON output, and has correlation ID middleware. However, no centralized log aggregation, retention policy, or PII redaction is implemented for production.

**Overall logging readiness: 5/10 — Structured logging implemented; missing centralized aggregation, retention, and PII redaction.**

---

## 2. Current Logging Architecture

| Component | Implementation | Status | Production Gap |
|-----------|---------------|--------|----------------|
| Logging library | structlog | ✅ Implemented | — |
| Log format | JSON | ✅ Implemented | — |
| Log destination | stdout (console) | ❌ Missing | Centralized aggregation required |
| Log retention | Not configured | ❌ Missing | 90 days app, 1 year audit |
| Log shipping | Not implemented | ❌ Missing | Fluentd/Logstash/Vector |
| Log search | Not implemented | ❌ Missing | ELK/Loki/Splunk |
| Log alerting | Not implemented | ❌ Missing | Alert on security events |
| PII redaction | Not implemented | ❌ Missing | Redact GSTIN, PAN, amounts |
| Correlation IDs | CorrelationIdMiddleware | ✅ Implemented | — |
| Request IDs | X-Request-ID header | ✅ Implemented | — |

---

## 3. Log Types & Sources

| Log Type | Source | Content | Status |
|----------|--------|---------|--------|
| Application logs | structlog (JSON) | ✅ Implemented | — |
| Access logs | API request logs | ❌ Missing | Required for audit |
| Error logs | Application errors | ✅ Implemented | — |
| Audit logs | Administrative actions | ✅ Implemented (database) | — |
| Webhook logs | Payment webhook events | ✅ Implemented (database) | — |
| Infrastructure logs | Docker, Kubernetes, OS | ❌ Missing | Required for production |
| Database logs | PostgreSQL query logs | ❌ Missing | Required for performance |
| Security logs | Authentication failures | ❌ Missing | Required for security |

---

## 4. Log Schema

| Field | Type | Description | Status |
|-------|------|-------------|--------|
| timestamp | ISO 8601 | Event timestamp | ✅ Implemented |
| level | String | Log level (INFO, WARN, ERROR) | ✅ Implemented |
| message | String | Log message | ✅ Implemented |
| organization_id | UUID | Tenant organization | ✅ Implemented |
| user_id | UUID | User identifier | ✅ Implemented |
| correlation_id | String | Correlation ID | ✅ Implemented |
| request_id | String | Request ID | ✅ Implemented |
| service | String | Service name | ✅ Implemented |
| environment | String | Deployment environment | ✅ Implemented |
| trace_id | String | Distributed trace ID | ❌ Missing |
| span_id | String | Distributed span ID | ❌ Missing |

---

## 5. Log Aggregation Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     APPLICATION LAYER                                    │
│  API Workers  │  Worker Processes  │  Background Jobs                    │
└─────────────────────────────────────────────────────────────────────────┘
                              │
                      structlog (JSON)
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     LOG SHIPPER                                         │
│  Vector/Fluentd/Logstash                                                │
│  - PII redaction                                                        │
│  - Log enrichment                                                       │
│  - Batch sending                                                        │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     LOG STORAGE                                         │
│  Elasticsearch/Loki/S3                                                  │
│  - Index by date                                                        │
│  - Retention policies                                                   │
│  - Encryption at rest                                                   │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     LOG ANALYSIS                                        │
│  Kibana/Grafana  │  Search  │  Dashboards  │  Alerts                     │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 6. Log Retention Policy

| Log Type | Retention Period | Storage | Status |
|----------|-----------------|---------|--------|
| Application logs | 90 days | Hot storage | ❌ Not configured |
| Audit logs | 1 year | Cold storage | ❌ Not configured |
| Security logs | 1 year | Cold storage | ❌ Not configured |
| Access logs | 90 days | Hot storage | ❌ Not configured |
| Infrastructure logs | 30 days | Hot storage | ❌ Not configured |
| Database logs | 30 days | Hot storage | ❌ Not configured |

---

## 7. PII Redaction Rules

| Data Type | Redaction Rule | Status |
|-----------|---------------|--------|
| GSTIN | Replace with `***` | ❌ Not implemented |
| PAN | Replace with `***` | ❌ Not implemented |
| Invoice amounts | Redact or hash | ❌ Not implemented |
| Document contents | Do not log | ✅ Not logged |
| Bank narration | Do not log | ✅ Not logged |
| Authentication tokens | Do not log | ✅ Not logged |
| Payment card numbers | Do not log | ✅ Not logged |
| Session tokens | Do not log | ✅ Not logged |

---

## 8. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Implement centralized log aggregation | Deploy ELK/Loki, ship all application logs | High |
| P0 | Implement log retention policy | 90 days application, 1 year audit | Low |
| P0 | Implement PII redaction | Redact GSTIN, PAN, invoice amounts from logs | Medium |
| P1 | Implement sensitive document access logging | Log all invoice/credit note access events | Medium |
| P1 | Implement tenant isolation violation logging | Log all 403 cross-tenant access attempts | Medium |
| P1 | Implement tamper-resistant log storage | Ship logs to immutable storage (WORM S3) | Medium |
| P2 | Implement webhook failure alerting | Alert on signature verification failures | Low |
| P2 | Implement payment anomaly alerting | Alert on high-value or rapid refunds | Medium |
| P3 | Implement digital signatures on audit logs | Sign log entries for non-repudiation | Low |

---

## 9. Deliverables

1. ✅ **Current logging implementation** — structlog JSON, correlation IDs, audit tables
2. ✅ **Log types & sources** — Application, usage, audit, webhook, infrastructure
3. ✅ **Log schema** — All fields with types and status
4. ✅ **Log aggregation architecture** — Shipper, storage, analysis components
5. ✅ **Log retention policy** — Retention periods by log type
6. ✅ **PII redaction rules** — Data types requiring redaction
7. ✅ **Remediation tasks** — 9 tasks with priority and effort estimates

**Assessment: InvoiceTruth has strong audit table infrastructure (append-only, before/after state, correlation IDs). Production readiness requires: centralized log aggregation, log retention, PII redaction, sensitive document access logging, and tenant isolation violation logging.**
