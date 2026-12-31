# P20-003 — Production Deployment Strategy & Environment Architecture

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-003  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Environment Overview

InvoiceTruth supports four deployment environments plus optional preview environments. Each environment is fully isolated with its own database, object storage bucket, secrets, and network access.

| Environment | Purpose | Data | Secrets | Network Access |
|-------------|---------|------|---------|----------------|
| **Development** | Local developer workstation | Synthetic test data | `.env` file (committed placeholder values) | localhost only |
| **Testing** | CI pipeline, automated tests | Ephemeral test database | `.env.test.example` (committed placeholder values) | CI runner only |
| **Staging** | Pre-production validation, launch rehearsal | Sanitized synthetic data | Secret Manager (staging scope) | VPN/internal only |
| **Production** | Live customer traffic | Real customer data | Secret Manager (production scope) | Public internet (HTTPS only) |
| **Preview** (optional) | Per-PR review environments | Ephemeral test data | Secret Manager (preview scope) | Internal only |

---

## 2. Environment-Specific Configuration

### 2.1 Development Environment

| Setting | Value | Source |
|---------|-------|--------|
| `INVOICETRUTH_ENVIRONMENT` | `development` | `.env` |
| Database | PostgreSQL (Docker Compose) | `docker-compose.yaml` |
| Object Storage | MinIO (Docker Compose) | `docker-compose.yaml` |
| Queue | PostgreSQL SKIP LOCKED | In-app |
| OIDC | Local Keycloak | `scripts/start-local-keycloak.ps1` |
| OCR | Local Tesseract | Disabled by default |
| Malware Scanner | Local ClamAV | Disabled by default |
| Session Cookie | `secure=false`, `samesite=lax` | Config |
| Docs | Enabled (`/api/docs`) | Config |
| Secrets | `.env` file (placeholders) | Committed (development only) |

### 2.2 Testing Environment

| Setting | Value | Source |
|---------|-------|--------|
| `INVOICETRUTH_ENVIRONMENT` | `test` | `.env.test.example` |
| Database | PostgreSQL (CI service container) | `.github/workflows/ci.yml` |
| Object Storage | MinIO (CI service) | CI pipeline |
| Queue | PostgreSQL SKIP LOCKED | In-app |
| OIDC | Disabled | Empty issuer |
| OCR | Disabled | Empty provider |
| Malware Scanner | Disabled | Empty executable |
| Session Cookie | `secure=false` | Config |
| Docs | Disabled | Config |
| Secrets | `.env.test.example` (placeholders) | Committed (test only) |

### 2.3 Staging Environment

| Setting | Value | Source |
|---------|-------|--------|
| `INVOICETRUTH_ENVIRONMENT` | `staging` | Secret Manager |
| Database | Managed PostgreSQL (staging instance) | Secret Manager |
| Object Storage | S3 bucket `invoicetruth-staging` | Secret Manager |
| Queue | Managed queue adapter (TBD) | Secret Manager |
| OIDC | Approved provider (HTTPS) | Secret Manager |
| OCR | Approved cloud provider | Secret Manager |
| Malware Scanner | Managed service | Secret Manager |
| Session Cookie | `secure=true`, `samesite=lax` | Config |
| Docs | Disabled | Config |
| Secrets | Secret Manager (staging scope) | Not committed |

### 2.4 Production Environment

| Setting | Value | Source |
|---------|-------|--------|
| `INVOICETRUTH_ENVIRONMENT` | `production` | Secret Manager |
| Database | Managed PostgreSQL (multi-AZ) | Secret Manager |
| Object Storage | S3 bucket `invoicetruth-prod` | Secret Manager |
| Queue | Managed queue adapter | Secret Manager |
| OIDC | Approved provider (HTTPS, MFA required) | Secret Manager |
| OCR | Approved cloud provider | Secret Manager |
| Malware Scanner | Managed service | Secret Manager |
| Session Cookie | `secure=true`, `samesite=strict` | Config |
| Docs | Disabled | Config |
| Secrets | Secret Manager (production scope) | Not committed |

### 2.5 Production Configuration Validation (Existing Code)

The `Settings` class enforces production constraints via `model_validator`:

| Validation | Production Requirement |
|------------|----------------------|
| Database URL | Must not use `invoicetruth_dev_only` or `127.0.0.1`/`localhost` |
| Object Storage Secret | Must not use `invoicetruth_dev_only` |
| API Public Base URL | Must use HTTPS |
| Web Origin | Must use HTTPS |
| OIDC Provider | Must be configured (issuer, client ID, client secret) |
| OIDC Issuer | Must use HTTPS |
| OIDC Redirect URI | Must use HTTPS |
| OIDC MFA AMR | Must be configured |
| OIDC Recovery/MFA URLs | Must use HTTPS in production |
| Filesystem Object Storage | Rejected in production (must use S3/minio) |
| Tesseract OCR | Rejected in production (cloud provider only) |

---

## 3. Infrastructure Architecture by Environment

### 3.1 Development (Docker Compose)

```
┌─────────────────┐      ┌─────────────────┐
│   Developer     │──────│   localhost:8000│
│   Workstation   │      │   FastAPI API   │
└─────────────────┘      └─────────────────┘
                              │
                    ┌─────────┴─────────┐
                    │                   │
            ┌───────▼───────┐  ┌──────▼──────┐
            │  PostgreSQL   │  │    MinIO    │
            │  (port 5432)  │  │ (port 9000) │
            └───────┬───────┘  └──────┬──────┘
                    │                 │
            ┌───────▼───────┐  ┌──────▼──────┐
            │  Keycloak     │  │   ClamAV    │
            │  (OIDC)       │  │  (Malware)  │
            └───────────────┘  └─────────────┘
```

**Deploy**: `docker-compose up`  
**Secrets**: `.env` file (development only, never committed with real values)

### 3.2 Testing (CI Pipeline)

```
GitHub Actions
├── Web Job: lint → typecheck → format:check → test → build → npm audit
└── API Job:
    ├─ PostgreSQL service container (port 5432)
    ├─ ruff check → ruff format → alembic upgrade head → pytest → pip-audit
    └─ OpenAPI export → git diff --exit-code (contract drift detection)
```

**Deploy**: Ephemeral, destroyed after each run  
**Secrets**: GitHub Actions encrypted secrets (none currently configured)

### 3.3 Staging (To Be Implemented)

```
┌──────────────┐      ┌──────────────────┐
│   Reviewers  │──────│  API (staging)   │
│   (VPN only) │      │  (port 8000)     │
└──────────────┘      └────────┬─────────┘
                               │
                    ┌──────────┴──────────┐
                    │                     │
         ┌──────────▼──────────┐  ┌──────▼──────────┐
         │  PostgreSQL (staging)│  │  S3 (staging)   │
         │   (multi-AZ)         │  │   (versioned)   │
         └──────────┬──────────┘  └──────┬──────────┘
                    │                     │
         ┌──────────▼──────────┐  ┌──────▼──────────┐
         │   OIDC Provider     │  │  Secret Manager   │
         │   (approved, HTTPS) │  │   (staging scope) │
         └─────────────────────┘  └───────────────────┘
```

**Deploy**: CI/CD promotion from main branch  
**Secrets**: Secret Manager (staging scope)

### 3.4 Production (To Be Implemented)

```
┌──────────────┐      ┌──────────────────┐
│   Customers  │──────│  Load Balancer   │
│   (Internet) │      │  (HTTPS, TLS)    │
└──────────────┘      └────────┬─────────┘
                               │
                    ┌──────────┴──────────┐
                    │                     │
         ┌──────────▼──────────┐  ┌──────▼──────────┐
         │   API (prod, AZ-1)  │  │  API (prod, AZ-2) │
         │   (port 8000)       │  │   (port 8000)     │
         └──────────┬──────────┘  └──────┬──────────┘
                    │                     │
         ┌──────────┴──────────┐  ┌──────┴──────────┐
         │                     │                     │
  ┌──────▼────────┐   ┌──────▼──────┐   ┌─────▼──────┐
  │  PostgreSQL   │   │    S3       │   │ Secret     │
  │  (multi-AZ)   │   │  (versioned)  │   │ Manager    │
  │  (primary+replica)│  │  (encrypted)│   │ (prod scope)│
  └──────┬────────┘   └──────┬──────┘   └─────┬──────┘
         │                   │                 │
  ┌──────▼────────┐   ┌──────▼──────┐   ┌─────▼──────┐
  │  Cloud OCR    │   │  Email      │   │  Payment   │
  │  Provider     │   │  Provider   │   │  Providers │
  │  (HTTPS)      │   │  (HTTPS)    │   │  (HTTPS)   │
  └───────────────┘   └─────────────┘   └────────────┘
```

**Deploy**: CI/CD promotion with approval gates  
**Secrets**: Secret Manager (production scope), never in code  
**Network**: Public HTTPS only, no direct database access from internet

---

## 4. Secrets Management by Environment

| Secret Type | Development | Testing | Staging | Production |
|-------------|-------------|---------|---------|------------|
| Database credentials | `.env` (placeholder) | `.env.test` (placeholder) | Secret Manager | Secret Manager |
| Object storage keys | `.env` (placeholder) | `.env.test` (placeholder) | Secret Manager | Secret Manager |
| Session secret | `.env` (placeholder) | `.env.test` (placeholder) | Secret Manager | Secret Manager |
| OIDC client secret | `.env` (local Keycloak) | Not configured | Secret Manager | Secret Manager |
| Payment provider keys | Not configured | Not configured | Secret Manager | Secret Manager |
| Webhook secrets | Not configured | Not configured | Secret Manager | Secret Manager |
| Encryption keys | Not configured | Not configured | Secret Manager | Secret Manager |

**Rule**: Production secrets must never be committed to version control. The `.env` and `.env.test.example` files contain only placeholder values that fail production validation.

---

## 5. Network Access Controls

| Environment | Inbound | Outbound | Database Access |
|-------------|---------|----------|-----------------|
| Development | localhost only | Any | Direct (5432) |
| Testing | CI runner only | Any (CI network) | Direct (service container) |
| Staging | VPN/internal only | Approved endpoints only | VPC private subnet |
| Production | Public HTTPS (443) | Approved endpoints only | VPC private subnet, no public access |
| Preview | Internal only | Approved endpoints only | VPC private subnet |

---

## 6. Logging & Monitoring by Environment

| Component | Development | Testing | Staging | Production |
|-----------|-------------|---------|---------|------------|
| Application Logging | structlog (console) | structlog (console) | structlog (JSON) | structlog (JSON) |
| Log Level | INFO | WARNING | INFO | INFO |
| Log Destination | stdout | stdout | Centralized (TBD) | Centralized (TBD) |
| Metrics (Prometheus) | Disabled | Disabled | Disabled | Enabled (TBD) |
| Health Checks | Basic | Basic | Deep | Deep |
| Tracing | Disabled | Disabled | Disabled | Enabled (TBD) |

---

## 7. Backup Requirements by Environment

| Component | Development | Testing | Staging | Production |
|-----------|-------------|---------|---------|------------|
| Database | None (ephemeral) | None (ephemeral) | Daily automated | Daily automated + PITR |
| Object Storage | None | None | Weekly automated | Daily automated + versioning |
| Secrets | N/A | N/A | Secret Manager rotation | Secret Manager rotation |
| Restoration Test | None | None | Quarterly | Monthly |

---

## 8. Deployment Permissions

| Role | Development | Testing | Staging | Production |
|------|-------------|---------|---------|------------|
| Developer | Can deploy | Cannot deploy | Cannot deploy | Cannot deploy |
| CI Pipeline | N/A | Can deploy | Can promote | Cannot promote |
| Release Manager | N/A | N/A | Can promote | Can approve |
| Production Operator | N/A | N/A | N/A | Can deploy |

---

## 9. Environment Isolation Rules

1. **No shared resources**: Each environment has its own database, object storage bucket, and secrets scope.
2. **No production data in lower environments**: Staging and testing must use sanitized synthetic data only.
3. **No localhost references in production**: Configuration validator rejects `127.0.0.1`, `localhost`, and `invoicetruth_dev_only` in production.
4. **No filesystem object storage in production**: Production must use S3/minio, not local filesystem.
5. **No Tesseract OCR in production**: Production must use an approved cloud OCR provider.
6. **No HTTP in production**: API public base URL, web origin, OIDC issuer, and redirect URIs must all use HTTPS.
7. **OIDC MFA required in production**: Required AMR values must be configured.

---

## 10. Deliverables

1. ✅ **Environment definitions** — Development, Testing, Staging, Production, Preview with infrastructure, database, storage, secrets, network access
2. ✅ **Configuration mapping** — All `INVOICETRUTH_*` settings mapped per environment
3. ✅ **Secrets management matrix** — Where each secret type lives per environment
4. ✅ **Network access controls** — Inbound/outbound rules per environment
5. ✅ **Logging & monitoring** — Per-environment observability configuration
6. ✅ **Backup requirements** — Per-component backup frequency and retention
7. ✅ **Deployment permissions** — Role-based deployment authority per environment
8. ✅ **Environment isolation rules** — Hard rules preventing cross-environment contamination
9. ✅ **Production configuration validation** — Documented existing code-level enforcement

**Assessment: Environment architecture is well-defined in configuration code, but staging and production infrastructure (IaC, Kubernetes, Terraform, Secret Manager integration) does not yet exist. These are addressed in P20-024 through P20-030.**
