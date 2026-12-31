"""TruthOCR cost controls package.

P07-028 — OCR Provider Cost, Usage & Rate-Limit Controls

Public exports for cost management, rate limiting, and usage tracking.
"""

from __future__ import annotations

from invoicetruth.truthocr.cost.controls import (
    DEFAULT_PROVIDER_COSTS,
    CostBreakdown,
    CostManager,
    ProviderCostConfig,
    RateLimitConfig,
    RateLimiter,
    TokenBucket,
    UsageQuota,
    UsageStats,
    UsageTracker,
    check_and_enforce_budget,
    check_and_enforce_quota,
    estimate_processing_cost,
    get_cost_manager,
    get_rate_limiter,
    get_usage_statistics,
    get_usage_tracker,
    rate_limited,
    record_usage,
)

__all__ = [
    # Data classes
    "ProviderCostConfig",
    "UsageQuota",
    "RateLimitConfig",
    "TokenBucket",
    "CostBreakdown",
    "UsageStats",
    # Managers
    "CostManager",
    "RateLimiter",
    "UsageTracker",
    # Factory functions
    "get_cost_manager",
    "get_rate_limiter",
    "get_usage_tracker",
    # Convenience functions
    "rate_limited",
    "estimate_processing_cost",
    "check_and_enforce_budget",
    "check_and_enforce_quota",
    "record_usage",
    "get_usage_statistics",
    # Constants
    "DEFAULT_PROVIDER_COSTS",
]
