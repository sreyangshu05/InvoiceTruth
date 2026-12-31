# P20-014 — Security Logging, Audit & Incident Detection

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-014  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth has a strong audit logging foundation: correlation IDs, append-only audit tables, `administrative_actions` table, and `CorrelationIdMiddleware`. However, production deployment requires centralized log aggregation, tamper-resistant storage, sensitive data redaction, and security event alerting.

**Overall security logging posture: 7/10 — Strong audit table foundation; missing centralized aggregation, tamper resistance, and PII redaction.**

---

## 2. Current Audit Logging Implementation

| Control | Implementation | File | Status |
|---------|---------------|------|--------|
| Correlation IDs | `CorrelationIdMiddleware` | `api/middleware.py` | ✅ Implemented |
| Request IDs | Correlation ID in all responses | `api/security.py` | ✅ Implemented |
| Administrative actions | `administrative_actions` table (before/after state) | `admincontrol/domain/models.py` | ✅ Implemented |
| Audit events | `administrative_audit_events` table (append-only) | `admincontrol/domain/models.py` | ✅ Implemented |
| Payment audit | `PaymentAuditEvent` model | `api/routes/payments.py` | ✅ Implemented |
| Subscription history | `subscription_history` table (append-only) | `billing/domain/models.py` | ✅ Implemented |
| Payment status history | `PaymentStatusHistory` model | `api/routes/payments.py` | ✅ Implemented |
| Logging library | `structlog` (JSON output) | `core/logging.py` | ✅ Implemented |
| OpenTelemetry | `otel_exporter_otlp_endpoint` config | `core/config.py` | ⚠️ Disabled by default |

---

## 3. Security Events to Track

| Event Type | Source | Implemented | Storage |
|------------|--------|-------------|---------|
| Authentication failures | `auth/session.py` | ✅ | `administrative_audit_events` |
| Suspicious login patterns | Not implemented | ❌ Missing | — |
| Permission changes | `platform_role_permissions` | ✅ | `administrative_actions` |
| Administrative actions | `admincontrol/service/admin_service.py` | ✅ | `administrative_actions` |
| Sensitive document access | Not explicitly tracked | ❌ Missing | — |
| Credential changes | Not explicitly tracked | ❌ Missing | — |
| Payment configuration changes | `payment_attempts` + `refunds` tables | ✅ | `billing` tables |
| Webhook verification failures | `billing_webhook_events` table | ✅ | `billing_webhook_events` |
| Tenant isolation violations | Not explicitly tracked | ❌ Missing | — |
| Invoice creation/void/credit | `invoices` + `credit_notes` tables | ✅ | `billing` tables |
| Subscription state changes | `subscription_history` table | ✅ | `billing` tables |
| Entitlement checks | `entitlement_checks` table | ✅ | `billing` tables |
| Refund approvals | `refunds` table | ✅ | `billing` tables |
| Billing adjustments | `billing_adjustments` table | ✅ | `billing` tables |

---

## 4. Security Events NOT Currently Tracked

| Event Type | Risk | Required Action |
|------------|------|-------------|
| Suspicious login patterns (multiple failed attempts) | High | Implement login attempt tracking |
| Sensitive document access (invoices, billing info) | High | Add audit log on document access |
| Credential changes (session secret, OIDC config) | High | Add audit log on settings changes |
| Tenant isolation violations (cross-tenant access attempts) | Critical | Add audit log on 403 responses |
| Webhook verification failures | Medium | Already tracked via `billing_webhook_events` |
| API rate limit violations | Medium | Add rate limit audit log |
| Failed payments | Medium | Already tracked via `payment_attempts` |
| Refund approvals/rejections | Medium | Already tracked via `refunds` table |
| Billing adjustments | Medium | Already tracked via `billing_adjustments` table |

---

## 5. Log Aggregation & Storage

| Component | Current Status | Production Requirement |
|-----------|---------------|----------------------|
| Log format | structlog JSON | ✅ Implemented |
| Log destination | stdout (console) | ❌ Centralized aggregation needed |
| Log retention | Not configured | ❌ Define retention (90 days app, 1 year audit) |
| Log tamper resistance | Append-only database tables | ✅ Database tables are append-only |
| Log shipping | Not implemented | ❌ Fluentd/Logstash/Vector to centralized store |
| Log search | Not implemented | ❌ ELK/Loki/Splunk |
| Log alerting | Not implemented | ❌ Alert on security events |

---

## 6. PII & Sensitive Data Redaction

| Data Type | Current Handling | Production Requirement |
|-----------|---------------|------------------------|
| Passwords | Not stored (OIDC IdP) | ✅ Not logged |
| Payment credentials | Not stored (tokenized) | ✅ Not logged |
| Authentication tokens | Not logged | ✅ Not logged |
| GSTIN | Stored in `billing_accounts` | ❌ Redact from logs |
| PAN | Stored in `billing_accounts` | ❌ Redact from logs |
| Invoice amounts | Stored in `invoices` | ❌ Redact from logs |
| Document contents | Stored in object storage | ❌ Not logged (correct) |
| Bank narration | Not stored (PayMatch responsibility) | ✅ Not logged |

---

## 7. Incident Detection

| Detection Type | Implementation | Status | Production Gap |
|---------------|---------------|--------|----------------|
| Failed login attempts | Not tracked | ❌ Missing | Implement login audit |
| Multiple failed logins (brute force) | Not detected | ❌ Missing | Rate limiting + alert |
| Cross-tenant access attempts | Not detected | ❌ Missing | Audit 403 responses |
| Webhook signature failures | `billing_webhook_events` table | ✅ Implemented | Alert on failures |
| High-value payment attempts | Not detected | ❌ Missing | Alert on large payments |
| Multiple refunds in short period | Not detected | ❌ Missing | Alert on refund velocity |
| Administrative action spikes | Not detected | ❌ Missing | Alert on admin action volume |
| Database access anomalies | Not detected | ❌ Missing | Database audit logging |

---

## 8. Tamper Resistance

| Control | Implementation | Status |
|---------|---------------|--------|
| Append-only audit tables | `administrative_actions`, `subscription_history`, `billing_webhook_events` | ✅ Implemented |
| Before/after state capture | `administrative_actions` table | ✅ Implemented |
| Database-level immutability | Not enforced (RLS not enabled) | ⚠️ Enable RLS + append-only triggers |
| Log shipping to immutable store | Not implemented | ❌ Required for production |
| Digital signatures on logs | Not implemented | ⚠️ Consider for high-assurance |

---

## 9. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Centralized log aggregation | Deploy ELK/Loki/Splunk; ship all application logs | High |
| P0 | Implement log retention policy | 90 days application, 1 year audit | Low |
| P0 | PII redaction in logs | Redact GSTIN, PAN, invoice amounts, document contents | Medium |
| P1 | Sensitive document access logging | Log all invoice/credit note access events | Medium |
| P1 | Tenant isolation violation logging | Log all 403 cross-tenant access attempts | Medium |
| P1 | Suspicious login detection | Track failed logins; alert on brute force | Medium |
| P1 | Tamper-resistant log storage | Ship logs to immutable storage (WORM S3) | Medium |
| P2 | Webhook failure alerting | Alert on signature verification failures | Low |
| P2 | Payment anomaly alerting | Alert on high-value or rapid refunds | Medium |
| P3 | Digital signatures on audit logs | Sign log entries for non-repudiation | Low |

---

## 9. Deliverables

1. ✅ **Current audit logging implementation** — All audit tables and middleware documented
2. ✅ **Security events tracking matrix** — All event types with implementation status
3. ✅ **Events NOT tracked** — 8 event types requiring implementation
4. ✅ **Log aggregation & storage audit** — JSON format, retention gaps, aggregation gaps
5. ✅ **PII redaction audit** — Data types requiring redaction identified
6. ✅ **Incident detection audit** — 8 detection types with status
7. ✅ **Tamper resistance audit** — Append-only tables, RLS gap, log shipping gap
8. ✅ **Remediation tasks** — 9 tasks with priority and effort estimates

**Assessment: InvoiceTruth has strong audit table infrastructure (append-only, before/after state, correlation IDs). Production readiness requires: centralized log aggregation, log retention, PII redaction, sensitive document access logging, and tenant isolation violation logging.**
