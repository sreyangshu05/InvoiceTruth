# P20-012 — Data Encryption & Key Management

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-012  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth's encryption foundation is solid: TLS for data in transit, `Numeric(19,4)` decimal fields for financial data, and configurable object storage encryption. However, production deployment requires explicit encryption key management (KMS), object storage encryption, backup encryption, and clear documentation of what is encrypted by infrastructure vs. application.

**Overall encryption posture: 6/10 — TLS and decimal-safe fields implemented; key management and backup encryption not configured.**

---

## 2. Encryption at Rest

### 2.1 Database Encryption

| Component | Implementation | Status | Production Requirement |
|-----------|---------------|--------|----------------------|
| PostgreSQL data at rest | Managed service (AWS RDS/Azure SQL/GCP Cloud SQL) | ❌ Not configured | Enable managed service encryption |
| Database backups | Not configured | ❌ Not configured | Enable backup encryption |
| Application-layer encryption | Not implemented | ❌ Not implemented | Consider for sensitive fields (GSTIN, PAN) |

### 2.2 Object Storage Encryption

| Component | Implementation | Status | Production Requirement |
|-----------|---------------|--------|----------------------|
| Object storage at rest | S3 SSE-S3 or SSE-KMS | ❌ Not configured | Enable SSE-S3 or SSE-KMS |
| Object versioning | Not configured | ❌ Not configured | Enable for WORM |
| Object access logging | Not configured | ❌ Not configured | Enable for audit |

### 2.3 Backup Encryption

| Component | Implementation | Status | Production Requirement |
|-----------|---------------|--------|----------------------|
| Database backups | Not configured | ❌ Not configured | Enable KMS encryption |
| Object storage backups | Not configured | ❌ Not configured | Enable encryption |
| Configuration backups | Not configured | ❌ Not configured | Enable encryption |

---

## 3. Encryption in Transit

| Component | Implementation | Status | Production Requirement |
|-----------|---------------|--------|----------------------|
| API (HTTPS) | Config validates HTTPS in production | ✅ Implemented | TLS 1.2+ required |
| Object storage (HTTPS) | `object_storage_use_ssl` config | ✅ Implemented | Must be `true` in production |
| OIDC (HTTPS) | Config validates HTTPS in production | ✅ Implemented | Required |
| Webhook endpoints (HTTPS) | Config validates HTTPS in production | ✅ Implemented | Required |
| Database connections | SSL/TLS (psycopg) | ✅ Implemented | Required |
| Email (SMTP/SES) | STARTTLS/TLS | ✅ Implemented (adapter pattern) | Required |

### 3.1 Production TLS Validation

The `Settings` class enforces:
- `api_public_base_url` must use HTTPS in production
- `web_origin` must use HTTPS in production
- `oidc_issuer` must use HTTPS in production
- `oidc_redirect_uri` must use HTTPS in production
- `oidc_recovery_url` must use HTTPS in production (if set)
- `oidc_mfa_url` must use HTTPS in production (if set)

---

## 4. Encryption Key Management

### 4.1 Current State

| Key Type | Current Status | Production Requirement |
|----------|---------------|------------------------|
| Data encryption key | Not configured | KMS or Secret Manager |
| Object storage encryption key | Not configured | KMS key |
| Backup encryption key | Not configured | KMS key |
| Session signing key | `INVOICETRUTH_SESSION_SECRET` (env var) | Secret Manager |
| Webhook signing keys | `INVOICETRUTH_INTEGRATION_*_WEBHOOK_SECRET` (env var) | Secret Manager |
| Database encryption key | Managed service native | Cloud provider KMS |

### 4.2 Key Management Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Key Management Service (KMS)                  │
│  • Data encryption keys                                           │
│  • Object storage encryption keys                                 │
│  • Backup encryption keys                                         │
│  • Key rotation (automated, 365 days)                             │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ IAM role / service account
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Secret Manager                                │
│  • Database credentials                                           │
│  • Object storage access keys                                     │
│  • Session signing secret                                         │
│  • Webhook signing secrets                                        │
│  • OAuth client secrets                                           │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ Application reads at startup
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    InvoiceTruth Application                      │
│  • Encrypts/decrypts sensitive fields using KMS                  │
│  • Verifies webhook signatures using Secret Manager              │
│  • Signs sessions using Secret Manager                           │
└─────────────────────────────────────────────────────────────────┘
```

### 4.3 Key Rotation Policy

| Key Type | Rotation Frequency | Method | Automation |
|----------|-------------------|--------|------------|
| Data encryption key | Every 365 days | KMS automatic rotation | Automated |
| Object storage key | Every 365 days | KMS automatic rotation | Automated |
| Backup encryption key | Every 365 days | KMS automatic rotation | Automated |
| Session signing secret | Every 180 days | Secret Manager rotation | Manual |
| Webhook signing secrets | Every 180 days | Provider dashboard + Secret Manager | Semi-automated |
| OAuth client secrets | Every 180 days | IdP dashboard + Secret Manager | Semi-automated |

---

## 5. Field-Level Encryption Considerations

| Field | Current Protection | Production Consideration |
|-------|-------------------|------------------------|
| GSTIN | Config regex validation only | Consider application-layer encryption |
| PAN | Config field only | Consider application-layer encryption |
| Bank account details | Not stored (PayMatch responsibility) | N/A — PayMatch handles |
| Payment provider tokens | `provider_metadata` (JSONB) | Consider encryption at rest |
| Webhook secrets | Environment variable | Move to Secret Manager |
| Session secret | Environment variable | Move to Secret Manager |

**Assessment: GSTIN and PAN are sensitive tax identifiers. Consider application-layer encryption for these fields in production.**

---

## 6. Encryption Gaps

| Gap | Severity | Description |
|-----|----------|-------------|
| No KMS integration | High | No key management service for encryption keys |
| No backup encryption | High | Database and object storage backups unencrypted |
| No object storage encryption | High | Objects stored unencrypted |
| No application-layer encryption for GSTIN/PAN | Medium | Sensitive tax identifiers stored in plaintext |
| No key rotation policy | Medium | No defined rotation schedule |
| No HSM consideration | Low | May be required for high-assurance deployments |

---

## 7. Encryption Claims (What We Do NOT Claim)

| Claim | Status | Reason |
|-------|--------|--------|
| End-to-end encryption | ❌ Not claimed | InvoiceTruth processes documents and invoices; cannot be E2EE |
| Zero-knowledge encryption | ❌ Not claimed | InvoiceTruth needs access to process financial data |
| Client-side encryption | ❌ Not claimed | All processing happens server-side |
| Homomorphic encryption | ❌ Not claimed | Not implemented |
| Quantum-resistant encryption | ❌ Not claimed | Not implemented |

**Assessment: InvoiceTruth uses standard TLS for transit and managed service encryption for at rest. No end-to-end or zero-knowledge claims are made.**

---

## 8. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Integrate KMS for encryption keys | Data encryption, object storage encryption, backup encryption | High |
| P0 | Enable object storage encryption | SSE-S3 or SSE-KMS for all production buckets | Medium |
| P0 | Enable backup encryption | Database and object storage backup encryption | Medium |
| P1 | Implement application-layer encryption for GSTIN/PAN | Encrypt sensitive tax identifiers at rest | Medium |
| P1 | Define key rotation policy | Document rotation frequency and method per key type | Low |
| P2 | Add encryption key auditing | Log who accesses which keys and when | Medium |
| P3 | Consider HSM for high-assurance deployments | Evaluate if required for target market | Low |

---

## 9. Deliverables

1. ✅ **Encryption at rest inventory** — Database, object storage, backups
2. ✅ **Encryption in transit inventory** — API, object storage, OIDC, webhooks, database, email
3. ✅ **Production TLS validation** — All config validators documented
4. ✅ **Encryption key management architecture** — KMS + Secret Manager diagram
5. ✅ **Key rotation policy** — Rotation frequency and method per key type
6. ✅ **Field-level encryption considerations** — GSTIN, PAN, payment tokens identified
7. ✅ **Encryption claims** — What is NOT claimed (E2EE, zero-knowledge, client-side)
8. ✅ **Encryption gaps** — 6 gaps with severity
9. ✅ **Remediation tasks** — 7 tasks with priority and effort estimates

**Assessment: InvoiceTruth uses TLS for transit and relies on managed service encryption for at rest. Production requires: KMS integration, object storage encryption, backup encryption, and consideration of application-layer encryption for sensitive tax identifiers.**
