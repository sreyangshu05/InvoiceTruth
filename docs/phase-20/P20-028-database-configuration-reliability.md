# P20-028 — Production Database Configuration & Reliability

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-028  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth uses PostgreSQL as its primary database with proper tenant isolation, Decimal-safe monetary fields, and Alembic migrations. However, production deployment requires managed PostgreSQL with Multi-AZ, automated backups, point-in-time recovery, connection pooling, and migration governance.

**Overall database production readiness: 5/10 — Schema well-designed; missing production configuration, HA, backup automation, and migration governance.**

---

## 2. Current Database Configuration

| Setting | Current Value | Production Requirement |
|---------|--------------|-----------------------|
| Database URL | `postgresql+psycopg://...` (env var) | Managed PostgreSQL with credentials from Secret Manager |
| Database pool size | 5 | Tune based on concurrency (10-50) |
| Database pool timeout | 30 seconds | Adjust based on peak load |
| Queue adapter | `postgres` | Managed queue adapter for production |
| Worker poll interval | 1 second | Increase to 5-10 seconds for production |
| Worker concurrency | 2 | Tune based on job types |
| Job max attempts | 3 | Appropriate for background jobs |
| Job visibility timeout | 60 seconds | Adjust based on job duration |

### 3.1 Database Configuration Validation

The `Settings` class enforces:
- `database_url` must start with `postgresql+` and contain `://`
- Production rejects `invoicetruth_dev_only` and `127.0.0.1`/`localhost`
- Session secret must be 32+ characters, no placeholders

---

## 3. Production Database Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     PRIMARY DATABASE                             │
│  Multi-AZ PostgreSQL                                               │
│  - Primary instance in AZ-1                                        │
│  - Standby replica in AZ-2                                         │
│  - Automated failover                                              │
│  - Automated daily backups                                         │
│  - Point-in-time recovery (PITR)                                   │
└────────────────────────────────────────────────────────────────────┘
                              │
          ┌───────────────────┴───────────────────┐
          │                                       │
┌─────────▼─────────┐                   ┌─────────▼─────────┐
│   READ REPLICA 1  │                   │   READ REPLICA 2  │
│   (AZ-2, read-only)   │                   │   (AZ-3, read-only)   │
└───────────────────┘                   └───────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     CONNECTION POOLING                                  │
│  PgBouncer (application connects through pooler)                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Backup Strategy

| Component | Frequency | Retention | Storage | Status |
|-----------|-----------|-----------|---------|--------|
| Automated daily backup | Daily | 7 days | Managed service | ❌ Not configured |
| Point-in-time recovery | Continuous | 35 days | WAL archiving | ❌ Not configured |
| Manual snapshot | Before migrations | 30 days | Manual | ❌ Not configured |
| Cross-region backup | Weekly | 30 days | Cross-region S3 | ❌ Not configured |
| Application data export | Monthly | 90 days | Application export | ❌ Not configured |

### 4.1 Backup Validation

| Test | Frequency | Status | Purpose |
|------|-----------|--------|---------|
| Automated backup verification | Daily | ❌ Not implemented | Verify backups complete |
| Restoration test | Monthly | ❌ Not implemented | Verify restore works |
| PITR test | Quarterly | ❌ Not implemented | Verify point-in-time recovery |
| Cross-region restore | Semi-annually | ❌ Not implemented | Verify DR capability |

---

## 5. High Availability Configuration

| Component | Configuration | Status | Production Requirement |
|-----------|--------------|--------|-----------------------|
| Primary database | Single instance | ❌ Not provisioned | Multi-AZ required |
| Read replicas | Not configured | ❌ Not implemented | Required for read scaling |
| Automatic failover | Not configured | ❌ Not implemented | Required for HA |
| Connection pooling | PgBouncer (not implemented) | ❌ Not implemented | Required for production |
| Database encryption at rest | Not configured | ❌ Not implemented | Required for production |
| Database encryption in transit | SSL/TLS | ✅ Implemented in config | Required |

### 5.1 RPO/RTO Targets

| Metric | Target | Status |
|--------|--------|--------|
| Recovery Point Objective (RPO) | < 1 hour | ❌ Not defined |
| Recovery Time Objective (RTO) | < 4 hours | ❌ Not defined |
| Backup frequency | Daily | ❌ Not configured |
| PITR window | 35 days | ❌ Not configured |

---

## 6. Migration Strategy

| Migration Aspect | Current Status | Production Requirement |
|-----------------|---------------|-----------------------|
| Migration tool | Alembic 1.17.2 | ✅ Implemented |
| Migration testing | Not tested on production-like data | ❌ Required |
| Migration downtime | Unknown | ⚠️ Minimize downtime |
| Rollback procedure | Not documented | ❌ Required |
| Expand/contract pattern | Not documented | ❌ Required for zero-downtime |
| Migration approval | Manual review | ⚠️ Require PR review |

### 6.1 Migration Safety Rules

| Rule | Description | Status |
|------|-------------|--------|
| No destructive changes without approval | DROP TABLE, DROP COLUMN require review | ❌ Not enforced |
| Backward-compatible changes | Add columns before removing old ones | ❌ Not documented |
| Online migrations | Use `CONCURRENTLY` for index creation on large tables | ❌ Not documented |
| Migration testing | Test on staging with production-sized data | ❌ Not implemented |
| Rollback testing | Test rollback procedures | ❌ Not implemented |

---

## 7. Database Security

| Control | Implementation | Status | Production Gap |
|---------|---------------|--------|----------------|
| Encryption at rest | Not configured | ❌ Missing | Enable managed service encryption |
| Encryption in transit | SSL/TLS (psycopg) | ✅ Implemented | ✅ Present |
| Network isolation | VPC private subnet | ❌ Not provisioned | Required |
| IAM authentication | Not configured | ⚠️ Optional | Consider IAM auth |
| Row-Level Security | Schema defined, not enabled | ⚠️ Not enabled | Enable `FORCE ROW LEVEL SECURITY` |
| Column-level encryption | Not implemented | ❌ Missing | Consider for GSTIN/PAN |
| Audit logging | PostgreSQL audit extension | ❌ Not implemented | Consider pg_audit |

---

## 8. Performance & Scaling

| Metric | Current Value | Production Target |
|--------|--------------|-------------------|
| Connections | 5 (pool size) | Tune based on concurrency (10-50) |
| Read replicas | 0 | 2-4 for read-heavy workloads |
| Storage | Not provisioned | Based on data growth projections |
| IOPS | Not provisioned | Based on workload requirements |
| Backup retention | Not configured | 7 days automated, 35 days PITR |

---

## 9. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Provision managed PostgreSQL | Multi-AZ, automated backups, PITR | High |
| P0 | Implement connection pooling | PgBouncer for API and workers | Medium |
| P0 | Configure automated backups | Daily backups with PITR | High |
| P1 | Configure read replicas | Offload read traffic from primary | High |
| P1 | Enable RLS | `FORCE ROW LEVEL SECURITY` on tenant tables | Low |
| P1 | Implement database encryption at rest | Managed service encryption | Medium |
| P2 | Implement connection pooling | PgBouncer for API and workers | Medium |
| P2 | Define migration governance | PR review, staging testing, rollback procedures | Medium |
| P3 | Implement table partitioning | Partition `usage_events` by date for large tables | High |
| P3 | Add database monitoring | Slow query log, connection metrics | Medium |

---

## 10. Deliverables

1. ✅ **Database configuration inventory** — Current settings and production requirements
2. ✅ **Production database architecture** — Multi-AZ primary, read replicas, connection pooling
3. ✅ **Backup strategy** — Automated backups, PITR, cross-region, restoration testing
4. ✅ **HA configuration** — Multi-AZ primary, automatic failover
5. ✅ **Migration strategy** — Expand/contract, backward-compatible, rollback procedures
6. ✅ **Database security** — Encryption, network isolation, RLS, audit logging
7. ✅ **Performance & scaling** — Connection pooling, read replicas, partitioning
8. ✅ **Remediation tasks** — 10 tasks with priority and effort estimates

**Assessment: InvoiceTruth's database schema is well-designed with proper tenant isolation and Decimal-safe monetary fields. Production readiness requires: managed PostgreSQL with Multi-AZ, automated backups with PITR, connection pooling, read replicas, RLS enablement, and migration governance.**
