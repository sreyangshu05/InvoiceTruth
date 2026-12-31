"""BusinessPulse domain models.

P15-002 through P15-004 — Business Intelligence Domain Model & Analytics Architecture

STATUS: Implementation in progress.

Defines the complete business intelligence and analytics domain:

METRIC REGISTRY & CALCULATION
- MetricDefinition: Central catalog of all business metrics with formulas, provenance, versioning
- MetricVersion: Immutable snapshots of metric definitions for reproducibility
- AnalyticsDimension: Reusable analytical dimensions (time, supplier, department, currency, etc.)

ANALYTICAL DATA STORAGE
- AnalyticsSnapshot: Point-in-time metric calculations with full provenance
- AggregationRecord: Pre-computed aggregations for dashboard performance
- DataQualityIndicator: Completeness, freshness, coverage metrics per source/metric

DASHBOARDS & REPORTING
- DashboardConfiguration: User dashboard layouts with widgets, filters, sharing
- DashboardWidget: Individual widget definitions (metric, chart, table, kpi, aging, trend)
- ReportDefinition: Saved report configurations (data sources, dimensions, metrics, filters,
  grouping)
- ReportExecution: Report run history with parameters, results, performance
- ReportExport: Generated export files (PDF/CSV/XLSX) with manifests and expiry

FORECASTING & AI ANALYTICS
- ForecastRecord: Forecast predictions with confidence intervals, assumptions, model version
- BusinessInsight: AI-generated insights (trend, anomaly, correlation, recommendation)
- InsightQuery: Natural language query history with generated SQL and evidence

OPERATIONS
- AnalyticsRefreshJob: Scheduled aggregation/snapshot/forecast/quality jobs

Key design principles:
1. READ-ONLY from transactional modules — BusinessPulse never writes to authoritative
   financial records
2. Metric definitions as first-class citizens — versioned, auditable, with formula provenance
3. Calculation provenance — every dashboard value traces to AnalyticsSnapshot with source query hash
4. Decimal safety — Numeric(19,4) for amounts, Numeric(18,6) for quantities
5. Currency awareness — explicit currency on every monetary metric, exchange rates explicit
6. Tenant isolation — all records scoped to organization_id with RLS
7. Actuals vs Estimates separation — forecasts, AI insights clearly labeled and isolated
8. Data quality built-in — completeness, freshness, coverage for every analytical source
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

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
# ENUMS / CONSTANTS (as CheckConstraint values)
# =============================================================================

# MetricDefinition.metric_type: financial | operational | procurement | delivery | payment |
# discrepancy | risk | custom
# MetricDefinition.currency_treatment: single | multi_with_base | multi_explicit | none
# MetricDefinition.time_grain: daily | weekly | monthly | quarterly | annually | custom
# MetricDefinition.calculation_method: sql | python | hybrid | external
# MetricVersion.change_type: created | formula_changed | sources_changed | filters_changed |
# deprecated

# AnalyticsDimension.dimension_type: time | supplier | department | currency | category | entity |
# account | custom
# AnalyticsDimension.granularity: day | week | month | quarter | year | none

# AnalyticsSnapshot.status: computed | computing | failed | stale
# AnalyticsSnapshot.trigger_type: scheduled | manual | event_driven | backfill

# AggregationRecord.aggregation_type: daily | weekly | monthly | quarterly | annually | custom

# DashboardConfiguration.layout_type: grid | flex | canvas
# DashboardWidget.widget_type: metric | line_chart | bar_chart | stacked_chart | area_chart |
# pie_chart | waterfall_chart | table | kpi | aging | trend | gauge | heatmap
# DashboardWidget.visualization_scale: linear | log | percentage

# ReportDefinition.report_type: financial | procurement | supplier | payment | reconciliation |
# delivery | discrepancy | operational | custom
# ReportExecution.status: pending | running | completed | failed | cancelled | partial
# ReportExport.format: pdf | csv | xlsx | json
# ReportExport.status: generating | ready | expired | failed

# ForecastRecord.forecast_type: cash_flow | receivables | payables | supplier_delivery |
# supplier_dispute | procurement_cost | custom
# ForecastRecord.model_type: arima | prophet | lstm | linear_regression | exponential_smoothing |
# monte_carlo | custom
# ForecastRecord.horizon: short_term | medium_term | long_term
# ForecastRecord.status: generated | validated | superseded | archived

# BusinessInsight.insight_type: trend | anomaly | correlation | recommendation | summary |
# risk_alert
# BusinessInsight.severity: informational | low | medium | high | critical
# BusinessInsight.status: generated | reviewed | accepted | dismissed | actioned

# InsightQuery.status: completed | failed | partial | timeout

# DataQualityIndicator.check_type: completeness | freshness | coverage | consistency | accuracy |
# validity
# DataQualityIndicator.severity: informational | warning | critical

# AnalyticsRefreshJob.job_type: aggregation | snapshot | forecast | quality | insight
# AnalyticsRefreshJob.status: scheduled | running | completed | failed | disabled
# AnalyticsRefreshJob.trigger_type: cron | event | manual | dependency


# =============================================================================
# METRIC REGISTRY & CALCULATION
# =============================================================================


class MetricDefinition(Base):
    """Central catalog of all business metrics with formulas, provenance, and versioning.

    A metric definition is the authoritative specification for a business metric.
    It includes the formula, data sources, filters, currency treatment, and all
    rules needed for consistent calculation across dashboards and reports.
    """

    __tablename__ = "metric_definitions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal metric identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    # Identification
    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Machine-readable code (e.g., 'outstanding_receivables', 'supplier_on_time_rate')",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Human-readable name",
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Detailed description of what this metric measures",
    )

    # Classification
    metric_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "financial | operational | procurement | "
            "delivery | payment | discrepancy | risk | "
            "custom"
        ),
    )

    category: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Sub-category for organization (e.g., 'aging', 'performance', 'exposure')",
    )

    tags: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of tags for filtering and discovery",
    )

    # Formula & Calculation
    formula: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment=(
            "Human-readable formula (e.g., "
            "'SUM(invoice_amount - allocated_amount) "
            "WHERE due_date < now()')"
        ),
    )

    calculation_method: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="sql",
        comment="sql | python | hybrid | external",
    )

    calculation_query: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Parameterized SQL query for direct calculation (when method=sql)",
    )

    # Data Sources
    data_sources: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment=(
            "Array of source table/view names (e.g., "
            "['payment_obligations', "
            "'payment_allocations'])"
        ),
    )

    source_filters: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Default filters applied to source data (e.g., {'status': ['open', 'partial']})",
    )

    # Currency & Time
    currency_treatment: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="single",
        comment="single | multi_with_base | multi_explicit | none",
    )

    base_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
        comment="ISO 4217 base currency when currency_treatment=multi_with_base",
    )

    exchange_rate_source: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Source for exchange rates (e.g., 'ecb', 'manual', 'fx_rates_table')",
    )

    time_grain: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="monthly",
        comment="daily | weekly | monthly | quarterly | annually | custom",
    )

    time_dimension: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="period_end",
        comment=(
            "Which date field defines the period (e.g., 'due_date', 'payment_date', 'invoice_date')"
        ),
    )

    # Inclusion/Exclusion Rules
    inclusion_rules: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Rules for including records (e.g., {'status': ['open', 'partial']})",
    )

    exclusion_rules: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Rules for excluding records (e.g., {'is_deleted': True, 'is_test': True})",
    )

    # Aggregation
    aggregation_function: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="sum",
        comment="sum | avg | count | min | max | median | percentile_95 | weighted_avg",
    )

    weight_field: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Field name for weighted averages",
    )

    # Grouping & Dimensions
    default_dimensions: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Default dimension keys for grouping (e.g., ['supplier', 'currency', 'department'])"
        ),
    )

    supported_dimensions: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="List of dimension keys this metric supports",
    )

    # Data Quality & Freshness
    min_sample_size: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Minimum sample size for reliable calculation",
    )

    max_data_age_hours: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Maximum age of source data before metric considered stale",
    )

    known_limitations: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Known limitations, edge cases, or assumptions",
    )

    data_coverage_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Notes on data coverage, missing periods, or quality issues",
    )

    # Status & Access
    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    is_system: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="System metrics cannot be deleted",
    )

    required_capability: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Required capability to view this metric (e.g., 'analytics.receivables.read')",
    )

    # Ownership
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who created the metric definition",
    )

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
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
            name="fk_metric_definitions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_metric_definitions_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_metric_definitions_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "metric_type IN "
                "('financial','operational','procurement','de"
                "livery','payment','discrepancy','risk','cust"
                "om')"
            ),
            name="ck_metric_definitions_type",
        ),
        CheckConstraint(
            "currency_treatment IN ('single','multi_with_base','multi_explicit','none')",
            name="ck_metric_definitions_currency_treatment",
        ),
        CheckConstraint(
            "time_grain IN ('daily','weekly','monthly','quarterly','annually','custom')",
            name="ck_metric_definitions_time_grain",
        ),
        CheckConstraint(
            "calculation_method IN ('sql','python','hybrid','external')",
            name="ck_metric_definitions_calc_method",
        ),
        CheckConstraint(
            (
                "aggregation_function IN "
                "('sum','avg','count','min','max','median','p"
                "ercentile_95','weighted_avg')"
            ),
            name="ck_metric_definitions_agg_func",
        ),
        UniqueConstraint(
            "organization_id",
            "code",
            name="uq_metric_definitions_org_code",
        ),
        Index("ix_metric_definitions_org_id", "organization_id"),
        Index("ix_metric_definitions_type", "metric_type"),
        Index("ix_metric_definitions_active", "is_active"),
        {"comment": "Central metric catalog — authoritative definitions for all business metrics"},
    )

    def __repr__(self) -> str:
        return (
            f"<MetricDefinition code={self.code} type={self.metric_type} active={self.is_active}>"
        )


class MetricVersion(Base):
    """Immutable snapshots of metric definitions for reproducibility and audit.

    Every change to a metric definition creates a new version. Versions are
    never modified after creation. This ensures historical calculations
    remain reproducible and auditable.
    """

    __tablename__ = "metric_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    metric_definition_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    version_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        comment="Monotonically increasing version number",
    )

    change_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="created | formula_changed | sources_changed | filters_changed | deprecated",
    )

    change_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Complete snapshot of the definition at this version
    formula_snapshot: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    calculation_method_snapshot: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    calculation_query_snapshot: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    data_sources_snapshot: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
    )

    source_filters_snapshot: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    currency_treatment_snapshot: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    base_currency_snapshot: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    time_grain_snapshot: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    inclusion_rules_snapshot: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    exclusion_rules_snapshot: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    aggregation_function_snapshot: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    default_dimensions_snapshot: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    known_limitations_snapshot: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        comment="When this version becomes effective",
    )

    effective_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When this version is superseded (null = current)",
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["metric_definition_id"],
            ["metric_definitions.id"],
            name="fk_metric_versions_definition",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_metric_versions_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "change_type IN "
                "('created','formula_changed','sources_change"
                "d','filters_changed','deprecated')"
            ),
            name="ck_metric_versions_change_type",
        ),
        CheckConstraint(
            "version_number >= 1",
            name="ck_metric_versions_version_positive",
        ),
        UniqueConstraint(
            "metric_definition_id",
            "version_number",
            name="uq_metric_versions_def_version",
        ),
        Index("ix_metric_versions_definition_id", "metric_definition_id"),
        Index("ix_metric_versions_effective", "effective_from", "effective_until"),
        {"comment": "Immutable metric definition versions for reproducibility and audit"},
    )


class AnalyticsDimension(Base):
    """Reusable analytical dimensions for grouping, filtering, and drill-down.

    Dimensions define the analytical axes (time, supplier, department, etc.)
    that can be applied across multiple metrics. They support hierarchies
    and attributes for rich drill-down capabilities.
    """

    __tablename__ = "analytics_dimensions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Identification
    dimension_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Machine-readable key (e.g., 'supplier', 'department', 'currency', 'time_month')",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Classification
    dimension_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="time | supplier | department | currency | category | entity | account | custom",
    )

    granularity: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="none",
        comment="day | week | month | quarter | year | none",
    )

    # Source mapping
    source_table: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Transactional table this dimension maps to",
    )

    source_column: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Column in source table for the dimension value",
    )

    source_join_key: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="FK column for joining to source table",
    )

    # Hierarchy support
    parent_dimension_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Parent dimension for hierarchical drill-down",
    )

    hierarchy_path: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
        comment="Materialized path for hierarchy (e.g., '/finance/ap/team-a')",
    )

    hierarchy_level: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    # Attributes (JSONB for flexible schema)
    attributes: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Additional attributes (e.g., {'currency': 'USD', 'is_active': true})",
    )

    # Display
    display_format: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Format hint for UI (e.g., 'currency', 'percentage', 'date', 'supplier_name')",
    )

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
            name="fk_analytics_dimensions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["parent_dimension_id"],
            ["analytics_dimensions.id"],
            name="fk_analytics_dimensions_parent",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_analytics_dimensions_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "dimension_type IN "
                "('time','supplier','department','currency','"
                "category','entity','account','custom')"
            ),
            name="ck_analytics_dimensions_type",
        ),
        CheckConstraint(
            "granularity IN ('day','week','month','quarter','year','none')",
            name="ck_analytics_dimensions_granularity",
        ),
        UniqueConstraint(
            "organization_id",
            "dimension_key",
            name="uq_analytics_dimensions_org_key",
        ),
        Index("ix_analytics_dimensions_org_id", "organization_id"),
        Index("ix_analytics_dimensions_type", "dimension_type"),
        Index("ix_analytics_dimensions_hierarchy", "parent_dimension_id"),
        {"comment": "Reusable analytical dimensions for grouping, filtering, and drill-down"},
    )


# =============================================================================
# ANALYTICAL DATA STORAGE
# =============================================================================


class AnalyticsSnapshot(Base):
    """Point-in-time metric calculation with full provenance.

    Every metric calculation creates a snapshot recording the value,
    the exact query used, the data freshness, and all parameters.
    This enables audit, reproducibility, and historical comparison.
    """

    __tablename__ = "analytics_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    metric_definition_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    metric_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Version of metric definition used for this calculation",
    )

    # Period
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Currency
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        comment="ISO 4217 currency of the calculated value",
    )

    exchange_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=True,
        comment="Exchange rate to base currency if applicable",
    )

    base_currency_value: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Value converted to base currency",
    )

    # Calculated Value
    value: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        comment="Calculated metric value",
    )

    sample_size: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Number of source records included in calculation",
    )

    # Data Quality
    data_freshness_hours: Mapped[float | None] = mapped_column(
        Numeric(precision=10, scale=2),
        nullable=True,
        comment="Age of oldest source record in hours",
    )

    completeness_pct: Mapped[float | None] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=True,
        comment="Estimated data completeness percentage (0-100)",
    )

    coverage_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Performance
    calculation_duration_ms: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Provenance
    source_query_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 hash of the exact query used for calculation",
    )

    source_query: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Full query text (optional, for debugging)",
    )

    trigger_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="scheduled",
        comment="scheduled | manual | event_driven | backfill",
    )

    triggered_by: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Job ID, user ID, or event correlation ID",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="computed",
        comment="computed | computing | failed | stale",
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Dimension values (for grouped calculations)
    dimension_values: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Dimension key->value pairs for this snapshot "
            "(e.g., {'supplier': 'ACME Corp', 'currency': "
            "'USD'})"
        ),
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
            name="fk_analytics_snapshots_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["metric_definition_id"],
            ["metric_definitions.id"],
            name="fk_analytics_snapshots_metric",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["metric_version_id"],
            ["metric_versions.id"],
            name="fk_analytics_snapshots_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('computed','computing','failed','stale')",
            name="ck_analytics_snapshots_status",
        ),
        CheckConstraint(
            "trigger_type IN ('scheduled','manual','event_driven','backfill')",
            name="ck_analytics_snapshots_trigger",
        ),
        Index(
            "ix_analytics_snapshots_org_metric_period",
            "organization_id",
            "metric_definition_id",
            "period_start",
            "period_end",
        ),
        Index("ix_analytics_snapshots_org_period", "organization_id", "period_start", "period_end"),
        Index("ix_analytics_snapshots_metric_version", "metric_version_id"),
        Index("ix_analytics_snapshots_currency", "currency"),
        Index("ix_analytics_snapshots_dimensions", "dimension_values"),
        Index("ix_analytics_snapshots_created", "created_at"),
        {"comment": "Point-in-time metric calculations with full calculation provenance"},
    )


class AggregationRecord(Base):
    """Pre-computed aggregations for high-performance dashboards.

    These are materialized summary records computed by scheduled jobs.
    They trade freshness for query performance on large datasets.
    """

    __tablename__ = "aggregation_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Aggregation identity
    aggregation_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="daily | weekly | monthly | quarterly | annually | custom",
    )

    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Dimensions (key->value pairs)
    dimension_keys: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment=(
            "Dimension key->value pairs (e.g., "
            "{'supplier': 'ACME', 'currency': 'USD', "
            "'department': 'IT'})"
        ),
    )

    dimension_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 hash of dimension_keys for fast lookup",
    )

    # Metric values (metric_code -> value with metadata)
    metric_values: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment=(
            "Map of metric_code -> {value, sample_size, "
            "currency, base_currency_value, "
            "freshness_hours}"
        ),
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    record_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        comment="Number of source records aggregated",
    )

    # Data quality
    completeness_pct: Mapped[float | None] = mapped_column(
        Numeric(precision=5, scale=2),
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
            name="fk_aggregation_records_org",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "aggregation_type IN ('daily','weekly','monthly','quarterly','annually','custom')",
            name="ck_aggregation_records_type",
        ),
        UniqueConstraint(
            "organization_id",
            "aggregation_type",
            "period_start",
            "period_end",
            "dimension_hash",
            name="uq_aggregation_records_unique",
        ),
        Index("ix_aggregation_records_org_period", "organization_id", "period_start", "period_end"),
        Index(
            "ix_aggregation_records_type_period", "aggregation_type", "period_start", "period_end"
        ),
        Index("ix_aggregation_records_dimensions", "dimension_hash"),
        {"comment": "Pre-computed aggregations for high-performance dashboard queries"},
    )


class DataQualityIndicator(Base):
    """Data quality metrics for analytical sources.

    Tracks completeness, freshness, coverage, and consistency
    of source data used for metric calculations.
    """

    __tablename__ = "data_quality_indicators"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Source identification
    data_source: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment=(
            "Transactional table or view name (e.g., 'payment_obligations', 'purchase_invoices')"
        ),
    )

    metric_definition_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment=(
            "Specific metric this quality indicator "
            "applies to (null = all metrics using this "
            "source)"
        ),
    )

    # Dimension scope
    dimension_keys: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Dimension filters for scoped quality check",
    )

    # Quality metrics
    check_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="completeness | freshness | coverage | consistency | accuracy | validity",
    )

    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="informational",
        comment="informational | warning | critical",
    )

    # Measurements
    completeness_pct: Mapped[float | None] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=True,
        comment="Percentage of expected records present (0-100)",
    )

    freshness_hours: Mapped[float | None] = mapped_column(
        Numeric(precision=10, scale=2),
        nullable=True,
        comment="Age of most recent record in hours",
    )

    expected_record_count: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    actual_record_count: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    sample_size: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Issues found
    issues: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of detected issues with details",
    )

    # Timing
    period_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_refresh_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    next_check_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_data_quality_indicators_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["metric_definition_id"],
            ["metric_definitions.id"],
            name="fk_data_quality_indicators_metric",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            (
                "check_type IN "
                "('completeness','freshness','coverage','cons"
                "istency','accuracy','validity')"
            ),
            name="ck_data_quality_check_type",
        ),
        CheckConstraint(
            "severity IN ('informational','warning','critical')",
            name="ck_data_quality_severity",
        ),
        Index("ix_data_quality_org_source", "organization_id", "data_source"),
        Index("ix_data_quality_metric", "metric_definition_id"),
        Index("ix_data_quality_severity", "severity"),
        Index("ix_data_quality_refresh", "last_refresh_at"),
        {
            "comment": (
                "Data quality metrics for analytical sources — completeness, freshness, coverage"
            )
        },
    )


# =============================================================================
# DASHBOARDS & REPORTING
# =============================================================================


class DashboardConfiguration(Base):
    """User dashboard layouts with widgets, filters, and sharing."""

    __tablename__ = "dashboard_configurations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Dashboard owner",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Layout
    layout_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="grid",
        comment="grid | flex | canvas",
    )

    layout_config: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Layout-specific configuration (columns, row_height, etc.)",
    )

    # Global filters applied to all widgets
    global_filters: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Default filters for all widgets (e.g., {'period': 'current_month', 'currency': 'USD'})"
        ),
    )

    # Date range defaults
    default_period_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    default_period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    default_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    # Sharing
    is_default: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Default dashboard for user",
    )

    is_shared: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    shared_with: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="List of {user_id|role_id, permission: 'view'|'edit'} for shared access",
    )

    # Tags
    tags: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Status
    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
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
            name="fk_dashboard_configurations_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_dashboard_configurations_owner",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_dashboard_configurations_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_dashboard_configurations_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "layout_type IN ('grid','flex','canvas')",
            name="ck_dashboard_configurations_layout",
        ),
        UniqueConstraint(
            "organization_id",
            "user_id",
            "name",
            name="uq_dashboard_configurations_user_name",
        ),
        Index("ix_dashboard_configurations_org_user", "organization_id", "user_id"),
        Index("ix_dashboard_configurations_shared", "is_shared"),
        {"comment": "User dashboard layouts with widgets, filters, and sharing"},
    )


class DashboardWidget(Base):
    """Individual widget definitions within a dashboard."""

    __tablename__ = "dashboard_widgets"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    dashboard_configuration_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Widget type and metric
    widget_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "metric | line_chart | bar_chart | "
            "stacked_chart | area_chart | pie_chart | "
            "waterfall_chart | table | kpi | aging | "
            "trend | gauge | heatmap"
        ),
    )

    metric_definition_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Primary metric for this widget (null for multi-metric widgets)",
    )

    # Visualization configuration
    visualization_config: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Type-specific config (colors, axes, legends, thresholds, etc.)",
    )

    visualization_scale: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="linear",
        comment="linear | log | percentage",
    )

    # Widget-specific filters (override global)
    filters: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Dimensions for grouping
    group_by_dimensions: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Title and display
    title: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    subtitle: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    # Position (for grid/flex layouts)
    position_x: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    position_y: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    width: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=4,
    )

    height: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=3,
    )

    min_width: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    min_height: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Behavior
    is_enabled: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    refresh_interval_seconds: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Auto-refresh interval (null = manual only)",
    )

    drill_down_dashboard_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Dashboard to navigate to on drill-down",
    )

    drill_down_filters: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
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
            ["dashboard_configuration_id"],
            ["dashboard_configurations.id"],
            name="fk_dashboard_widgets_config",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["metric_definition_id"],
            ["metric_definitions.id"],
            name="fk_dashboard_widgets_metric",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["drill_down_dashboard_id"],
            ["dashboard_configurations.id"],
            name="fk_dashboard_widgets_drilldown",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "widget_type IN "
                "('metric','line_chart','bar_chart','stacked_"
                "chart','area_chart','pie_chart','waterfall_c"
                "hart','table','kpi','aging','trend','gauge',"
                "'heatmap')"
            ),
            name="ck_dashboard_widgets_type",
        ),
        CheckConstraint(
            "visualization_scale IN ('linear','log','percentage')",
            name="ck_dashboard_widgets_scale",
        ),
        CheckConstraint(
            "width >= 1 AND height >= 1",
            name="ck_dashboard_widgets_size_positive",
        ),
        Index("ix_dashboard_widgets_config", "dashboard_configuration_id"),
        Index("ix_dashboard_widgets_metric", "metric_definition_id"),
        {"comment": "Individual widget definitions within a dashboard"},
    )


class ReportDefinition(Base):
    """Saved report configurations for reusable, parameterized reports."""

    __tablename__ = "report_definitions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Identification
    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Machine-readable code (e.g., 'monthly_ap_aging', 'supplier_performance_qbr')",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    report_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="custom",
        comment=(
            "financial | procurement | supplier | payment "
            "| reconciliation | delivery | discrepancy | "
            "operational | custom"
        ),
    )

    # Data sources
    data_sources: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Array of source tables/views",
    )

    # Dimensions (grouping)
    dimensions: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Dimension keys for grouping (e.g., ['supplier', 'currency', 'month'])",
    )

    # Metrics
    metrics: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Array of {metric_code, aggregation, label, format, filters} objects",
    )

    # Filters
    available_filters: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Available filter definitions with types, defaults, options",
    )

    default_filters: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Grouping & Sorting
    grouping: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Group by dimension keys",
    )

    sorting: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of {field, direction: 'asc'|'desc'} objects",
    )

    # Totals & Subtotals
    show_totals: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    show_subtotals: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    subtotal_dimensions: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Pagination
    page_size: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=50,
    )

    max_page_size: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1000,
    )

    # Export options
    available_formats: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=["csv", "xlsx"],
    )

    # Permissions
    required_capability: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    is_template: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    template_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Ownership
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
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
            name="fk_report_definitions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_report_definitions_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_report_definitions_updater",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["template_source_id"],
            ["report_definitions.id"],
            name="fk_report_definitions_template",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "report_type IN "
                "('financial','procurement','supplier','payme"
                "nt','reconciliation','delivery','discrepancy"
                "','operational','custom')"
            ),
            name="ck_report_definitions_type",
        ),
        UniqueConstraint(
            "organization_id",
            "code",
            name="uq_report_definitions_org_code",
        ),
        Index("ix_report_definitions_org_id", "organization_id"),
        Index("ix_report_definitions_type", "report_type"),
        Index("ix_report_definitions_template", "is_template"),
        {"comment": "Saved report configurations for reusable, parameterized reports"},
    )


class ReportExecution(Base):
    """Report run history with parameters, results, and performance."""

    __tablename__ = "report_executions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    report_definition_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Parameters
    parameters: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Runtime parameters (filters, date ranges, etc.)",
    )

    filters_applied: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Status & Performance
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="pending | running | completed | failed | cancelled | partial",
    )

    row_count: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    execution_duration_ms: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Results
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Summary statistics (totals, counts, min/max per metric)",
    )

    result_preview: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="First N rows for preview",
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Output
    output_format: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
    )

    # Timing
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Idempotency
    idempotency_key: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["report_definition_id"],
            ["report_definitions.id"],
            name="fk_report_executions_definition",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_report_executions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_report_executions_user",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('pending','running','completed','failed','cancelled','partial')",
            name="ck_report_executions_status",
        ),
        Index("ix_report_executions_definition", "report_definition_id"),
        Index("ix_report_executions_org_user", "organization_id", "user_id"),
        Index("ix_report_executions_status", "status"),
        Index("ix_report_executions_started", "started_at"),
        {"comment": "Report run history with parameters, results, and performance"},
    )


class ReportExport(Base):
    """Generated export files with manifests and expiry."""

    __tablename__ = "report_exports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    report_execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # File info
    file_path: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        comment="Storage path or URL for the export file",
    )

    file_size_bytes: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 checksum for integrity verification",
    )

    format: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="pdf | csv | xlsx | json",
    )

    # Manifest
    manifest: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Export manifest with row counts, checksums per sheet, column definitions",
    )

    # Expiry & Access
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="generating",
        comment="generating | ready | expired | failed",
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    download_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    max_downloads: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Access control
    allowed_user_ids: Mapped[list[uuid.UUID] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    allowed_role_ids: Mapped[list[uuid.UUID] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["report_execution_id"],
            ["report_executions.id"],
            name="fk_report_exports_execution",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_report_exports_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name="fk_report_exports_requester",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('generating','ready','expired','failed')",
            name="ck_report_exports_status",
        ),
        CheckConstraint(
            "format IN ('pdf','csv','xlsx','json')",
            name="ck_report_exports_format",
        ),
        Index("ix_report_exports_execution", "report_execution_id"),
        Index("ix_report_exports_org_status", "organization_id", "status"),
        Index("ix_report_exports_expires", "expires_at"),
        {"comment": "Generated export files with manifests and expiry"},
    )


# =============================================================================
# FORECASTING & AI ANALYTICS
# =============================================================================


class ForecastRecord(Base):
    """Forecast predictions with confidence intervals, assumptions, and model version."""

    __tablename__ = "forecast_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Forecast identity
    forecast_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "cash_flow | receivables | payables | "
            "supplier_delivery | supplier_dispute | "
            "procurement_cost | custom"
        ),
    )

    model_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "arima | prophet | lstm | linear_regression | "
            "exponential_smoothing | monte_carlo | custom"
        ),
    )

    model_version: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Model version identifier for reproducibility",
    )

    horizon: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="short_term | medium_term | long_term",
    )

    # Period
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Currency
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    # Predicted values
    predicted_value: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        comment="Point forecast",
    )

    confidence_interval_lower: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Lower bound of confidence interval",
    )

    confidence_interval_upper: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Upper bound of confidence interval",
    )

    confidence_level: Mapped[float] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=False,
        default=Decimal("95.00"),
        comment="Confidence level percentage (e.g., 95.00)",
    )

    # Assumptions & Inputs
    assumptions: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Key assumptions (e.g., "
            "'customer_payment_delay_days': 30, "
            "'supplier_payment_delay_days': 45)"
        ),
    )

    input_snapshots: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="References to AnalyticsSnapshot IDs used as inputs",
    )

    scenario_parameters: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Scenario-specific parameters for what-if analysis",
    )

    # Model performance metrics (if available)
    mae: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Mean Absolute Error on validation set",
    )

    rmse: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Root Mean Square Error on validation set",
    )

    mape: Mapped[float | None] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=True,
        comment="Mean Absolute Percentage Error on validation set",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="generated",
        comment="generated | validated | superseded | archived",
    )

    validated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    validated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    superseded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Metadata
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    generated_by: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="system",
        comment="system | user:{user_id} | scheduled_job",
    )

    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_forecast_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["validated_by_user_id"],
            ["users.id"],
            name="fk_forecast_records_validator",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["superseded_by_id"],
            ["forecast_records.id"],
            name="fk_forecast_records_superseded",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "forecast_type IN "
                "('cash_flow','receivables','payables','suppl"
                "ier_delivery','supplier_dispute','procuremen"
                "t_cost','custom')"
            ),
            name="ck_forecast_records_type",
        ),
        CheckConstraint(
            (
                "model_type IN "
                "('arima','prophet','lstm','linear_regression"
                "','exponential_smoothing','monte_carlo','cus"
                "tom')"
            ),
            name="ck_forecast_records_model",
        ),
        CheckConstraint(
            "horizon IN ('short_term','medium_term','long_term')",
            name="ck_forecast_records_horizon",
        ),
        CheckConstraint(
            "status IN ('generated','validated','superseded','archived')",
            name="ck_forecast_records_status",
        ),
        CheckConstraint(
            "confidence_level >= 0 AND confidence_level <= 100",
            name="ck_forecast_records_confidence",
        ),
        Index(
            "ix_forecast_records_org_type_period",
            "organization_id",
            "forecast_type",
            "period_start",
            "period_end",
        ),
        Index("ix_forecast_records_model", "model_type", "model_version"),
        Index("ix_forecast_records_status", "status"),
        {
            "comment": (
                "Forecast predictions with confidence intervals, assumptions, and model version"
            )
        },
    )


class BusinessInsight(Base):
    """AI-generated business insights with evidence grounding."""

    __tablename__ = "business_insights"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Insight identity
    insight_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="trend | anomaly | correlation | recommendation | summary | risk_alert",
    )

    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="informational",
        comment="informational | low | medium | high | critical",
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    narrative: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="Human-readable insight narrative",
    )

    # Evidence grounding
    supporting_metrics: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Array of {metric_code, value, period, change_pct, direction} supporting this insight"
        ),
    )

    evidence_records: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of {source_table, record_id, field, value} evidence records",
    )

    confidence_score: Mapped[float] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=False,
        default=Decimal("0.00"),
        comment="Model confidence 0-100",
    )

    # Context
    period_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    affected_dimensions: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Dimensions this insight applies to (e.g., "
            "{'supplier': 'ACME Corp', 'category': "
            "'discrepancy'})"
        ),
    )

    # Limitations
    limitations: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Known limitations, missing data, or assumptions",
    )

    data_quality_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Review workflow
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="generated",
        comment="generated | reviewed | accepted | dismissed | actioned",
    )

    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    review_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Actions
    action_taken: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    action_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    action_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Metadata
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    generated_by: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="ai_engine",
        comment="ai_engine | user:{user_id} | scheduled_job",
    )

    model_version: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_business_insights_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reviewed_by_user_id"],
            ["users.id"],
            name="fk_business_insights_reviewer",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["action_by_user_id"],
            ["users.id"],
            name="fk_business_insights_actor",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "insight_type IN "
                "('trend','anomaly','correlation','recommenda"
                "tion','summary','risk_alert')"
            ),
            name="ck_business_insights_type",
        ),
        CheckConstraint(
            "severity IN ('informational','low','medium','high','critical')",
            name="ck_business_insights_severity",
        ),
        CheckConstraint(
            "status IN ('generated','reviewed','accepted','dismissed','actioned')",
            name="ck_business_insights_status",
        ),
        CheckConstraint(
            "confidence_score >= 0 AND confidence_score <= 100",
            name="ck_business_insights_confidence",
        ),
        Index("ix_business_insights_org_type", "organization_id", "insight_type"),
        Index("ix_business_insights_status", "status"),
        Index("ix_business_insights_severity", "severity"),
        Index("ix_business_insights_generated", "generated_at"),
        {"comment": "AI-generated business insights with evidence grounding and review workflow"},
    )


class InsightQuery(Base):
    """Natural language query history with generated SQL and evidence."""

    __tablename__ = "insight_queries"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    query_text: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="Original natural language query",
    )

    # Generated SQL
    generated_sql: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Generated query with {sql, parameters, tables_accessed, estimated_cost}",
    )

    executed_sql: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Actually executed query (may differ from generated due to safety rewrites)",
    )

    # Results
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Summary of results (row count, key metrics, sample rows)",
    )

    result_row_count: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Performance
    execution_duration_ms: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="completed",
        comment="completed | failed | partial | timeout",
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Safety
    tables_accessed: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="List of tables accessed by the query",
    )

    permissions_checked: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Capabilities checked before execution",
    )

    # Feedback
    user_rating: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="1-5 rating from user",
    )

    user_feedback: Mapped[str | None] = mapped_column(
        Text(),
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
            name="fk_insight_queries_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_insight_queries_user",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('completed','failed','partial','timeout')",
            name="ck_insight_queries_status",
        ),
        Index("ix_insight_queries_org_user", "organization_id", "user_id"),
        Index("ix_insight_queries_status", "status"),
        Index("ix_insight_queries_created", "created_at"),
        {"comment": "Natural language query history with generated SQL and evidence"},
    )


# =============================================================================
# OPERATIONS
# =============================================================================


class AnalyticsRefreshJob(Base):
    """Scheduled aggregation/snapshot/forecast/quality jobs."""

    __tablename__ = "analytics_refresh_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Job identity
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    job_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="aggregation | snapshot | forecast | quality | insight",
    )

    # Schedule
    schedule_type: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="cron",
        comment="cron | event | manual | dependency",
    )

    cron_expression: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Cron expression for scheduled runs",
    )

    event_trigger: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Event type that triggers this job (e.g., 'payment_received', 'invoice_approved')",
    )

    depends_on_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Job that must complete before this one runs",
    )

    # Target
    target_metrics: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Metric codes to refresh (null = all active metrics)",
    )

    target_dimensions: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    aggregation_types: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Aggregation types to compute (e.g., ['daily', 'monthly'])",
    )

    # Configuration
    lookback_days: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="How many days back to recompute",
    )

    max_calculation_duration_seconds: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=3600,
    )

    # Status
    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="scheduled",
        comment="scheduled | running | completed | failed | disabled",
    )

    last_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_duration_ms: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    last_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="success | failed | partial",
    )

    last_error: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    next_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    run_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    failure_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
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
            name="fk_analytics_refresh_jobs_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["depends_on_job_id"],
            ["analytics_refresh_jobs.id"],
            name="fk_analytics_refresh_jobs_depends",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_analytics_refresh_jobs_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "job_type IN ('aggregation','snapshot','forecast','quality','insight')",
            name="ck_analytics_refresh_jobs_type",
        ),
        CheckConstraint(
            "schedule_type IN ('cron','event','manual','dependency')",
            name="ck_analytics_refresh_jobs_schedule",
        ),
        CheckConstraint(
            "status IN ('scheduled','running','completed','failed','disabled')",
            name="ck_analytics_refresh_jobs_status",
        ),
        Index("ix_analytics_refresh_jobs_org_active", "organization_id", "is_active"),
        Index("ix_analytics_refresh_jobs_next_run", "next_run_at"),
        Index("ix_analytics_refresh_jobs_depends", "depends_on_job_id"),
        {"comment": "Scheduled aggregation/snapshot/forecast/quality jobs"},
    )


# Export all models
__all__ = [
    # Metric Registry
    "MetricDefinition",
    "MetricVersion",
    "AnalyticsDimension",
    # Analytical Data
    "AnalyticsSnapshot",
    "AggregationRecord",
    "DataQualityIndicator",
    # Dashboards
    "DashboardConfiguration",
    "DashboardWidget",
    # Reporting
    "ReportDefinition",
    "ReportExecution",
    "ReportExport",
    # Forecasting & AI
    "ForecastRecord",
    "BusinessInsight",
    "InsightQuery",
    # Operations
    "AnalyticsRefreshJob",
]
