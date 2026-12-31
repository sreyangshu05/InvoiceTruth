"""DiscrepancyIQ Configuration.

P12-004 — DiscrepancyIQ Configuration Management
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DiscrepancyIQConfig(BaseSettings):
    """DiscrepancyIQ configuration settings."""

    model_config = SettingsConfigDict(
        env_prefix="DISCREPANCYIQ_",
        case_sensitive=False,
        extra="ignore",
    )

    # Detection engine settings
    default_detection_timeout_seconds: int = Field(
        default=300,
        description="Maximum time for a single detection run",
    )
    max_concurrent_detection_runs: int = Field(
        default=3,
        description="Maximum concurrent detection runs per organization",
    )
    detection_batch_size: int = Field(
        default=1000,
        description="Batch size for processing records in detection runs",
    )

    # Statistical anomaly detection
    anomaly_detection_enabled: bool = Field(
        default=True,
        description="Enable statistical anomaly detection",
    )
    anomaly_min_baseline_records: int = Field(
        default=30,
        description="Minimum records needed for statistical baseline",
    )
    anomaly_default_method: str = Field(
        default="iqr",
        description="Default statistical method (iqr, zscore, percentile, isolation_forest)",
    )
    anomaly_score_threshold: float = Field(
        default=0.8,
        ge=0.0,
        le=1.0,
        description="Threshold for anomaly score alerts (0.0-1.0)",
    )

    # Risk assessment
    risk_calculation_method: str = Field(
        default="weighted",
        description="Risk calculation method (weighted, max, average)",
    )
    risk_weights: dict[str, float] = Field(
        default={"financial": 0.4, "operational": 0.2, "compliance": 0.2, "reputational": 0.2},
        description="Weights for overall risk calculation",
    )

    # Exposure calculation
    exposure_default_method: str = Field(
        default="absolute_difference",
        description="Default exposure calculation method",
    )
    exposure_confidence_threshold: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Minimum confidence for exposure estimates",
    )
    prevent_double_counting: bool = Field(
        default=True,
        description="Prevent double-counting in exposure calculations",
    )

    # False positive management
    false_positive_retention_days: int = Field(
        default=365,
        description="Days to retain false positive records",
    )
    auto_calibration_enabled: bool = Field(
        default=False,
        description="Enable automatic rule calibration from false positives",
    )
    calibration_min_false_positives: int = Field(
        default=5,
        description="Minimum false positives before suggesting calibration",
    )

    # Investigation workflow
    investigation_default_due_days: int = Field(
        default=14,
        description="Default investigation due date in days",
    )
    investigation_escalation_days: int = Field(
        default=7,
        description="Days before investigation escalation",
    )
    max_investigation_tasks: int = Field(
        default=50,
        description="Maximum tasks per investigation case",
    )

    # Evidence
    evidence_max_attachments: int = Field(
        default=10,
        description="Maximum evidence attachments per finding",
    )
    evidence_max_size_mb: int = Field(
        default=50,
        description="Maximum evidence attachment size in MB",
    )

    # AI-assisted investigation
    ai_assisted_investigation_enabled: bool = Field(
        default=True,
        description="Enable AI-assisted investigation explanations",
    )
    ai_model: str = Field(
        default="gpt-4",
        description="AI model for investigation assistance",
    )
    ai_max_tokens: int = Field(
        default=2000,
        description="Maximum tokens for AI responses",
    )
    ai_temperature: float = Field(
        default=0.1,
        ge=0.0,
        le=1.0,
        description="AI temperature for explanations",
    )

    # Performance
    detection_batch_size: int = Field(
        default=500,
        description="Batch size for detection processing",
    )
    max_concurrent_detection_jobs: int = Field(
        default=2,
        description="Maximum concurrent detection jobs per organization",
    )
    detection_job_timeout_seconds: int = Field(
        default=600,
        description="Timeout for detection jobs in seconds",
    )

    # Retention
    detection_result_retention_days: int = Field(
        default=90,
        description="Days to retain detection results",
    )
    detection_run_retention_days: int = Field(
        default=365,
        description="Days to retain detection run records",
    )
    finding_retention_days: int = Field(
        default=2555,  # ~7 years
        description="Days to retain findings",
    )
    investigation_retention_days: int = Field(
        default=2555,  # ~7 years
        description="Days to retain investigation cases",
    )

    # Notifications
    notify_on_critical_finding: bool = Field(
        default=True,
        description="Send notifications for critical findings",
    )
    notify_on_investigation_assignment: bool = Field(
        default=True,
        description="Notify when investigation assigned",
    )
    notify_on_investigation_due: bool = Field(
        default=True,
        description="Notify when investigation is due",
    )

    # Testing
    test_mode: bool = Field(
        default=False,
        description="Enable test mode with relaxed constraints",
    )


@lru_cache
def get_discrepancyiq_config() -> DiscrepancyIQConfig:
    """Get cached DiscrepancyIQ configuration."""
    return DiscrepancyIQConfig()


def set_discrepancyiq_config(config: DiscrepancyIQConfig) -> None:
    """Set DiscrepancyIQ configuration (for testing)."""
    get_discrepancyiq_config.cache_clear()
    # In production, this would update a config store
    pass
