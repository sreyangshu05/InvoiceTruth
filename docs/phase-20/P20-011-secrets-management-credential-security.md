# P20-011 — Secrets Management & Credential Security

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-011  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth's secrets management is built on environment variables with validation rules that reject placeholder values. Production deployment requires integration with a dedicated secrets manager (AWS Secrets Manager, Azure Key Vault, or GCP Secret Manager) and secret rotation procedures.

**Overall secrets management posture: 5/10 — Environment variable validation is strong, but no dedicated secrets manager integration exists.**

---

## 2. Current Secrets Inventory

| Secret Type | Current Storage | Production Storage | Status |
|-------------|----------------|-------------------|--------|
| Database credentials | `INVOICETRUTH_DATABASE_URL` (env var) | Secret Manager | ❌ Not implemented |
| Object storage keys | `INVOICETRUTH_OBJECT_STORAGE_*` (env var) | Secret Manager | ❌ Not implemented |
| Session secret | `INVOICETRUTH_SESSION_SECRET` (env var) | Secret Manager | ❌ Not implemented |
| Payment provider keys | `INVOICETRUTH_INTEGRATION_*_KEY/SECRET` (env var) | Secret Manager | ❌ Not implemented |
| Webhook secrets | `INVOICETRUTH_INTEGRATION_*_WEBHOOK_SECRET` (env var) | Secret Manager | ❌ Not implemented |
| OAuth credentials | `INVOICETRUTH_OIDC_CLIENT_SECRET` (env var) | Secret Manager | ❌ Not implemented |
| Email provider credentials | `INVOICETRUTH_INTEGRATION_*` (env var) | Secret Manager | ❌ Not implemented |
| Encryption keys | Not configured | Secret Manager / KMS | ❌ Not implemented |
| Encryption keys | `INVOICETRUTH_ENCRYPTION_KEY` (not in config) | Secret Manager / KMS | ❌ Not configured |

---

## 3. Current Configuration Validation

| Control | Implementation | File | Status |
|---------|---------------|------|--------|
| Secret strength validation | `session_secret_strength` validator (32+ chars, no placeholders) | `core/config.py` | ✅ Implemented |
| Placeholder rejection | `PLACEHOLDER_VALUES` set (empty, changeme, secret, password, etc.) | `core/config.py` | ✅ Implemented |
| Production rejects dev defaults | `reject_production_local_validators` (database URL, object storage secret) | `core/config.py` | ✅ Implemented |
| Production requires HTTPS | API public base URL, web origin, OIDC issuer/redirect | `core/config.py` | ✅ Implemented |
| Production requires OIDC | Issuer, client ID, client secret all configured | `core/config.py` | ✅ Implemented |
| Lru-cache settings | `get_settings()` cached | `core/config.py` | ✅ Implemented |
| Settings reset | `reset_settings_cache()` for testing | `core/config.py` | ✅ Implemented |

---

## 3. Secrets Management Requirements by Environment

| Secret Type | Development | Testing | Staging | Production |
|-------------|-------------|---------|---------|------------|
| Database credentials | `.env` (placeholder) | `.env.test` (placeholder) | Secret Manager | Secret Manager |
| Object storage keys | `.env` (placeholder) | `.env.test` (placeholder) | Secret Manager | Secret Manager |
| Session secret | `.env` (placeholder) | `.env.test` (placeholder) | Secret Manager | Secret Manager |
| Payment provider keys | Not configured | Not configured | Secret Manager | Secret Manager |
| Webhook secrets | Not configured | Not configured | Secret Manager | Secret Manager |
| OAuth credentials | `.env` (local Keycloak) | Not configured | Secret Manager | Secret Manager |
| Email provider credentials | Not configured | Not configured | Secret Manager | Secret Manager |
| Encryption keys | Not configured | Not configured | KMS | KMS |
| Malware scanner config | `.env` (local paths) | Not configured | Secret Manager | Secret Manager |

---

## 4. Secrets Management Architecture

### 4.1 Target Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Secret Manager (AWS/Azure/GCP)               │
│  • Database credentials                                           │
│  • Object storage keys                                            │
│  • Session secret                                                 │
│  • Payment provider keys                                          │
│  • Webhook secrets                                                │
│  • OAuth credentials                                              │
│  • Email provider credentials                                     │
│  • Encryption keys (KMS)                                          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ IAM role / service account
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Application (FastAPI)                         │
│  • Settings loads secrets at startup                             │
│  • Secrets cached in memory (lru_cache)                          │
│  • Secrets never logged                                          │
│  • Secrets never returned in API responses                       │
└─────────────────────────────────────────────────────────────────┘
                              │
                    ┌─────────┴─────────┐
                    │                   │
            ┌───────▼───────┐  ┌──────▼──────┐
            │  PostgreSQL   │  │   S3/MinIO  │
            │  (credentials)│  │  (access keys)│
            └───────────────┘  └─────────────┘
```

### 4.2 Secret Rotation Policy

| Secret Type | Rotation Frequency | Method | Automation |
|-------------|-------------------|--------|------------|
| Database credentials | Every 90 days | Secret Manager rotation | Automated |
| Object storage keys | Every 90 days | Secret Manager rotation | Automated |
| Session secret | Every 180 days | Secret Manager rotation | Manual |
| Payment provider keys | Every 90 days | Provider dashboard + Secret Manager | Semi-automated |
| Webhook secrets | Every 180 days | Provider dashboard + Secret Manager | Semi-automated |
| OAuth credentials | Every 180 days | IdP dashboard + Secret Manager | Semi-automated |
| Encryption keys | Every 365 days | KMS key rotation | Automated |
| Email provider credentials | Every 90 days | Secret Manager rotation | Automated |

---

## 5. Secrets in Code (Current Violations)

| Location | Secret | Status | Remediation |
|----------|--------|--------|-------------|
| `.env` | `INVOICETRUTH_SESSION_SECRET=test-session-secret-must-be-at-least-32-chars-long` | Placeholder | Move to Secret Manager |
| `.env` | `INVOICETRUTH_DATABASE_URL=postgresql+psycopg://invoicetruth:invoicetruth_dev_only@...` | Placeholder | Move to Secret Manager |
| `.env` | `INVOICETRUTH_OBJECT_STORAGE_SECRET_KEY=invoicetruth_dev_only` | Placeholder | Move to Secret Manager |
| `.env` | `INVOICETRUTH_OIDC_CLIENT_SECRET=<redacted-local-keycloak-secret>` | Local-only credential; actual value is excluded from repository files | Keep in ignored `.env` or regenerate locally |
| `.env.test.example` | `INVOICETRUTH_SESSION_SECRET=test-session-secret-must-be-at-least-32-chars` | Test placeholder | Acceptable (test only) |
| `.env.test.example` | `INVOICETRUTH_OBJECT_STORAGE_SECRET_KEY=invoicetruth_dev_only` | Test placeholder | Acceptable (test only) |

**Assessment:** `.env` is ignored by Git. Example files contain documented development/test placeholders only. Actual local credentials must never be copied into this report or other tracked files.

---

## 6. Secrets in Logs (Audit)

| Location | Risk | Status | Remediation |
|----------|------|--------|-------------|
| Application logs | Structlog JSON output | ✅ No secrets logged | — |
| Error responses | `problem_response()` with sanitized detail | ✅ No secrets exposed | — |
| Middleware logs | Correlation ID only | ✅ No secrets | — |
| Webhook logs | Payload may contain sensitive data | ⚠️ Review needed | Redact sensitive fields |
| Audit logs | Administrative actions only | ✅ No secrets | — |

---

## 7. Encryption Key Management

| Key Type | Current Status | Production Requirement |
|----------|---------------|------------------------|
| Data encryption key | Not configured | KMS or Secret Manager |
| Encryption at rest | PostgreSQL native encryption | Managed service |
| Object storage encryption | Not configured | S3 SSE-S3 or SSE-KMS |
| Backup encryption | Not configured | KMS |
| Transit encryption | TLS 1.2+ (enforced in production) | ✅ Config validation |

---

## 8. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Integrate Secret Manager | Replace all environment variable secrets with Secret Manager integration | High |
| P0 | Implement secret rotation | Automated rotation for database credentials, object storage keys, payment provider keys | High |
| P1 | Configure KMS for encryption keys | Data encryption at rest, backup encryption | Medium |
| P1 | Audit all secrets in code | Verify no real secrets committed to version control | Low |
| P2 | Add secret access auditing | Log who accesses which secrets and when | Medium |
| P2 | Implement secret versioning | Keep previous versions for rollback | Low |
| P3 | Add secret expiry notifications | Alert before secrets expire | Low |

---

## 9. Deliverables

1. ✅ **Secrets inventory** — All secret types, current storage, production storage
2. ✅ **Configuration validation audit** — All config validators documented
3. ✅ **Environment-specific secrets matrix** — Development/testing/staging/production mapping
4. ✅ **Target architecture** — Secret Manager integration diagram
5. ✅ **Secret rotation policy** — Rotation frequency and method per secret type
6. ✅ **Secrets in code audit** — All current secrets identified with remediation status
7. ✅ **Secrets in logs audit** — No secrets logged; webhook payload review needed
8. ✅ **Encryption key management** — KMS requirements documented
9. ✅ **Remediation tasks** — 7 tasks with priority and effort estimates

**Assessment: InvoiceTruth's secrets management foundation is strong (environment variable validation, placeholder rejection, production credential rejection). Production readiness requires: Secret Manager integration, secret rotation, KMS for encryption keys, and verification that no real secrets are committed to version control.**
