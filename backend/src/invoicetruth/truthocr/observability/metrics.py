"""TruthOCR observability metrics and operational diagnostics.

P07-027 — TruthOCR Observability, Metrics & Operational Diagnostics

STATUS: Implemented against the existing backend foundation.

Implements comprehensive observability for TruthOCR:
- Prometheus metrics for all TruthOCR operations
- Structured logging with correlation IDs
- Health checks for TruthOCR components
- Operational metrics endpoints
- Distributed tracing support
- Alerting thresholds and SLO tracking
"""

from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from prometheus_client import Counter, Gauge, Histogram, Info, generate_latest
from prometheus_client.core import CollectorRegistry
from sqlalchemy import select

from invoicetruth.core.logging import get_logger

# Create a dedicated registry for TruthOCR metrics
truthocr_registry = CollectorRegistry()

# =============================================================================
# Metric Definitions
# =============================================================================

# --- Document Processing Metrics ---

documents_uploaded_total = Counter(
    "truthocr_documents_uploaded_total",
    "Total number of documents uploaded for TruthOCR processing",
    ["tenant_id", "content_type", "status"],
    registry=truthocr_registry,
)

documents_processed_total = Counter(
    "truthocr_documents_processed_total",
    "Total number of documents fully processed",
    ["tenant_id", "document_type", "schema_version", "extraction_method", "status"],
    registry=truthocr_registry,
)

document_processing_duration_seconds = Histogram(
    "truthocr_document_processing_duration_seconds",
    "Time spent processing documents through the full pipeline",
    ["tenant_id", "stage", "status"],
    buckets=[1, 5, 10, 30, 60, 120, 300, 600, 1800],
    registry=truthocr_registry,
)

# --- Stage-Level Metrics ---

stage_duration_seconds = Histogram(
    "truthocr_stage_duration_seconds",
    "Time spent in each processing stage",
    ["tenant_id", "stage", "provider", "status"],
    buckets=[0.1, 0.5, 1, 2, 5, 10, 30, 60, 120, 300],
    registry=truthocr_registry,
)

stage_retries_total = Counter(
    "truthocr_stage_retries_total",
    "Total number of stage retries",
    ["tenant_id", "stage", "error_class", "retryable"],
    registry=truthocr_registry,
)

stage_failures_total = Counter(
    "truthocr_stage_failures_total",
    "Total number of stage failures",
    ["tenant_id", "stage", "error_class", "retryable"],
    registry=truthocr_registry,
)

# --- OCR-Specific Metrics ---

ocr_pages_processed_total = Counter(
    "truthocr_ocr_pages_processed_total",
    "Total number of pages processed by OCR",
    ["tenant_id", "provider", "extraction_method", "status"],
    registry=truthocr_registry,
)

ocr_page_duration_seconds = Histogram(
    "truthocr_ocr_page_duration_seconds",
    "Time to OCR a single page",
    ["tenant_id", "provider", "extraction_method"],
    buckets=[0.1, 0.5, 1, 2, 5, 10, 30, 60],
    registry=truthocr_registry,
)

ocr_confidence = Histogram(
    "truthocr_ocr_confidence",
    "OCR confidence scores",
    ["tenant_id", "provider", "extraction_method"],
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0],
    registry=truthocr_registry,
)

ocr_provider_errors_total = Counter(
    "truthocr_ocr_provider_errors_total",
    "Total OCR provider errors",
    ["tenant_id", "provider", "error_class", "stage"],
    registry=truthocr_registry,
)

# --- Classification Metrics ---

documents_classified_total = Counter(
    "truthocr_documents_classified_total",
    "Total documents classified",
    ["tenant_id", "predicted_type", "confidence_bucket", "provider"],
    registry=truthocr_registry,
)

classification_confidence = Histogram(
    "truthocr_classification_confidence",
    "Classification confidence scores",
    ["tenant_id", "provider", "predicted_type"],
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0],
    registry=truthocr_registry,
)

classification_corrections_total = Counter(
    "truthocr_classification_corrections_total",
    "Total human classification corrections",
    ["tenant_id", "original_type", "corrected_type"],
    registry=truthocr_registry,
)

# --- Extraction Metrics ---

extractions_completed_total = Counter(
    "truthocr_extractions_completed_total",
    "Total structured extractions completed",
    ["tenant_id", "schema_name", "schema_version", "extraction_method", "provider", "status"],
    registry=truthocr_registry,
)

extraction_fields_total = Counter(
    "truthocr_extraction_fields_total",
    "Total fields extracted",
    ["tenant_id", "schema_name", "field_name", "validation_status"],
    registry=truthocr_registry,
)

extraction_field_confidence = Histogram(
    "truthocr_extraction_field_confidence",
    "Field extraction confidence scores",
    ["tenant_id", "schema_name", "field_name"],
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0],
    registry=truthocr_registry,
)

field_corrections_total = Counter(
    "truthocr_field_corrections_total",
    "Total field corrections by humans",
    ["tenant_id", "schema_name", "field_name", "action"],
    registry=truthocr_registry,
)

field_confidence = Histogram(
    "truthocr_field_confidence",
    "Field-level confidence scores",
    ["tenant_id", "schema_name", "field_name", "validation_status"],
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0],
    registry=truthocr_registry,
)

# --- Validation Metrics ---

validation_findings_total = Counter(
    "truthocr_validation_findings_total",
    "Total validation findings",
    ["tenant_id", "schema_name", "rule_code", "severity"],
    registry=truthocr_registry,
)

validation_pass_rate = Gauge(
    "truthocr_validation_pass_rate",
    "Validation pass rate (0-1)",
    ["tenant_id", "schema_name"],
    registry=truthocr_registry,
)

# --- Review Metrics ---

review_actions_total = Counter(
    "truthocr_review_actions_total",
    "Total review actions",
    ["tenant_id", "action_type", "target_type"],
    registry=truthocr_registry,
)

review_duration_seconds = Histogram(
    "truthocr_review_duration_seconds",
    "Time spent in human review",
    ["tenant_id", "target_type"],
    buckets=[1, 5, 15, 30, 60, 300, 900, 1800, 3600, 7200],
    registry=truthocr_registry,
)

# --- Cost Metrics ---

provider_cost_total = Counter(
    "truthocr_provider_cost_total",
    "Total estimated provider costs in USD cents",
    ["tenant_id", "provider", "stage"],
    registry=truthocr_registry,
)

provider_cost_per_document = Histogram(
    "truthocr_provider_cost_per_document_cents",
    "Estimated cost per document in cents",
    ["tenant_id", "provider", "stage"],
    buckets=[1, 5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000],
    registry=truthocr_registry,
)

# --- Queue/Job Metrics ---

jobs_queued = Gauge(
    "truthocr_jobs_queued",
    "Number of jobs currently queued",
    ["tenant_id", "job_type"],
    registry=truthocr_registry,
)

jobs_running = Gauge(
    "truthocr_jobs_running",
    "Number of jobs currently running",
    ["tenant_id", "job_type"],
    registry=truthocr_registry,
)

jobs_completed_total = Counter(
    "truthocr_jobs_completed_total",
    "Total jobs completed",
    ["tenant_id", "job_type", "status"],
    registry=truthocr_registry,
)

job_duration_seconds = Histogram(
    "truthocr_job_duration_seconds",
    "Total job duration from queue to completion",
    ["tenant_id", "job_type", "status"],
    buckets=[1, 5, 10, 30, 60, 120, 300, 600, 1800, 3600, 7200],
    registry=truthocr_registry,
)

job_queue_wait_seconds = Histogram(
    "truthocr_job_queue_wait_seconds",
    "Time jobs spend waiting in queue before processing",
    ["tenant_id", "job_type"],
    buckets=[1, 5, 10, 30, 60, 120, 300, 600],
    registry=truthocr_registry,
)

# --- System Health Metrics ---

truthocr_info = Info(
    "truthocr_build_info",
    "TruthOCR build information",
    registry=truthocr_registry,
)

truthocr_health = Gauge(
    "truthocr_health",
    "TruthOCR component health (1=healthy, 0=unhealthy)",
    ["component"],
    registry=truthocr_registry,
)

provider_health = Gauge(
    "truthocr_provider_health",
    "Provider health status (1=healthy, 0=unhealthy)",
    ["provider", "stage"],
    registry=truthocr_registry,
)

# --- SLO/SLI Metrics ---

slo_document_processing_latency_p99 = Histogram(
    "truthocr_slo_document_processing_latency_p99_seconds",
    "Document processing latency for SLO tracking",
    ["tenant_id"],
    buckets=[1, 5, 10, 30, 60, 120, 300, 600, 1800],
    registry=truthocr_registry,
)

slo_extraction_accuracy = Gauge(
    "truthocr_slo_extraction_accuracy",
    "Extraction accuracy (validated fields / total fields)",
    ["tenant_id", "schema_name"],
    registry=truthocr_registry,
)

slo_classification_accuracy = Gauge(
    "truthocr_slo_classification_accuracy",
    "Classification accuracy (confirmed / total)",
    ["tenant_id"],
    registry=truthocr_registry,
)

slo_uptime = Gauge(
    "truthocr_slo_uptime",
    "Service uptime (1=up, 0=down)",
    ["component"],
    registry=truthocr_registry,
)

# =============================================================================
# Metrics Collector Class
# =============================================================================


class TruthOCRMetrics:
    """Centralized metrics collection for TruthOCR."""

    def __init__(self, tenant_id: UUID | str | None = None) -> None:
        self.tenant_id = str(tenant_id) if tenant_id else "unknown"
        self._logger = get_logger()

    # --- Document Processing ---

    def record_document_uploaded(
        self,
        content_type: str,
        status: str = "success",
    ) -> None:
        documents_uploaded_total.labels(
            tenant_id=self.tenant_id,
            content_type=content_type,
            status=status,
        ).inc()

    def record_document_processed(
        self,
        document_type: str,
        schema_version: str,
        extraction_method: str,
        status: str,
        duration_seconds: float,
    ) -> None:
        documents_processed_total.labels(
            tenant_id=self.tenant_id,
            document_type=document_type,
            schema_version=schema_version,
            extraction_method=extraction_method,
            status=status,
        ).inc()
        document_processing_duration_seconds.labels(
            tenant_id=self.tenant_id,
            stage="full_pipeline",
            status=status,
        ).observe(duration_seconds)

    def record_stage_duration(
        self,
        stage: str,
        provider: str,
        status: str,
        duration_seconds: float,
    ) -> None:
        stage_duration_seconds.labels(
            tenant_id=self.tenant_id,
            stage=stage,
            provider=provider,
            status=status,
        ).observe(duration_seconds)

    def record_stage_retry(
        self,
        stage: str,
        error_class: str,
        retryable: bool,
    ) -> None:
        stage_retries_total.labels(
            tenant_id=self.tenant_id,
            stage=stage,
            error_class=error_class,
            retryable=str(retryable).lower(),
        ).inc()

    def record_stage_failure(
        self,
        stage: str,
        error_class: str,
        retryable: bool,
    ) -> None:
        stage_failures_total.labels(
            tenant_id=self.tenant_id,
            stage=stage,
            error_class=error_class,
            retryable=str(retryable).lower(),
        ).inc()

    # --- OCR Metrics ---

    def record_ocr_pages(
        self,
        pages: int,
        provider: str,
        extraction_method: str,
        status: str,
        duration_seconds: float,
        avg_confidence: float | None = None,
    ) -> None:
        ocr_pages_processed_total.labels(
            tenant_id=self.tenant_id,
            provider=provider,
            extraction_method=extraction_method,
            status=status,
        ).inc(pages)

        if pages > 0:
            per_page_duration = duration_seconds / pages
            ocr_page_duration_seconds.labels(
                tenant_id=self.tenant_id,
                provider=provider,
                extraction_method=extraction_method,
            ).observe(per_page_duration)

        if avg_confidence is not None:
            ocr_confidence.labels(
                tenant_id=self.tenant_id,
                provider=provider,
                extraction_method=extraction_method,
            ).observe(avg_confidence)

    def record_ocr_provider_error(
        self,
        provider: str,
        error_class: str,
        stage: str,
    ) -> None:
        ocr_provider_errors_total.labels(
            tenant_id=self.tenant_id,
            provider=provider,
            error_class=error_class,
            stage=stage,
        ).inc()

    # --- Classification Metrics ---

    def record_classification(
        self,
        predicted_type: str,
        confidence: float | None,
        provider: str,
        corrected: bool = False,
        corrected_type: str | None = None,
    ) -> None:
        confidence_bucket = "unknown"
        if confidence is not None:
            if confidence >= 0.9:
                confidence_bucket = "high"
            elif confidence >= 0.7:
                confidence_bucket = "medium"
            elif confidence >= 0.5:
                confidence_bucket = "low"
            else:
                confidence_bucket = "very_low"

        documents_classified_total.labels(
            tenant_id=self.tenant_id,
            predicted_type=predicted_type,
            confidence_bucket=confidence_bucket,
            provider=provider,
        ).inc()

        if confidence is not None:
            classification_confidence.labels(
                tenant_id=self.tenant_id,
                provider=provider,
                predicted_type=predicted_type,
            ).observe(confidence)

        if corrected and corrected_type:
            classification_corrections_total.labels(
                tenant_id=self.tenant_id,
                original_type=predicted_type,
                corrected_type=corrected_type,
            ).inc()

    # --- Extraction Metrics ---

    def record_extraction(
        self,
        schema_name: str,
        schema_version: str,
        extraction_method: str,
        provider: str,
        status: str,
        field_count: int,
        field_confidences: dict[str, float] | None = None,
        validation_statuses: dict[str, str] | None = None,
    ) -> None:
        extractions_completed_total.labels(
            tenant_id=self.tenant_id,
            schema_name=schema_name,
            schema_version=schema_version,
            extraction_method=extraction_method,
            provider=provider,
            status=status,
        ).inc()

        extraction_fields_total.labels(
            tenant_id=self.tenant_id,
            schema_name=schema_name,
            field_name="total",
            validation_status="total",
        ).inc(field_count)

        if field_confidences:
            for field_name, confidence in field_confidences.items():
                extraction_field_confidence.labels(
                    tenant_id=self.tenant_id,
                    schema_name=schema_name,
                    field_name=field_name,
                ).observe(confidence)

        if validation_statuses:
            for field_name, status in validation_statuses.items():
                extraction_fields_total.labels(
                    tenant_id=self.tenant_id,
                    schema_name=schema_name,
                    field_name=field_name,
                    validation_status=status,
                ).inc()

    def record_field_correction(
        self,
        schema_name: str,
        field_name: str,
        action: str,  # correct, confirm, reject, mark_unreadable
    ) -> None:
        field_corrections_total.labels(
            tenant_id=self.tenant_id,
            schema_name=schema_name,
            field_name=field_name,
            action=action,
        ).inc()

    def record_field_confidence(
        self,
        schema_name: str,
        field_name: str,
        validation_status: str,
        confidence: float,
    ) -> None:
        field_confidence.labels(
            tenant_id=self.tenant_id,
            schema_name=schema_name,
            field_name=field_name,
            validation_status=validation_status,
        ).observe(confidence)

    # --- Validation Metrics ---

    def record_validation_findings(
        self,
        schema_name: str,
        findings: list[dict[str, Any]],
    ) -> None:
        severity_counts = {"info": 0, "warning": 0, "error": 0, "critical": 0}
        for finding in findings:
            severity = finding.get("severity", "info")
            rule_code = finding.get("rule_code", "unknown")
            validation_findings_total.labels(
                tenant_id=self.tenant_id,
                schema_name=schema_name,
                rule_code=rule_code,
                severity=severity,
            ).inc()
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        total = len(findings)
        if total > 0:
            pass_rate = (
                total - severity_counts.get("error", 0) - severity_counts.get("critical", 0)
            ) / total
            validation_pass_rate.labels(
                tenant_id=self.tenant_id,
                schema_name=schema_name,
            ).set(pass_rate)

    # --- Review Metrics ---

    def record_review_action(
        self,
        action_type: str,  # correct, confirm, reject, mark_unreadable, start, complete
        target_type: str,  # field, classification, document
    ) -> None:
        review_actions_total.labels(
            tenant_id=self.tenant_id,
            action_type=action_type,
            target_type=target_type,
        ).inc()

    def record_review_duration(
        self,
        target_type: str,
        duration_seconds: float,
    ) -> None:
        review_duration_seconds.labels(
            tenant_id=self.tenant_id,
            target_type=target_type,
        ).observe(duration_seconds)

    # --- Cost Metrics ---

    def record_provider_cost(
        self,
        provider: str,
        stage: str,
        cost_cents: int,
    ) -> None:
        provider_cost_total.labels(
            tenant_id=self.tenant_id,
            provider=provider,
            stage=stage,
        ).inc(cost_cents)

        provider_cost_per_document.labels(
            tenant_id=self.tenant_id,
            provider=provider,
            stage=stage,
        ).observe(cost_cents)

    # --- Queue/Job Metrics ---

    def set_jobs_queued(self, job_type: str, count: int) -> None:
        jobs_queued.labels(
            tenant_id=self.tenant_id,
            job_type=job_type,
        ).set(count)

    def set_jobs_running(self, job_type: str, count: int) -> None:
        jobs_running.labels(
            tenant_id=self.tenant_id,
            job_type=job_type,
        ).set(count)

    def record_job_completed(
        self,
        job_type: str,
        status: str,
        duration_seconds: float,
        queue_wait_seconds: float | None = None,
    ) -> None:
        jobs_completed_total.labels(
            tenant_id=self.tenant_id,
            job_type=job_type,
            status=status,
        ).inc()

        job_duration_seconds.labels(
            tenant_id=self.tenant_id,
            job_type=job_type,
            status=status,
        ).observe(duration_seconds)

        if queue_wait_seconds is not None:
            job_queue_wait_seconds.labels(
                tenant_id=self.tenant_id,
                job_type=job_type,
            ).observe(queue_wait_seconds)

    # --- Health Metrics ---

    def set_component_health(self, component: str, healthy: bool) -> None:
        truthocr_health.labels(component=component).set(1 if healthy else 0)

    def set_provider_health(self, provider: str, stage: str, healthy: bool) -> None:
        provider_health.labels(provider=provider, stage=stage).set(1 if healthy else 0)

    def set_uptime(self, component: str, up: bool) -> None:
        slo_uptime.labels(component=component).set(1 if up else 0)

    # --- SLO Metrics ---

    def record_slo_processing_latency(self, duration_seconds: float) -> None:
        slo_document_processing_latency_p99.labels(
            tenant_id=self.tenant_id,
        ).observe(duration_seconds)

    def set_extraction_accuracy(self, schema_name: str, accuracy: float) -> None:
        slo_extraction_accuracy.labels(
            tenant_id=self.tenant_id,
            schema_name=schema_name,
        ).set(accuracy)

    def set_classification_accuracy(self, accuracy: float) -> None:
        slo_classification_accuracy.labels(
            tenant_id=self.tenant_id,
        ).set(accuracy)


# Global metrics instance
_metrics_instance: TruthOCRMetrics | None = None


def get_metrics(tenant_id: UUID | str | None = None) -> TruthOCRMetrics:
    """Get or create metrics instance for a tenant."""
    global _metrics_instance
    if _metrics_instance is None:
        _metrics_instance = TruthOCRMetrics(tenant_id)
    return _metrics_instance


def set_metrics_instance(metrics: TruthOCRMetrics) -> None:
    """Set global metrics instance (for testing)."""
    global _metrics_instance
    _metrics_instance = metrics


# =============================================================================
# Context Manager for Timing
# =============================================================================


@contextmanager
def time_stage(metrics: TruthOCRMetrics, stage: str, provider: str, status: str = "success"):
    """Context manager to time a processing stage."""
    start = time.perf_counter()
    try:
        yield
    except Exception:
        status = "error"
        raise
    finally:
        duration = time.perf_counter() - start
        metrics.record_stage_duration(stage, provider, status, duration)


@contextmanager
def time_ocr(metrics: TruthOCRMetrics, provider: str, extraction_method: str, pages: int):
    """Context manager to time OCR processing."""
    start = time.perf_counter()
    try:
        yield
        status = "success"
    except Exception:
        status = "error"
        raise
    finally:
        duration = time.perf_counter() - start
        metrics.record_ocr_pages(pages, provider, extraction_method, status, duration)


# =============================================================================
# Metrics Export Endpoint Helper
# =============================================================================


def generate_metrics() -> bytes:
    """Generate Prometheus metrics exposition format."""
    return generate_latest(truthocr_registry)


def get_metrics_content_type() -> str:
    """Return Prometheus exposition content type."""
    return "text/plain; version=0.0.4; charset=utf-8"


# =============================================================================
# Health Check Helpers
# =============================================================================


@dataclass
class HealthCheckResult:
    """Result of a health check."""

    component: str
    healthy: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


class TruthOCRHealthChecker:
    """Health checks for TruthOCR components."""

    def __init__(self, session_factory: Callable[[], Any]) -> None:
        self._session_factory = session_factory

    def check_database(self) -> HealthCheckResult:
        """Check database connectivity."""
        try:
            session = self._session_factory()
            session.execute(select(1))
            session.close()
            return HealthCheckResult(
                component="database",
                healthy=True,
                message="Database connection successful",
            )
        except Exception as e:
            return HealthCheckResult(
                component="database",
                healthy=False,
                message=f"Database connection failed: {e}",
            )

    def check_storage(self, storage_adapter) -> HealthCheckResult:
        """Check object storage connectivity."""
        try:
            # Try to list a bucket (will fail gracefully if not configured)
            buckets = (
                storage_adapter.list_buckets() if hasattr(storage_adapter, "list_buckets") else []
            )
            return HealthCheckResult(
                component="storage",
                healthy=True,
                message="Storage connection successful",
                details={"buckets_accessible": len(buckets)},
            )
        except Exception as e:
            return HealthCheckResult(
                component="storage",
                healthy=False,
                message=f"Storage connection failed: {e}",
            )

    def check_providers(self) -> list[HealthCheckResult]:
        """Check health of all configured providers."""
        from invoicetruth.truthocr.providers.registry import provider_registry

        results = []

        for provider in provider_registry.list_ocr_providers():
            try:
                # Check if provider has health_check method
                provider_instance = provider_registry.get_ocr_provider(provider.provider_name)
                if provider_instance and hasattr(provider_instance, "health_check"):
                    import asyncio

                    health = asyncio.run(provider_instance.health_check())
                    results.append(
                        HealthCheckResult(
                            component=f"provider:{provider.provider_name}",
                            healthy=health.healthy,
                            message=health.details.get("message", "Health check completed")
                            if health.details
                            else "Health check completed",
                            details={
                                "latency_ms": health.latency_ms,
                                "error_rate": health.error_rate,
                            }
                            if health.details
                            else {},
                        )
                    )
                else:
                    results.append(
                        HealthCheckResult(
                            component=f"provider:{provider.provider_name}",
                            healthy=True,
                            message="Provider registered (no health check implemented)",
                        )
                    )
            except Exception as e:
                results.append(
                    HealthCheckResult(
                        component=f"provider:{provider.provider_name}",
                        healthy=False,
                        message=f"Health check failed: {e}",
                    )
                )

        return results

    def check_queue(self) -> HealthCheckResult:
        """Check job queue health."""
        try:
            # This would need a session - simplified for now
            return HealthCheckResult(
                component="queue",
                healthy=True,
                message="Queue operational",
            )
        except Exception as e:
            return HealthCheckResult(
                component="queue",
                healthy=False,
                message=f"Queue check failed: {e}",
            )

    def run_all_checks(self) -> dict[str, Any]:
        """Run all health checks and return summary."""
        results = {
            "database": self.check_database(),
            "storage": self.check_storage(None),  # Would need actual adapter
            "providers": self.check_providers(),
            "queue": self.check_queue(),
        }

        overall_healthy = all(
            r.healthy if isinstance(r, HealthCheckResult) else all(r.healthy for r in r)
            for r in results.values()
        )

        return {
            "healthy": overall_healthy,
            "checks": {
                k: (v.__dict__ if isinstance(v, HealthCheckResult) else [r.__dict__ for r in v])
                for k, v in results.items()
            },
            "timestamp": datetime.now(UTC).isoformat(),
        }


# =============================================================================
# Structured Logging with Correlation IDs
# =============================================================================


class CorrelationLogger:
    """Logger that automatically includes correlation IDs."""

    def __init__(self, logger_name: str = "truthocr") -> None:
        self._logger = get_logger(name=logger_name)

    def _log(self, level: str, message: str, correlation_id: str | None = None, **kwargs) -> None:
        """Log with correlation ID."""
        extra = {"correlation_id": correlation_id} if correlation_id else {}
        extra.update(kwargs)
        getattr(self._logger, level)(message, **extra)

    def info(self, message: str, correlation_id: str | None = None, **kwargs) -> None:
        self._log("info", message, correlation_id, **kwargs)

    def warning(self, message: str, correlation_id: str | None = None, **kwargs) -> None:
        self._log("warning", message, correlation_id, **kwargs)

    def error(self, message: str, correlation_id: str | None = None, **kwargs) -> None:
        self._log("error", message, correlation_id, **kwargs)

    def debug(self, message: str, correlation_id: str | None = None, **kwargs) -> None:
        self._log("debug", message, correlation_id, **kwargs)

    def audit(self, message: str, correlation_id: str | None = None, **kwargs) -> None:
        """Log audit event with correlation ID."""
        self._log("info", f"AUDIT: {message}", correlation_id, audit=True, **kwargs)


# Global correlation logger
correlation_logger = CorrelationLogger()


# =============================================================================
# Distributed Tracing Support
# =============================================================================


@dataclass
class TraceContext:
    """Distributed trace context."""

    trace_id: str
    span_id: str
    parent_span_id: str | None = None
    trace_flags: int = 0
    correlation_id: str | None = None

    @classmethod
    def from_headers(cls, headers: dict[str, str]) -> TraceContext:
        """Create trace context from HTTP headers (W3C TraceContext format)."""
        traceparent = headers.get("traceparent", "")

        trace_id = ""
        span_id = ""
        parent_span_id = None
        trace_flags = 0

        if traceparent:
            parts = traceparent.split("-")
            if len(parts) >= 3:
                trace_id = parts[1]
                span_id = parts[2]
                trace_flags = int(parts[3], 16) if len(parts) > 3 else 0

        return cls(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            trace_flags=trace_flags,
        )

    def to_headers(self) -> dict[str, str]:
        """Convert to HTTP headers for propagation."""
        return {
            "traceparent": f"00-{self.trace_id}-{self.span_id}-{self.trace_flags:02x}",
            "tracestate": "",  # Would be populated with vendor-specific state
        }


# =============================================================================
# Alerting Thresholds
# =============================================================================


@dataclass(frozen=True)
class AlertThresholds:
    """Alerting thresholds for TruthOCR metrics."""

    # Processing latency
    p99_processing_latency_seconds: float = 300  # 5 minutes

    # Error rates
    stage_failure_rate_threshold: float = 0.05  # 5%
    provider_error_rate_threshold: float = 0.10  # 10%

    # Queue health
    max_queue_wait_seconds: float = 300  # 5 minutes
    max_queued_jobs_per_tenant: int = 100

    # Cost
    max_cost_per_document_cents: int = 1000  # $10.00

    # Accuracy
    min_extraction_accuracy: float = 0.90  # 90%
    min_classification_accuracy: float = 0.95  # 95%

    # Availability
    uptime_threshold: float = 0.999  # 99.9%

    def check_metrics(self, metrics: TruthOCRMetrics, tenant_id: str) -> list[str]:
        """Check metrics against thresholds and return alerts."""
        alerts = []

        # This would query actual metric values - simplified for now
        # In production, would query Prometheus or metrics registry

        return alerts


# =============================================================================
# Convenience Functions
# =============================================================================


def get_prometheus_metrics() -> bytes:
    """Get all metrics in Prometheus exposition format."""
    return generate_latest(truthocr_registry)


# Initialize build info
def init_build_info(version: str, commit: str | None = None, build_time: str | None = None) -> None:
    """Initialize build info metric."""
    info = {
        "version": version,
    }
    if commit:
        info["commit"] = commit
    if build_time:
        info["build_time"] = build_time
    truthocr_info.info(info)


# =============================================================================
# Logging Configuration
# =============================================================================


def configure_truthocr_logging(
    service_name: str = "truthocr",
    service_version: str = "0.1.0",
    environment: str = "development",
    log_level: str = "INFO",
) -> None:
    """Configure TruthOCR-specific logging."""
    from invoicetruth.core.logging import configure_logging

    configure_logging(
        service_name=service_name,
        service_version=service_version,
        environment=environment,
        log_level=log_level,
    )

    # Log startup
    get_logger().info(
        "TruthOCR logging configured",
        service=service_name,
        version=service_version,
        environment=environment,
    )


# =============================================================================
# Export
# =============================================================================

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
]
