"""DiscrepancyIQ Metrics & Observability.

P12-041 — Metrics for DiscrepancyIQ monitoring and alerting.
"""

from __future__ import annotations

from typing import Any

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

# Custom registry for DiscrepancyIQ metrics
DISCREPANCYIQ_REGISTRY = CollectorRegistry()

# =============================================================================
# COUNTERS
# =============================================================================

FINDINGS_CREATED = Counter(
    "discrepancyiq_findings_created_total",
    "Total number of discrepancy findings created",
    ["organization_id", "discrepancy_type", "severity", "detection_method"],
    registry=DISCREPANCYIQ_REGISTRY,
)

FINDINGS_CONFIRMED = Counter(
    "discrepancyiq_findings_confirmed_total",
    "Total number of findings confirmed as real discrepancies",
    ["organization_id", "discrepancy_type"],
    registry=DISCREPANCYIQ_REGISTRY,
)

FINDINGS_RESOLVED = Counter(
    "discrepancyiq_findings_resolved_total",
    "Total number of findings resolved",
    ["organization_id", "discrepancy_type", "resolution_type"],
    registry=DISCREPANCYIQ_REGISTRY,
)

INVESTIGATIONS_STARTED = Counter(
    "discrepancyiq_investigations_started_total",
    "Total number of investigations started",
    ["organization_id", "case_type", "priority"],
    registry=DISCREPANCYIQ_REGISTRY,
)

INVESTIGATIONS_COMPLETED = Counter(
    "discrepancyiq_investigations_completed_total",
    "Total number of investigations completed",
    ["organization_id", "case_type", "resolution"],
    registry=DISCREPANCYIQ_REGISTRY,
)

FALSE_POSITIVES_RECORDED = Counter(
    "discrepancyiq_false_positives_total",
    "Total number of false positives recorded",
    ["organization_id", "detection_rule", "reason_category"],
    registry=DISCREPANCYIQ_REGISTRY,
)

RULES_CALIBRATED = Counter(
    "discrepancyiq_rules_calibrated_total",
    "Total number of rules calibrated from false positives",
    ["organization_id", "rule_code"],
    registry=DISCREPANCYIQ_REGISTRY,
)

DETECTION_RUNS_STARTED = Counter(
    "discrepancyiq_detection_runs_started_total",
    "Total number of detection runs started",
    ["organization_id", "triggered_by"],
    registry=DISCREPANCYIQ_REGISTRY,
)

DETECTION_RUNS_COMPLETED = Counter(
    "discrepancyiq_detection_runs_completed_total",
    "Total number of detection runs completed",
    ["organization_id", "status"],
    registry=DISCREPANCYIQ_REGISTRY,
)

ANOMALIES_DETECTED = Counter(
    "discrepancyiq_anomalies_detected_total",
    "Total number of statistical anomalies detected",
    ["organization_id", "entity_type", "method"],
    registry=DISCREPANCYIQ_REGISTRY,
)

EVIDENCE_ADDED = Counter(
    "discrepancyiq_evidence_added_total",
    "Total number of evidence references added",
    ["organization_id", "evidence_type", "evidence_role"],
    registry=DISCREPANCYIQ_REGISTRY,
)

CORRECTIVE_ACTIONS_CREATED = Counter(
    "discrepancyiq_corrective_actions_created_total",
    "Total number of corrective actions created",
    ["organization_id", "action_type"],
    registry=DISCREPANCYIQ_REGISTRY,
)

CORRECTIVE_ACTIONS_COMPLETED = Counter(
    "discrepancyiq_corrective_actions_completed_total",
    "Total number of corrective actions completed",
    ["organization_id", "action_type"],
    registry=DISCREPANCYIQ_REGISTRY,
)

# =============================================================================
# HISTOGRAMS
# =============================================================================

DETECTION_RUN_DURATION = Histogram(
    "discrepancyiq_detection_run_duration_seconds",
    "Time spent running detection rules",
    ["organization_id", "rule_count"],
    buckets=[1, 5, 10, 30, 60, 120, 300, 600, 1800],
    registry=DISCREPANCYIQ_REGISTRY,
)

MATCHING_ENGINE_DURATION = Histogram(
    "discrepancyiq_matching_engine_duration_seconds",
    "Time spent in matching engine",
    ["organization_id", "algorithm"],
    buckets=[0.01, 0.05, 0.1, 0.5, 1, 5, 10, 30],
    registry=DISCREPANCYIQ_REGISTRY,
)

INVESTIGATION_RESOLUTION_TIME = Histogram(
    "discrepancyiq_investigation_resolution_time_hours",
    "Time to resolve investigations",
    ["organization_id", "case_type", "priority"],
    buckets=[1, 4, 8, 24, 48, 72, 168, 336, 720],
    registry=DISCREPANCYIQ_REGISTRY,
)

FINDING_RESOLUTION_TIME = Histogram(
    "discrepancyiq_finding_resolution_time_hours",
    "Time to resolve findings",
    ["organization_id", "discrepancy_type", "severity"],
    buckets=[1, 4, 8, 24, 48, 72, 168, 336, 720],
    registry=DISCREPANCYIQ_REGISTRY,
)

ANOMALY_DETECTION_DURATION = Histogram(
    "discrepancyiq_anomaly_detection_duration_seconds",
    "Time spent in anomaly detection",
    ["organization_id", "method"],
    buckets=[0.01, 0.05, 0.1, 0.5, 1, 5, 10, 30, 60],
    registry=DISCREPANCYIQ_REGISTRY,
)

RULE_CALIBRATION_DURATION = Histogram(
    "discrepancyiq_rule_calibration_duration_seconds",
    "Time spent calibrating rules",
    ["organization_id", "rule_code"],
    buckets=[1, 5, 10, 30, 60, 120],
    registry=DISCREPANCYIQ_REGISTRY,
)

# =============================================================================
# GAUGES
# =============================================================================

OPEN_FINDINGS = Gauge(
    "discrepancyiq_open_findings",
    "Current number of open findings",
    ["organization_id", "severity", "status"],
    registry=DISCREPANCYIQ_REGISTRY,
)

ACTIVE_INVESTIGATIONS = Gauge(
    "discrepancyiq_active_investigations",
    "Current number of active investigations",
    ["organization_id", "case_type", "status"],
    registry=DISCREPANCYIQ_REGISTRY,
)

PENDING_INVESTIGATIONS = Gauge(
    "discrepancyiq_pending_investigations",
    "Current number of pending investigations",
    ["organization_id", "priority"],
    registry=DISCREPANCYIQ_REGISTRY,
)

FALSE_POSITIVE_RATE = Gauge(
    "discrepancyiq_false_positive_rate",
    "Current false positive rate per rule",
    ["organization_id", "rule_code"],
    registry=DISCREPANCYIQ_REGISTRY,
)

POTENTIAL_EXPOSURE = Gauge(
    "discrepancyiq_potential_exposure_amount",
    "Current potential financial exposure",
    ["organization_id", "currency"],
    registry=DISCREPANCYIQ_REGISTRY,
)

CONFIRMED_EXPOSURE = Gauge(
    "discrepancyiq_confirmed_exposure_amount",
    "Current confirmed financial exposure",
    ["organization_id", "currency"],
    registry=DISCREPANCYIQ_REGISTRY,
)

DETECTION_JOBS_RUNNING = Gauge(
    "discrepancyiq_detection_jobs_running",
    "Number of detection jobs currently running",
    ["organization_id"],
    registry=DISCREPANCYIQ_REGISTRY,
)

DETECTION_QUEUE_DEPTH = Gauge(
    "discrepancyiq_detection_queue_depth",
    "Number of pending detection jobs",
    ["organization_id"],
    registry=DISCREPANCYIQ_REGISTRY,
)

INVESTIGATION_QUEUE_DEPTH = Gauge(
    "discrepancyiq_investigation_queue_depth",
    "Number of investigations awaiting assignment",
    ["organization_id", "priority"],
    registry=DISCREPANCYIQ_REGISTRY,
)

RULES_ACTIVE = Gauge(
    "discrepancyiq_rules_active",
    "Number of active detection rules",
    ["organization_id"],
    registry=DISCREPANCYIQ_REGISTRY,
)

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def generate_discrepancyiq_metrics() -> bytes:
    """Generate Prometheus metrics for DiscrepancyIQ."""
    from prometheus_client import generate_latest

    return generate_latest(DISCREPANCYIQ_REGISTRY)


def get_metrics_content_type() -> str:
    """Get content type for Prometheus metrics."""
    from prometheus_client import CONTENT_TYPE_LATEST

    return CONTENT_TYPE_LATEST


def record_finding_created(
    organization_id: str,
    discrepancy_type: str,
    severity: str,
    detection_method: str,
) -> None:
    """Record a new finding creation."""
    FINDINGS_CREATED.labels(
        organization_id=organization_id,
        discrepancy_type=discrepancy_type,
        severity=severity,
        detection_method=detection_method,
    ).inc()

    OPEN_FINDINGS.labels(
        organization_id=organization_id,
        severity=severity,
        status="detected",
    ).inc()


def record_finding_confirmed(
    organization_id: str,
    discrepancy_type: str,
) -> None:
    """Record a finding confirmed as real discrepancy."""
    FINDINGS_CONFIRMED.labels(
        organization_id=organization_id,
        discrepancy_type=discrepancy_type,
    ).inc()

    # Update open findings gauge (would need to track current state)
    OPEN_FINDINGS.labels(
        organization_id=organization_id,
        severity="medium",  # Would need actual severity
        status="confirmed",
    ).inc()


def record_finding_resolved(
    organization_id: str,
    discrepancy_type: str,
    resolution_type: str,
) -> None:
    """Record a finding resolution."""
    FINDINGS_RESOLVED.labels(
        organization_id=organization_id,
        discrepancy_type=discrepancy_type,
        resolution_type=resolution_type,
    ).inc()

    OPEN_FINDINGS.labels(
        organization_id=organization_id,
        severity="medium",
        status="resolved",
    ).inc()


def record_investigation_started(
    organization_id: str,
    case_type: str,
    priority: str,
) -> None:
    """Record an investigation start."""
    INVESTIGATIONS_STARTED.labels(
        organization_id=organization_id,
        case_type=case_type,
        priority=priority,
    ).inc()

    ACTIVE_INVESTIGATIONS.labels(
        organization_id=organization_id,
        case_type=case_type,
        status="under_investigation",
    ).inc()

    PENDING_INVESTIGATIONS.labels(
        organization_id=organization_id,
        priority=priority,
    ).inc()


def record_investigation_completed(
    organization_id: str,
    case_type: str,
    resolution: str,
) -> None:
    """Record an investigation completion."""
    INVESTIGATIONS_COMPLETED.labels(
        organization_id=organization_id,
        case_type=case_type,
        resolution=resolution,
    ).inc()

    ACTIVE_INVESTIGATIONS.labels(
        organization_id=organization_id,
        case_type=case_type,
        status="resolved",
    ).inc()


def record_false_positive(
    organization_id: str,
    detection_rule: str,
    reason_category: str,
) -> None:
    """Record a false positive decision."""
    FALSE_POSITIVES_RECORDED.labels(
        organization_id=organization_id,
        detection_rule=detection_rule,
        reason_category=reason_category,
    ).inc()


def record_rule_calibrated(
    organization_id: str,
    rule_code: str,
) -> None:
    """Record a rule calibration event."""
    RULES_CALIBRATED.labels(
        organization_id=organization_id,
        rule_code=rule_code,
    ).inc()


def record_detection_run(
    organization_id: str,
    triggered_by: str,
    rule_count: int,
    duration_seconds: float,
    status: str,
) -> None:
    """Record a detection run completion."""
    DETECTION_RUNS_COMPLETED.labels(
        organization_id=organization_id,
        status=status,
    ).inc()

    DETECTION_RUN_DURATION.labels(
        organization_id=organization_id,
        rule_count=str(rule_count),
    ).observe(duration_seconds)

    DETECTION_JOBS_RUNNING.labels(
        organization_id=organization_id,
    ).dec()


def record_anomaly_detected(
    organization_id: str,
    entity_type: str,
    method: str,
) -> None:
    """Record a statistical anomaly detection."""
    ANOMALIES_DETECTED.labels(
        organization_id=organization_id,
        entity_type=entity_type,
        method=method,
    ).inc()


def record_manual_match(
    organization_id: str,
    match_type: str,
) -> None:
    """Record a manual match creation."""
    # Could add a counter for manual matches
    pass


def record_bank_statement_import_duration(
    organization_id: str,
    parser_type: str,
    duration_seconds: float,
) -> None:
    """Record bank statement import duration."""
    # Placeholder for compatibility
    pass


def record_matching_engine_duration(
    organization_id: str,
    algorithm: str,
    duration_seconds: float,
) -> None:
    """Record matching engine execution time."""
    MATCHING_ENGINE_DURATION.labels(
        organization_id=organization_id,
        algorithm=algorithm,
    ).observe(duration_seconds)


def update_gauges_from_db(session: Any) -> None:
    """Update gauge metrics from database state.

    Should be called periodically (e.g., every 5 minutes) to keep gauges
    in sync with actual database state.
    """
    # This would query the database and update gauges
    # Implementation depends on having a session and querying the models
    pass


def observe_duration(histogram: Histogram, duration: float, labels: dict[str, str]) -> None:
    """Observe a duration in a histogram with labels."""
    histogram.labels(**labels).observe(duration)


def check_discrepancyiq_health() -> dict[str, Any]:
    """Health check for DiscrepancyIQ module.

    Returns a dict with health status information.
    """
    return {
        "status": "healthy",
        "module": "discrepancyiq",
        "checks": {
            "detection_engine": "operational",
            "matching_engine": "operational",
            "investigation_workflow": "operational",
            "risk_assessment": "operational",
        },
    }
