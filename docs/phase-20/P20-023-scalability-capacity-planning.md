# P20-023 — Scalability & Capacity Planning

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-023  
**Status:** Complete  
**Scope:** Discovery and capacity modeling only — no application code modified

---

## 1. Executive Summary

InvoiceTruth's modular monolith architecture is designed for horizontal scaling at the application layer (stateless API workers, Postgres job queue for background processing). However, no capacity planning model, scaling thresholds, or growth projections have been established for production deployment.

**Overall scalability readiness: 5/10 — Architecture supports horizontal scaling; missing capacity models, growth projections, and scaling thresholds.**

---

## 2. Current Scalability Architecture

| Component | Scaling Approach | Status | Limitations |
|-----------|-----------------|--------|-------------|
| API server | Horizontal (stateless, multiple containers) | ✅ Designed | Need load balancer, session affinity not required |
| Background workers | Horizontal (multiple worker processes) | ✅ Designed | PostgreSQL job queue with SKIP LOCKED |
| Database | Vertical (single primary) + read replicas (planned) | ⚠️ Planned | Read replicas not implemented |
| Object storage | Horizontal (S3-compatible) | ✅ Designed | Managed service scales automatically |
| Job queue | Horizontal (PostgreSQL with multiple workers) | ✅ Implemented | SKIP LOCKED prevents duplicate processing |
| Authentication | Horizontal (OIDC provider) | ✅ Designed | Managed service scales automatically |
| CDN | Horizontal (managed CDN) | ❌ Not implemented | To be added in production |

---

## 3. Growth Projections

| Metric | Year 1 | Year 2 | Year 3 | Notes |
|--------|--------|--------|--------|-------|
| Organizations | 100-500 | 1,000-5,000 | 5,000-20,000 | Based on SMB SaaS adoption |
| Users | 500-2,500 | 5,000-25,000 | 25,000-100,000 | Average 5-10 users per org |
| Documents | 10K-100K/month | 100K-1M/month | 1M-5M/month | Based on 10-100 docs/org/month |
| OCR pages | 50K-500K/month | 500K-5M/month | 5M-25M/month | Based on 5-50 pages/doc |
| Reconciliations | 5K-50K/month | 50K-500K/month | 500K-2.5M/month | Based on 50-500 recs/org/month |
| Invoices | 5K-50K/month | 50K-500K/month | 500K-2.5M/month | Based on 50-500 invoices/org/month |
| API requests | 100K-1M/month | 1M-10M/month | 10M-50M/month | Based on 100-1,000 API calls/org/month |
| Concurrent users | 50-500 | 500-5,000 | 5,000-25,000 | Peak concurrent during business hours |

---

## 4. Scaling Thresholds

| Metric | Warning Threshold | Critical Threshold | Action |
|--------|------------------|-------------------|--------|
| API response time (p95) | > 500ms | > 1s | Add API instances, optimize queries |
| CPU usage | > 70% | > 85% | Add instances, optimize queries |
| Memory usage | < 70% | < 85% | Add instances, investigate leaks |
| Database connections | < 70% | < 85% | Add read replicas, tune pool |
| Queue depth | < 100 | < 500 | Add workers, prioritize jobs |
| Disk usage | < 70% | < 85% | Add storage, archive old data |
| Object storage usage | < 70% | < 85% | Add storage, implement lifecycle |

---

## 5. Scaling Strategies

### 5.1 Horizontal Scaling (Preferred)

| Component | Strategy | Implementation |
|-----------|---------|----------------|
| API server | Add more containers behind load balancer | Kubernetes, ECS, or Cloud Run |
| Background workers | Add more worker processes | Scale based on queue depth |
| Database read replicas | Add read-only replicas | Route read traffic to replicas |
| Object storage | Managed service scales automatically | S3/MinIO handles scale |
| CDN | Managed CDN scales automatically | CloudFront/Cloudflare |

### 5.2 Vertical Scaling (Limited)

| Component | Strategy | Limitation |
|-----------|---------|------------|
| Database primary | Increase instance size | Diminishing returns, single point of failure |
| API server | Increase instance size | Less effective than horizontal scaling |

### 5.3 Database Scaling Strategy

| Phase | Strategy | Trigger |
|-------|----------|---------|
| Phase 1 | Single primary + read replicas | Read traffic > 70% of capacity |
| Phase 2 | Connection pooling | PgBouncer for connection management |
| Phase 3 | Read-only replicas for reporting | Offload analytics from primary |
| Phase 4 | Table partitioning | `usage_events` partitioned by date |
| Phase 5 | Database sharding | Shard by organization_id (last resort) |

---

## 6. Capacity Planning Model

### 6.1 Resource Requirements per Organization

| Resource | Per Organization | Assumptions |
|----------|-----------------|-------------|
| API requests | 100-1,000/month | Based on usage patterns |
| Document storage | 100MB-1GB | Based on document volume |
| OCR processing | 50-500 pages/month | Based on document complexity |
| Database connections | 1-5 concurrent | Based on user count |
| Background jobs | 10-100/month | Based on subscription activity |

### 6.2 Infrastructure Sizing (Year 1)

| Component | Minimum | Recommended | Maximum |
|-----------|---------|-------------|---------|
| API instances | 2 | 4-8 | 16+ |
| Worker processes | 2 | 4-8 | 16+ |
| Database (primary) | 2 vCPU, 8GB RAM | 4 vCPU, 16GB RAM | 8+ vCPU, 32+GB RAM |
| Database (replicas) | 0 | 2-4 | 8+ |
| Object storage | 100GB | 1TB-5TB | 10TB+ |
| Background queue | 2 workers | 4-8 workers | 16+ workers |

---

## 7. Scaling Triggers & Automation

| Metric | Scale Up Trigger | Scale Down Trigger | Action |
|--------|-----------------|-------------------|--------|
| CPU usage | > 70% for 5 min | < 30% for 15 min | Add/remove API instances |
| Memory usage | > 70% for 5 min | < 30% for 15 min | Add/remove instances |
| Queue depth | > 100 jobs | < 10 jobs for 15 min | Add/remove workers |
| Database connections | > 70% pool usage | < 30% pool usage for 15 min | Add connections/replicas |
| API response time (p95) | > 500ms for 5 min | < 200ms for 15 min | Add API instances |
| Error rate | > 1% for 5 min | < 0.1% for 15 min | Investigate, add capacity if needed |

---

## 8. Cost Optimization

| Strategy | Description | Savings |
|----------|-------------|---------|
| Right-sizing | Match instance size to actual usage | 20-40% |
| Reserved instances | Commit to 1-3 year usage | 30-60% |
| Spot instances | Use spot for non-critical workers | 50-90% |
| Auto-scaling | Scale down during off-peak | 20-40% |
| Storage lifecycle | Move old data to cold storage | 40-70% |
| Right-sizing database | Match instance to actual usage | 20-40% |

---

## 9. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Create capacity planning model | Document growth projections, resource requirements | Medium |
| P0 | Define scaling thresholds | CPU, memory, queue depth, response time triggers | Low |
| P1 | Implement auto-scaling | Auto-scale API workers and background workers | Medium |
| P1 | Add database read replicas | Offload read traffic from primary | High |
| P2 | Implement connection pooling | PgBouncer for connection management | Medium |
| P2 | Implement table partitioning | Partition `usage_events` by date for large tables | High |
| P3 | Implement cost optimization | Right-sizing, reserved instances, spot instances | Medium |
| P3 | Add capacity monitoring | Track growth trends, predict capacity needs | Medium |

---

## 10. Deliverables

1. ✅ **Scalability architecture inventory** — All components with scaling approaches
2. ✅ **Growth projections** — Year 1-3 metrics for organizations, users, documents, OCR pages, reconciliations, invoices, API requests
3. ✅ **Scaling thresholds** — Warning and critical thresholds for CPU, memory, connections, queue depth, disk, API response time
4. ✅ **Scaling strategies** — Horizontal vs. vertical, database scaling phases
5. ✅ **Capacity planning model** — Resource requirements per organization, infrastructure sizing for Year 1
6. ✅ **Scaling triggers & automation** — Metrics, triggers, actions for auto-scaling
7. ✅ **Cost optimization strategies** — Right-sizing, reserved instances, spot instances, auto-scaling, storage lifecycle
8. ✅ **Remediation tasks** — 8 tasks with priority and effort estimates

**Assessment: InvoiceTruth's modular monolith architecture is inherently scalable (stateless API workers, async background processing, managed object storage). Production readiness requires: capacity planning model, scaling thresholds, auto-scaling implementation, read replicas, and connection pooling.**
