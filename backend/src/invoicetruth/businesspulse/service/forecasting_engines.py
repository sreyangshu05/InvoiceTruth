"""BusinessPulse Forecasting Engines.

P15-031 — Cash Flow Forecasting Engine
P15-032 — Receivables & Payables Forecasting
P15-033 — Supplier Performance Forecasting

Forecasting engines with confidence intervals and model management.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.businesspulse.domain.models import (
    ForecastRecord,
)
from invoicetruth.core.errors import AppError
from invoicetruth.deliveryproof.domain.models import (
    FulfilmentReconciliation,
)
from invoicetruth.paymatch.domain.models import (
    PaymentRecord,
)
from invoicetruth.purchaseverify.domain.models import (
    PurchaseOrder,
)


@dataclass
class ForecastResult:
    """Result of a forecast calculation."""

    period_start: date
    period_end: date
    predicted_value: Decimal
    confidence_lower: Decimal | None
    confidence_upper: Decimal | None
    confidence_level: float


class CashFlowForecastingEngine:
    """Cash flow forecasting with multiple model support and confidence intervals."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # P15-031 — CASH FLOW FORECASTING ENGINE
    # =========================================================================

    def generate_cash_flow_forecast(
        self,
        organization_id: UUID,
        user_id: UUID,
        horizon_months: int = 3,
        confidence_level: float = 0.95,
        model_type: str = "auto",
        scenario_params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Generate cash flow forecast with confidence intervals.

        Args:
            organization_id: Tenant organization
            user_id: Requesting user
            horizon_months: Forecast horizon (1-12 months)
            confidence_level: Confidence level (0.8-0.99)
            model_type: arima, prophet, lstm, linear_regression, exponential_smoothing,
                monte_carlo, auto
            scenario_params: What-if scenario parameters

        Returns:
            Forecast with confidence intervals and assumptions
        """
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.forecast.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access cash flow forecasting",
            )

        if not 1 <= horizon_months <= 12:
            raise AppError(
                status=400,
                code="invalid_horizon",
                title="Invalid forecast horizon",
                detail="Horizon must be between 1 and 12 months",
            )

        if not 0.8 <= confidence_level <= 0.99:
            raise AppError(
                status=400,
                code="invalid_confidence",
                title="Invalid confidence level",
                detail="Confidence level must be between 0.8 and 0.99",
            )

        # Get historical data for modeling
        historical_data = self._get_historical_cash_flow(organization_id, lookback_months=24)

        if len(historical_data) < 6:
            raise AppError(
                status=400,
                code="insufficient_data",
                title="Insufficient historical data",
                detail="Need at least 6 months of historical cash flow data",
            )

        # Apply scenario adjustments if provided
        if scenario_params:
            historical_data = self._apply_scenario(historical_data, scenario_params)

        # Select and run model
        model_type = self._select_model(historical_data, model_type)
        forecast_results = self._run_forecast_model(
            historical_data, horizon_months, confidence_level, model_type
        )

        # Store forecast record
        forecast_record = self._store_forecast(
            organization_id=organization_id,
            forecast_type="cash_flow",
            model_type=model_type,
            model_version="1.0",
            horizon=horizon_months,
            confidence_level=confidence_level,
            forecast_results=forecast_results,
            scenario_params=scenario_params,
            created_by=user_id,
        )

        return {
            "forecast_id": str(forecast_record.id),
            "forecast_type": "cash_flow",
            "horizon_months": horizon_months,
            "confidence_level": confidence_level,
            "model_used": model_type,
            "model_version": "1.0",
            "generated_at": datetime.now(UTC).isoformat(),
            "forecast": [
                {
                    "period_start": r.period_start.isoformat(),
                    "period_end": r.period_end.isoformat(),
                    "predicted_value": str(r.predicted_value),
                    "confidence_lower": str(r.confidence_lower) if r.confidence_lower else None,
                    "confidence_upper": str(r.confidence_upper) if r.confidence_upper else None,
                    "confidence_level": r.confidence_level,
                }
                for r in forecast_results
            ],
            "assumptions": self._get_forecast_assumptions(historical_data, scenario_params),
            "model_metrics": self._get_model_metrics(historical_data, model_type),
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_cash_flow_forecast(
        self,
        organization_id: UUID,
        user_id: UUID,
        forecast_id: UUID,
    ) -> dict[str, Any]:
        """Retrieve a stored cash flow forecast."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.forecast.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access cash flow forecasting",
            )

        forecast = self._session.get(ForecastRecord, forecast_id)
        if not forecast or forecast.organization_id != organization_id:
            raise AppError(
                status=404,
                code="forecast_not_found",
                title="Forecast not found",
                detail="Cash flow forecast not found",
            )

        if forecast.forecast_type != "cash_flow":
            raise AppError(
                status=400,
                code="invalid_forecast_type",
                title="Invalid forecast type",
                detail="Requested forecast is not a cash flow forecast",
            )

        # Parse assumptions
        assumptions = forecast.assumptions or {}

        return {
            "forecast_id": str(forecast.id),
            "forecast_type": forecast.forecast_type,
            "horizon": forecast.horizon,
            "model_type": forecast.model_type,
            "model_version": forecast.model_version,
            "confidence_level": float(forecast.confidence_level),
            "status": forecast.status,
            "generated_at": forecast.generated_at.isoformat(),
            "validated_at": forecast.validated_at.isoformat() if forecast.validated_at else None,
            "assumptions": assumptions,
            "scenario_parameters": forecast.scenario_parameters,
            "mae": str(forecast.mae) if forecast.mae else None,
            "rmse": str(forecast.rmse) if forecast.rmse else None,
            "mape": str(forecast.mape) if forecast.mape else None,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def list_cash_flow_forecasts(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """List cash flow forecasts for an organization."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.forecast.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list cash flow forecasts",
            )

        query = select(ForecastRecord).where(
            ForecastRecord.organization_id == organization_id,
            ForecastRecord.forecast_type == "cash_flow",
        )

        if status:
            query = query.where(ForecastRecord.status == status)

        query = query.order_by(ForecastRecord.generated_at.desc()).limit(limit).offset(offset)

        forecasts = list(self._session.scalars(query).all())

        return {
            "forecasts": [
                {
                    "forecast_id": str(f.id),
                    "horizon": f.horizon,
                    "model_type": f.model_type,
                    "model_version": f.model_version,
                    "confidence_level": float(f.confidence_level),
                    "status": f.status,
                    "generated_at": f.generated_at.isoformat(),
                    "validated_at": f.validated_at.isoformat() if f.validated_at else None,
                    "generated_by": f.generated_by,
                }
                for f in forecasts
            ],
            "total": len(forecasts),
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # INTERNAL METHODS
    # =========================================================================

    def _get_historical_cash_flow(
        self, organization_id: UUID, lookback_months: int = 24
    ) -> list[dict[str, Any]]:
        """Get historical monthly cash flow data."""
        end_date = date.today().replace(day=1) - timedelta(days=1)
        start_date = end_date - timedelta(days=30 * lookback_months)

        # Get inflows (customer payments, incoming transfers)
        inflows = self._session.scalars(
            select(
                func.date_trunc("month", PaymentRecord.payment_date).label("month"),
                func.sum(PaymentRecord.payment_amount).label("total"),
            )
            .where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(["completed", "settled"]),
                PaymentRecord.payment_type.in_(
                    ["customer_receipt", "incoming_transfer", "refund_received"]
                ),
                PaymentRecord.payment_date >= start_date,
                PaymentRecord.payment_date <= end_date,
            )
            .group_by(func.date_trunc("month", PaymentRecord.payment_date))
        ).all()

        # Get outflows (supplier payments, outgoing transfers)
        outflows = self._session.scalars(
            select(
                func.date_trunc("month", PaymentRecord.payment_date).label("month"),
                func.sum(PaymentRecord.payment_amount).label("total"),
            )
            .where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(["completed", "settled"]),
                PaymentRecord.payment_type.in_(
                    ["supplier_payment", "outgoing_transfer", "expense_payment", "refund_sent"]
                ),
                PaymentRecord.payment_date >= start_date,
                PaymentRecord.payment_date <= end_date,
            )
            .group_by(func.date_trunc("month", PaymentRecord.payment_date))
        ).all()

        # Combine into monthly net cash flow
        monthly_flow = defaultdict(lambda: {"inflow": Decimal("0"), "outflow": Decimal("0")})

        for month, total in inflows:
            monthly_flow[month]["inflow"] += total

        for month, total in outflows:
            monthly_flow[month]["outflow"] += total

        # Build sorted time series
        results = []
        for month in sorted(monthly_flow.keys()):
            results.append(
                {
                    "period": month.date(),
                    "inflow": monthly_flow[month]["inflow"],
                    "outflow": monthly_flow[month]["outflow"],
                    "net": monthly_flow[month]["inflow"] - monthly_flow[month]["outflow"],
                }
            )

        return results

    def _apply_scenario(self, historical_data: list[dict], scenario_params: dict) -> list[dict]:
        """Apply what-if scenario adjustments to historical data."""
        adjusted = []
        for point in historical_data:
            new_point = point.copy()
            # Apply growth rate
            if "growth_rate" in scenario_params:
                growth = Decimal(str(scenario_params["growth_rate"]))
                new_point["inflow"] *= 1 + growth / 100
                new_point["outflow"] *= 1 + growth / 100
            # Apply payment delay
            if "payment_delay_days" in scenario_params:
                scenario_params["payment_delay_days"]
                # This would shift cash flows - simplified here
                pass
            # Apply supplier payment terms change
            if "supplier_terms_change_pct" in scenario_params:
                change = Decimal(str(scenario_params["supplier_terms_change_pct"]))
                new_point["outflow"] *= 1 + change / 100
            adjusted.append(new_point)
        return adjusted

    def _select_model(self, historical_data: list[dict], model_type: str) -> str:
        """Select best model based on data characteristics."""
        if model_type != "auto":
            return model_type

        n = len(historical_data)
        if n < 12:
            return "moving_average"
        elif n < 24:
            return "exponential_smoothing"
        else:
            # Check for trend and seasonality
            values = [float(d["net"]) for d in historical_data]
            if self._has_trend(values):
                if self._has_seasonality(values):
                    return "sarima"
                return "arima"
            return "exponential_smoothing"

    def _has_trend(self, values: list[float]) -> bool:
        """Check if data has a trend using linear regression."""
        if len(values) < 3:
            return False
        n = len(values)
        list(range(n))
        sum_x = sum(range(n))
        sum_y = sum(values)
        sum(i * values[i] for i in range(n))
        sum_x2 = sum(i * i for i in range(n))
        denom = n * sum_x2 - sum_x * sum_x
        if denom == 0:
            return False
        slope = (n * sum(i * values[i] for i in range(n)) - sum_x * sum_y) / denom
        return abs(slope) > 0.01 * (max(values) - min(values))

    def _has_seasonality(self, values: list[float]) -> bool:
        """Check for seasonality using lag-12 autocorrelation."""
        if len(values) < 24:
            return False
        vals = values
        n = len(vals)
        mean = sum(vals) / n
        var = sum((x - mean) ** 2 for x in vals) / n
        if var == 0:
            return False
        lag12_corr = sum((vals[i] - mean) * (vals[i - 12] - mean) for i in range(12, n)) / (n * var)
        return abs(lag12_corr) > 0.3

    def _run_forecast_model(
        self,
        historical_data: list[dict],
        horizon_months: int,
        confidence_level: float,
        model_type: str,
    ) -> list[ForecastResult]:
        """Run the selected forecasting model."""
        if model_type == "moving_average":
            return self._moving_average_forecast(historical_data, horizon_months, confidence_level)
        elif model_type == "exponential_smoothing":
            return self._exponential_smoothing_forecast(
                historical_data, horizon_months, confidence_level
            )
        elif model_type == "linear_regression":
            return self._linear_regression_forecast(
                historical_data, horizon_months, confidence_level
            )
        elif model_type == "arima":
            return self._arima_forecast(historical_data, horizon_months, confidence_level)
        elif model_type == "sarima":
            return self._sarima_forecast(historical_data, horizon_months, confidence_level)
        else:
            return self._exponential_smoothing_forecast(
                historical_data, horizon_months, confidence_level
            )

    def _moving_average_forecast(
        self, historical_data: list[dict], horizon_months: int, confidence_level: float
    ) -> list[ForecastResult]:
        """Simple moving average forecast."""
        window = min(3, len(historical_data))
        recent = historical_data[-window:]
        avg_net = sum(d["net"] for d in recent) / len(recent)
        std_net = (
            statistics.stdev([float(d["net"]) for d in historical_data])
            if len(historical_data) > 1
            else 0
        )

        results = []
        last_date = historical_data[-1]["period"]
        for _i in range(1, horizon_months + 1):
            if last_date.month == 12:
                next_date = last_date.replace(year=last_date.year + 1, month=1)
            else:
                next_date = last_date.replace(month=last_date.month + 1)

            # Simple confidence interval
            z = 1.96 if confidence_level >= 0.95 else 1.645
            margin = Decimal(str(z * std_net))

            results.append(
                ForecastResult(
                    period_start=next_date,
                    period_end=(next_date + timedelta(days=30)).replace(day=1) - timedelta(days=1),
                    predicted_value=avg_net,
                    confidence_lower=avg_net - margin,
                    confidence_upper=avg_net + margin,
                    confidence_level=confidence_level,
                )
            )
            last_date = next_date
        return results

    def _exponential_smoothing_forecast(
        self, historical_data: list[dict], horizon_months: int, confidence_level: float
    ) -> list[ForecastResult]:
        """Simple exponential smoothing (SES) forecast."""
        alpha = 0.3  # smoothing factor
        values = [float(d["net"]) for d in historical_data]

        # Initialize
        level = values[0]
        for v in values[1:]:
            level = alpha * v + (1 - alpha) * level

        forecast_value = Decimal(str(level))
        std_net = statistics.stdev(values) if len(values) > 1 else 0

        results = []
        last_date = historical_data[-1]["period"]
        z = 1.96 if confidence_level >= 0.95 else 1.645
        margin = Decimal(str(z * std_net))

        for _i in range(1, horizon_months + 1):
            if last_date.month == 12:
                next_date = last_date.replace(year=last_date.year + 1, month=1)
            else:
                next_date = last_date.replace(month=last_date.month + 1)

            results.append(
                ForecastResult(
                    period_start=next_date,
                    period_end=(next_date + timedelta(days=30)).replace(day=1) - timedelta(days=1),
                    predicted_value=forecast_value,
                    confidence_lower=forecast_value - margin,
                    confidence_upper=forecast_value + margin,
                    confidence_level=confidence_level,
                )
            )
            last_date = next_date
        return results

    def _linear_regression_forecast(
        self, historical_data: list[dict], horizon_months: int, confidence_level: float
    ) -> list[ForecastResult]:
        """Linear regression forecast with confidence intervals."""
        n = len(historical_data)
        x = list(range(n))
        y = [float(d["net"]) for d in historical_data]

        sum_x = sum(range(n))
        sum_y = sum(y)
        sum_xy = sum(i * y[i] for i in range(n))
        sum_x2 = sum(i * i for i in range(n))

        denom = n * sum_x2 - sum_x * sum_x
        if denom == 0:
            return self._exponential_smoothing_forecast(
                historical_data, horizon_months, confidence_level
            )

        slope = (n * sum_xy - sum_x * sum_y) / denom
        intercept = (sum_y - slope * sum_x) / n

        # Calculate residuals for confidence interval
        y_pred = [slope * xi + intercept for xi in x]
        residuals = [y[i] - y_pred[i] for i in range(n)]
        std_resid = statistics.stdev(residuals) if len(residuals) > 1 else 0

        results = []
        historical_data[-1]["period"]
        z = 1.96 if confidence_level >= 0.95 else 1.645
        Decimal(str(z * std_resid))

        for i in range(1, horizon_months + 1):
            if historical_data[-1]["period"].month == 12:
                next_date = historical_data[-1]["period"].replace(
                    year=historical_data[-1]["period"].year + 1, month=1
                )
            else:
                next_date = historical_data[-1]["period"].replace(
                    month=historical_data[-1]["period"].month + 1
                )

            predicted = Decimal(str(slope * (n + i - 1) + intercept))
            results.append(
                ForecastResult(
                    period_start=next_date,
                    period_end=(next_date + timedelta(days=30)).replace(day=1) - timedelta(days=1),
                    predicted_value=predicted,
                    confidence_lower=predicted - Decimal(str(z * std_resid)),
                    confidence_upper=predicted + Decimal(str(z * std_resid)),
                    confidence_level=confidence_level,
                )
            )
        return results

    def _arima_forecast(
        self, historical_data: list[dict], horizon_months: int, confidence_level: float
    ) -> list[ForecastResult]:
        """ARIMA forecast - simplified implementation."""
        # In production, would use statsmodels or similar
        # Fall back to exponential smoothing for now
        return self._exponential_smoothing_forecast(
            historical_data, horizon_months, confidence_level
        )

    def _sarima_forecast(
        self, historical_data: list[dict], horizon_months: int, confidence_level: float
    ) -> list[ForecastResult]:
        """SARIMA forecast - simplified implementation."""
        # In production, would use statsmodels SARIMAX
        # Fall back to exponential smoothing for now
        return self._exponential_smoothing_forecast(
            historical_data, horizon_months, confidence_level
        )

    def _store_forecast(
        self,
        organization_id: UUID,
        forecast_type: str,
        model_type: str,
        model_version: str,
        horizon: int,
        confidence_level: float,
        forecast_results: list[ForecastResult],
        scenario_params: dict | None,
        created_by: UUID,
    ) -> ForecastRecord:
        """Store forecast record in database."""
        # Calculate model metrics

        forecast = ForecastRecord(
            organization_id=organization_id,
            forecast_type=forecast_type,
            model_type=model_type,
            model_version="1.0",
            horizon=len(forecast_results),
            period_start=forecast_results[0].period_start,
            period_end=forecast_results[-1].period_end,
            currency="USD",  # Would come from context
            predicted_value=forecast_results[0].predicted_value,  # First period
            confidence_interval_lower=forecast_results[0].confidence_lower,
            confidence_interval_upper=forecast_results[0].confidence_upper,
            confidence_level=Decimal(str(confidence_level)),
            assumptions={"model": model_type, "horizon_months": len(forecast_results)},
            scenario_parameters=scenario_params,
            generated_by=f"user:{created_by}",
            status="generated",
        )
        self._session.add(forecast)
        self._session.flush()
        return forecast

    def _get_forecast_assumptions(
        self, historical_data: list[dict], scenario_params: dict | None
    ) -> dict[str, Any]:
        """Generate assumptions documentation for forecast."""
        return {
            "historical_periods": len(historical_data),
            "data_range": {
                "start": historical_data[0]["period"].isoformat() if historical_data else None,
                "end": historical_data[-1]["period"].isoformat() if historical_data else None,
            },
            "model_selection": "auto" if True else "manual",
            "scenario_params": scenario_params,
            "key_assumptions": [
                "Historical patterns will continue",
                "No major market disruptions expected",
                "Payment terms remain stable",
                "No major supplier/customer changes",
            ],
            "limitations": [
                "Does not account for major market disruptions",
                "Assumes linear continuation of trends",
                "Confidence intervals based on historical volatility",
            ],
        }

    def _get_model_metrics(self, historical_data: list[dict], model_type: str) -> dict[str, Any]:
        """Calculate model performance metrics on historical data."""
        if len(historical_data) < 6:
            return {"note": "Insufficient data for model validation"}

        # Simple backtesting: train on first 70%, test on last 30%
        split = int(len(historical_data) * 0.7)
        train = historical_data[:split]
        test = historical_data[split:]

        # Run model on train data
        train_results = self._run_forecast_model(train, len(test), 0.95, model_type)

        # Calculate errors
        actuals = [float(d["net"]) for d in test]
        predicted = [float(r.predicted_value) for r in train_results]

        if len(actuals) != len(predicted) or not actuals:
            return {"note": "Insufficient test data for metrics"}

        mae = sum(abs(a - p) for a, p in zip(actuals, predicted, strict=False)) / len(actuals)
        rmse = (
            sum((a - p) ** 2 for a, p in zip(actuals, predicted, strict=False)) / len(actuals)
        ) ** 0.5
        mape = (
            sum(abs(a - p) / abs(a) for a, p in zip(actuals, predicted, strict=False) if a != 0)
            / len([a for a in actuals if a != 0])
            if any(a != 0 for a in actuals)
            else 0
        )

        return {
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "mape": round(mape, 4),
            "test_periods": len(test),
            "train_periods": len(train),
        }

    # =========================================================================
    # P15-032 — RECEIVABLES & PAYABLES FORECASTING
    # =========================================================================

    def generate_receivables_forecast(
        self,
        organization_id: UUID,
        user_id: UUID,
        horizon_months: int = 3,
        confidence_level: float = 0.95,
        model_type: str = "auto",
        scenario_params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Generate receivables forecast with expected collections.

        Args:
            organization_id: Tenant organization
            user_id: Requesting user
            horizon_months: Forecast horizon (1-12 months)
            confidence_level: Confidence level (0.8-0.99)
            model_type: arima, prophet, lstm, linear_regression, exponential_smoothing,
                monte_carlo, auto
            scenario_params: What-if scenario parameters

        Returns:
            Forecast of expected collections with aging bucket breakdown
        """
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.forecast.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access receivables forecasting",
            )

        if not 1 <= horizon_months <= 12:
            raise AppError(
                status=400,
                code="invalid_horizon",
                title="Invalid forecast horizon",
                detail="Horizon must be between 1 and 12 months",
            )

        if not 0.8 <= confidence_level <= 0.99:
            raise AppError(
                status=400,
                code="invalid_confidence",
                title="Invalid confidence level",
                detail="Confidence level must be between 0.8 and 0.99",
            )

        # Get historical receivables data
        historical_data = self._get_historical_receivables(organization_id, lookback_months=24)

        if len(historical_data) < 6:
            raise AppError(
                status=400,
                code="insufficient_data",
                title="Insufficient historical data",
                detail="Need at least 6 months of historical receivables data",
            )

        # Apply scenario adjustments if provided
        if scenario_params:
            historical_data = self._apply_receivables_scenario(historical_data, scenario_params)

        # Select and run model
        model_type = self._select_model(historical_data, model_type)
        forecast_results = self._run_forecast_model(
            historical_data, horizon_months, confidence_level, model_type
        )

        # Store forecast record
        forecast_record = self._store_forecast(
            organization_id=organization_id,
            forecast_type="receivables",
            model_type=model_type,
            model_version="1.0",
            horizon=horizon_months,
            confidence_level=confidence_level,
            forecast_results=forecast_results,
            scenario_params=scenario_params,
            created_by=user_id,
        )

        return {
            "forecast_id": str(forecast_record.id),
            "forecast_type": "receivables",
            "horizon_months": horizon_months,
            "confidence_level": confidence_level,
            "model_used": model_type,
            "model_version": "1.0",
            "generated_at": datetime.now(UTC).isoformat(),
            "forecast": [
                {
                    "period_start": r.period_start.isoformat(),
                    "period_end": r.period_end.isoformat(),
                    "predicted_value": str(r.predicted_value),
                    "confidence_lower": str(r.confidence_lower) if r.confidence_lower else None,
                    "confidence_upper": str(r.confidence_upper) if r.confidence_upper else None,
                    "confidence_level": r.confidence_level,
                }
                for r in forecast_results
            ],
            "assumptions": self._get_forecast_assumptions(historical_data, scenario_params),
            "model_metrics": self._get_model_metrics(historical_data, model_type),
            "as_of": datetime.now(UTC).isoformat(),
        }

    def generate_payables_forecast(
        self,
        organization_id: UUID,
        user_id: UUID,
        horizon_months: int = 3,
        confidence_level: float = 0.95,
        model_type: str = "auto",
        scenario_params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Generate payables forecast with expected payments.

        Args:
            organization_id: Tenant organization
            user_id: Requesting user
            horizon_months: Forecast horizon (1-12 months)
            confidence_level: Confidence level (0.8-0.99)
            model_type: arima, prophet, lstm, linear_regression, exponential_smoothing,
                monte_carlo, auto
            scenario_params: What-if scenario parameters

        Returns:
            Forecast of expected payments with due date distribution
        """
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.forecast.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access payables forecasting",
            )

        if not 1 <= horizon_months <= 12:
            raise AppError(
                status=400,
                code="invalid_horizon",
                title="Invalid forecast horizon",
                detail="Horizon must be between 1 and 12 months",
            )

        if not 0.8 <= confidence_level <= 0.99:
            raise AppError(
                status=400,
                code="invalid_confidence",
                title="Invalid confidence level",
                detail="Confidence level must be between 0.8 and 0.99",
            )

        # Get historical payables data
        historical_data = self._get_historical_payables(organization_id, lookback_months=24)

        if len(historical_data) < 6:
            raise AppError(
                status=400,
                code="insufficient_data",
                title="Insufficient historical data",
                detail="Need at least 6 months of historical payables data",
            )

        # Apply scenario adjustments if provided
        if scenario_params:
            historical_data = self._apply_payables_scenario(historical_data, scenario_params)

        # Select and run model
        model_type = self._select_model(historical_data, model_type)
        forecast_results = self._run_forecast_model(
            historical_data, horizon_months, confidence_level, model_type
        )

        # Store forecast record
        forecast_record = self._store_forecast(
            organization_id=organization_id,
            forecast_type="payables",
            model_type=model_type,
            model_version="1.0",
            horizon=horizon_months,
            confidence_level=confidence_level,
            forecast_results=forecast_results,
            scenario_params=scenario_params,
            created_by=user_id,
        )

        return {
            "forecast_id": str(forecast_record.id),
            "forecast_type": "payables",
            "horizon_months": horizon_months,
            "confidence_level": confidence_level,
            "model_used": model_type,
            "model_version": "1.0",
            "generated_at": datetime.now(UTC).isoformat(),
            "forecast": [
                {
                    "period_start": r.period_start.isoformat(),
                    "period_end": r.period_end.isoformat(),
                    "predicted_value": str(r.predicted_value),
                    "confidence_lower": str(r.confidence_lower) if r.confidence_lower else None,
                    "confidence_upper": str(r.confidence_upper) if r.confidence_upper else None,
                    "confidence_level": r.confidence_level,
                }
                for r in forecast_results
            ],
            "assumptions": self._get_forecast_assumptions(historical_data, scenario_params),
            "model_metrics": self._get_model_metrics(historical_data, model_type),
            "as_of": datetime.now(UTC).isoformat(),
        }

    def _get_historical_receivables(
        self, organization_id: UUID, lookback_months: int = 24
    ) -> list[dict[str, Any]]:
        """Get historical monthly receivables collections data."""
        end_date = date.today().replace(day=1) - timedelta(days=1)
        start_date = end_date - timedelta(days=30 * lookback_months)

        # Get customer payments (incoming)
        payments = self._session.scalars(
            select(
                func.date_trunc("month", PaymentRecord.payment_date).label("month"),
                func.sum(PaymentRecord.payment_amount).label("total"),
            )
            .where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(["completed", "settled"]),
                PaymentRecord.payment_type.in_(
                    ["customer_receipt", "incoming_transfer", "refund_received"]
                ),
                PaymentRecord.payment_date >= start_date,
                PaymentRecord.payment_date <= end_date,
            )
            .group_by(func.date_trunc("month", PaymentRecord.payment_date))
        ).all()

        # Build monthly series
        monthly_collections = defaultdict(Decimal)
        for month, total in payments:
            monthly_collections[month] += total

        results = []
        for month in sorted(monthly_collections.keys()):
            results.append(
                {
                    "period": month.date(),
                    "collections": monthly_collections[month],
                }
            )

        return results

    def _get_historical_payables(
        self, organization_id: UUID, lookback_months: int = 24
    ) -> list[dict[str, Any]]:
        """Get historical monthly payables payments data."""
        end_date = date.today().replace(day=1) - timedelta(days=1)
        start_date = end_date - timedelta(days=30 * lookback_months)

        # Get supplier payments (outgoing)
        payments = self._session.scalars(
            select(
                func.date_trunc("month", PaymentRecord.payment_date).label("month"),
                func.sum(PaymentRecord.payment_amount).label("total"),
            )
            .where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(["completed", "settled"]),
                PaymentRecord.payment_type.in_(
                    ["supplier_payment", "outgoing_transfer", "expense_payment", "refund_sent"]
                ),
                PaymentRecord.payment_date >= start_date,
                PaymentRecord.payment_date <= end_date,
            )
            .group_by(func.date_trunc("month", PaymentRecord.payment_date))
        ).all()

        # Build monthly series
        monthly_payments = defaultdict(Decimal)
        for month, total in payments:
            monthly_payments[month] += total

        results = []
        for month in sorted(monthly_payments.keys()):
            results.append(
                {
                    "period": month.date(),
                    "payments": monthly_payments[month],
                }
            )

        return results

    def _apply_receivables_scenario(
        self, historical_data: list[dict], scenario_params: dict
    ) -> list[dict]:
        """Apply what-if scenario adjustments to receivables historical data."""
        adjusted = []
        for point in historical_data:
            new_point = point.copy()
            # Apply collection rate change
            if "collection_rate_change" in scenario_params:
                change = Decimal(str(scenario_params["collection_rate_change"]))
                new_point["collections"] *= 1 + change / 100
            # Apply payment delay scenario
            if "customer_payment_delay_days" in scenario_params:
                # Would shift collections - simplified
                pass
            adjusted.append(new_point)
        return adjusted

    def _apply_payables_scenario(
        self, historical_data: list[dict], scenario_params: dict
    ) -> list[dict]:
        """Apply what-if scenario adjustments to payables historical data."""
        adjusted = []
        for point in historical_data:
            new_point = point.copy()
            # Apply supplier payment terms change
            if "supplier_terms_change_pct" in scenario_params:
                change = Decimal(str(scenario_params["supplier_terms_change_pct"]))
                new_point["payments"] *= 1 + change / 100
            # Apply early payment discount utilization
            if "early_payment_discount_rate" in scenario_params:
                rate = Decimal(str(scenario_params["early_payment_discount_rate"]))
                new_point["payments"] *= 1 - rate / 100
            adjusted.append(new_point)
        return adjusted

    # =========================================================================
    # P15-033 — SUPPLIER PERFORMANCE FORECASTING
    # =========================================================================

    def generate_supplier_performance_forecast(
        self,
        organization_id: UUID,
        user_id: UUID,
        horizon_months: int = 3,
        confidence_level: float = 0.95,
        model_type: str = "auto",
        supplier_entity_id: UUID | None = None,
        scenario_params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Generate supplier performance forecast.

        Args:
            organization_id: Tenant organization
            user_id: Requesting user
            horizon_months: Forecast horizon (1-12 months)
            confidence_level: Confidence level (0.8-0.99)
            model_type: arima, prophet, lstm, linear_regression, exponential_smoothing,
                monte_carlo, auto
            supplier_entity_id: Optional specific supplier to forecast
            scenario_params: What-if scenario parameters

        Returns:
            Forecast of supplier delivery delays, payment disputes, invoice discrepancies
        """
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.forecast.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access supplier performance forecasting",
            )

        if not 1 <= horizon_months <= 12:
            raise AppError(
                status=400,
                code="invalid_horizon",
                title="Invalid forecast horizon",
                detail="Horizon must be between 1 and 12 months",
            )

        if not 0.8 <= confidence_level <= 0.99:
            raise AppError(
                status=400,
                code="invalid_confidence",
                title="Invalid confidence level",
                detail="Confidence level must be between 0.8 and 0.99",
            )

        # Get historical supplier performance data
        historical_data = self._get_historical_supplier_performance(
            organization_id, supplier_entity_id, lookback_months=24
        )

        if len(historical_data) < 6:
            raise AppError(
                status=400,
                code="insufficient_data",
                title="Insufficient historical data",
                detail="Need at least 6 months of historical supplier performance data",
            )

        # Apply scenario adjustments if provided
        if scenario_params:
            historical_data = self._apply_supplier_scenario(historical_data, scenario_params)

        # Select and run model
        model_type = self._select_model(historical_data, model_type)
        forecast_results = self._run_forecast_model(
            historical_data, horizon_months, confidence_level, model_type
        )

        # Store forecast record
        forecast_record = self._store_forecast(
            organization_id=organization_id,
            forecast_type="supplier_performance",
            model_type=model_type,
            model_version="1.0",
            horizon=horizon_months,
            confidence_level=confidence_level,
            forecast_results=forecast_results,
            scenario_params=scenario_params,
            created_by=user_id,
        )

        return {
            "forecast_id": str(forecast_record.id),
            "forecast_type": "supplier_performance",
            "horizon_months": horizon_months,
            "confidence_level": confidence_level,
            "model_used": model_type,
            "model_version": "1.0",
            "generated_at": datetime.now(UTC).isoformat(),
            "forecast": [
                {
                    "period_start": r.period_start.isoformat(),
                    "period_end": r.period_end.isoformat(),
                    "predicted_value": str(r.predicted_value),
                    "confidence_lower": str(r.confidence_lower) if r.confidence_lower else None,
                    "confidence_upper": str(r.confidence_upper) if r.confidence_upper else None,
                    "confidence_level": r.confidence_level,
                }
                for r in forecast_results
            ],
            "assumptions": self._get_forecast_assumptions(historical_data, scenario_params),
            "model_metrics": self._get_model_metrics(historical_data, model_type),
            "as_of": datetime.now(UTC).isoformat(),
        }

    def _get_historical_supplier_performance(
        self,
        organization_id: UUID,
        supplier_entity_id: UUID | None,
        lookback_months: int = 24,
    ) -> list[dict[str, Any]]:
        """Get historical supplier performance metrics."""
        end_date = date.today().replace(day=1) - timedelta(days=1)
        start_date = end_date - timedelta(days=30 * lookback_months)

        # Get fulfilment reconciliations for delivery performance
        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= start_date,
                    FulfilmentReconciliation.created_at <= end_date,
                )
            )
        )

        # Filter by supplier if specified
        if supplier_entity_id:
            po_ids = set(r.purchase_order_id for r in reconciliations)
            pos = {
                p.id: p
                for p in self._session.scalars(
                    select(PurchaseOrder).where(PurchaseOrder.id.in_(po_ids))
                )
            }
            reconciliations = [
                r
                for r in reconciliations
                if r.purchase_order_id in pos
                and pos[r.purchase_order_id].supplier_entity_id == supplier_entity_id
            ]

        # Group by month
        monthly = defaultdict(
            lambda: {
                "on_time": 0,
                "late": 0,
                "partial": 0,
                "rejected": 0,
                "total": 0,
                "avg_fulfilment_pct": [],
                "delays": [],
            }
        )

        for r in reconciliations:
            month_key = r.created_at.replace(day=1)
            m = monthly[month_key]
            m["total"] += 1

            # Fulfilment
            if r.fulfilment_pct:
                m["avg_fulfilment_pct"].append(float(r.fulfilment_pct))

            # On-time
            if r.expected_delivery_date and r.updated_at:
                delay = (r.updated_at.date() - r.expected_delivery_date).days
                m["delays"].append(delay)
                if delay <= 0:
                    m["on_time"] += 1
                else:
                    m["late"] += 1
            else:
                m["on_time"] += 1

            # Partial
            if r.quantity_received > 0 and r.quantity_received < r.quantity_ordered:
                m["partial"] += 1

            # Rejected
            if r.quantity_rejected > 0:
                m["rejected"] += 1

            # Shortfall
            if r.quantity_received == 0:
                m["shortfalls"] += 1

        # Convert monthly delivery observations to a time series for the
        # forecasting algorithms, which use the `period` and `net` fields.
        results: list[dict[str, Any]] = []
        for period, performance in sorted(monthly.items()):
            total = performance["total"]
            if total == 0:
                continue
            on_time_rate = performance["on_time"] / total
            late_rate = performance["late"] / total
            partial_rate = performance["partial"] / total
            rejection_rate = performance["rejected"] / total
            average_fulfilment = (
                sum(performance["avg_fulfilment_pct"]) / len(performance["avg_fulfilment_pct"])
                if performance["avg_fulfilment_pct"]
                else on_time_rate * 100
            )
            results.append(
                {
                    "period": period.date() if isinstance(period, datetime) else period,
                    "net": Decimal(str(average_fulfilment)),
                    "on_time_rate": on_time_rate,
                    "late_rate": late_rate,
                    "partial_rate": partial_rate,
                    "rejection_rate": rejection_rate,
                    "avg_delay_days": (
                        sum(performance["delays"]) / len(performance["delays"])
                        if performance["delays"]
                        else 0
                    ),
                }
            )
        return results

    def _apply_supplier_scenario(
        self, historical_data: list[dict], scenario_params: dict
    ) -> list[dict]:
        """Apply what-if scenario adjustments to supplier performance historical data."""
        adjusted = []
        for point in historical_data:
            new_point = point.copy()
            # Apply delivery delay improvement
            if "delivery_improvement_pct" in scenario_params:
                Decimal(str(scenario_params["delivery_improvement_pct"]))
                # Reduce late rate
                new_point["late_rate"] *= (
                    1 - Decimal(str(scenario_params["delivery_improvement_pct"])) / 100
                )
                new_point["on_time_rate"] = min(
                    1,
                    new_point["on_time_rate"]
                    + (
                        new_point["late_rate"]
                        * Decimal(str(scenario_params["delivery_improvement_pct"]))
                        / 100
                    ),
                )
            # Apply quality improvement
            if "quality_improvement_pct" in scenario_params:
                Decimal(str(scenario_params["quality_improvement_pct"]))
                new_point["rejection_rate"] *= (
                    1 - Decimal(str(scenario_params["quality_improvement_pct"])) / 100
                )
            adjusted.append(new_point)
        return adjusted
