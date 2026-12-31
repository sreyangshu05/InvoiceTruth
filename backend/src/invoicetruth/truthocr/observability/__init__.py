"""TruthOCR observability package.

P07-027 — TruthOCR Observability, Metrics & Operational Diagnostics

Public exports for metrics, health checks, logging, and tracing.
"""

from __future__ import annotations

from invoicetruth.truthocr.observability.metrics import (
    AlertThresholds,
    CorrelationLogger,
    HealthCheckResult,
    TraceContext,
    TruthOCRHealthChecker,
    TruthOCRMetrics,
    configure_truthocr_logging,
    correlation_logger,
    generate_metrics,
    get_metrics,
    get_metrics_content_type,
    init_build_info,
    set_metrics_instance,
    time_ocr,
    time_stage,
    truthocr_registry,
)

__all__ = [
    # Metrics
    "TruthOCRMetrics",
    "get_metrics",
    "set_metrics_instance",
    "generate_metrics",
    "get_metrics_content_type",
    "init_build_info",
    # Health
    "TruthOCRHealthChecker",
    "HealthCheckResult",
    # Logging
    "CorrelationLogger",
    "correlation_logger",
    # Tracing
    "TraceContext",
    # Alerting
    "AlertThresholds",
    # Timing
    "time_stage",
    "time_ocr",
    # Registry
    "truthocr_registry",
    # Configuration
    "configure_truthocr_logging",
]
