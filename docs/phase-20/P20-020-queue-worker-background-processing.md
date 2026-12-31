# P20-020 — Queue, Worker & Background Processing Optimization

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-020  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth uses a PostgreSQL-based job queue for background processing with SKIP LOCKED for concurrent worker access. The architecture supports asynchronous OCR processing, notification delivery, dunning processing, subscription renewals, and usage aggregation. However, no production queue monitoring, worker autoscaling, or backpressure handling has been implemented.

**Overall queue/worker posture: 6/10 — PostgreSQL job queue implemented; missing monitoring, autoscaling, and backpressure handling.**

---

## 2. Current Queue Architecture

| Component | Implementation | Status | Details |
|-----------|---------------|--------|---------|
| Queue adapter | PostgreSQL SKIP LOCKED | ✅ Implemented | `INVOICETRUTH_QUEUE_ADAPTER=postgres` |
| Job storage | PostgreSQL tables | ✅ Implemented | Job state persisted in database |
| Worker concurrency | 2 (configurable) | ✅ Implemented | `INVOICETRUTH_WORKER_CONCURRENCY` |
| Poll interval | 1 second (configurable) | ✅ Implemented | `INVOICETRUTH_WORKER_POLL_INTERVAL_SECONDS` |
| Max job attempts | 3 (configurable) | ✅ Implemented | `INVOICETRUTH_JOB_MAX_ATTEMPTS` |
| Visibility timeout | 60 seconds (configurable) | ✅ Implemented | `INVOICETRUTH_JOB_VISIBILITY_TIMEOUT_SECONDS` |
| Job handlers | Registered per job type | ✅ Implemented | `register_truthocr_handlers()` |
| Worker entry point | `invoicetruth.workers.document.__main__:main` | ✅ Implemented | CLI worker |

---

## 3. Background Job Types

| Job Type | Trigger | Expected Duration | Concurrency | Failure Handling |
|----------|---------|------------------|-------------|------------------|
| Document OCR processing | Document upload | 5-30s per document | Configurable | Retry + DLQ |
| Notification email | Notification creation | < 1s per email | Configurable | Retry + DLQ |
| Usage aggregation | Scheduled (periodic) | < 1s per metric | Sequential per org | Retry + idempotency |
| Dunning processing | Scheduled (daily) | < 1s per subscription | Configurable concurrency | Retry + escalation |
| Subscription renewal | Scheduled (period end) | < 2s per subscription | Configurable concurrency | Retry + webhook confirmation |
| MRR snapshot | Scheduled (daily) | < 10s per day | Daily job | Retry + idempotency |

---

## 4. Job Processing Flow

```
1. Job created in database (status: pending)
2. Worker polls queue (SKIP LOCKED to claim job)
3. Job status updated to: processing
4. Job handler executes
5. On success: Job status = completed
6. On failure: Job status = failed, increment attempt count
7. If attempts < max: Reschedule with visibility timeout
8. If attempts >= max: Move to dead-letter queue
```

---

## 5. Concurrency Model

| Component | Configuration | Production Consideration |
|-----------|--------------|-------------------------|
| Worker concurrency | 2 (configurable) | Tune based on job types and CPU |
| Poll interval | 1 second | Increase for production to reduce DB load |
| Visibility timeout | 60 seconds | Adjust based on job duration |
| Max attempts | 3 | Increase for transient failures |
| SKIP LOCKED | Enabled | Prevents duplicate processing |

---

## 6. Performance Bottlenecks & Risks

| Bottleneck | Severity | Description | Mitigation |
|------------|----------|-------------|------------|
| Month-end billing volume | High | All subscriptions renew simultaneously | Staggered renewal scheduling, queue prioritization |
| OCR processing volume | High | Large document uploads can overwhelm workers | Worker autoscaling, queue prioritization |
| Notification bursts | High | Marketing or system notifications can flood queue | Queue prioritization, rate limiting |
| Database connection exhaustion | Medium | Workers competing with API for connections | Separate connection pools, tune pool size |
| Poll interval too aggressive | Low | 1-second polling can cause DB load | Increase to 5-10 seconds in production |
| Long-running jobs | Medium | Jobs exceeding visibility timeout can be reprocessed | Adjust visibility timeout based on job duration |

---

## 7. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Implement queue monitoring | Track queue depth, job latency, failure rate | High |
| P0 | Implement worker autoscaling | Scale workers based on queue depth | Medium |
| P1 | Add backpressure handling | Reject new jobs when queue is full | Medium |
| P1 | Implement graceful shutdown | Complete in-progress jobs before shutdown | Medium |
| P2 | Add dead-letter queue monitoring | Alert on DLQ growth | Low |
| P2 | Tune poll interval and visibility timeout | Optimize for production workload | Low |
| P3 | Separate connection pools | API workers vs. background workers | Medium |
| P3 | Implement job priority | High-priority jobs processed first | Medium |

---

## 8. Deliverables

1. ✅ **Queue architecture inventory** — All components with implementation status
2. ✅ **Background job types** — Job types, triggers, durations, concurrency, failure handling
3. ✅ **Job processing flow** — End-to-end job lifecycle
4. ✅ **Concurrency model** — Configuration settings and production considerations
5. ✅ **Performance bottlenecks & risks** — 6 bottlenecks with severity and mitigation
6. ✅ **Remediation tasks** — 8 tasks with priority and effort estimates

**Assessment: InvoiceTruth's PostgreSQL job queue is well-designed with SKIP LOCKED for concurrent access, configurable concurrency, and retry logic. Production readiness requires: queue monitoring, worker autoscaling, backpressure handling, graceful shutdown, and connection pool separation.**
