# P20-024 — Production Infrastructure Architecture

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-024  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth's production infrastructure architecture is designed as a modular monolith deployed on containerized infrastructure. The architecture uses managed PostgreSQL for the primary database, object storage for documents/evidence, a PostgreSQL job queue for background processing, and managed OIDC for authentication. No cloud provider has been selected yet (D-01/D-02 pending).

**Overall infrastructure readiness: 4/10 — Architecture designed; no production infrastructure provisioned.**

---

## 2. Production Infrastructure Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         EXTERNAL DEPENDENCIES                            │
│  PostgreSQL (Multi-AZ)  │  Object Storage (S3)  │  Email Provider         │
│  Payment Providers      │  OIDC Identity Provider  │  OCR Cloud Provider   │
│  Email Provider         │  Monitoring/Alerting     │  Secret Manager       │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     EDGE LAYER                                           │
│  DNS (Route 4/Cloudflare)  │  TLS Certificates  │  WAF (optional)        │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     LOAD BALANCER LAYER                                  │
│  Application Load Balancer (HTTPS termination, TLS 1.2+)                  │
│  Health checks, SSL termination, request routing                          │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     API LAYER (Stateless)                                │
│  Auto-scaling group: FastAPI containers (python:3.14-slim)               │
│  Multiple AZs for high availability                                       │
│  Health checks: /api/v1/health                                            │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     WORKER LAYER (Async)                                 │
│  Auto-scaling group: Worker containers                                    │
│  PostgreSQL job queue with SKIP LOCKED                                    │
│  Workers process OCR, notifications, dunning, renewals, usage            │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     DATA LAYER                                           │
│  PostgreSQL Primary (Multi-AZ, PITR)                                     │
│  PostgreSQL Read Replicas (for read-heavy workloads)                     │
│  Object Storage (S3, versioned, encrypted)                               │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     SECRETS & CONFIGURATION                              │
│  Secret Manager (AWS Secrets Manager/Azure Key Vault/GCP Secret Manager)│
│  KMS (encryption keys)                                                   │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     OBSERVABILITY                                        │
│  Prometheus + Grafana (metrics)                                            │
│  ELK/Loki (logs)                                                           │
│  OpenTelemetry (traces)                                                    │
│  Alerting (PagerDuty/Slack)                                                │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Infrastructure Components by Layer

### 2.1 Edge Layer

| Component | Technology | Purpose | Production Requirement |
|-----------|-----------|---------|---------------------|
| DNS | Route 53/Cloudflare | Domain resolution | Required |
| TLS Certificates | ACME/Let's Encrypt | HTTPS termination | Required |
| WAF | Cloudflare/AWS WAF | DDoS protection, SQL injection | Recommended |

### 2.2 API Layer

| Component | Technology | Purpose | Production Requirement |
|-----------|-----------|---------|---------------------|
| Compute | ECS/Fargate/Cloud Run/EC2 | Stateless API containers | Required |
| Load Balancer | ALB/NLB | HTTPS termination, health checks | Required |
| Auto Scaling | CPU/memory/queue depth based | Scale based on demand | Required |
| Container Image | python:3.14-slim-bookworm | Consistent runtime | Required |

### 2.3 Worker Layer

| Component | Technology | Purpose | Production Requirement |
|-----------|-----------|---------|---------------------|
| Compute | ECS/Fargate/EC2 | Background job workers | Required |
| Job Queue | PostgreSQL SKIP LOCKED | Durable job storage | ✅ Implemented |
| Worker Concurrency | Configurable | Based on job types | Required |
| Graceful Shutdown | Complete in-progress jobs | Required for deployments |

### 2.4 Data Layer

| Component | Technology | Purpose | Production Requirement |
|-----------|-----------|---------|---------------------|
| Primary Database | Managed PostgreSQL (Multi-AZ) | ACID transactions, tenant isolation | Required |
| Read Replicas | PostgreSQL read replicas | Offload read traffic | Recommended |
| Object Storage | S3 (versioned, encrypted) | Documents, invoices, evidence | Required |
| Backup | Automated daily + PITR | Disaster recovery | Required |

### 2.5 Secrets & Configuration

| Component | Technology | Purpose | Production Requirement |
|-----------|-----------|---------|---------------------|
| Secret Manager | AWS Secrets Manager/Azure Key Vault/GCP Secret Manager | Database credentials, API keys, session secret | Required |
| KMS | Cloud KMS | Encryption keys | Required |
| Configuration | Environment variables | Application configuration | Required |

### 2.6 Observability

| Component | Technology | Purpose | Production Requirement |
|-----------|-----------|---------|---------------------|
| Metrics | Prometheus + Grafana | API latency, error rates, queue depth | Required |
| Logging | ELK/Loki | Centralized log aggregation | Required |
| Tracing | OpenTelemetry | Distributed tracing | Recommended |
| Alerting | PagerDuty/Slack | Incident notification | Required |

---

## 3. Environment-Specific Infrastructure

| Component | Development | Staging | Production |
|-----------|-------------|---------|------------|
| API instances | 1-2 local/dev | 2-3 staging | 4-8 production |
| Worker processes | 1-2 | 2-4 | 4-8 |
| Database | Local PostgreSQL | Staging instance | Multi-AZ production |
| Object storage | Local MinIO | Staging bucket | Production bucket |
| Secrets | `.env` file | Secret Manager | Secret Manager |
| OIDC provider | Local Keycloak | Staging IdP | Production IdP |
| Monitoring | Disabled | Basic | Full (metrics, logs, traces, alerts) |
| Backups | None | Daily automated | Daily + PITR |

---

## 4. Network Architecture

| Component | Configuration | Production Requirement |
|-----------|--------------|-----------------------|
| VPC | Private subnets for DB, public for API | Required |
| Subnets | Public (API), Private (DB, workers) | Required |
| Security Groups | Least privilege access | Required |
| NACLs | Additional network layer security | Recommended |
| NAT Gateway | Outbound internet from private subnets | Required |
| VPN/Direct Connect | Administrative access | Optional |

### 4.1 Network Security Rules

| Direction | Source | Destination | Port | Protocol | Purpose |
|-----------|--------|-------------|------|----------|---------|
| Inbound | Internet (0.0.0.0/0) | ALB | 443 | HTTPS | Customer access |
| Inbound | ALB | API instances | 8000 | HTTP | Internal traffic |
| Inbound | API instances | Workers | 8000 | HTTP | Internal communication |
| Inbound | API/Workers | PostgreSQL | 5432 | TCP | Database access |
| Inbound | API/Workers | S3 | 443 | HTTPS | Object storage |
| Outbound | API/Workers | Payment providers | 443 | HTTPS | Payment processing |
| Outbound | API/Workers | OIDC provider | 443 | HTTPS | Authentication |
| Outbound | API/Workers | Secret Manager | 443 | HTTPS | Secret retrieval |

---

## 4. Disaster Recovery Architecture

| Component | Primary Region | DR Region | Replication |
|-----------|---------------|-----------|-------------|
| Database | Primary region | DR region | Cross-region replication |
| Object Storage | Primary bucket | DR bucket | Cross-region replication |
| API Workers | Primary region | DR region | Auto-scaling in both |
| Secrets | Primary Secret Manager | DR Secret Manager | Cross-region replication |

**RPO Target:** < 1 hour (PITR enables point-in-time recovery)
**RTO Target:** < 4 hours (failover to DR region)

---

## 5. Infrastructure as Code Readiness

| Component | Current Status | Production Requirement |
|-----------|---------------|------------------------|
| Infrastructure as Code | Not implemented | Terraform/OpenTofu/Pulumi required |
| State Management | Not implemented | Remote state with locking |
| Environment Separation | Not implemented | Separate state per environment |
| Secret Management in IaC | Not implemented | Reference Secret Manager, no secrets in code |
| Change Management | Not implemented | PR review, automated testing |

---

## 6. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Select cloud provider | AWS/Azure/GCP based on D-01/D-02 | High |
| P0 | Provision production infrastructure | VPC, subnets, security groups, load balancer | High |
| P0 | Provision managed PostgreSQL | Multi-AZ, PITR, automated backups | High |
| P0 | Provision object storage | S3 bucket with versioning, encryption | Medium |
| P1 | Implement IaC | Terraform/OpenTofu for all infrastructure | High |
| P1 | Configure Secret Manager | Database credentials, API keys, session secret | High |
| P1 | Implement CDN | CloudFront/Cloudflare for static assets | Medium |
| P2 | Implement DR region | Cross-region replication for database and storage | High |
| P2 | Implement monitoring | Prometheus + Grafana, alerting | High |
| P3 | Implement WAF | Cloudflare/AWS WAF for DDoS protection | Medium |

---

## 7. Deliverables

1. ✅ **Production infrastructure architecture** — Layered diagram with all components
2. ✅ **Infrastructure components by layer** — Edge, API, Worker, Data, Secrets, Observability
3. ✅ **Environment-specific infrastructure** — Development/staging/production mapping
4. ✅ **Network architecture** — VPC, subnets, security groups, NACLs, NAT Gateway
5. ✅ **Disaster recovery architecture** — RPO/RTO targets, cross-region replication
6. ✅ **Infrastructure as Code readiness** — Terraform/OpenTofu requirements
7. ✅ **Remediation tasks** — 10 tasks with priority and effort estimates

**Assessment: InvoiceTruth's infrastructure architecture is well-designed (modular monolith, containerized, managed database, object storage, secret manager). Production readiness requires: cloud provider selection, infrastructure provisioning, IaC implementation, Secret Manager integration, monitoring, and disaster recovery setup.**
