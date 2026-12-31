# TruthOCR Retry, Idempotency & Processing Reliability

**Prompt:** P07-012 — OCR Retry, Idempotency & Processing Reliability  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the reliability implementation for TruthOCR processing. The system provides idempotency, retry logic with exponential backoff, error classification, timeout monitoring, cancellation support, and dead-letter handling.

---

## 2. Idempotency

### 2.1 Idempotency Keys

- **Scope**: Organization + Document + Operation
- **Client provides**: `Idempotency-Key` header on API requests
- **Server validates**: Key format (alphanumeric + `_` `-`, 8-128 chars)
- **Storage**: `OCRJob.idempotency_key` with unique constraint per org+document

### 2.2 IdempotencyManager

```python
manager = IdempotencyManager(session)
is_new, existing_job = manager.check_and_reserve(
    idempotency_key="client-key-123",
    organization_id=org_id,
    document_id=doc_id,
    operation="process",
)
```

- Returns `(True, None)` if key is new → proceed with processing
- Returns `(False, existing_job)` if duplicate → return existing job

---

## 3. Error Classification

Errors are classified into 5 categories:

| Classification | Retryable | Examples |
|----------------|-----------|----------|
| `RETRYABLE` | Yes | Network errors, timeouts, temporary failures |
| `RATE_LIMITED` | Yes (with delay) | Provider rate limits (429) |
| `TIMEOUT` | Yes | Request timeouts |
| `CONFIGURATION` | No | Invalid credentials, schema errors |
| `NON_RETRYABLE` | No | Auth errors, permission denied, unsupported format |

### 3.1 ErrorClassifier

```python
classification = ErrorClassifier.classify(exception)
is_retryable = ErrorClassifier.is_retryable(exception)
```

- Pattern-based matching on error class names and messages
- Provider errors use `.retryable` attribute
- Conservative default: unknown errors → `NON_RETRYABLE`

---

## 4. Retry Policies

### 4.1 RetryPolicy Configuration

```python
@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay_seconds: float = 2.0
    max_delay_seconds: float = 300.0
    exponential_base: float = 2.0
    jitter_factor: float = 0.1
    retry_strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    timeout_seconds: int = 300
```

### 4.2 Default Policies Per Stage

| Stage | Max Attempts | Base Delay | Max Delay |
|-------|--------------|------------|-----------|
| `preparing` | 2 | 1s | 5s |
| `ocr` | 3 | 5s | 60s |
| `classification` | 3 | 2s | 30s |
| `extraction` | 3 | 3s | 30s |
| `validation` | 2 | 1s | 10s |

### 4.3 Exponential Backoff with Jitter

```python
delay = base_delay * (exponential_base ** (attempt - 1))
delay = min(delay, max_delay)
jitter = delay * jitter_factor * (2 * random() - 1)  # ±10%
```

---

## 5. RetryExecutor

### 5.1 Synchronous Execution

```python
executor = RetryExecutor(session, retry_policy)

result = executor.execute_with_retry(
    operation=lambda: provider.extract_text(...),
    job_id=job_id,
    stage="ocr",
    provider="aws_textract",
    on_retry=lambda ctx: log_retry(ctx),
)
```

### 5.2 Asynchronous Execution

```python
result = await executor.execute_async_with_retry(
    operation=lambda: async_provider.extract_text(...),
    job_id=job_id,
    stage="ocr",
    provider="aws_textract",
)
```

### 5.3 RetryContext (passed to on_retry callback)

```python
@dataclass(frozen=True)
class RetryContext:
    job_id: UUID
    attempt_number: int
    stage: str
    provider: str
    error_class: str
    error_detail: str
    started_at: datetime
    retry_policy: RetryPolicy
    classification: ErrorClassification
```

---

## 6. Job Timeout Monitoring

### 6.1 JobTimeoutMonitor

Monitors stuck jobs using the existing job queue visibility timeout:

```python
monitor = JobTimeoutMonitor(session)
timed_out_job_ids = monitor.check_and_handle_timeouts()
```

**Behavior:**
- Finds jobs in non-terminal states older than `job_visibility_timeout_seconds` (default 60s)
- Marks running attempt as failed with `JobTimeout` error
- Transitions job to `failed` (triggers retry if attempts remain)
- Runs periodically via worker or scheduler

---

## 6. Processing Cancellation

### 6.1 CancellationManager

```python
manager = CancellationManager(session)
success = manager.cancel_job(
    job_id=job_id,
    organization_id=org_id,
    actor_user_id=user_id,
    correlation_id=corr_id,
    reason="user_cancelled",
)
```

**Cancels:**
- Running attempts → `cancelled` status
- Pending attempts → `cancelled` status
- Job → `cancelled` status (terminal)

**Preconditions:**
- Job must exist and belong to organization
- Job must not be in terminal state (`completed`, `failed`, `cancelled`, `dead_letter`)

---

## 7. Dead-Letter Handling

### 7.1 DeadLetterHandler

When a job exhausts all retry attempts:

```python
handler = DeadLetterHandler(session)

# Move to dead-letter
handler.move_to_dead_letter(
    job=job,
    error_class="ProviderTimeout",
    reason="Max retries (3) exhausted for OCR stage",
)

# Inspect dead-letter jobs
dead_jobs = handler.get_dead_letter_jobs(organization_id=org_id, limit=100)

# Retry a dead-letter job (resets to queued)
retry_job = handler.retry_dead_letter_job(
    dead_letter_id=dl_id,
    organization_id=org_id,
    actor_user_id=user_id,
    correlation_id=corr_id,
)
```

**Dead-letter record includes:**
- Original job reference
- Error class and reason
- Creation timestamp
- Document info for debugging

---

## 8. Implementation Files

| File | Purpose |
|------|---------|
| `backend/src/invoicetruth/truthocr/pipeline/reliability.py` | All reliability components |
| `backend/src/invoicetruth/truthocr/pipeline/__init__.py` | Exports reliability components |

---

## 9. Key Classes Summary

| Class | Purpose |
|-------|---------|
| `IdempotencyManager` | Check/reserve idempotency keys |
| `ErrorClassifier` | Classify exceptions for retry decisions |
| `RetryPolicy` | Configure retry behavior per stage |
| `RetryExecutor` | Execute operations with retry logic |
| `JobTimeoutMonitor` | Detect and handle stuck jobs |
| `CancellationManager` | Cancel in-progress jobs |
| `DeadLetterHandler` | Manage exhausted-retries jobs |

---

## 10. Configuration

| Setting | Source | Default |
|---------|--------|---------|
| Job visibility timeout | `INVOICETRUTH_JOB_VISIBILITY_TIMEOUT_SECONDS` | 60s |
| Max job attempts | `INVOICETRUTH_JOB_MAX_ATTEMPTS` | 3 |
| Stage retry policies | Code (`DEFAULT_RETRY_POLICIES`) | Per-stage |

---

## 11. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Idempotency keys prevent duplicate jobs | ✅ | `IdempotencyManager.check_and_reserve()` with unique constraint |
| Retryable vs non-retryable errors | ✅ | `ErrorClassifier` with 5 categories |
| Exponential backoff | ✅ | `RetryPolicy.get_delay()` with jitter |
| Retry limits per stage | ✅ | `DEFAULT_RETRY_POLICIES` per stage |
| Job timeout handling | ✅ | `JobTimeoutMonitor.check_and_handle_timeouts()` |
| Provider rate-limit handling | ✅ | `ErrorClassification.RATE_LIMITED` with `retry_after_seconds` |
| Processing cancellation | ✅ | `CancellationManager.cancel_job()` |
| Dead-letter inspection | ✅ | `DeadLetterHandler.get_dead_letter_jobs()` |

---

## 12. Next Steps

Proceed to:
- **P07-013** — Document Classification Engine

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.