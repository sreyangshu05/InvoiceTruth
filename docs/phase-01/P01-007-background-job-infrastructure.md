# P01-007 — Background Job Infrastructure

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-007  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Background Job Assessment

InvoiceTruth already carries background job scaffolding:

#### Database Schema (`0001_foundation_jobs.py`)
Defines foundation jobs infrastructure with job scheduling tables.

#### Service layer (`backend/src/invoicetruth/jobs/`)
Job management service for background task execution.

---

## 2. Background Job Requirements

| ID | Requirement |
|----|-------------|
| J-01 | PostgreSQL-based job queue with `SKIP LOCKED` for concurrency |
| J-02 | Job states: pending, processing, completed, failed |
| J-03 | Retry with exponential backoff |
| J-04 | Dead letter queue for permanently failed jobs |
| J-05 | Worker concurrency controls |
| J-06 | Job visibility timeout |
| J-07 | Scheduled/delayed jobs support |
| J-08 | Job priority levels |
| J-09 | Idempotent job execution |
| J-10 | Job correlation IDs for tracing |

---

## 3. Job States & Transitions

| State | Description | Transition |
|-------|-------------|------------|
| `pending` | Job queued, not yet picked up | → `processing` |
| `processing` | Worker is executing the job | → `completed` or `failed` |
| `completed` | Job finished successfully | Terminal state |
| `failed` | Job execution failed | → `pending` (retry) or `dead_letter` |
| `dead_letter` | Job permanently failed after max retries | Terminal state |

---

## 4. Job Categories

| Category | Examples | Priority | Retry Policy |
|----------|----------|----------|--------------|
| Critical | Invoice generation, payment processing | High | Immediate retry, 5 attempts |
| Standard | Usage aggregation, email sending | Medium | Exponential backoff, 3 attempts |
| Low | Analytics snapshots, cleanup tasks | Low | Daily retry, 1 attempt |

---

## 5. Concurrency Model

| Mechanism | Description |
|-----------|-------------|
| `SKIP LOCKED` | Workers claim jobs without blocking each other |
| Visibility timeout | Job hidden from other workers during processing |
| Heartbeat | Workers update job heartbeat to prevent stale locks |
| Lease renewal | Long-running jobs renew lease before timeout |

---

## 6. Database Implementation Plan

### 6.1 Fix existing migrations (`0001` through `0007`)

1. Add missing foreign key constraints on job tables
2. Add indexes on job state, scheduled_at, priority
3. Add check constraints on job state enum

### 6.2 New tables needed

| Table | Purpose |
|-------|---------|
| `job_queue` | Pending and processing jobs |
| `job_history` | Completed and failed job records |
| `dead_letter_queue` | Permanently failed jobs |

### 6.3 Indexes / constraints

- Index on `(state, scheduled_at, priority)` for worker polling
- Index on `organization_id` for tenant-scoped job queries
- Unique constraint on idempotency key per job type

---

## 7. API Implementation Plan

### 7.1 Endpoint groups

- `GET /api/v1/jobs` — List jobs (admin only)
- `GET /api/v1/jobs/{id}` — Job detail
- `POST /api/v1/jobs/{id}/retry` — Retry failed job
- `GET /api/v1/jobs/stats` — Job queue statistics (admin only)

### 7.2 Worker pattern

```
1. Poll job_queue for pending jobs with SKIP LOCKED
2. Claim job by updating state to processing + worker_id
3. Execute job logic
4. Mark as completed or failed with error details
5. On failure, schedule retry with exponential backoff
```

---

## 8. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-004 | Blueprint, domain model, auth schema | Schema migrates cleanly; auth APIs registered |
| P01-005 | Organization & tenant management | Multi-tenant isolation verified |
| P01-006 | RBAC & authorization | All endpoints protected; default deny verified |
| **P01-007** | Background job infrastructure | Job queue operational; retry working |
| P01-008 to P01-010 | Audit logging, security hardening, testing | Security and testing complete |
| P01-011 to P01-018 | Integration contracts, testing | Contracts defined; tests passing |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Idempotent job execution — same job must not produce duplicate effects.
5. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Review job queue schema and worker implementation
2. Implement job claim pattern with SKIP LOCKED
3. Add retry logic with exponential backoff
4. Add dead letter queue for permanently failed jobs
5. Add integration tests for job processing and concurrency