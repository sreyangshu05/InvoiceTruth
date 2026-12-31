"""BusinessPulse Metric Calculation Engine.

P15-005 — Metric Definition & Calculation Engine.

Centralized engine for executing metric definitions, handling currency conversions,
writing analytics snapshots with full provenance, updating aggregation records,
and emitting data quality indicators.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from invoicetruth.businesspulse.domain.models import (
    AggregationRecord,
    AnalyticsSnapshot,
    DataQualityIndicator,
    MetricDefinition,
    MetricVersion,
)
from invoicetruth.core.errors import AppError


class MetricCalculationEngine:
    """Executes metric definitions and manages analytical snapshots."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._exchange_rate_service = ExchangeRateService(session)

    # =========================================================================
    # PUBLIC API
    # =========================================================================

    def calculate_metric(
        self,
        metric_def: MetricDefinition,
        period_start: datetime,
        period_end: datetime,
        currency: str,
        dimension_filters: dict[str, Any] | None = None,
        trigger_type: str = "scheduled",
        triggered_by: str | None = None,
    ) -> AnalyticsSnapshot:
        """Execute a metric calculation and persist the snapshot.

        Args:
            metric_def: The metric definition to calculate
            period_start: Start of the calculation period (inclusive)
            period_end: End of the calculation period (exclusive)
            currency: ISO 4217 currency code for the result
            dimension_filters: Optional dimension key->value filters
            trigger_type: scheduled | manual | event_driven | backfill
            triggered_by: Job ID, user ID, or correlation ID

        Returns:
            The created AnalyticsSnapshot with full provenance
        """
        # Validate metric is active
        if not metric_def.is_active:
            raise AppError(
                status=400,
                code="metric_inactive",
                title="Metric inactive",
                detail=f"Metric {metric_def.code} is not active",
            )

        # Build and execute the parameterized query
        query, params = self._build_query(
            metric_def, period_start, period_end, currency, dimension_filters
        )

        # Execute with timing
        start_time = time.perf_counter()
        result = self._session.execute(text(query), params).fetchone()
        duration_ms = int((time.perf_counter() - start_time) * 1000)

        if result is None:
            raise AppError(
                status=500,
                code="calculation_no_result",
                title="Calculation returned no result",
                detail=f"Metric {metric_def.code} query returned no rows",
            )

        # Extract value and sample size from result
        value = self._extract_value(result, metric_def)
        sample_size = self._extract_sample_size(result, metric_def)

        # Handle currency conversion
        base_value, exchange_rate = self._convert_to_base_currency(
            value, currency, metric_def, period_end
        )

        # Calculate data quality metrics
        freshness_hours = self._calculate_freshness(metric_def.data_sources, period_end)
        completeness_pct = self._estimate_completeness(
            metric_def, period_start, period_end, sample_size
        )

        # Get current metric version
        metric_version = self._get_current_version(metric_def)

        # Create snapshot with full provenance
        snapshot = AnalyticsSnapshot(
            organization_id=metric_def.organization_id,
            metric_definition_id=metric_def.id,
            metric_version_id=metric_version.id,
            period_start=period_start,
            period_end=period_end,
            currency=currency,
            value=value,
            base_currency_value=base_value,
            exchange_rate=exchange_rate,
            sample_size=sample_size,
            data_freshness_hours=freshness_hours,
            completeness_pct=completeness_pct,
            calculation_duration_ms=duration_ms,
            source_query_hash=self._hash_query(query, params),
            trigger_type=trigger_type,
            triggered_by=triggered_by,
            dimension_values=dimension_filters,
            status="computed",
        )

        self._session.add(snapshot)
        self._session.flush()

        # Update aggregation records if applicable
        if metric_def.aggregation_function in ("sum", "avg", "count", "min", "max"):
            self._update_aggregation(metric_def, snapshot, dimension_filters, currency)

        # Emit data quality indicators
        self._emit_quality_indicators(
            metric_def, snapshot, freshness_hours, completeness_pct, sample_size
        )

        return snapshot

    def calculate_metric_batch(
        self,
        metric_def: MetricDefinition,
        periods: list[tuple[datetime, datetime]],
        currency: str,
        dimension_filters: dict[str, Any] | None = None,
        trigger_type: str = "backfill",
        triggered_by: str | None = None,
    ) -> list[AnalyticsSnapshot]:
        """Calculate multiple periods in batch (for backfill/historical)."""
        snapshots = []
        for period_start, period_end in periods:
            # Check if snapshot already exists
            existing = (
                self._session.query(AnalyticsSnapshot)
                .filter(
                    AnalyticsSnapshot.metric_definition_id == metric_def.id,
                    AnalyticsSnapshot.period_start == period_start,
                    AnalyticsSnapshot.period_end == period_end,
                    AnalyticsSnapshot.currency == currency,
                    AnalyticsSnapshot.dimension_values == dimension_filters,
                )
                .first()
            )

            if existing:
                continue

            snapshot = self.calculate_metric(
                metric_def=metric_def,
                period_start=period_start,
                period_end=period_end,
                currency=currency,
                dimension_filters=dimension_filters,
                trigger_type=trigger_type,
                triggered_by=triggered_by,
            )
            snapshots.append(snapshot)

        self._session.commit()
        return snapshots

    def refresh_metric(
        self,
        metric_code: str,
        organization_id: UUID,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        currency: str | None = None,
    ) -> AnalyticsSnapshot | None:
        """Manually trigger a metric refresh for the latest period."""
        metric_def = (
            self._session.query(MetricDefinition)
            .filter(
                MetricDefinition.organization_id == organization_id,
                MetricDefinition.code == metric_code,
                MetricDefinition.is_active.is_(True),
            )
            .first()
        )

        if not metric_def:
            raise AppError(
                status=404,
                code="metric_not_found",
                title="Metric not found",
                detail=f"Active metric {metric_code} not found for organization",
            )

        # Default to current period based on time_grain
        if period_end is None:
            period_end = datetime.now(period_end.tzinfo if period_end.tzinfo else None).replace(
                hour=0, minute=0, second=0, microsecond=0
            )

        if period_start is None:
            period_start = self._calculate_period_start(period_end, metric_def.time_grain)

        if currency is None:
            currency = metric_def.base_currency or "USD"

        return self.calculate_metric(
            metric_def=metric_def,
            period_start=period_start,
            period_end=period_end,
            currency=currency,
            trigger_type="manual",
            triggered_by=f"manual_refresh_{metric_code}",
        )

    # =========================================================================
    # QUERY BUILDING
    # =========================================================================

    def _build_query(
        self,
        metric_def: MetricDefinition,
        period_start: datetime,
        period_end: datetime,
        currency: str,
        dimension_filters: dict[str, Any] | None,
    ) -> tuple[str, dict[str, Any]]:
        """Build parameterized SQL query from metric definition."""

        # Use custom calculation_query if provided
        if metric_def.calculation_query:
            query = metric_def.calculation_query
        else:
            query = self._build_default_query(metric_def)

        # Build parameters
        params = {
            "period_start": period_start,
            "period_end": period_end,
            "currency": currency,
        }

        # Add source filters
        if metric_def.source_filters:
            params.update({f"src_{k}": v for k, v in metric_def.source_filters.items()})

        # Add inclusion rules
        if metric_def.inclusion_rules:
            params.update({f"inc_{k}": v for k, v in metric_def.inclusion_rules.items()})

        # Add exclusion rules
        if metric_def.exclusion_rules:
            params.update({f"exc_{k}": v for k, v in metric_def.exclusion_rules.items()})

        # Add dimension filters
        if dimension_filters:
            params.update({f"dim_{k}": v for k, v in dimension_filters.items()})

        return query, params

    def _build_default_query(self, metric_def: MetricDefinition) -> str:
        """Build a default aggregation query from metric definition components."""
        # This is a template - real implementation would be more sophisticated
        # For now, return a structured query that can be customized per metric
        sources = ", ".join(metric_def.data_sources)

        # Build WHERE clause
        where_conditions = [
            "organization_id = :organization_id",
            "is_deleted = false",
            f"{metric_def.time_dimension} >= :period_start",
            f"{metric_def.time_dimension} < :period_end",
        ]

        # Currency filter if applicable
        if metric_def.currency_treatment != "none":
            where_conditions.append("currency = :currency")

        # Source filters
        if metric_def.source_filters:
            for key in metric_def.source_filters:
                where_conditions.append(f"{key} = :src_{key}")

        # Inclusion rules
        if metric_def.inclusion_rules:
            for key, value in metric_def.inclusion_rules.items():
                if isinstance(value, list):
                    placeholders = ", ".join([f":inc_{key}_{i}" for i in range(len(value))])
                    where_conditions.append(f"{key} IN ({placeholders})")
                else:
                    where_conditions.append(f"{key} = :inc_{key}")

        # Exclusion rules
        if metric_def.exclusion_rules:
            for key, value in metric_def.exclusion_rules.items():
                if isinstance(value, list):
                    placeholders = ", ".join([f":exc_{key}_{i}" for i in range(len(value))])
                    where_conditions.append(f"{key} NOT IN ({placeholders})")
                else:
                    where_conditions.append(f"{key} != :exc_{key}")

        # Dimension filters
        dimension_conditions = []
        if metric_def.default_dimensions:
            for dim in metric_def.default_dimensions:
                dimension_conditions.append(f"{dim}")

        where_clause = " AND ".join(where_conditions)

        # Build aggregation
        agg_func = metric_def.aggregation_function.upper()
        value_column = "amount"  # Default - would be configurable per metric
        if metric_def.aggregation_function == "weighted_avg" and metric_def.weight_field:
            agg_expr = (
                f"SUM({value_column} * {metric_def.weight_field}"
                f") / NULLIF(SUM({metric_def.weight_field}), 0)"
            )
        else:
            agg_expr = f"{agg_func}({value_column})"

        # Group by dimensions
        group_by = ", ".join(metric_def.default_dimensions) if metric_def.default_dimensions else ""

        query = f"""
            SELECT
                {agg_expr} as value,
                COUNT(*) as sample_size
                {", " + group_by if group_by else ""}
            FROM {sources}
            WHERE {where_clause}
            {f"GROUP BY {group_by}" if group_by else ""}
        """

        return query.strip()

    # =========================================================================
    # CURRENCY CONVERSION
    # =========================================================================

    def _convert_to_base_currency(
        self,
        value: Decimal,
        from_currency: str,
        metric_def: MetricDefinition,
        rate_date: datetime,
    ) -> tuple[Decimal | None, Decimal | None]:
        """Convert value to base currency if needed."""
        if metric_def.currency_treatment == "none":
            return None, None

        if metric_def.currency_treatment == "single":
            return value, Decimal("1.000000")

        if from_currency == metric_def.base_currency:
            return value, Decimal("1.000000")

        # multi_with_base or multi_explicit
        rate = self._exchange_rate_service.get_rate(
            from_currency=from_currency,
            to_currency=metric_def.base_currency or "USD",
            rate_date=rate_date,
        )

        base_value = value * rate
        return base_value, rate

    # =========================================================================
    # DATA QUALITY CALCULATIONS
    # =========================================================================

    def _calculate_freshness(self, data_sources: list[str], period_end: datetime) -> float | None:
        """Calculate data freshness in hours."""
        if not data_sources:
            return None

        # Query the most recent record across all source tables
        max_age_hours = 0.0
        for source in data_sources:
            try:
                # This assumes source tables have a created_at or updated_at column
                query = f"""
                    SELECT EXTRACT(EPOCH FROM (:period_end - GREATEST(
                        COALESCE(MAX(created_at), '1970-01-01'),
                        COALESCE(MAX(updated_at), '1970-01-01')
                    ))) / 3600.0 as age_hours
                    FROM {source}
                    WHERE is_deleted = false
                """
                result = self._session.execute(text(query), {"period_end": period_end}).scalar()
                if result is not None:
                    max_age_hours = max(max_age_hours, float(result))
            except Exception:
                # Table might not have expected columns
                continue

        return max_age_hours if max_age_hours > 0 else None

    def _estimate_completeness(
        self,
        metric_def: MetricDefinition,
        period_start: datetime,
        period_end: datetime,
        actual_count: int | None,
    ) -> float | None:
        """Estimate data completeness percentage."""
        if not metric_def.min_sample_size or actual_count is None:
            return None

        # Simple heuristic: if we have at least min_sample_size, assume 100%
        # In reality, this would compare against expected counts per dimension
        expected = metric_def.min_sample_size
        if actual_count >= expected:
            return 100.0

        return round((actual_count / expected) * 100, 2)

    def _emit_quality_indicators(
        self,
        metric_def: MetricDefinition,
        snapshot: AnalyticsSnapshot,
        freshness_hours: float | None,
        completeness_pct: float | None,
        sample_size: int | None,
    ) -> None:
        """Emit data quality indicators for this calculation."""
        indicators = []

        # Freshness check
        if metric_def.max_data_age_hours and freshness_hours is not None:
            severity = "informational"
            if freshness_hours > metric_def.max_data_age_hours * 2:
                severity = "critical"
            elif freshness_hours > metric_def.max_data_age_hours:
                severity = "warning"

            indicators.append(
                DataQualityIndicator(
                    organization_id=metric_def.organization_id,
                    data_source=metric_def.data_sources[0]
                    if metric_def.data_sources
                    else "unknown",
                    metric_definition_id=metric_def.id,
                    dimension_keys=snapshot.dimension_values,
                    check_type="freshness",
                    severity=severity,
                    freshness_hours=freshness_hours,
                    period_start=snapshot.period_start,
                    period_end=snapshot.period_end,
                    issues=[
                        {
                            "type": "stale_data",
                            "max_allowed_hours": metric_def.max_data_age_hours,
                            "actual_hours": freshness_hours,
                        }
                    ],
                )
            )

        # Completeness check
        if metric_def.min_sample_size and sample_size is not None:
            severity = "informational"
            if completeness_pct is not None and completeness_pct < 50:
                severity = "critical"
            elif completeness_pct is not None and completeness_pct < 80:
                severity = "warning"

            indicators.append(
                DataQualityIndicator(
                    organization_id=metric_def.organization_id,
                    data_source=metric_def.data_sources[0]
                    if metric_def.data_sources
                    else "unknown",
                    metric_definition_id=metric_def.id,
                    dimension_keys=snapshot.dimension_values,
                    check_type="completeness",
                    severity=severity,
                    completeness_pct=completeness_pct,
                    sample_size=sample_size,
                    expected_record_count=metric_def.min_sample_size,
                    actual_record_count=sample_size,
                    issues=[
                        {
                            "type": "insufficient_sample",
                            "min_required": metric_def.min_sample_size,
                            "actual": sample_size,
                        }
                    ],
                )
            )

        # Coverage check (dimensions present)
        if metric_def.default_dimensions and snapshot.dimension_values:
            expected_dims = set(metric_def.default_dimensions)
            actual_dims = set(snapshot.dimension_values.keys())
            missing_dims = expected_dims - actual_dims

            if missing_dims:
                coverage_pct = round((len(actual_dims) / len(expected_dims)) * 100, 2)
                indicators.append(
                    DataQualityIndicator(
                        organization_id=metric_def.organization_id,
                        data_source=metric_def.data_sources[0]
                        if metric_def.data_sources
                        else "unknown",
                        metric_definition_id=metric_def.id,
                        dimension_keys=snapshot.dimension_values,
                        check_type="coverage",
                        severity="warning" if coverage_pct >= 50 else "critical",
                        completeness_pct=coverage_pct,
                        period_start=snapshot.period_start,
                        period_end=snapshot.period_end,
                        issues=[
                            {
                                "type": "missing_dimensions",
                                "missing": list(missing_dims),
                                "expected": list(expected_dims),
                            }
                        ],
                    )
                )

        if indicators:
            self._session.add_all(indicators)

    # =========================================================================
    # AGGREGATION RECORD UPDATES
    # =========================================================================

    def _update_aggregation(
        self,
        metric_def: MetricDefinition,
        snapshot: AnalyticsSnapshot,
        dimension_filters: dict[str, Any] | None,
        currency: str,
    ) -> None:
        """Update or create aggregation records for dashboard performance."""
        # Determine aggregation types from metric's time_grain
        agg_types = self._get_aggregation_types(metric_def.time_grain)

        for agg_type in agg_types:
            # Calculate aggregation period boundaries
            agg_start, agg_end = self._get_aggregation_period(snapshot.period_start, agg_type)

            # Build dimension key
            dim_keys = dimension_filters or {}
            if snapshot.dimension_values:
                dim_keys.update(snapshot.dimension_values)

            # Add time dimension
            dim_keys["period"] = agg_start.isoformat()

            # Create dimension hash for fast lookup
            dim_hash = hashlib.sha256(json.dumps(dim_keys, sort_keys=True).encode()).hexdigest()[
                :64
            ]

            # Upsert aggregation record
            agg = (
                self._session.query(AggregationRecord)
                .filter(
                    AggregationRecord.organization_id == metric_def.organization_id,
                    AggregationRecord.aggregation_type == agg_type,
                    AggregationRecord.period_start == agg_start,
                    AggregationRecord.period_end == agg_end,
                    AggregationRecord.dimension_hash == dim_hash,
                )
                .first()
            )

            metric_value = {
                "value": str(snapshot.value),
                "sample_size": snapshot.sample_size,
                "currency": snapshot.currency,
                "base_currency_value": str(snapshot.base_currency_value)
                if snapshot.base_currency_value
                else None,
                "freshness_hours": snapshot.data_freshness_hours,
            }

            if agg:
                # Update existing
                existing_values = agg.metric_values or {}
                existing_values[metric_def.code] = metric_value
                agg.metric_values = existing_values
                agg.record_count = (agg.record_count or 0) + (snapshot.sample_size or 0)
                agg.completeness_pct = snapshot.completeness_pct
            else:
                # Create new
                agg = AggregationRecord(
                    organization_id=metric_def.organization_id,
                    aggregation_type=agg_type,
                    period_start=agg_start,
                    period_end=agg_end,
                    dimension_keys=dim_keys,
                    dimension_hash=dim_hash,
                    metric_values={metric_def.code: metric_value},
                    currency=currency,
                    record_count=snapshot.sample_size or 0,
                    completeness_pct=snapshot.completeness_pct,
                )
                self._session.add(agg)

    def _get_aggregation_types(self, time_grain: str) -> list[str]:
        """Map time_grain to aggregation types to compute."""
        mapping = {
            "daily": ["daily", "weekly", "monthly"],
            "weekly": ["weekly", "monthly", "quarterly"],
            "monthly": ["monthly", "quarterly", "annually"],
            "quarterly": ["quarterly", "annually"],
            "annually": ["annually"],
        }
        return mapping.get(time_grain, ["monthly"])

    def _get_aggregation_period(
        self, period_start: datetime, agg_type: str
    ) -> tuple[datetime, datetime]:
        """Calculate aggregation period boundaries."""
        if agg_type == "daily":
            start = period_start.replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(days=1)
        elif agg_type == "weekly":
            # Monday start
            start = period_start - timedelta(days=period_start.weekday())
            start = start.replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(weeks=1)
        elif agg_type == "monthly":
            start = period_start.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            if start.month == 12:
                end = start.replace(year=start.year + 1, month=1)
            else:
                end = start.replace(month=start.month + 1)
        elif agg_type == "quarterly":
            quarter = (period_start.month - 1) // 3
            start = period_start.replace(
                month=quarter * 3 + 1, day=1, hour=0, minute=0, second=0, microsecond=0
            )
            next_quarter_month = (quarter + 1) * 3 + 1
            if next_quarter_month > 12:
                end = start.replace(year=start.year + 1, month=1)
            else:
                end = start.replace(month=next_quarter_month)
        elif agg_type == "annually":
            start = period_start.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
            end = start.replace(year=start.year + 1)
        else:
            start = period_start
            end = start + timedelta(days=1)

        return start, end

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _get_current_version(self, metric_def: MetricDefinition) -> MetricVersion:
        """Get the current effective version of a metric definition."""
        version = (
            self._session.query(MetricVersion)
            .filter(
                MetricVersion.metric_definition_id == metric_def.id,
                MetricVersion.effective_from <= datetime.now(),
                (MetricVersion.effective_until.is_(None))
                | (MetricVersion.effective_until > datetime.now()),
            )
            .order_by(MetricVersion.version_number.desc())
            .first()
        )

        if not version:
            raise AppError(
                status=500,
                code="metric_version_missing",
                title="No effective metric version",
                detail=f"Metric {metric_def.code} has no effective version",
            )
        return version

    def _extract_value(self, result: Any, metric_def: MetricDefinition) -> Decimal:
        """Extract the calculated value from query result."""
        if hasattr(result, "value"):
            return Decimal(str(result.value))
        # Fallback to first column
        return Decimal(str(result[0]))

    def _extract_sample_size(self, result: Any, metric_def: MetricDefinition) -> int | None:
        """Extract sample size from query result."""
        if hasattr(result, "sample_size"):
            return int(result.sample_size)
        return None

    def _calculate_period_start(self, period_end: datetime, time_grain: str) -> datetime:
        """Calculate period start from end and grain."""
        if time_grain == "daily":
            return period_end - timedelta(days=1)
        elif time_grain == "weekly":
            return period_end - timedelta(weeks=1)
        elif time_grain == "monthly":
            if period_end.month == 1:
                return period_end.replace(year=period_end.year - 1, month=12, day=1)
            return period_end.replace(month=period_end.month - 1, day=1)
        elif time_grain == "quarterly":
            quarter = (period_end.month - 1) // 3
            start_month = quarter * 3 + 1
            if start_month == 1:
                return period_end.replace(year=period_end.year - 1, month=10, day=1)
            return period_end.replace(month=start_month - 3, day=1)
        elif time_grain == "annually":
            return period_end.replace(year=period_end.year - 1, month=1, day=1)
        return period_end - timedelta(days=1)

    def _hash_query(self, query: str, params: dict[str, Any]) -> str:
        """Create deterministic hash of query + parameters for provenance."""
        canonical = {
            "query": query.strip(),
            "params": {k: str(v) for k, v in sorted(params.items())},
        }
        return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()


# =============================================================================
# EXCHANGE RATE SERVICE (Required by Calculation Engine)
# =============================================================================


class ExchangeRateService:
    """Service for fetching and managing exchange rates."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._cache: dict[str, tuple[Decimal, datetime]] = {}

    def get_rate(
        self,
        from_currency: str,
        to_currency: str,
        rate_date: datetime,
    ) -> Decimal:
        """Get exchange rate from -> to for a given date."""
        if from_currency == to_currency:
            return Decimal("1.000000")

        cache_key = f"{from_currency}_{to_currency}_{rate_date.date()}"
        if cache_key in self._cache:
            cached_rate, cached_at = self._cache[cache_key]
            if (datetime.now() - cached_at).total_seconds() < 3600:  # 1 hour cache
                return cached_rate

        # Try manual override table first
        rate = self._get_manual_rate(from_currency, to_currency, rate_date)
        if rate:
            self._cache[cache_key] = (rate, datetime.now())
            return rate

        # Try ECB or other external source
        rate = self._get_external_rate(from_currency, to_currency, rate_date)
        if rate:
            self._cache[cache_key] = (rate, datetime.now())
            return rate

        # Fallback: raise error or return 1.0
        raise AppError(
            status=500,
            code="exchange_rate_unavailable",
            title="Exchange rate unavailable",
            detail=(
                f"No exchange rate found for {from_currency} -> {to_currency} on {rate_date.date()}"
            ),
        )

    def _get_manual_rate(
        self, from_currency: str, to_currency: str, rate_date: datetime
    ) -> Decimal | None:
        """Get rate from manual override table (if exists)."""
        # This would query a manual fx_rates table
        # For now, return None to fall through to external
        return None

    def _get_external_rate(
        self, from_currency: str, to_currency: str, rate_date: datetime
    ) -> Decimal | None:
        """Get rate from external source (ECB, etc.)."""
        # In production, this would call ECB API or similar
        # For now, return a dummy rate for testing
        # Real implementation would use httpx to fetch from ECB
        return Decimal("1.000000")  # Placeholder

    def set_manual_rate(
        self,
        from_currency: str,
        to_currency: str,
        rate: Decimal,
        rate_date: datetime,
        set_by_user_id: UUID,
    ) -> None:
        """Set a manual exchange rate override."""
        # Would insert into fx_rates table
        pass
