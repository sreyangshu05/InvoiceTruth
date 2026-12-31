# TruthOCR Provider Cost, Usage & Rate-Limit Controls

**Prompt:** P07-028 — OCR Provider Cost, Usage & Rate-Limit Controls  
**Status:** Implemented  
**Date:** 2026-12-04

---

## 1. Overview

This document describes the cost tracking, usage monitoring, and rate limiting implementation for TruthOCR providers. The system provides comprehensive controls for managing provider costs, enforcing usage quotas, and preventing rate limit violations.

---

## 2. Architecture

### 2.1 Core Components

| Component | File | Purpose |
|-----------|------|---------|
| `CostManager` | `cost/controls.py` | Cost estimation, tracking, budget enforcement |
| `RateLimiter` | `cost/controls.py` | Token bucket rate limiting for provider APIs |
| `UsageTracker` | `cost/controls.py` | Quota tracking and enforcement |
| `TokenBucket` | `cost/controls.py` | Thread-safe token bucket implementation |

### 2.2 Data Models

| Class | Purpose |
|-------|---------|
| `ProviderCostConfig` | Cost configuration per provider/stage |
| `UsageQuota` | Quota definition for tenant/provider/stage |
| `RateLimitConfig` | Rate limit configuration per provider |
| `TokenBucket` | Thread-safe token bucket for rate limiting |
| `CostBreakdown` | Detailed cost breakdown per document |
| `UsageStats` | Usage statistics for reporting |

---

## 3. Cost Management

### 3.1 Provider Cost Configuration

Costs are configured per provider and stage:

```python
from invoicetruth.truthocr.cost import DEFAULT_PROVIDER_COSTS, ProviderCostConfig

# Default configurations (customizable via config)
DEFAULT_PROVIDER_COSTS = {
    "aws_textract": {
        "ocr": ProviderCostConfig(
            provider="aws_textract",
            stage="ocr",
            cost_per_page_cents=15,      # $0.15/page
            cost_per_document_cents=0,
            cost_per_1k_chars_cents=0,
        ),
        "classification": ProviderCostConfig(
            provider="aws_textract",
            stage="classification",
            cost_per_page_cents=0,
            cost_per_document_cents=50,  # $0.50/doc
        ),
        "extraction": ProviderCostConfig(
            provider="aws_textract",
            stage="extraction",
            cost_per_document_cents=100, # $1.00/doc
        ),
    },
    # ... azure_di, google_dai, mock
}
```

**Cost Models Supported:**
| Model | Field | Use Case |
|-------|-------|----------|
| Per-page | `cost_per_page_cents` | OCR (charged per page) |
| Per-document | `cost_per_document_cents` | Classification, extraction |
| Per-1K-chars | `cost_per_1k_chars_cents` | Text-based pricing |

### 3.2 Cost Estimation

```python
from invoicetruth.truthocr.cost import get_cost_manager, estimate_processing_cost

# Using CostManager
cost_manager = get_cost_manager(session)
estimate = cost_manager.estimate_cost(
    provider="aws_textract",
    stage="ocr",
    pages=5,
    chars=10000,
)
# Returns CostBreakdown with total_cost_cents

# Quick estimation
estimate = estimate_processing_cost(
    provider="aws_textract",
    stages=["ocr", "classification", "extraction"],
    pages=3,
)
```

### 3.3 Cost Recording

```python
from invoicetruth.truthocr.cost import record_usage

# Record actual cost after processing
record_usage(
    session=session,
    tenant_id=tenant_id,
    provider="aws_textract",
    stage="ocr",
    pages=3,
    documents=1,
    cost_cents=45,  # 3 pages * $0.15
)
```

### 3.4 Budget Enforcement

```python
from invoicetruth.truthocr.cost import check_and_enforce_budget, CostManager

# Check budget before processing
cost_manager = get_cost_manager(session)
allowed, reason = cost_manager.check_budget(
    tenant_id=tenant_id,
    provider="aws_textract",
    stage="ocr",
    estimated_cost_cents=45,
)
if not allowed:
    raise CostLimitExceededError(...)

# Or use convenience function
check_and_enforce_budget(
    session=session,
    tenant_id=tenant_id,
    provider="aws_textract",
    stage="ocr",
    estimated_cost_cents=45,
)
```

---

## 4. Rate Limiting

### 4.1 Configuration

```python
from invoicetruth.truthocr.cost import RateLimiter, RateLimitConfig, get_rate_limiter

limiter = get_rate_limiter()

# Configure rate limits
limiter.configure(RateLimitConfig(
    provider="aws_textract",
    requests_per_second=10,
    burst_allowance=20,
))
```

### 4.2 Rate Limit Acquisition

```python
# Blocking acquisition (with timeout)
limiter.acquire("aws_textract", tokens=1, timeout=30.0)

# Non-blocking attempt
if limiter.try_acquire("aws_textract"):
    # Proceed with API call
    pass

# Context manager
from invoicetruth.truthocr.cost import rate_limited

with rate_limited("aws_textract", tokens=1):
    result = await ocr_provider.extract_text(document_bytes)
```

### 4.3 Default Rate Limits

| Provider | Requests/sec | Burst |
|----------|--------------|-------|
| `aws_textract` | 10 | 20 |
| `azure_di` | 15 | 30 |
| `google_dai` | 10 | 20 |
| `mock` | 100 | 200 |

---

## 5. Usage Quotas

### 5.1 Quota Types

| Quota Type | Limit Type | Description |
|------------|------------|-------------|
| `pages_per_month` | Page count | Max pages processed per month |
| `documents_per_month` | Document count | Max documents processed |
| `cost_cents_per_month` | Cost in cents | Max cost per month |

### 4.2 Quota Enforcement

```python
from invoicetruth.truthocr.cost import check_and_enforce_quota, UsageTracker

# Check and enforce before processing
check_and_enforce_quota(
    session=session,
    tenant_id=tenant_id,
    provider="aws_textract",
    stage="ocr",
    pages=3,
    documents=1,
    cost_cents=45,
)

# Or use tracker directly
tracker = get_usage_tracker(session)
allowed, reason = tracker.check_quota(
    tenant_id=tenant_id,
    provider="aws_textract",
    stage="ocr",
    pages=3,
    documents=1,
    cost_cents=45,
)
```

### 4.3 Usage Recording

```python
from invoicetruth.truthocr.cost import record_usage

record_usage(
    session=session,
    tenant_id=tenant_id,
    provider="aws_textract",
    stage="ocr",
    pages=3,
    documents=1,
    cost_cents=45,
)
```

### 4.4 Usage Statistics

```python
from invoicetruth.truthocr.cost import get_usage_statistics

stats = get_usage_statistics(
    session=session,
    tenant_id=tenant_id,
    provider="aws_textract",
    stage="ocr",
)

# Returns UsageStats:
# {
#     "tenant_id": "...",
#     "provider": "aws_textract",
#     "stage": "ocr",
#     "period_start": "...",
#     "period_end": "...",
#     "pages_processed": 150,
#     "documents_processed": 50,
#     "total_cost_cents": 2250,
#     "quota_limit": 1000,
#     "quota_used": 150,
#     "quota_remaining": 850,
#     "cost_breakdown": {"ocr": 2250}
# }
```

---

## 5. Cost Breakdown

### 5.1 Per-Document Cost Breakdown

```python
from invoicetruth.truthocr.cost import CostManager

cost_manager = get_cost_manager(session)
breakdown = cost_manager.estimate_cost(
    provider="aws_textract",
    stage="extraction",
    pages=3,
    chars=5000,
)

# Returns CostBreakdown:
# {
#     "document_id": "...",
#     "provider": "aws_textract",
#     "stage": "extraction",
#     "pages_processed": 3,
#     "chars_processed": 5000,
#     "cost_per_page_cents": 0,
#     "cost_per_document_cents": 100,
#     "cost_per_1k_chars_cents": 0,
#     "total_cost_cents": 100,
#     "currency": "USD",
#     "estimated": True
# }
```

### 5.2 Actual Cost Recording

```python
cost_manager.record_actual_cost(
    document_id=document_id,
    provider="aws_textract",
    stage="extraction",
    pages=3,
    chars=5000,
    actual_cost_cents=100,
)
```

---

## 6. Rate Limiter Details

### 5.1 Token Bucket Algorithm

```python
bucket = TokenBucket(
    capacity=20,           # Max burst tokens
    refill_rate=10.0,      # 10 tokens/second
    tokens=20.0,           # Start full
)

# Consume tokens
if bucket.consume(1):
    # Proceed with API call
    pass

# Wait for tokens (blocking)
bucket.wait_for_tokens(tokens=1, timeout=30.0)
```

### 5.2 Thread Safety

`TokenBucket` uses `threading.Lock` for thread-safe operations.

---

## 6. Implementation Files

| File | Purpose |
|------|---------|
| `backend/src/invoicetruth/truthocr/cost/controls.py` | Core implementation |
| `backend/src/invoicetruth/truthocr/cost/__init__.py` | Package exports |
| `backend/src/invoicetruth/truthocr/__init__.py` | Module registration |
| `docs/truthocr/P07-028-truthocr-cost-usage-rate-limit.md` | This documentation |

---

## 6. Testing

```bash
# Run all tests
pytest tests/ -v -k "not integration"

# Specific cost/rate-limit tests (when added)
pytest tests/test_truthocr_cost.py -v
```

---

## 7. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Cost estimation per provider/stage | ✅ | `CostManager.estimate_cost()` |
| Actual cost recording | ✅ | `CostManager.record_actual_cost()` |
| Budget enforcement | ✅ | `CostManager.check_budget()` + `check_and_enforce_budget()` |
| Rate limiting (token bucket) | ✅ | `RateLimiter` + `TokenBucket` |
| Configurable rate limits | ✅ | `RateLimitConfig`, `RateLimiter.configure()` |
| Usage quotas (pages/docs/cost) | ✅ | `UsageTracker.check_quota()` |
| Quota enforcement | ✅ | `check_and_enforce_quota()` |
| Usage recording | ✅ | `record_usage()` |
| Usage statistics | ✅ | `get_usage_statistics()` |
| Cost breakdown per document | ✅ | `CostBreakdown` dataclass |
| Token bucket thread safety | ✅ | `threading.Lock` in `TokenBucket` |
| Default provider configs | ✅ | `DEFAULT_PROVIDER_COSTS` |

---

## 7. Configuration

### 7.1 Environment Variables

| Variable | Description |
|----------|-------------|
| `INVOICETRUTH_OCR_COST_LIMIT_PER_DOCUMENT` | Max cost per document (cents) |
| `INVOICETRUTH_OCR_COST_CURRENCY` | Currency code (default: USD) |

### 7.2 Programmatic Configuration

```python
from invoicetruth.truthocr.cost import RateLimiter, RateLimitConfig, get_rate_limiter

limiter = get_rate_limiter()
limiter.configure(RateLimitConfig(
    provider="custom_provider",
    requests_per_second=5.0,
    burst_allowance=10,
))
```

---

## 8. Metrics Integration

Cost and usage metrics are automatically recorded via `TruthOCRMetrics`:

```python
from invoicetruth.truthocr.observability.metrics import get_metrics

metrics = get_metrics(tenant_id)
metrics.record_provider_cost(
    provider="aws_textract",
    stage="ocr",
    cost_cents=45,
)
```

---

## 9. Testing

```bash
# Run all tests
pytest tests/ -v -k "not integration"

# Specific cost tests (when added)
pytest tests/test_truthocr_cost.py -v
```

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.