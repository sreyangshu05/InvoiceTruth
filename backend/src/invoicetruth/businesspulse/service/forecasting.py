"""BusinessPulse Forecasting & AI-Assisted Intelligence Service.

P15-030 — Historical Data Preparation & Forecasting Readiness
P15-031 — Cash Flow Forecasting Engine
P15-032 — Receivables & Payables Forecasting
P15-033 — Supplier Performance Forecasting
P15-034 — AI-Powered Business Insights & Natural Language Analytics
P15-035 — Automated Executive Summary & Business Intelligence Narratives

Forecasting and AI-assisted analytics using verified InvoiceTruth data.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.businesspulse.domain.models import (
    AggregationRecord,
    MetricDefinition,
)
from invoicetruth.core.errors import AppError


@dataclass
class DataQualityReport:
    """Report on historical data quality for forecasting."""

    metric_code: str
    total_periods: int
    periods_with_data: int
    completeness_pct: float
    missing_periods: list[date]
    outliers_count: int
    seasonality_detected: bool
    trend_stability: str  # stable, volatile, trending
    min_periods_for_forecast: int
    recommended_model_types: list[str]
    readiness_score: float  # 0-100


class ForecastingReadinessService:
    """Assess historical data quality and forecasting readiness."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # P15-030 — HISTORICAL DATA PREPARATION & FORECASTING READINESS
    # =========================================================================

    def assess_forecasting_readiness(
        self,
        organization_id: UUID,
        user_id: UUID,
        metric_codes: list[str],
        lookback_months: int = 24,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Assess whether historical data supports forecasting for given metrics."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.forecast.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access forecasting readiness",
            )

        end_date = date.today()
        start_date = end_date - timedelta(days=lookback_months * 30)

        reports = []
        for metric_code in metric_codes:
            report = self._assess_metric_readiness(
                organization_id, metric_code, start_date, end_date, currency
            )
            reports.append(report)

        # Overall readiness
        avg_readiness = sum(r.readiness_score for r in reports) / len(reports) if reports else 0
        ready_count = sum(1 for r in reports if r.readiness_score >= 70)

        return {
            "organization_id": str(organization_id),
            "assessment_date": datetime.now(UTC).isoformat(),
            "lookback_months": lookback_months,
            "currency": currency,
            "overall_readiness_score": round(avg_readiness, 1),
            "metrics_ready_for_forecasting": ready_count,
            "total_metrics_assessed": len(reports),
            "metric_reports": [
                {
                    "metric_code": r.metric_code,
                    "total_periods": r.total_periods,
                    "periods_with_data": r.periods_with_data,
                    "completeness_pct": round(r.completeness_pct, 1),
                    "missing_periods": len(r.missing_periods),
                    "outliers_count": r.outliers_count,
                    "seasonality_detected": r.seasonality_detected,
                    "trend_stability": r.trend_stability,
                    "min_periods_for_forecast": r.min_periods_for_forecast,
                    "recommended_model_types": r.recommended_model_types,
                    "readiness_score": round(r.readiness_score, 1),
                }
                for r in reports
            ],
            "recommendations": self._generate_readiness_recommendations(reports),
            "as_of": datetime.now(UTC).isoformat(),
        }

    def _assess_metric_readiness(
        self,
        organization_id: UUID,
        metric_code: str,
        start_date: date,
        end_date: date,
        currency: str,
    ) -> DataQualityReport:
        """Assess data quality for a single metric."""
        # Get metric definition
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
            return DataQualityReport(
                metric_code=metric_code,
                total_periods=0,
                periods_with_data=0,
                completeness_pct=0.0,
                missing_periods=[],
                outliers_count=0,
                seasonality_detected=False,
                trend_stability="unknown",
                min_periods_for_forecast=12,
                recommended_model_types=[],
                readiness_score=0.0,
            )

        # Get aggregation records for this metric
        records = list(
            self._session.scalars(
                select(AggregationRecord).where(
                    AggregationRecord.organization_id == metric_def.organization_id,
                    AggregationRecord.aggregation_type == "monthly",
                    AggregationRecord.period_start >= start_date,
                    AggregationRecord.period_end <= end_date,
                    AggregationRecord.currency == currency,
                )
            )
        )

        # Build monthly series
        monthly_data = {}
        for record in records:
            if record.metric_values and metric_code in record.metric_values:
                period_key = record.period_start.replace(day=1)
                val = record.metric_values[metric_code].get("value")
                if val is not None:
                    monthly_data[period_key] = Decimal(str(val))

        # Generate expected periods
        expected_periods = []
        current = start_date.replace(day=1)
        while current <= end_date:
            expected_periods.append(current)
            # Move to next month
            if current.month == 12:
                current = current.replace(year=current.year + 1, month=1)
            else:
                current = current.replace(month=current.month + 1)

        # Calculate completeness
        periods_with_data = sum(1 for p in expected_periods if p in monthly_data)
        total_periods = len(expected_periods)
        completeness = (periods_with_data / total_periods * 100) if total_periods > 0 else 0

        missing_periods = [p for p in expected_periods if p not in monthly_data]

        # Detect outliers (simple IQR method)
        values = [monthly_data[p] for p in expected_periods if p in monthly_data]
        outliers_count = self._count_outliers(values)

        # Detect seasonality (simple autocorrelation at lag 12)
        seasonality = self._detect_seasonality(values)

        # Assess trend stability
        trend_stability = self._assess_trend_stability(values)

        # Determine minimum periods needed
        min_periods = self._get_min_periods_for_forecast(metric_code)

        # Recommend model types
        recommended_models = self._recommend_models(values, metric_code)

        # Calculate readiness score
        readiness = self._calculate_readiness_score(
            completeness=completeness,
            periods_with_data=len(values),
            min_required=min_periods,
            has_seasonality=bool(recommended_models),
            outliers=len(values) - outliers_count if values else 0,
        )

        return DataQualityReport(
            metric_code=metric_code,
            total_periods=total_periods,
            periods_with_data=len(values),
            completeness_pct=completeness,
            missing_periods=missing_periods,
            outliers_count=outliers_count,
            seasonality_detected=seasonality,
            trend_stability=trend_stability,
            min_periods_for_forecast=min_periods,
            recommended_model_types=recommended_models,
            readiness_score=readiness,
        )

    def _count_outliers(self, values: list[Decimal]) -> int:
        """Count outliers using IQR method."""
        if len(values) < 4:
            return 0
        vals = sorted([float(v) for v in values])
        q1 = vals[len(vals) // 4]
        q3 = vals[3 * len(vals) // 4]
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        return sum(1 for v in vals if v < lower or v > upper)

    def _detect_seasonality(self, values: list[Decimal]) -> bool:
        """Simple seasonality detection using lag-12 autocorrelation."""
        if len(values) < 24:
            return False
        vals = [float(v) for v in values]
        n = len(vals)
        mean = sum(vals) / n
        var = sum((x - mean) ** 2 for x in vals) / n
        if var == 0:
            return False
        # Lag-12 correlation
        lag12_corr = sum((vals[i] - mean) * (vals[i - 12] - mean) for i in range(12, n)) / (n * var)
        return abs(lag12_corr) > 0.3

    def _assess_trend_stability(self, values: list[Decimal]) -> str:
        """Assess trend stability."""
        if len(values) < 3:
            return "insufficient_data"
        vals = [float(v) for v in values]
        # Linear regression slope
        n = len(vals)
        x = list(range(n))
        y = vals
        sum_x = sum(x)
        sum_y = sum(y)
        sum(x[i] * y[i] for i in range(n))
        sum(xi * xi for xi in x)
        slope = (
            (n * sum(x[i] * y[i] for i in range(n)) - sum_x * sum_y)
            / (n * sum(xi * xi for xi in x) - sum_x**2)
            if (n * sum(xi * xi for xi in x) - sum_x**2) != 0
            else 0
        )
        # R-squared
        y_pred = [slope * xi + (sum_y - slope * sum_x) / n for xi in x]
        ss_res = sum((y[i] - y_pred[i]) ** 2 for i in range(len(y)))
        ss_tot = sum((yi - sum(y) / n) ** 2 for yi in y)
        r2 = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
        if r2 > 0.7:
            return "stable_trend"
        elif r2 > 0.3:
            return "moderate_trend"
        return "volatile"

    def _get_min_periods_for_forecast(self, metric_code: str) -> int:
        """Get minimum periods required for forecasting this metric type."""
        financial_metrics = ["revenue", "expenses", "cash_flow", "receivables", "payables"]
        procurement_metrics = ["po_value", "invoice_value", "spend"]
        delivery_metrics = ["delivery_performance", "on_time_rate"]
        if any(m in metric_code for m in financial_metrics):
            return 12  # 1 year for financial
        elif any(m in metric_code for m in procurement_metrics):
            return 12
        elif any(m in metric_code for m in delivery_metrics):
            return 6
        return 12

    def _recommend_models(self, values: list[Decimal], metric_code: str) -> list[str]:
        """Recommend forecasting models based on data characteristics."""
        if len(values) < 12:
            return ["naive", "moving_average"]

        models = ["arima", "ets", "prophet"]
        vals = [float(v) for v in values]

        # Check for trend
        has_trend = self._assess_trend_stability(vals) != "volatile"
        if has_trend:
            models.append("linear_regression")

        # Check for seasonality
        if self._detect_seasonality([Decimal(str(v)) for v in vals]):
            models.append("sarima")
            models.append("prophet")

        return models

    def _calculate_readiness_score(
        self,
        completeness: float,
        periods_with_data: int,
        min_required: int,
        has_seasonality: bool,
        outliers: int,
    ) -> float:
        """Calculate overall readiness score (0-100)."""
        score = 0.0
        # Completeness (0-40 points)
        score += min(completeness, 40)
        # Data quantity (0-30 points)
        score += min(periods_with_data / 24 * 30, 30)
        # Minimum periods (0-15 points)
        if periods_with_data >= 12:
            score += 15
        elif periods_with_data >= 6:
            score += 10
        elif periods_with_data >= 3:
            score += 5
        # Seasonality bonus (0-10 points)
        if has_seasonality:
            score += 10
        # Outlier penalty (0-5 points deducted)
        score = max(0, score - min(5, 5 * (1 - min(1, len(outliers) / max(1, 12)))))
        return min(100, score)

    def _generate_readiness_recommendations(self, reports: list[DataQualityReport]) -> list[str]:
        """Generate actionable recommendations based on readiness assessment."""
        recs = []
        for r in reports:
            if r.readiness_score < 50:
                recs.append(
                    f"Metric '{r.metric_code}': Insufficient data "
                    f"for reliable forecasting (score: "
                    f"{r.readiness_score:.1f}). Need at least "
                    f"{r.min_periods_for_forecast} periods of "
                    f"historical data."
                )
            elif r.readiness_score < 70:
                recs.append(
                    f"Metric '{r.metric_code}': Marginal readiness "
                    f"(score: {r.readiness_score:.1f}). Consider "
                    f"collecting more data before forecasting."
                )
            if r.completeness_pct < 80:
                recs.append(
                    f"Metric '{r.metric_code}': Low data "
                    f"completeness ({r.completeness_pct:.1f}%). "
                    f"Investigate missing periods: "
                    f"{len(r.missing_periods)} missing."
                )
            if r.outliers_count > len(r.missing_periods) * 0.1:
                recs.append(
                    f"Metric '{r.metric_code}': High outlier count ("
                    f"{r.outliers_count}). Review data quality."
                )
            if not r.seasonality_detected and "prophet" in r.recommended_model_types:
                recs.append(
                    f"Metric '{r.metric_code}': Seasonality not "
                    f"detected. Prophet/SARIMA may overfit."
                )
        if not recs:
            recs.append("All assessed metrics have good forecasting readiness.")
        return recs

    def get_historical_data_summary(
        self,
        organization_id: UUID,
        user_id: UUID,
        metric_codes: list[str],
        lookback_months: int = 24,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get summary of available historical data for metrics."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.forecast.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access historical data summary",
            )

        end_date = date.today()
        start_date = end_date - timedelta(days=lookback_months * 30)

        summary = {}
        for metric_code in metric_codes:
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
                summary[metric_code] = {"error": "Metric not found"}
                continue

            records = list(
                self._session.scalars(
                    select(AggregationRecord).where(
                        AggregationRecord.organization_id == organization_id,
                        AggregationRecord.metric_definition_id == metric_def.id,
                        AggregationRecord.aggregation_type == "monthly",
                        AggregationRecord.period_start >= start_date,
                        AggregationRecord.period_end <= end_date,
                        AggregationRecord.currency == currency,
                    )
                )
            )

            len(records)
            values = []
            for r in records:
                if r.metric_values and metric_code in r.metric_values:
                    v = r.metric_values[metric_code].get("value")
                    if v is not None:
                        values.append(Decimal(str(v)))

            summary[metric_code] = {
                "metric_name": metric_def.name,
                "metric_type": metric_def.metric_type,
                "total_periods": len(records),
                "periods_with_data": len(values),
                "data_range": {
                    "start": min([r.period_start for r in records]).isoformat()
                    if records
                    else None,
                    "end": max([r.period_end for r in records]).isoformat() if records else None,
                },
                "statistics": {
                    "min": str(min(values)) if values else None,
                    "max": str(max(values)) if values else None,
                    "avg": str(sum(values) / len(values)) if values else None,
                    "std": str(self._std(values)) if len(values) > 1 else None,
                },
                "currency": currency,
            }

        return {
            "organization_id": str(organization_id),
            "lookback_months": lookback_months,
            "currency": currency,
            "metrics": summary,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def _std(self, values: list[Decimal]) -> Decimal:
        """Calculate standard deviation."""
        if len(values) < 2:
            return Decimal("0")
        vals = [float(v) for v in values]
        sum(vals) / len(vals)
        variance = sum((x - sum(vals) / len(vals)) ** 2 for x in vals) / (len(vals) - 1)
        return Decimal(str(variance**0.5))
