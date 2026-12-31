"""DiscrepancyIQ domain models.

P12-002 through P12-003 — Discrepancy Domain Model & Database Schema

STATUS: Implemented against the existing InvoiceTruth foundation.

Defines the complete discrepancy detection and investigation domain:
- Discrepancy Types & Categories (configurable taxonomy)
- Detection Rules & Rule Versions (versioned, auditable)
- Detection Runs & Results (reproducible, immutable snapshots)
- Discrepancies & Findings (with evidence, severity, confidence)
- Anomaly Scores & Risk Assessments (explainable, separable)
- Investigations & Tasks (case management)
- Evidence References (provenance chain)
- Resolutions & Corrective Actions (authorized workflows)
- Audit Trail (immutable history)

Key design principles:
1. Anomaly ≠ Discrepancy ≠ Fraud (distinct categories, escalating certainty)
2. Deterministic rules first; statistical anomalies as recommendations
3. All monetary values use Decimal with explicit precision (Numeric(19,4) for amounts)
4. All tables tenant-scoped via organization_id with RLS
5. Soft-delete pattern on all mutable tables
6. Full provenance: Source Record → Detection Rule → Detection Run → Finding → Evidence →
   Investigation → Resolution
7. Severity and confidence are independent dimensions
8. Potential exposure is calculated without double-counting
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base
from invoicetruth.db.types import JSONBType

# =============================================================================
# DISCREPANCY TAXONOMY (Configurable)
# =============================================================================


class DiscrepancyCategory(Base):
    """Configurable discrepancy category taxonomy.

    Allows administrators to define custom categories aligned with business structure.
    """

    __tablename__ = "discrepancy_categories"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal category identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Machine-readable category code (e.g., 'invoice_po_amount')",
    )

    name: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Human-readable category name",
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Classification
    parent_category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Parent category for hierarchy",
    )

    # Default severity for findings in this category
    default_severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="medium",
        comment="informational | low | medium | high | critical",
    )

    # Detection configuration
    requires_investigation: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
        comment="Whether findings in this category require investigation",
    )

    auto_resolve_allowed: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Whether findings can be auto-resolved without human review",
    )

    # Financial impact
    financial_impact_type: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment=(
            "overbilling | underbilling | duplicate_payment | missing_payment | unallocated | other"
        ),
    )

    # Display and ordering
    sort_order: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    is_system: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="System categories cannot be deleted",
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_discrepancy_categories_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["parent_category_id"],
            ["discrepancy_categories.id"],
            name="fk_discrepancy_categories_parent",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_discrepancy_categories_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "default_severity IN ('informational','low','medium','high','critical')",
            name="ck_discrepancy_categories_default_severity",
        ),
        CheckConstraint(
            "financial_impact_type IS NULL OR financial_impact_type IN "
            "('overbilling','underbilling','duplicate_payment','missing_payment','unallocated','other')",
            name="ck_discrepancy_categories_financial_impact",
        ),
        Index("ix_discrepancy_categories_org_id", "organization_id"),
        Index("ix_discrepancy_categories_parent_id", "parent_category_id"),
        Index("ix_discrepancy_categories_code", "organization_id", "code"),
        {"comment": "Configurable discrepancy category taxonomy"},
    )


class DiscrepancyType(Base):
    """Specific discrepancy type within a category.

    More granular classification for precise detection rules and routing.
    """

    __tablename__ = "discrepancy_types"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Machine-readable type code (e.g., 'invoice_amount_exceeds_po')",
    )

    name: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Default configuration
    default_severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="medium",
    )

    requires_investigation: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    # Detection hints
    typical_detection_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="rule_based | statistical | ml | hybrid",
    )

    # Financial impact
    financial_impact_type: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    # Default financial impact calculation method
    impact_calculation_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="absolute_difference | percentage_of_invoice | percentage_of_po | custom",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    is_system: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    sort_order: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_discrepancy_types_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["category_id"],
            ["discrepancy_categories.id"],
            name="fk_discrepancy_types_category",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_discrepancy_types_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "default_severity IN ('informational','low','medium','high','critical')",
            name="ck_discrepancy_types_default_severity",
        ),
        Index("ix_discrepancy_types_org_id", "organization_id"),
        Index("ix_discrepancy_types_category_id", "category_id"),
        Index("ix_discrepancy_types_code", "organization_id", "code"),
        {"comment": "Specific discrepancy types within categories"},
    )


# =============================================================================
# DETECTION RULES (Versioned, Auditable)
# =============================================================================


class DetectionRule(Base):
    """Versioned detection rule definition.

    Rules define the logic for detecting discrepancies. Each version is immutable
    to ensure reproducible detection runs.
    """

    __tablename__ = "detection_rules"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Rule identity
    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Stable rule code (e.g., 'INV-PO-001')",
    )

    version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
        comment="Rule version for reproducibility",
    )

    # Rule metadata
    name: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    discrepancy_type_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Rule definition (structured, not executable code)
    rule_definition: Mapped[dict] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Structured rule definition: conditions, thresholds, tolerances, scopes",
    )

    # Rule configuration
    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="medium",
    )

    confidence_weight: Mapped[Decimal] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=False,
        default=Decimal("1.0"),
        comment="Weight for confidence calculation (0.0-1.0)",
    )

    # Scope and scheduling
    scope_entity_types: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Entity types this rule applies to (e.g., ['purchase_invoice', 'payment_record'])",
    )

    scope_financial_account_ids: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Limit to specific financial accounts",
    )

    scope_counterparty_entity_ids: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Limit to specific counterparties",
    )

    # Tolerances
    amount_tolerance: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Absolute amount tolerance for matching",
    )

    amount_tolerance_percentage: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=True,
        comment="Percentage tolerance for matching (e.g., 0.5 for 0.5%)",
    )

    date_tolerance_days: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Date tolerance in days for matching",
    )

    # Scheduling
    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    effective_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    effective_to: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Execution
    run_frequency: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="cron expression or interval (e.g., '0 2 * * *' for daily at 2am)",
    )

    last_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    next_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Metadata
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_detection_rules_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["discrepancy_type_id"],
            ["discrepancy_types.id"],
            name="fk_detection_rules_type",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_detection_rules_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "severity IN ('informational','low','medium','high','critical')",
            name="ck_detection_rules_severity",
        ),
        CheckConstraint(
            "confidence_weight >= 0 AND confidence_weight <= 1",
            name="ck_detection_rules_confidence_weight",
        ),
        CheckConstraint(
            "version > 0",
            name="ck_detection_rules_version_positive",
        ),
        UniqueConstraint(
            "organization_id",
            "code",
            "version",
            name="uq_detection_rules_org_code_version",
        ),
        Index("ix_detection_rules_org_id", "organization_id"),
        Index("ix_detection_rules_type_id", "discrepancy_type_id"),
        Index("ix_detection_rules_active", "organization_id", "is_active"),
        Index("ix_detection_rules_next_run", "next_run_at"),
        {"comment": "Versioned detection rule definitions"},
    )


class DetectionRuleVersionHistory(Base):
    """Immutable history of detection rule changes."""

    __tablename__ = "detection_rule_version_history"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    detection_rule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    action: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="created | updated | deactivated | reactivated",
    )

    previous_definition: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    new_definition: Mapped[dict] = mapped_column(
        JSONBType(),
        nullable=False,
    )

    changed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    change_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["detection_rule_id"],
            ["detection_rules.id"],
            name="fk_detection_rule_history_rule",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
            name="fk_detection_rule_history_actor",
            ondelete="RESTRICT",
        ),
        Index("ix_detection_rule_history_rule_id", "detection_rule_id"),
        Index("ix_detection_rule_history_changed_at", "changed_at"),
        {"comment": "Immutable history of detection rule changes"},
    )


# =============================================================================
# DETECTION RUNS & RESULTS (Reproducible, Immutable)
# =============================================================================


class DetectionRun(Base):
    """A single execution of detection rules.

    Each run is an immutable snapshot to ensure reproducibility and auditability.
    """

    __tablename__ = "detection_runs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Run identity
    run_number: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Human-readable run identifier",
    )

    # Run configuration snapshot
    triggered_by: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="scheduled",
        comment="scheduled | manual | triggered | retry",
    )

    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Rule selection
    rule_ids: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment="Array of detection rule IDs included in this run",
    )

    rule_versions: Mapped[dict[str, int]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=dict,
        comment="Mapping of rule_id -> version used in this run",
    )

    # Scope
    scope_start_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    scope_end_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    scope_entity_types: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    scope_counterparty_entity_ids: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Execution
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="pending",
        comment="pending | running | completed | failed | partial | cancelled",
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Statistics
    rules_executed: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    records_evaluated: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    findings_generated: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    errors: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Metadata
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_detection_runs_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["triggered_by_user_id"],
            ["users.id"],
            name="fk_detection_runs_trigger_actor",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_detection_runs_creator",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('pending','running','completed','failed','partial','cancelled')",
            name="ck_detection_runs_status",
        ),
        CheckConstraint(
            "triggered_by IN ('scheduled','manual','triggered','retry')",
            name="ck_detection_runs_triggered_by",
        ),
        Index("ix_detection_runs_org_id", "organization_id"),
        Index("ix_detection_runs_status", "status"),
        Index("ix_detection_runs_started_at", "started_at"),
        {"comment": "Detection run executions (immutable snapshots)"},
    )


class DetectionResult(Base):
    """Individual detection result from a rule execution.

    Links a detection run to a specific finding, preserving the exact
    rule version and input data for reproducibility.
    """

    __tablename__ = "detection_results"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    detection_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Rule reference (immutable for this result)
    detection_rule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    detection_rule_version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    discrepancy_type_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Source data (immutable snapshot)
    source_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Type of source record (e.g., 'purchase_invoice', 'payment_record')",
    )

    source_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    source_entity_type_secondary: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Secondary entity for cross-record comparisons",
    )

    source_entity_id_secondary: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Detection outcome
    is_discrepancy: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    # Confidence (0.0 - 1.0)
    confidence: Mapped[Decimal] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=False,
        default=Decimal("0"),
    )

    # Severity from rule (may be overridden)
    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
    )

    # Financial impact
    financial_impact_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    financial_impact_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    financial_impact_type: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    # Rule evaluation details (for explainability)
    rule_evaluation: Mapped[dict] = mapped_column(
        JSONBType(),
        nullable=False,
        default=dict,
        comment="Detailed evaluation: conditions checked, values compared, thresholds, etc.",
    )

    # Evidence references
    evidence_references: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of evidence refs: {type, id, description, role}",
    )

    # Anomaly score (if statistical)
    anomaly_score: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=5, scale=4),
        nullable=True,
        comment="Statistical anomaly score (0.0-1.0), separate from confidence",
    )

    anomaly_score_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="Method used for anomaly score (e.g., 'isolation_forest', 'iqr', 'zscore')",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="detected",
        comment="detected | confirmed | dismissed | false_positive | resolved",
    )

    # Created as finding?
    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Link to created finding if promoted",
    )

    # Metadata
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["detection_run_id"],
            ["detection_runs.id"],
            name="fk_detection_results_run",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_detection_results_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["detection_rule_id"],
            ["detection_rules.id"],
            name="fk_detection_results_rule",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["discrepancy_type_id"],
            ["discrepancy_types.id"],
            name="fk_detection_results_type",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_detection_results_confidence",
        ),
        CheckConstraint(
            "severity IN ('informational','low','medium','high','critical')",
            name="ck_detection_results_severity",
        ),
        CheckConstraint(
            "status IN ('detected','confirmed','dismissed','false_positive','resolved')",
            name="ck_detection_results_status",
        ),
        CheckConstraint(
            "anomaly_score IS NULL OR (anomaly_score >= 0 AND anomaly_score <= 1)",
            name="ck_detection_results_anomaly_score",
        ),
        Index("ix_detection_results_run_id", "detection_run_id"),
        Index("ix_detection_results_org_id", "organization_id"),
        Index("ix_detection_results_source", "source_entity_type", "source_entity_id"),
        Index("ix_detection_results_rule_id", "detection_rule_id"),
        Index("ix_detection_results_status", "status"),
        Index("ix_detection_results_finding_id", "finding_id"),
        {"comment": "Individual detection results from rule executions"},
    )


# =============================================================================
# FINDINGS / DISCREPANCIES
# =============================================================================


class DiscrepancyFinding(Base):
    """A confirmed discrepancy finding promoted from a detection result.

    Represents a business-level discrepancy with evidence, severity, and financial impact.
    """

    __tablename__ = "discrepancy_findings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Finding identification
    finding_number: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Human-readable finding reference (e.g., 'DSC-2024-00123')",
    )

    finding_number_normalized: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Normalized for matching",
    )

    # Classification
    discrepancy_type_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    discrepancy_category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Source records
    primary_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    primary_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    related_entity_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Detection origin
    detection_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    detection_result_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    detection_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Financial details
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
    )

    # Financial impact
    impact_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Absolute financial impact amount",
    )

    impact_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    impact_type: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment=(
            "overbilling | underbilling | duplicate_payment | missing_payment | unallocated | other"
        ),
    )

    # Exposure calculation
    potential_exposure_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Maximum potential financial exposure",
    )

    exposure_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
        comment="Confidence in exposure estimate (0.0-1.0)",
    )

    exposure_calculation_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment=(
            "Method used: absolute_difference | percentage_of_invoice | percentage_of_po | custom"
        ),
    )

    # Severity and confidence (independent dimensions)
    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="medium",
        comment="informational | low | medium | high | critical",
    )

    confidence: Mapped[Decimal] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=False,
        default=Decimal("0"),
        comment="Confidence this is a real discrepancy (0.0-1.0)",
    )

    # Anomaly score (if statistical detection)
    anomaly_score: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=5, scale=4),
        nullable=True,
    )

    anomaly_score_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    # Lifecycle
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="detected",
        comment=(
            "detected | pending_review | "
            "under_investigation | confirmed | "
            "not_a_discrepancy | false_positive | "
            "requires_info | action_required | resolved | "
            "closed | reopened"
        ),
    )

    # Assignment
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Timestamps
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Resolution
    resolution_type: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment=(
            "corrected | supplier_clarified | "
            "credit_note_issued | refund_requested | "
            "allocation_adjusted | escalated | "
            "accepted_business_exception | other"
        ),
    )

    resolution_summary: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Evidence and explanation
    evidence_summary: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Human-readable summary of evidence",
    )

    explanation: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Structured explanation of the discrepancy",
    )

    ai_explanation: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="AI-generated explanation (clearly labeled)",
    )

    # Metadata
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_discrepancy_findings_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["discrepancy_type_id"],
            ["discrepancy_types.id"],
            name="fk_discrepancy_findings_type",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["discrepancy_category_id"],
            ["discrepancy_categories.id"],
            name="fk_discrepancy_findings_category",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["detection_run_id"],
            ["detection_runs.id"],
            name="fk_discrepancy_findings_run",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["detection_result_id"],
            ["detection_results.id"],
            name="fk_discrepancy_findings_result",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["detection_rule_id"],
            ["detection_rules.id"],
            name="fk_discrepancy_findings_rule",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["assigned_to_user_id"],
            ["users.id"],
            name="fk_discrepancy_findings_assignee",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_discrepancy_findings_resolver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_discrepancy_findings_creator",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "severity IN ('informational','low','medium','high','critical')",
            name="ck_discrepancy_findings_severity",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_discrepancy_findings_confidence",
        ),
        CheckConstraint(
            (
                "exposure_confidence IS NULL OR "
                "(exposure_confidence >= 0 AND "
                "exposure_confidence <= 1)"
            ),
            name="ck_discrepancy_findings_exposure_confidence",
        ),
        CheckConstraint(
            "status IN "
            "('detected','pending_review','under_investig"
            "ation','confirmed','not_a_discrepancy',"
            "'false_positive','requires_info','action_required','resolved','closed','reopened')",
            name="ck_discrepancy_findings_status",
        ),
        CheckConstraint(
            "impact_amount IS NULL OR impact_amount >= 0",
            name="ck_discrepancy_findings_impact_amount",
        ),
        CheckConstraint(
            "potential_exposure_amount IS NULL OR potential_exposure_amount >= 0",
            name="ck_discrepancy_findings_exposure_amount",
        ),
        Index("ix_discrepancy_findings_org_id", "organization_id"),
        Index("ix_discrepancy_findings_number", "organization_id", "finding_number_normalized"),
        Index("ix_discrepancy_findings_type_id", "discrepancy_type_id"),
        Index("ix_discrepancy_findings_category_id", "discrepancy_category_id"),
        Index("ix_discrepancy_findings_status", "status"),
        Index("ix_discrepancy_findings_severity", "severity"),
        Index("ix_discrepancy_findings_assignee", "assigned_to_user_id"),
        Index("ix_discrepancy_findings_detected_at", "detected_at"),
        Index("ix_discrepancy_findings_primary_entity", "primary_entity_type", "primary_entity_id"),
        {"comment": "Confirmed discrepancy findings with evidence and financial impact"},
    )


# =============================================================================
# EVIDENCE REFERENCES
# =============================================================================


class EvidenceReference(Base):
    """Reference to evidence supporting a finding.

    Maintains provenance chain from source document through detection to finding.
    """

    __tablename__ = "evidence_references"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    finding_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Evidence source
    source_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "document | bank_transaction | payment_record "
            "| invoice | purchase_order | shipment | "
            "entity | custom"
        ),
    )

    source_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    source_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # DocumentHub reference
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Original document in DocumentHub",
    )

    ocr_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="TruthOCR job that extracted this evidence",
    )

    # Evidence details
    evidence_role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="primary | supporting | contradictory | contextual",
    )

    evidence_description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Extracted data
    extracted_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    extracted_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    extracted_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    # Quality
    extraction_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
    )

    verified: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Metadata
    added_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_evidence_references_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["finding_id"],
            ["discrepancy_findings.id"],
            name="fk_evidence_references_finding",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_evidence_references_verifier",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["added_by_user_id"],
            ["users.id"],
            name="fk_evidence_references_adder",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "extraction_confidence IS NULL OR "
                "(extraction_confidence >= 0 AND "
                "extraction_confidence <= 1)"
            ),
            name="ck_evidence_references_extraction_confidence",
        ),
        Index("ix_evidence_references_org_id", "organization_id"),
        Index("ix_evidence_references_finding_id", "finding_id"),
        Index("ix_evidence_references_source", "source_entity_type", "source_entity_id"),
        {"comment": "Evidence references supporting discrepancy findings"},
    )


# =============================================================================
# INVESTIGATION CASE MANAGEMENT
# =============================================================================


class InvestigationCase(Base):
    """Investigation case grouping related findings.

    Allows multiple related findings to be investigated together.
    """

    __tablename__ = "investigation_cases"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    case_number: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Human-readable case reference",
    )

    case_number_normalized: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    # Case details
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Priority and classification
    priority: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="normal",
        comment="low | normal | high | urgent",
    )

    case_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="discrepancy",
        comment="discrepancy | anomaly | fraud_suspected | compliance | other",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="open",
        comment=(
            "open | assigned | under_investigation | "
            "pending_info | pending_decision | resolved | "
            "closed | reopened"
        ),
    )

    # Assignment
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    assigned_team: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Related findings
    finding_ids: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment="Array of finding IDs linked to this case",
    )

    # Timestamps
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    investigation_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    due_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Resolution
    resolution: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Metadata
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_investigation_cases_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["assigned_to_user_id"],
            ["users.id"],
            name="fk_investigation_cases_assignee",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_investigation_cases_resolver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_investigation_cases_creator",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "priority IN ('low','normal','high','urgent')",
            name="ck_investigation_cases_priority",
        ),
        CheckConstraint(
            (
                "status IN "
                "('open','assigned','under_investigation','pe"
                "nding_info','pending_decision','resolved','c"
                "losed','reopened')"
            ),
            name="ck_investigation_cases_status",
        ),
        CheckConstraint(
            "case_type IN ('discrepancy','anomaly','fraud_suspected','compliance','other')",
            name="ck_investigation_cases_type",
        ),
        Index("ix_investigation_cases_org_id", "organization_id"),
        Index("ix_investigation_cases_number", "organization_id", "case_number_normalized"),
        Index("ix_investigation_cases_status", "status"),
        Index("ix_investigation_cases_assignee", "assigned_to_user_id"),
        Index("ix_investigation_cases_priority", "priority"),
        {"comment": "Investigation cases grouping related findings"},
    )


class InvestigationTask(Base):
    """Individual task within an investigation case."""

    __tablename__ = "investigation_tasks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    task_number: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Task type
    task_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="review_evidence",
        comment="review_evidence | request_document | contact_supplier | verify_calculation | "
        "contact_bank | update_record | request_approval | other",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="pending",
        comment="pending | in_progress | completed | blocked | cancelled",
    )

    # Assignment
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Priority
    priority: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    # Due date
    due_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Completion
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    completion_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Related evidence
    evidence_references: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of evidence reference IDs",
    )

    # Metadata
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_investigation_tasks_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["case_id"],
            ["investigation_cases.id"],
            name="fk_investigation_tasks_case",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["assigned_to_user_id"],
            ["users.id"],
            name="fk_investigation_tasks_assignee",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["completed_by_user_id"],
            ["users.id"],
            name="fk_investigation_tasks_completer",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_investigation_tasks_creator",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('pending','in_progress','completed','blocked','cancelled')",
            name="ck_investigation_tasks_status",
        ),
        Index("ix_investigation_tasks_org_id", "organization_id"),
        Index("ix_investigation_tasks_case_id", "case_id"),
        Index("ix_investigation_tasks_status", "status"),
        Index("ix_investigation_tasks_assignee", "assigned_to_user_id"),
        {"comment": "Individual tasks within investigation cases"},
    )


class InvestigationNote(Base):
    """Notes and observations during investigation."""

    __tablename__ = "investigation_notes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Note content
    note_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="observation",
        comment="observation | evidence | analysis | decision | communication | ai_summary",
    )

    content: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    # AI-generated?
    is_ai_generated: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    ai_model: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    ai_prompt: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Confidentiality
    is_confidential: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    # Attachments
    attachment_ids: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Metadata
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_investigation_notes_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["case_id"],
            ["investigation_cases.id"],
            name="fk_investigation_notes_case",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["task_id"],
            ["investigation_tasks.id"],
            name="fk_investigation_notes_task",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["finding_id"],
            ["discrepancy_findings.id"],
            name="fk_investigation_notes_finding",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_investigation_notes_actor",
            ondelete="RESTRICT",
        ),
        Index("ix_investigation_notes_org_id", "organization_id"),
        Index("ix_investigation_notes_case_id", "case_id"),
        Index("ix_investigation_notes_task_id", "task_id"),
        Index("ix_investigation_notes_finding_id", "finding_id"),
        Index("ix_investigation_notes_created_at", "created_at"),
        {"comment": "Notes and observations during investigation"},
    )


class InvestigationDecision(Base):
    """Formal decision made during investigation."""

    __tablename__ = "investigation_decisions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    decision_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="confirm_discrepancy | dismiss_finding | escalate | request_info | "
        "correct_record | request_refund | issue_credit_note | adjust_allocation | "
        "contact_supplier | contact_bank | accept_exception | other",
    )

    decision: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="Summary of the decision",
    )

    rationale: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Decision maker
    decided_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    # Required actions
    requires_action: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    action_description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    action_due_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    action_assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Metadata
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_investigation_decisions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["case_id"],
            ["investigation_cases.id"],
            name="fk_investigation_decisions_case",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["finding_id"],
            ["discrepancy_findings.id"],
            name="fk_investigation_decisions_finding",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["decided_by_user_id"],
            ["users.id"],
            name="fk_investigation_decisions_actor",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["action_assigned_to_user_id"],
            ["users.id"],
            name="fk_investigation_decisions_action_assignee",
            ondelete="SET NULL",
        ),
        Index("ix_investigation_decisions_org_id", "organization_id"),
        Index("ix_investigation_decisions_case_id", "case_id"),
        Index("ix_investigation_decisions_finding_id", "finding_id"),
        Index("ix_investigation_decisions_decided_at", "decided_at"),
        {"comment": "Formal decisions made during investigations"},
    )


# =============================================================================
# CORRECTIVE ACTIONS & RESOLUTIONS
# =============================================================================


class CorrectiveAction(Base):
    """Corrective action resulting from an investigation."""

    __tablename__ = "corrective_actions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    action_id: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    action_number_normalized: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    # Action details
    action_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="correct_record | request_document | contact_supplier | request_refund | "
        "issue_credit_note | adjust_allocation | update_payment | contact_bank | "
        "escalate_external | update_procedure | other",
    )

    description: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    # Target
    target_entity_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    target_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="pending",
        comment="pending | in_progress | completed | failed | cancelled | on_hold",
    )

    # Assignment
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Due date
    due_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Completion
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    completion_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Outcome
    outcome: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Description of what was actually done",
    )

    # Financial impact of action
    financial_impact_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    financial_impact_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    # Metadata
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_corrective_actions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["case_id"],
            ["investigation_cases.id"],
            name="fk_corrective_actions_case",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["finding_id"],
            ["discrepancy_findings.id"],
            name="fk_corrective_actions_finding",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["assigned_to_user_id"],
            ["users.id"],
            name="fk_corrective_actions_assignee",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["completed_by_user_id"],
            ["users.id"],
            name="fk_corrective_actions_completer",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_corrective_actions_creator",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('pending','in_progress','completed','failed','cancelled','on_hold')",
            name="ck_corrective_actions_status",
        ),
        Index("ix_corrective_actions_org_id", "organization_id"),
        Index("ix_corrective_actions_case_id", "case_id"),
        Index("ix_corrective_actions_finding_id", "finding_id"),
        Index("ix_corrective_actions_status", "status"),
        Index("ix_corrective_actions_assignee", "assigned_to_user_id"),
        {"comment": "Corrective actions resulting from investigations"},
    )


class ResolutionRecord(Base):
    """Final resolution record for a finding or case."""

    __tablename__ = "resolution_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    resolution_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="corrected | supplier_clarified | credit_note_issued | refund_requested | "
        "allocation_adjusted | escalated | accepted_exception | closed_no_action | other",
    )

    resolution_summary: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    # Financial impact resolved
    resolved_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    resolved_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    # Resolution authority
    resolved_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    resolved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    # Approval (for high-severity resolutions)
    requires_approval: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Metadata
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_resolution_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["finding_id"],
            ["discrepancy_findings.id"],
            name="fk_resolution_records_finding",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["case_id"],
            ["investigation_cases.id"],
            name="fk_resolution_records_case",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_resolution_records_resolver",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_resolution_records_approver",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "resolution_type IN "
            "('corrected','supplier_clarified','credit_no"
            "te_issued','refund_requested',"
            "'allocation_adjusted','escalated','accepted_exception','closed_no_action','other')",
            name="ck_resolution_records_type",
        ),
        Index("ix_resolution_records_org_id", "organization_id"),
        Index("ix_resolution_records_finding_id", "finding_id"),
        Index("ix_resolution_records_case_id", "case_id"),
        Index("ix_resolution_records_resolved_at", "resolved_at"),
        {"comment": "Final resolution records for findings and cases"},
    )


# =============================================================================
# RISK ASSESSMENT & ANOMALY SCORING
# =============================================================================


class RiskAssessment(Base):
    """Risk assessment for a finding or group of findings.

    Separates severity from confidence, calculates potential exposure.
    """

    __tablename__ = "risk_assessments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Risk dimensions (independent)
    financial_risk: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="low",
        comment="informational | low | medium | high | critical",
    )

    operational_risk: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="low",
    )

    compliance_risk: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="low",
    )

    reputational_risk: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="low",
    )

    # Overall risk (calculated)
    overall_risk: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="low",
    )

    # Financial exposure
    potential_exposure_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Calculated potential financial exposure without double-counting",
    )

    exposure_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    exposure_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
    )

    exposure_calculation_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    # Exposure breakdown (to prevent double-counting)
    exposure_breakdown: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Breakdown: {confirmed_amount, potential_amount, estimated_amount, details}",
    )

    # Risk factors
    risk_factors: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of {factor, weight, evidence, description}",
    )

    # Recurrence
    is_recurring: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    recurrence_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    last_recurrence_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Metadata
    assessed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_risk_assessments_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["finding_id"],
            ["discrepancy_findings.id"],
            name="fk_risk_assessments_finding",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["case_id"],
            ["investigation_cases.id"],
            name="fk_risk_assessments_case",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["assessed_by_user_id"],
            ["users.id"],
            name="fk_risk_assessments_assessor",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "financial_risk IN ('informational','low','medium','high','critical')",
            name="ck_risk_assessments_financial_risk",
        ),
        CheckConstraint(
            "operational_risk IN ('informational','low','medium','high','critical')",
            name="ck_risk_assessments_operational_risk",
        ),
        CheckConstraint(
            "compliance_risk IN ('informational','low','medium','high','critical')",
            name="ck_risk_assessments_compliance_risk",
        ),
        CheckConstraint(
            "reputational_risk IN ('informational','low','medium','high','critical')",
            name="ck_risk_assessments_reputational_risk",
        ),
        CheckConstraint(
            "overall_risk IN ('informational','low','medium','high','critical')",
            name="ck_risk_assessments_overall_risk",
        ),
        CheckConstraint(
            (
                "exposure_confidence IS NULL OR "
                "(exposure_confidence >= 0 AND "
                "exposure_confidence <= 1)"
            ),
            name="ck_risk_assessments_exposure_confidence",
        ),
        Index("ix_risk_assessments_org_id", "organization_id"),
        Index("ix_risk_assessments_finding_id", "finding_id"),
        Index("ix_risk_assessments_case_id", "case_id"),
        Index("ix_risk_assessments_overall_risk", "overall_risk"),
        {"comment": "Risk assessments for findings and cases"},
    )


class AnomalyScore(Base):
    """Statistical anomaly score for a record or pattern.

    Separate from rule-based confidence. Purely statistical unusualness.
    """

    __tablename__ = "anomaly_scores"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Scored entity
    entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Score
    score: Mapped[Decimal] = mapped_column(
        Numeric(precision=5, scale=4),
        nullable=False,
        comment="Anomaly score (0.0-1.0, higher = more anomalous)",
    )

    method: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="isolation_forest | iqr | zscore | percentile | dbscan | lof | custom",
    )

    model_version: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    # Features used
    features: Mapped[dict] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Feature values used for scoring",
    )

    feature_names: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Baseline
    baseline_period_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    baseline_period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    baseline_statistics: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Mean, median, std, percentiles, etc.",
    )

    # Context
    detection_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Metadata
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_anomaly_scores_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["detection_run_id"],
            ["detection_runs.id"],
            name="fk_anomaly_scores_run",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["finding_id"],
            ["discrepancy_findings.id"],
            name="fk_anomaly_scores_finding",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "score >= 0 AND score <= 1",
            name="ck_anomaly_scores_score",
        ),
        Index("ix_anomaly_scores_org_id", "organization_id"),
        Index("ix_anomaly_scores_entity", "entity_type", "entity_id"),
        Index("ix_anomaly_scores_score", "score"),
        Index("ix_anomaly_scores_method", "method"),
        Index("ix_anomaly_scores_calculated_at", "calculated_at"),
        {"comment": "Statistical anomaly scores for records and patterns"},
    )


# =============================================================================
# FALSE POSITIVE MANAGEMENT & CALIBRATION
# =============================================================================


class FalsePositiveRecord(Base):
    """Record of false positive decisions for detection calibration."""

    __tablename__ = "false_positive_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    detection_result_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    detection_rule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # False positive details
    reason: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="Why this was marked as false positive",
    )

    reason_category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="business_exception | acceptable_variance | data_quality | "
        "legitimate_exception | rule_error | threshold_issue | other",
    )

    # Decision
    decided_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    # Rule adjustment suggestion
    suggested_threshold_adjustment: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=True,
    )

    suggested_rule_change: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Metadata
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_false_positive_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["detection_result_id"],
            ["detection_results.id"],
            name="fk_false_positive_records_result",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["finding_id"],
            ["discrepancy_findings.id"],
            name="fk_false_positive_records_finding",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["detection_rule_id"],
            ["detection_rules.id"],
            name="fk_false_positive_records_rule",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["decided_by_user_id"],
            ["users.id"],
            name="fk_false_positive_records_actor",
            ondelete="RESTRICT",
        ),
        Index("ix_false_positive_records_org_id", "organization_id"),
        Index("ix_false_positive_records_rule_id", "detection_rule_id"),
        Index("ix_false_positive_records_decided_at", "decided_at"),
        {"comment": "False positive decisions for detection calibration"},
    )


# =============================================================================
# AUDIT TRAIL
# =============================================================================


class DiscrepancyAuditEvent(Base):
    """Immutable audit trail for all discrepancy lifecycle events."""

    __tablename__ = "discrepancy_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Event target
    entity_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="finding | case | task | decision | action | resolution | evidence",
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Event
    event_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="created | updated | status_changed | assigned | reassigned | "
        "evidence_added | evidence_removed | note_added | decision_made | "
        "action_created | action_updated | action_completed | resolved | closed | reopened",
    )

    # Actor
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    actor_role: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    # Details
    previous_values: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    new_values: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    correlation_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # Timestamp
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_discrepancy_audit_events_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_discrepancy_audit_events_actor",
            ondelete="SET NULL",
        ),
        Index("ix_discrepancy_audit_events_org_id", "organization_id"),
        Index("ix_discrepancy_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_discrepancy_audit_events_occurred_at", "occurred_at"),
        Index("ix_discrepancy_audit_events_correlation_id", "correlation_id"),
        {"comment": "Immutable audit trail for discrepancy lifecycle"},
    )
