"""BusinessPulse Analytics Platform.

P15-004 — BusinessPulse Database Schema & Migration Implementation

Revision ID: 0024
Revises: 0023_evidencevault
Create Date: 2026-12-15

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

# revision identifiers, used by Alembic.
revision = "0024"
down_revision = "0023_evidencevault"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =============================================================================
    # METRIC REGISTRY & CALCULATION
    # =============================================================================

    op.create_table(
        "metric_definitions",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal metric identifier",
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "code",
            sa.String(64),
            nullable=False,
            comment="Machine-readable code (e.g., 'outstanding_receivables', 'supplier_on_time_rate')",
        ),
        sa.Column(
            "name",
            sa.String(255),
            nullable=False,
            comment="Human-readable name",
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
            comment="Detailed description of what this metric measures",
        ),
        sa.Column(
            "metric_type",
            sa.String(32),
            nullable=False,
            comment="financial | operational | procurement | delivery | payment | discrepancy | risk | custom",
        ),
        sa.Column(
            "category",
            sa.String(64),
            nullable=True,
            comment="Sub-category for organization (e.g., 'aging', 'performance', 'exposure')",
        ),
        sa.Column(
            "tags",
            JSONB(),
            nullable=True,
            comment="Array of tags for filtering and discovery",
        ),
        sa.Column(
            "formula",
            sa.Text(),
            nullable=False,
            comment="Human-readable formula (e.g., 'SUM(invoice_amount - allocated_amount) WHERE due_date < now()')",
        ),
        sa.Column(
            "calculation_method",
            sa.String(32),
            nullable=False,
            server_default="sql",
            comment="sql | python | hybrid | external",
        ),
        sa.Column(
            "calculation_query",
            sa.Text(),
            nullable=True,
            comment="Parameterized SQL query for direct calculation (when method=sql)",
        ),
        sa.Column(
            "data_sources",
            JSONB(),
            nullable=False,
            server_default="[]",
            comment="Array of source table/view names (e.g., ['payment_obligations', 'payment_allocations'])",
        ),
        sa.Column(
            "source_filters",
            JSONB(),
            nullable=True,
            comment="Default filters applied to source data (e.g., {'status': ['open', 'partial']})",
        ),
        sa.Column(
            "currency_treatment",
            sa.String(32),
            nullable=False,
            server_default="single",
            comment="single | multi_with_base | multi_explicit | none",
        ),
        sa.Column(
            "base_currency",
            sa.String(3),
            nullable=True,
            comment="ISO 4217 base currency when currency_treatment=multi_with_base",
        ),
        sa.Column(
            "exchange_rate_source",
            sa.String(64),
            nullable=True,
            comment="Source for exchange rates (e.g., 'ecb', 'manual', 'fx_rates_table')",
        ),
        sa.Column(
            "time_grain",
            sa.String(32),
            nullable=False,
            server_default="monthly",
            comment="daily | weekly | monthly | quarterly | annually | custom",
        ),
        sa.Column(
            "time_dimension",
            sa.String(64),
            nullable=False,
            server_default="period_end",
            comment="Which date field defines the period (e.g., 'due_date', 'payment_date', 'invoice_date')",
        ),
        sa.Column(
            "inclusion_rules",
            JSONB(),
            nullable=True,
            comment="Rules for including records (e.g., {'status': ['open', 'partial']})",
        ),
        sa.Column(
            "exclusion_rules",
            JSONB(),
            nullable=True,
            comment="Rules for excluding records (e.g., {'is_deleted': True, 'is_test': True})",
        ),
        sa.Column(
            "aggregation_function",
            sa.String(32),
            nullable=False,
            server_default="sum",
            comment="sum | avg | count | min | max | median | percentile_95 | weighted_avg",
        ),
        sa.Column(
            "weight_field",
            sa.String(64),
            nullable=True,
            comment="Field name for weighted averages",
        ),
        sa.Column(
            "default_dimensions",
            JSONB(),
            nullable=True,
            comment="Default dimension keys for grouping (e.g., ['supplier', 'currency', 'department'])",
        ),
        sa.Column(
            "supported_dimensions",
            JSONB(),
            nullable=True,
            comment="List of dimension keys this metric supports",
        ),
        sa.Column(
            "min_sample_size",
            sa.Integer(),
            nullable=True,
            comment="Minimum sample size for reliable calculation",
        ),
        sa.Column(
            "max_data_age_hours",
            sa.Integer(),
            nullable=True,
            comment="Maximum age of source data before metric considered stale",
        ),
        sa.Column(
            "known_limitations",
            sa.Text(),
            nullable=True,
            comment="Known limitations, edge cases, or assumptions",
        ),
        sa.Column(
            "data_coverage_notes",
            sa.Text(),
            nullable=True,
            comment="Notes on data coverage, missing periods, or quality issues",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "is_system",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
            comment="System metrics cannot be deleted",
        ),
        sa.Column(
            "required_capability",
            sa.String(64),
            nullable=True,
            comment="Required capability to view this metric (e.g., 'analytics.receivables.read')",
        ),
        sa.Column(
            "created_by_user_id",
            UUID(as_uuid=True),
            nullable=False,
            comment="User who created the metric definition",
        ),
        sa.Column(
            "updated_by_user_id",
            UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_foreign_key(
        "fk_metric_definitions_org",
        "metric_definitions",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_metric_definitions_creator",
        "metric_definitions",
        "users",
        ["created_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_metric_definitions_updater",
        "metric_definitions",
        "users",
        ["updated_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_check_constraint(
        "ck_metric_definitions_type",
        "metric_definitions",
        "metric_type IN ('financial','operational','procurement','delivery','payment','discrepancy','risk','custom')",
    )
    op.create_check_constraint(
        "ck_metric_definitions_currency_treatment",
        "metric_definitions",
        "currency_treatment IN ('single','multi_with_base','multi_explicit','none')",
    )
    op.create_check_constraint(
        "ck_metric_definitions_time_grain",
        "metric_definitions",
        "time_grain IN ('daily','weekly','monthly','quarterly','annually','custom')",
    )
    op.create_check_constraint(
        "ck_metric_definitions_calc_method",
        "metric_definitions",
        "calculation_method IN ('sql','python','hybrid','external')",
    )
    op.create_check_constraint(
        "ck_metric_definitions_agg_func",
        "metric_definitions",
        "aggregation_function IN ('sum','avg','count','min','max','median','percentile_95','weighted_avg')",
    )

    op.create_unique_constraint(
        "uq_metric_definitions_org_code",
        "metric_definitions",
        ["organization_id", "code"],
    )

    op.create_index("ix_metric_definitions_org_id", "metric_definitions", ["organization_id"])
    op.create_index("ix_metric_definitions_type", "metric_definitions", ["metric_type"])
    op.create_index("ix_metric_definitions_active", "metric_definitions", ["is_active"])
    op.execute("COMMENT ON TABLE metric_definitions IS 'Central metric catalog — authoritative definitions for all business metrics'")


    # Metric Versions
    op.create_table(
        "metric_versions",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "metric_definition_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "version_number",
            sa.Integer(),
            nullable=False,
            comment="Monotonically increasing version number",
        ),
        sa.Column(
            "change_type",
            sa.String(32),
            nullable=False,
            comment="created | formula_changed | sources_changed | filters_changed | deprecated",
        ),
        sa.Column(
            "change_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "formula_snapshot",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "calculation_method_snapshot",
            sa.String(32),
            nullable=False,
        ),
        sa.Column(
            "calculation_query_snapshot",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "data_sources_snapshot",
            JSONB(),
            nullable=False,
        ),
        sa.Column(
            "source_filters_snapshot",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "currency_treatment_snapshot",
            sa.String(32),
            nullable=False,
        ),
        sa.Column(
            "base_currency_snapshot",
            sa.String(3),
            nullable=True,
        ),
        sa.Column(
            "time_grain_snapshot",
            sa.String(32),
            nullable=False,
        ),
        sa.Column(
            "inclusion_rules_snapshot",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "exclusion_rules_snapshot",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "aggregation_function_snapshot",
            sa.String(32),
            nullable=False,
        ),
        sa.Column(
            "default_dimensions_snapshot",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "known_limitations_snapshot",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "effective_from",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="When this version becomes effective",
        ),
        sa.Column(
            "effective_until",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When this version is superseded (null = current)",
        ),
        sa.Column(
            "created_by_user_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_foreign_key(
        "fk_metric_versions_definition",
        "metric_versions",
        "metric_definitions",
        ["metric_definition_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_metric_versions_creator",
        "metric_versions",
        "users",
        ["created_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_check_constraint(
        "ck_metric_versions_change_type",
        "metric_versions",
        "change_type IN ('created','formula_changed','sources_changed','filters_changed','deprecated')",
    )
    op.create_check_constraint(
        "ck_metric_versions_version_positive",
        "metric_versions",
        "version_number >= 1",
    )

    op.create_unique_constraint(
        "uq_metric_versions_def_version",
        "metric_versions",
        ["metric_definition_id", "version_number"],
    )

    op.create_index("ix_metric_versions_definition_id", "metric_versions", ["metric_definition_id"])
    op.create_index("ix_metric_versions_effective", "metric_versions", ["effective_from", "effective_until"])
    op.execute("COMMENT ON TABLE metric_versions IS 'Immutable metric definition versions for reproducibility and audit'")


    # Analytics Dimensions
    op.create_table(
        "analytics_dimensions",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "dimension_key",
            sa.String(64),
            nullable=False,
            comment="Machine-readable key (e.g., 'supplier', 'department', 'currency', 'time_month')",
        ),
        sa.Column(
            "name",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "dimension_type",
            sa.String(32),
            nullable=False,
            comment="time | supplier | department | currency | category | entity | account | custom",
        ),
        sa.Column(
            "granularity",
            sa.String(32),
            nullable=False,
            server_default="none",
            comment="day | week | month | quarter | year | none",
        ),
        sa.Column(
            "source_table",
            sa.String(128),
            nullable=True,
            comment="Transactional table this dimension maps to",
        ),
        sa.Column(
            "source_column",
            sa.String(64),
            nullable=True,
            comment="Column in source table for the dimension value",
        ),
        sa.Column(
            "source_join_key",
            sa.String(64),
            nullable=True,
            comment="FK column for joining to source table",
        ),
        sa.Column(
            "parent_dimension_id",
            UUID(as_uuid=True),
            nullable=True,
            comment="Parent dimension for hierarchical drill-down",
        ),
        sa.Column(
            "hierarchy_path",
            sa.String(512),
            nullable=True,
            comment="Materialized path for hierarchy (e.g., '/finance/ap/team-a')",
        ),
        sa.Column(
            "hierarchy_level",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "attributes",
            JSONB(),
            nullable=True,
            comment="Additional attributes (e.g., {'currency': 'USD', 'is_active': true})",
        ),
        sa.Column(
            "display_format",
            sa.String(64),
            nullable=True,
            comment="Format hint for UI (e.g., 'currency', 'percentage', 'date', 'supplier_name')",
        ),
        sa.Column(
            "sort_order",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "is_system",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "created_by_user_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_foreign_key(
        "fk_analytics_dimensions_org",
        "analytics_dimensions",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_analytics_dimensions_parent",
        "analytics_dimensions",
        "analytics_dimensions",
        ["parent_dimension_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_analytics_dimensions_creator",
        "analytics_dimensions",
        "users",
        ["created_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_check_constraint(
        "ck_analytics_dimensions_type",
        "analytics_dimensions",
        "dimension_type IN ('time','supplier','department','currency','category','entity','account','custom')",
    )
    op.create_check_constraint(
        "ck_analytics_dimensions_granularity",
        "analytics_dimensions",
        "granularity IN ('day','week','month','quarter','year','none')",
    )

    op.create_unique_constraint(
        "uq_analytics_dimensions_org_key",
        "analytics_dimensions",
        ["organization_id", "dimension_key"],
    )

    op.create_index("ix_analytics_dimensions_org_id", "analytics_dimensions", ["organization_id"])
    op.create_index("ix_analytics_dimensions_type", "analytics_dimensions", ["dimension_type"])
    op.create_index("ix_analytics_dimensions_hierarchy", "analytics_dimensions", ["parent_dimension_id"])
    op.execute("COMMENT ON TABLE analytics_dimensions IS 'Reusable analytical dimensions for grouping, filtering, and drill-down'")


    # =============================================================================
    # ANALYTICAL DATA STORAGE
    # =============================================================================

    # Analytics Snapshots
    op.create_table(
        "analytics_snapshots",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "metric_definition_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "metric_version_id",
            UUID(as_uuid=True),
            nullable=False,
            comment="Version of metric definition used for this calculation",
        ),
        sa.Column(
            "period_start",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "period_end",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
            comment="ISO 4217 currency of the calculated value",
        ),
        sa.Column(
            "exchange_rate",
            sa.Numeric(precision=18, scale=6),
            nullable=True,
            comment="Exchange rate to base currency if applicable",
        ),
        sa.Column(
            "base_currency_value",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="Value converted to base currency",
        ),
        sa.Column(
            "value",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            comment="Calculated metric value",
        ),
        sa.Column(
            "sample_size",
            sa.Integer(),
            nullable=True,
            comment="Number of source records included in calculation",
        ),
        sa.Column(
            "data_freshness_hours",
            sa.Numeric(precision=10, scale=2),
            nullable=True,
            comment="Age of oldest source record in hours",
        ),
        sa.Column(
            "completeness_pct",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="Estimated data completeness percentage (0-100)",
        ),
        sa.Column(
            "coverage_notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "calculation_duration_ms",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "source_query_hash",
            sa.String(64),
            nullable=False,
            comment="SHA-256 hash of the exact query used for calculation",
        ),
        sa.Column(
            "source_query",
            sa.Text(),
            nullable=True,
            comment="Full query text (optional, for debugging)",
        ),
        sa.Column(
            "trigger_type",
            sa.String(32),
            nullable=False,
            server_default="scheduled",
            comment="scheduled | manual | event_driven | backfill",
        ),
        sa.Column(
            "triggered_by",
            sa.String(128),
            nullable=True,
            comment="Job ID, user ID, or event correlation ID",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="computed",
            comment="computed | computing | failed | stale",
        ),
        sa.Column(
            "error_message",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "dimension_values",
            JSONB(),
            nullable=True,
            comment="Dimension key->value pairs for this snapshot (e.g., {'supplier': 'ACME Corp', 'currency': 'USD'})",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_foreign_key(
        "fk_analytics_snapshots_org",
        "analytics_snapshots",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_analytics_snapshots_metric",
        "analytics_snapshots",
        "metric_definitions",
        ["metric_definition_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_analytics_snapshots_version",
        "analytics_snapshots",
        "metric_versions",
        ["metric_version_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_check_constraint(
        "ck_analytics_snapshots_status",
        "analytics_snapshots",
        "status IN ('computed','computing','failed','stale')",
    )
    op.create_check_constraint(
        "ck_analytics_snapshots_trigger",
        "analytics_snapshots",
        "trigger_type IN ('scheduled','manual','event_driven','backfill')",
    )

    op.create_index(
        "ix_analytics_snapshots_org_metric_period",
        "analytics_snapshots",
        ["organization_id", "metric_definition_id", "period_start", "period_end"],
    )
    op.create_index(
        "ix_analytics_snapshots_org_period",
        "analytics_snapshots",
        ["organization_id", "period_start", "period_end"],
    )
    op.create_index("ix_analytics_snapshots_metric_version", "analytics_snapshots", ["metric_version_id"])
    op.create_index("ix_analytics_snapshots_currency", "analytics_snapshots", ["currency"])
    op.create_index("ix_analytics_snapshots_dimensions", "analytics_snapshots", ["dimension_values"])
    op.create_index("ix_analytics_snapshots_created", "analytics_snapshots", ["created_at"])
    op.execute("COMMENT ON TABLE analytics_snapshots IS 'Point-in-time metric calculations with full calculation provenance'")


    # Aggregation Records
    op.create_table(
        "aggregation_records",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "aggregation_type",
            sa.String(32),
            nullable=False,
            comment="daily | weekly | monthly | quarterly | annually | custom",
        ),
        sa.Column(
            "period_start",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "period_end",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "dimension_keys",
            JSONB(),
            nullable=False,
            comment="Dimension key->value pairs (e.g., {'supplier': 'ACME', 'currency': 'USD', 'department': 'IT'})",
        ),
        sa.Column(
            "dimension_hash",
            sa.String(64),
            nullable=False,
            comment="SHA-256 hash of dimension_keys for fast lookup",
        ),
        sa.Column(
            "metric_values",
            JSONB(),
            nullable=False,
            comment="Map of metric_code -> {value, sample_size, currency, base_currency_value, freshness_hours}",
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "record_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Number of source records aggregated",
        ),
        sa.Column(
            "completeness_pct",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_foreign_key(
        "fk_aggregation_records_org",
        "aggregation_records",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_check_constraint(
        "ck_aggregation_records_type",
        "aggregation_records",
        "aggregation_type IN ('daily','weekly','monthly','quarterly','annually','custom')",
    )

    op.create_unique_constraint(
        "uq_aggregation_records_unique",
        "aggregation_records",
        ["organization_id", "aggregation_type", "period_start", "period_end", "dimension_hash"],
    )

    op.create_index(
        "ix_aggregation_records_org_period",
        "aggregation_records",
        ["organization_id", "period_start", "period_end"],
    )
    op.create_index(
        "ix_aggregation_records_type_period",
        "aggregation_records",
        ["aggregation_type", "period_start", "period_end"],
    )
    op.create_index("ix_aggregation_records_dimensions", "aggregation_records", ["dimension_hash"])
    op.execute("COMMENT ON TABLE aggregation_records IS 'Pre-computed aggregations for high-performance dashboard queries'")


    # Data Quality Indicators
    op.create_table(
        "data_quality_indicators",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "data_source",
            sa.String(128),
            nullable=False,
            comment="Transactional table or view name (e.g., 'payment_obligations', 'purchase_invoices')",
        ),
        sa.Column(
            "metric_definition_id",
            UUID(as_uuid=True),
            nullable=True,
            comment="Specific metric this quality indicator applies to (null = all metrics using this source)",
        ),
        sa.Column(
            "dimension_keys",
            JSONB(),
            nullable=True,
            comment="Dimension filters for scoped quality check",
        ),
        sa.Column(
            "check_type",
            sa.String(32),
            nullable=False,
            comment="completeness | freshness | coverage | consistency | accuracy | validity",
        ),
        sa.Column(
            "severity",
            sa.String(16),
            nullable=False,
            server_default="informational",
            comment="informational | warning | critical",
        ),
        sa.Column(
            "completeness_pct",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="Percentage of expected records present (0-100)",
        ),
        sa.Column(
            "freshness_hours",
            sa.Numeric(precision=10, scale=2),
            nullable=True,
            comment="Age of most recent record in hours",
        ),
        sa.Column(
            "expected_record_count",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "actual_record_count",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "sample_size",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "issues",
            JSONB(),
            nullable=True,
            comment="Array of detected issues with details",
        ),
        sa.Column(
            "period_start",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "period_end",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "last_refresh_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "next_check_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_data_quality_indicators_org",
        "data_quality_indicators",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_data_quality_indicators_metric",
        "data_quality_indicators",
        "metric_definitions",
        ["metric_definition_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_check_constraint(
        "ck_data_quality_check_type",
        "data_quality_indicators",
        "check_type IN ('completeness','freshness','coverage','consistency','accuracy','validity')",
    )
    op.create_check_constraint(
        "ck_data_quality_severity",
        "data_quality_indicators",
        "severity IN ('informational','warning','critical')",
    )

    op.create_index("ix_data_quality_org_source", "data_quality_indicators", ["organization_id", "data_source"])
    op.create_index("ix_data_quality_metric", "data_quality_indicators", ["metric_definition_id"])
    op.create_index("ix_data_quality_severity", "data_quality_indicators", ["severity"])
    op.create_index("ix_data_quality_refresh", "data_quality_indicators", ["last_refresh_at"])
    op.execute("COMMENT ON TABLE data_quality_indicators IS 'Data quality metrics for analytical sources — completeness, freshness, coverage'")


    # =============================================================================
    # DASHBOARDS & REPORTING
    # =============================================================================

    # Dashboard Configurations
    op.create_table(
        "dashboard_configurations",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            nullable=False,
            comment="Dashboard owner",
        ),
        sa.Column(
            "name",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "layout_type",
            sa.String(32),
            nullable=False,
            server_default="grid",
            comment="grid | flex | canvas",
        ),
        sa.Column(
            "layout_config",
            JSONB(),
            nullable=True,
            comment="Layout-specific configuration (columns, row_height, etc.)",
        ),
        sa.Column(
            "global_filters",
            JSONB(),
            nullable=True,
            comment="Default filters for all widgets (e.g., {'period': 'current_month', 'currency': 'USD'})",
        ),
        sa.Column(
            "default_period_start",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "default_period_end",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "default_currency",
            sa.String(3),
            nullable=True,
        ),
        sa.Column(
            "is_default",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
            comment="Default dashboard for user",
        ),
        sa.Column(
            "is_shared",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "shared_with",
            JSONB(),
            nullable=True,
            comment="List of {user_id|role_id, permission: 'view'|'edit'} for shared access",
        ),
        sa.Column(
            "tags",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_by_user_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "updated_by_user_id",
            UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_foreign_key(
        "fk_dashboard_configurations_org",
        "dashboard_configurations",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_dashboard_configurations_owner",
        "dashboard_configurations",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_dashboard_configurations_creator",
        "dashboard_configurations",
        "users",
        ["created_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_dashboard_configurations_updater",
        "dashboard_configurations",
        "users",
        ["updated_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_check_constraint(
        "ck_dashboard_configurations_layout",
        "dashboard_configurations",
        "layout_type IN ('grid','flex','canvas')",
    )

    op.create_unique_constraint(
        "uq_dashboard_configurations_user_name",
        "dashboard_configurations",
        ["organization_id", "user_id", "name"],
    )

    op.create_index("ix_dashboard_configurations_org_user", "dashboard_configurations", ["organization_id", "user_id"])
    op.create_index("ix_dashboard_configurations_shared", "dashboard_configurations", ["is_shared"])
    op.execute("COMMENT ON TABLE dashboard_configurations IS 'User dashboard layouts with widgets, filters, and sharing'")


    # Dashboard Widgets
    op.create_table(
        "dashboard_widgets",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "dashboard_configuration_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "widget_type",
            sa.String(32),
            nullable=False,
            comment="metric | line_chart | bar_chart | stacked_chart | area_chart | pie_chart | waterfall_chart | table | kpi | aging | trend | gauge | heatmap",
        ),
        sa.Column(
            "metric_definition_id",
            UUID(as_uuid=True),
            nullable=True,
            comment="Primary metric for this widget (null for multi-metric widgets)",
        ),
        sa.Column(
            "visualization_config",
            JSONB(),
            nullable=True,
            comment="Type-specific config (colors, axes, legends, thresholds, etc.)",
        ),
        sa.Column(
            "visualization_scale",
            sa.String(32),
            nullable=False,
            server_default="linear",
            comment="linear | log | percentage",
        ),
        sa.Column(
            "filters",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "group_by_dimensions",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "title",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "subtitle",
            sa.String(512),
            nullable=True,
        ),
        sa.Column(
            "position_x",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "position_y",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "width",
            sa.Integer(),
            nullable=False,
            server_default="4",
        ),
        sa.Column(
            "height",
            sa.Integer(),
            nullable=False,
            server_default="3",
        ),
        sa.Column(
            "min_width",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "min_height",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "is_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "refresh_interval_seconds",
            sa.Integer(),
            nullable=True,
            comment="Auto-refresh interval (null = manual only)",
        ),
        sa.Column(
            "drill_down_dashboard_id",
            UUID(as_uuid=True),
            nullable=True,
            comment="Dashboard to navigate to on drill-down",
        ),
        sa.Column(
            "drill_down_filters",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_foreign_key(
        "fk_dashboard_widgets_config",
        "dashboard_widgets",
        "dashboard_configurations",
        ["dashboard_configuration_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_dashboard_widgets_metric",
        "dashboard_widgets",
        "metric_definitions",
        ["metric_definition_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_dashboard_widgets_drilldown",
        "dashboard_widgets",
        "dashboard_configurations",
        ["drill_down_dashboard_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_check_constraint(
        "ck_dashboard_widgets_type",
        "dashboard_widgets",
        "widget_type IN ('metric','line_chart','bar_chart','stacked_chart','area_chart','pie_chart','waterfall_chart','table','kpi','aging','trend','gauge','heatmap')",
    )
    op.create_check_constraint(
        "ck_dashboard_widgets_scale",
        "dashboard_widgets",
        "visualization_scale IN ('linear','log','percentage')",
    )
    op.create_check_constraint(
        "ck_dashboard_widgets_size_positive",
        "dashboard_widgets",
        "width >= 1 AND height >= 1",
    )

    op.create_index("ix_dashboard_widgets_config", "dashboard_widgets", ["dashboard_configuration_id"])
    op.create_index("ix_dashboard_widgets_metric", "dashboard_widgets", ["metric_definition_id"])
    op.execute("COMMENT ON TABLE dashboard_widgets IS 'Individual widget definitions within a dashboard'")


    # Report Definitions
    op.create_table(
        "report_definitions",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "code",
            sa.String(64),
            nullable=False,
            comment="Machine-readable code (e.g., 'monthly_ap_aging', 'supplier_performance_qbr')",
        ),
        sa.Column(
            "name",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "report_type",
            sa.String(32),
            nullable=False,
            server_default="custom",
            comment="financial | procurement | supplier | payment | reconciliation | delivery | discrepancy | operational | custom",
        ),
        sa.Column(
            "data_sources",
            JSONB(),
            nullable=False,
            comment="Array of source tables/views",
        ),
        sa.Column(
            "dimensions",
            JSONB(),
            nullable=False,
            comment="Dimension keys for grouping (e.g., ['supplier', 'currency', 'month'])",
        ),
        sa.Column(
            "metrics",
            JSONB(),
            nullable=False,
            comment="Array of {metric_code, aggregation, label, format, filters} objects",
        ),
        sa.Column(
            "available_filters",
            JSONB(),
            nullable=True,
            comment="Available filter definitions with types, defaults, options",
        ),
        sa.Column(
            "default_filters",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "grouping",
            JSONB(),
            nullable=True,
            comment="Group by dimension keys",
        ),
        sa.Column(
            "sorting",
            JSONB(),
            nullable=True,
            comment="Array of {field, direction: 'asc'|'desc'} objects",
        ),
        sa.Column(
            "show_totals",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "show_subtotals",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "subtotal_dimensions",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "page_size",
            sa.Integer(),
            nullable=False,
            server_default="50",
        ),
        sa.Column(
            "max_page_size",
            sa.Integer(),
            nullable=False,
            server_default="1000",
        ),
        sa.Column(
            "available_formats",
            JSONB(),
            nullable=False,
            server_default='["csv", "xlsx"]',
        ),
        sa.Column(
            "required_capability",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "is_template",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "template_source_id",
            UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_by_user_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "updated_by_user_id",
            UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_report_definitions_org",
        "report_definitions",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_report_definitions_creator",
        "report_definitions",
        "users",
        ["created_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_report_definitions_updater",
        "report_definitions",
        "users",
        ["updated_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_report_definitions_template",
        "report_definitions",
        "report_definitions",
        ["template_source_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_check_constraint(
        "ck_report_definitions_type",
        "report_definitions",
        "report_type IN ('financial','procurement','supplier','payment','reconciliation','delivery','discrepancy','operational','custom')",
    )

    op.create_unique_constraint(
        "uq_report_definitions_org_code",
        "report_definitions",
        ["organization_id", "code"],
    )

    op.create_index("ix_report_definitions_org_id", "report_definitions", ["organization_id"])
    op.create_index("ix_report_definitions_type", "report_definitions", ["report_type"])
    op.create_index("ix_report_definitions_template", "report_definitions", ["is_template"])
    op.execute("COMMENT ON TABLE report_definitions IS 'Saved report configurations for reusable, parameterized reports'")


    # Report Executions
    op.create_table(
        "report_executions",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "report_definition_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "parameters",
            JSONB(),
            nullable=True,
            comment="Runtime parameters (filters, date ranges, etc.)",
        ),
        sa.Column(
            "filters_applied",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="pending",
            comment="pending | running | completed | failed | cancelled | partial",
        ),
        sa.Column(
            "row_count",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "execution_duration_ms",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "result_summary",
            JSONB(),
            nullable=True,
            comment="Summary statistics (totals, counts, min/max per metric)",
        ),
        sa.Column(
            "result_preview",
            JSONB(),
            nullable=True,
            comment="First N rows for preview",
        ),
        sa.Column(
            "error_message",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "output_format",
            sa.String(16),
            nullable=True,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "idempotency_key",
            sa.String(128),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_report_executions_definition",
        "report_executions",
        "report_definitions",
        ["report_definition_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_report_executions_org",
        "report_executions",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_report_executions_user",
        "report_executions",
        "users",
        ["user_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_check_constraint(
        "ck_report_executions_status",
        "report_executions",
        "status IN ('pending','running','completed','failed','cancelled','partial')",
    )

    op.create_index("ix_report_executions_definition", "report_executions", ["report_definition_id"])
    op.create_index("ix_report_executions_org_user", "report_executions", ["organization_id", "user_id"])
    op.create_index("ix_report_executions_status", "report_executions", ["status"])
    op.create_index("ix_report_executions_started", "report_executions", ["started_at"])
    op.execute("COMMENT ON TABLE report_executions IS 'Report run history with parameters, results, and performance'")


    # Report Exports
    op.create_table(
        "report_exports",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "report_execution_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "file_path",
            sa.String(512),
            nullable=False,
            comment="Storage path or URL for the export file",
        ),
        sa.Column(
            "file_size_bytes",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "checksum_sha256",
            sa.String(64),
            nullable=False,
            comment="SHA-256 checksum for integrity verification",
        ),
        sa.Column(
            "format",
            sa.String(16),
            nullable=False,
            comment="pdf | csv | xlsx | json",
        ),
        sa.Column(
            "manifest",
            JSONB(),
            nullable=True,
            comment="Export manifest with row counts, checksums per sheet, column definitions",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="generating",
            comment="generating | ready | expired | failed",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "download_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "max_downloads",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "allowed_user_ids",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "allowed_role_ids",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "requested_by_user_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_report_exports_execution",
        "report_exports",
        "report_executions",
        ["report_execution_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_report_exports_org",
        "report_exports",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_report_exports_requester",
        "report_exports",
        "users",
        ["requested_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_check_constraint(
        "ck_report_exports_status",
        "report_exports",
        "status IN ('generating','ready','expired','failed')",
    )
    op.create_check_constraint(
        "ck_report_exports_format",
        "report_exports",
        "format IN ('pdf','csv','xlsx','json')",
    )

    op.create_index("ix_report_exports_execution", "report_exports", ["report_execution_id"])
    op.create_index("ix_report_exports_org_status", "report_exports", ["organization_id", "status"])
    op.create_index("ix_report_exports_expires", "report_exports", ["expires_at"])
    op.execute("COMMENT ON TABLE report_exports IS 'Generated export files with manifests and expiry'")


    # =============================================================================
    # FORECASTING & AI ANALYTICS
    # =============================================================================

    # Forecast Records
    op.create_table(
        "forecast_records",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "forecast_type",
            sa.String(32),
            nullable=False,
            comment="cash_flow | receivables | payables | supplier_delivery | supplier_dispute | procurement_cost | custom",
        ),
        sa.Column(
            "model_type",
            sa.String(32),
            nullable=False,
            comment="arima | prophet | lstm | linear_regression | exponential_smoothing | monte_carlo | custom",
        ),
        sa.Column(
            "model_version",
            sa.String(32),
            nullable=False,
            comment="Model version identifier for reproducibility",
        ),
        sa.Column(
            "horizon",
            sa.String(16),
            nullable=False,
            comment="short_term | medium_term | long_term",
        ),
        sa.Column(
            "period_start",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "period_end",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "predicted_value",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            comment="Point forecast",
        ),
        sa.Column(
            "confidence_interval_lower",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="Lower bound of confidence interval",
        ),
        sa.Column(
            "confidence_interval_upper",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="Upper bound of confidence interval",
        ),
        sa.Column(
            "confidence_level",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            server_default=sa.text("95.00"),
            comment="Confidence level percentage (e.g., 95.00)",
        ),
        sa.Column(
            "assumptions",
            JSONB(),
            nullable=True,
            comment="Key assumptions (e.g., 'customer_payment_delay_days': 30, 'supplier_payment_delay_days': 45)",
        ),
        sa.Column(
            "input_snapshots",
            JSONB(),
            nullable=True,
            comment="References to AnalyticsSnapshot IDs used as inputs",
        ),
        sa.Column(
            "scenario_parameters",
            JSONB(),
            nullable=True,
            comment="Scenario-specific parameters for what-if analysis",
        ),
        sa.Column(
            "mae",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="Mean Absolute Error on validation set",
        ),
        sa.Column(
            "rmse",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="Root Mean Square Error on validation set",
        ),
        sa.Column(
            "mape",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="Mean Absolute Percentage Error on validation set",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="generated",
            comment="generated | validated | superseded | archived",
        ),
        sa.Column(
            "validated_by_user_id",
            UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "validated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "superseded_by_id",
            UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "generated_by",
            sa.String(64),
            nullable=False,
            server_default="system",
            comment="system | user:{user_id} | scheduled_job",
        ),
        sa.Column(
            "notes",
            sa.Text(),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_forecast_records_org",
        "forecast_records",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_forecast_records_validator",
        "forecast_records",
        "users",
        ["validated_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_forecast_records_superseded",
        "forecast_records",
        "forecast_records",
        ["superseded_by_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_check_constraint(
        "ck_forecast_records_type",
        "forecast_records",
        "forecast_type IN ('cash_flow','receivables','payables','supplier_delivery','supplier_dispute','procurement_cost','custom')",
    )
    op.create_check_constraint(
        "ck_forecast_records_model",
        "forecast_records",
        "model_type IN ('arima','prophet','lstm','linear_regression','exponential_smoothing','monte_carlo','custom')",
    )
    op.create_check_constraint(
        "ck_forecast_records_horizon",
        "forecast_records",
        "horizon IN ('short_term','medium_term','long_term')",
    )
    op.create_check_constraint(
        "ck_forecast_records_status",
        "forecast_records",
        "status IN ('generated','validated','superseded','archived')",
    )
    op.create_check_constraint(
        "ck_forecast_records_confidence",
        "forecast_records",
        "confidence_level >= 0 AND confidence_level <= 100",
    )

    op.create_index(
        "ix_forecast_records_org_type_period",
        "forecast_records",
        ["organization_id", "forecast_type", "period_start", "period_end"],
    )
    op.create_index("ix_forecast_records_model", "forecast_records", ["model_type", "model_version"])
    op.create_index("ix_forecast_records_status", "forecast_records", ["status"])
    op.execute("COMMENT ON TABLE forecast_records IS 'Forecast predictions with confidence intervals, assumptions, and model version'")


    # Business Insights
    op.create_table(
        "business_insights",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "insight_type",
            sa.String(32),
            nullable=False,
            comment="trend | anomaly | correlation | recommendation | summary | risk_alert",
        ),
        sa.Column(
            "severity",
            sa.String(16),
            nullable=False,
            server_default="informational",
            comment="informational | low | medium | high | critical",
        ),
        sa.Column(
            "title",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "narrative",
            sa.Text(),
            nullable=False,
            comment="Human-readable insight narrative",
        ),
        sa.Column(
            "supporting_metrics",
            JSONB(),
            nullable=True,
            comment="Array of {metric_code, value, period, change_pct, direction} supporting this insight",
        ),
        sa.Column(
            "evidence_records",
            JSONB(),
            nullable=True,
            comment="Array of {source_table, record_id, field, value} evidence records",
        ),
        sa.Column(
            "confidence_score",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            server_default=sa.text("0.00"),
            comment="Model confidence 0-100",
        ),
        sa.Column(
            "period_start",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "period_end",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "affected_dimensions",
            JSONB(),
            nullable=True,
            comment="Dimensions this insight applies to (e.g., {'supplier': 'ACME Corp', 'category': 'discrepancy'})",
        ),
        sa.Column(
            "limitations",
            sa.Text(),
            nullable=True,
            comment="Known limitations, missing data, or assumptions",
        ),
        sa.Column(
            "data_quality_notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="generated",
            comment="generated | reviewed | accepted | dismissed | actioned",
        ),
        sa.Column(
            "reviewed_by_user_id",
            UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "review_notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "action_taken",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "action_by_user_id",
            UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "action_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "generated_by",
            sa.String(64),
            nullable=False,
            server_default="ai_engine",
            comment="ai_engine | user:{user_id} | scheduled_job",
        ),
        sa.Column(
            "model_version",
            sa.String(32),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_business_insights_org",
        "business_insights",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_business_insights_reviewer",
        "business_insights",
        "users",
        ["reviewed_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_business_insights_actor",
        "business_insights",
        "users",
        ["action_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_check_constraint(
        "ck_business_insights_type",
        "business_insights",
        "insight_type IN ('trend','anomaly','correlation','recommendation','summary','risk_alert')",
    )
    op.create_check_constraint(
        "ck_business_insights_severity",
        "business_insights",
        "severity IN ('informational','low','medium','high','critical')",
    )
    op.create_check_constraint(
        "ck_business_insights_status",
        "business_insights",
        "status IN ('generated','reviewed','accepted','dismissed','actioned')",
    )
    op.create_check_constraint(
        "ck_business_insights_confidence",
        "business_insights",
        "confidence_score >= 0 AND confidence_score <= 100",
    )

    op.create_index("ix_business_insights_org_type", "business_insights", ["organization_id", "insight_type"])
    op.create_index("ix_business_insights_status", "business_insights", ["status"])
    op.create_index("ix_business_insights_severity", "business_insights", ["severity"])
    op.create_index("ix_business_insights_generated", "business_insights", ["generated_at"])
    op.execute("COMMENT ON TABLE business_insights IS 'AI-generated business insights with evidence grounding and review workflow'")


    # Insight Queries
    op.create_table(
        "insight_queries",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "query_text",
            sa.Text(),
            nullable=False,
            comment="Original natural language query",
        ),
        sa.Column(
            "generated_sql",
            JSONB(),
            nullable=True,
            comment="Generated query with {sql, parameters, tables_accessed, estimated_cost}",
        ),
        sa.Column(
            "executed_sql",
            JSONB(),
            nullable=True,
            comment="Actually executed query (may differ from generated due to safety rewrites)",
        ),
        sa.Column(
            "result_summary",
            JSONB(),
            nullable=True,
            comment="Summary of results (row count, key metrics, sample rows)",
        ),
        sa.Column(
            "result_row_count",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "execution_duration_ms",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="completed",
            comment="completed | failed | partial | timeout",
        ),
        sa.Column(
            "error_message",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "tables_accessed",
            JSONB(),
            nullable=True,
            comment="List of tables accessed by the query",
        ),
        sa.Column(
            "permissions_checked",
            JSONB(),
            nullable=True,
            comment="Capabilities checked before execution",
        ),
        sa.Column(
            "user_rating",
            sa.Integer(),
            nullable=True,
            comment="1-5 rating from user",
        ),
        sa.Column(
            "user_feedback",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_foreign_key(
        "fk_insight_queries_org",
        "insight_queries",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_insight_queries_user",
        "insight_queries",
        "users",
        ["user_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_check_constraint(
        "ck_insight_queries_status",
        "insight_queries",
        "status IN ('completed','failed','partial','timeout')",
    )

    op.create_index("ix_insight_queries_org_user", "insight_queries", ["organization_id", "user_id"])
    op.create_index("ix_insight_queries_status", "insight_queries", ["status"])
    op.create_index("ix_insight_queries_created", "insight_queries", ["created_at"])
    op.execute("COMMENT ON TABLE insight_queries IS 'Natural language query history with generated SQL and evidence'")


    # =============================================================================
    # OPERATIONS
    # =============================================================================

    # Analytics Refresh Jobs
    op.create_table(
        "analytics_refresh_jobs",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "name",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "job_type",
            sa.String(32),
            nullable=False,
            comment="aggregation | snapshot | forecast | quality | insight",
        ),
        sa.Column(
            "schedule_type",
            sa.String(16),
            nullable=False,
            server_default="cron",
            comment="cron | event | manual | dependency",
        ),
        sa.Column(
            "cron_expression",
            sa.String(64),
            nullable=True,
            comment="Cron expression for scheduled runs",
        ),
        sa.Column(
            "event_trigger",
            sa.String(128),
            nullable=True,
            comment="Event type that triggers this job (e.g., 'payment_received', 'invoice_approved')",
        ),
        sa.Column(
            "depends_on_job_id",
            UUID(as_uuid=True),
            nullable=True,
            comment="Job that must complete before this one runs",
        ),
        sa.Column(
            "target_metrics",
            JSONB(),
            nullable=True,
            comment="Metric codes to refresh (null = all active metrics)",
        ),
        sa.Column(
            "target_dimensions",
            JSONB(),
            nullable=True,
        ),
        sa.Column(
            "aggregation_types",
            JSONB(),
            nullable=True,
            comment="Aggregation types to compute (e.g., ['daily', 'monthly'])",
        ),
        sa.Column(
            "lookback_days",
            sa.Integer(),
            nullable=True,
            comment="How many days back to recompute",
        ),
        sa.Column(
            "max_calculation_duration_seconds",
            sa.Integer(),
            nullable=False,
            server_default="3600",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="scheduled",
            comment="scheduled | running | completed | failed | disabled",
        ),
        sa.Column(
            "last_run_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "last_duration_ms",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "last_status",
            sa.String(32),
            nullable=True,
            comment="success | failed | partial",
        ),
        sa.Column(
            "last_error",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "next_run_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "run_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "failure_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "created_by_user_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_foreign_key(
        "fk_analytics_refresh_jobs_org",
        "analytics_refresh_jobs",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_analytics_refresh_jobs_depends",
        "analytics_refresh_jobs",
        "analytics_refresh_jobs",
        ["depends_on_job_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_analytics_refresh_jobs_creator",
        "analytics_refresh_jobs",
        "users",
        ["created_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_check_constraint(
        "ck_analytics_refresh_jobs_type",
        "analytics_refresh_jobs",
        "job_type IN ('aggregation','snapshot','forecast','quality','insight')",
    )
    op.create_check_constraint(
        "ck_analytics_refresh_jobs_schedule",
        "analytics_refresh_jobs",
        "schedule_type IN ('cron','event','manual','dependency')",
    )
    op.create_check_constraint(
        "ck_analytics_refresh_jobs_status",
        "analytics_refresh_jobs",
        "status IN ('scheduled','running','completed','failed','disabled')",
    )

    op.create_index("ix_analytics_refresh_jobs_org_active", "analytics_refresh_jobs", ["organization_id", "is_active"])
    op.create_index("ix_analytics_refresh_jobs_next_run", "analytics_refresh_jobs", ["next_run_at"])
    op.create_index("ix_analytics_refresh_jobs_depends", "analytics_refresh_jobs", ["depends_on_job_id"])
    op.execute("COMMENT ON TABLE analytics_refresh_jobs IS 'Scheduled aggregation/snapshot/forecast/quality jobs'")


def downgrade() -> None:
    # Drop in reverse dependency order
    op.drop_table("analytics_refresh_jobs")
    op.drop_table("insight_queries")
    op.drop_table("business_insights")
    op.drop_table("forecast_records")
    op.drop_table("report_exports")
    op.drop_table("report_executions")
    op.drop_table("report_definitions")
    op.drop_table("dashboard_widgets")
    op.drop_table("dashboard_configurations")
    op.drop_table("data_quality_indicators")
    op.drop_table("aggregation_records")
    op.drop_table("analytics_snapshots")
    op.drop_table("analytics_dimensions")
    op.drop_table("metric_versions")
    op.drop_table("metric_definitions")