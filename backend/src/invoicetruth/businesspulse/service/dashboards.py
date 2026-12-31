"""BusinessPulse Dashboard Service.

P15-006 — Executive Dashboard Architecture.

Service for managing dashboard configurations, widgets, and real-time data retrieval.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.businesspulse.domain.models import (
    AggregationRecord,
    AnalyticsSnapshot,
    DashboardConfiguration,
    DashboardWidget,
    ForecastRecord,
    MetricDefinition,
)
from invoicetruth.core.errors import AppError
from invoicetruth.deliveryproof.domain.models import FulfilmentReconciliation
from invoicetruth.discrepancyiq.domain.models import DetectionRun, DiscrepancyFinding
from invoicetruth.paymatch.domain.models import (
    ChargebackRecord,
    PaymentAllocation,
    PaymentObligation,
    PaymentRecord,
    ReconciliationSession,
    RefundRecord,
    ReversalRecord,
    SettlementRecord,
)
from invoicetruth.purchaseverify.domain.models import POInvoiceMatch, PurchaseInvoice, PurchaseOrder


class DashboardService:
    """Service for managing dashboards, widgets, and real-time data."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # DASHBOARD CONFIGURATION MANAGEMENT
    # =========================================================================

    def create_dashboard(
        self,
        organization_id: UUID,
        user_id: UUID,
        name: str,
        description: str | None = None,
        layout_type: str = "grid",
        layout_config: dict[str, Any] | None = None,
        global_filters: dict[str, Any] | None = None,
        default_currency: str | None = None,
        is_default: bool = False,
        is_shared: bool = False,
        shared_with: list[dict[str, Any]] | None = None,
    ) -> DashboardConfiguration:
        """Create a new dashboard configuration."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.dashboard.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create dashboards",
            )

        # If setting as default, unset other defaults
        if is_default:
            self._session.query(DashboardConfiguration).filter(
                DashboardConfiguration.organization_id == organization_id,
                DashboardConfiguration.user_id == user_id,
                DashboardConfiguration.is_default.is_(True),
            ).update({"is_default": False})

        dashboard = DashboardConfiguration(
            organization_id=organization_id,
            user_id=user_id,
            name=name,
            description=description,
            layout_type=layout_type,
            layout_config=layout_config,
            global_filters=global_filters,
            default_currency=default_currency,
            is_default=is_default,
            is_shared=is_shared,
            shared_with=shared_with,
            created_by_user_id=user_id,
        )
        self._session.add(dashboard)
        self._session.flush()
        return dashboard

    def get_dashboard(
        self,
        organization_id: UUID,
        dashboard_id: UUID,
        user_id: UUID,
    ) -> DashboardConfiguration:
        """Get a dashboard by ID with authorization."""
        dashboard = self._session.get(DashboardConfiguration, dashboard_id)
        if not dashboard or dashboard.organization_id != organization_id:
            raise AppError(
                status=404,
                code="dashboard_not_found",
                title="Dashboard not found",
                detail="Dashboard not found or not accessible",
            )

        if not self._can_access_dashboard(dashboard, user_id, organization_id):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access this dashboard",
            )

        return dashboard

    def list_dashboards(
        self,
        organization_id: UUID,
        user_id: UUID,
        include_shared: bool = True,
        include_templates: bool = False,
    ) -> list[DashboardConfiguration]:
        """List dashboards accessible to the user."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.dashboard.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list dashboards",
            )

        query = select(DashboardConfiguration).where(
            DashboardConfiguration.organization_id == organization_id,
            DashboardConfiguration.is_deleted.is_(False),
        )

        # Filter by access
        if include_shared:
            # Own dashboards + shared with user/role
            # For simplicity, show all non-deleted dashboards in org
            # In production, would filter by shared_with
            pass
        else:
            query = query.where(DashboardConfiguration.user_id == user_id)

        if not include_templates:
            query = query.where(DashboardConfiguration.is_template.is_(False))

        return list(
            self._session.scalars(query.order_by(DashboardConfiguration.updated_at.desc())).all()
        )

    def update_dashboard(
        self,
        organization_id: UUID,
        dashboard_id: UUID,
        user_id: UUID,
        name: str | None = None,
        description: str | None = None,
        layout_type: str | None = None,
        layout_config: dict[str, Any] | None = None,
        global_filters: dict[str, Any] | None = None,
        default_currency: str | None = None,
        is_default: bool | None = None,
        is_shared: bool | None = None,
        shared_with: list[dict[str, Any]] | None = None,
        is_active: bool | None = None,
    ) -> DashboardConfiguration:
        """Update a dashboard configuration."""
        dashboard = self.get_dashboard(organization_id, dashboard_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.dashboard.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update dashboards",
            )

        if name is not None:
            dashboard.name = name
        if description is not None:
            dashboard.description = description
        if layout_type is not None:
            dashboard.layout_type = layout_type
        if layout_config is not None:
            dashboard.layout_config = layout_config
        if global_filters is not None:
            dashboard.global_filters = global_filters
        if default_currency is not None:
            dashboard.default_currency = default_currency
        if is_default is not None:
            if is_default:
                self._session.query(DashboardConfiguration).filter(
                    DashboardConfiguration.organization_id == organization_id,
                    DashboardConfiguration.user_id == user_id,
                    DashboardConfiguration.is_default.is_(True),
                    DashboardConfiguration.id != dashboard_id,
                ).update({"is_default": False})
            dashboard.is_default = is_default
        if is_shared is not None:
            dashboard.is_shared = is_shared
        if shared_with is not None:
            dashboard.shared_with = shared_with
        if is_active is not None:
            dashboard.is_active = is_active

        dashboard.updated_by_user_id = user_id
        dashboard.updated_at = datetime.now(UTC)
        self._session.flush()
        return dashboard

    def delete_dashboard(
        self,
        organization_id: UUID,
        dashboard_id: UUID,
        user_id: UUID,
    ) -> None:
        """Soft delete a dashboard."""
        dashboard = self.get_dashboard(organization_id, dashboard_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.dashboard.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete dashboards",
            )

        dashboard.is_deleted = True
        dashboard.deleted_at = datetime.now(UTC)
        dashboard.updated_by_user_id = user_id
        self._session.flush()

    def clone_dashboard(
        self,
        organization_id: UUID,
        dashboard_id: UUID,
        user_id: UUID,
        new_name: str,
    ) -> DashboardConfiguration:
        """Clone an existing dashboard with all widgets."""
        source = self.get_dashboard(organization_id, dashboard_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.dashboard.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot clone dashboards",
            )

        # Create new dashboard
        new_dashboard = DashboardConfiguration(
            organization_id=organization_id,
            user_id=user_id,
            name=new_name,
            description=f"Cloned from {source.name}",
            layout_type=source.layout_type,
            layout_config=source.layout_config,
            global_filters=source.global_filters,
            default_currency=source.default_currency,
            is_default=False,
            is_shared=False,
            created_by_user_id=user_id,
        )
        self._session.add(new_dashboard)
        self._session.flush()

        # Clone widgets
        widgets = (
            self._session.query(DashboardWidget)
            .filter(DashboardWidget.dashboard_configuration_id == source.id)
            .all()
        )

        for widget in widgets:
            new_widget = DashboardWidget(
                dashboard_configuration_id=new_dashboard.id,
                widget_type=widget.widget_type,
                metric_definition_id=widget.metric_definition_id,
                visualization_config=widget.visualization_config,
                visualization_scale=widget.visualization_scale,
                filters=widget.filters,
                group_by_dimensions=widget.group_by_dimensions,
                title=widget.title,
                subtitle=widget.subtitle,
                position_x=widget.position_x,
                position_y=widget.position_y,
                width=widget.width,
                height=widget.height,
                min_width=widget.min_width,
                min_height=widget.min_height,
                is_enabled=widget.is_enabled,
                refresh_interval_seconds=widget.refresh_interval_seconds,
                drill_down_dashboard_id=widget.drill_down_dashboard_id,
                drill_down_filters=widget.drill_down_filters,
            )
            self._session.add(new_widget)

        self._session.flush()
        return new_dashboard

    # =========================================================================
    # WIDGET MANAGEMENT
    # =========================================================================

    def add_widget(
        self,
        organization_id: UUID,
        dashboard_id: UUID,
        user_id: UUID,
        widget_type: str,
        metric_definition_id: UUID | None = None,
        visualization_config: dict[str, Any] | None = None,
        visualization_scale: str = "linear",
        filters: dict[str, Any] | None = None,
        group_by_dimensions: list[str] | None = None,
        title: str | None = None,
        subtitle: str | None = None,
        position_x: int = 0,
        position_y: int = 0,
        width: int = 4,
        height: int = 3,
        min_width: int | None = None,
        min_height: int | None = None,
        is_enabled: bool = True,
        refresh_interval_seconds: int | None = None,
        drill_down_dashboard_id: UUID | None = None,
        drill_down_filters: dict[str, Any] | None = None,
    ) -> DashboardWidget:
        """Add a widget to a dashboard."""
        self.get_dashboard(organization_id, dashboard_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.dashboard.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot add widgets",
            )

        # Validate metric exists if provided
        if metric_definition_id:
            metric = self._session.get(MetricDefinition, metric_definition_id)
            if not metric or metric.organization_id != organization_id:
                raise AppError(
                    status=404,
                    code="metric_not_found",
                    title="Metric not found",
                    detail="Metric definition not found",
                )

        widget = DashboardWidget(
            dashboard_configuration_id=dashboard_id,
            widget_type=widget_type,
            metric_definition_id=metric_definition_id,
            visualization_config=visualization_config,
            visualization_scale=visualization_scale,
            filters=filters,
            group_by_dimensions=group_by_dimensions,
            title=title,
            subtitle=subtitle,
            position_x=position_x,
            position_y=position_y,
            width=width,
            height=height,
            min_width=min_width,
            min_height=min_height,
            is_enabled=is_enabled,
            refresh_interval_seconds=refresh_interval_seconds,
            drill_down_dashboard_id=drill_down_dashboard_id,
            drill_down_filters=drill_down_filters,
        )
        self._session.add(widget)
        self._session.flush()
        return widget

    def update_widget(
        self,
        organization_id: UUID,
        dashboard_id: UUID,
        widget_id: UUID,
        user_id: UUID,
        **kwargs,
    ) -> DashboardWidget:
        """Update a widget."""
        self.get_dashboard(organization_id, dashboard_id, user_id)

        widget = (
            self._session.query(DashboardWidget)
            .filter(
                DashboardWidget.id == widget_id,
                DashboardWidget.dashboard_configuration_id == dashboard_id,
            )
            .first()
        )

        if not widget:
            raise AppError(
                status=404,
                code="widget_not_found",
                title="Widget not found",
                detail="Widget not found in dashboard",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.dashboard.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update widgets",
            )

        allowed_fields = {
            "widget_type",
            "metric_definition_id",
            "visualization_config",
            "visualization_scale",
            "filters",
            "group_by_dimensions",
            "title",
            "subtitle",
            "position_x",
            "position_y",
            "width",
            "height",
            "min_width",
            "min_height",
            "is_enabled",
            "refresh_interval_seconds",
            "drill_down_dashboard_id",
            "drill_down_filters",
        }

        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(widget, key, value)

        self._session.flush()
        return widget

    def delete_widget(
        self,
        organization_id: UUID,
        dashboard_id: UUID,
        widget_id: UUID,
        user_id: UUID,
    ) -> None:
        """Delete a widget."""
        self.get_dashboard(organization_id, dashboard_id, user_id)

        widget = (
            self._session.query(DashboardWidget)
            .filter(
                DashboardWidget.id == widget_id,
                DashboardWidget.dashboard_configuration_id == dashboard_id,
            )
            .first()
        )

        if not widget:
            raise AppError(
                status=404,
                code="widget_not_found",
                title="Widget not found",
                detail="Widget not found in dashboard",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.dashboard.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete widgets",
            )

        self._session.delete(widget)
        self._session.flush()

    def reorder_widgets(
        self,
        organization_id: UUID,
        dashboard_id: UUID,
        user_id: UUID,
        widget_orders: list[
            dict[str, Any]
        ],  # [{"id": uuid, "x": int, "y": int, "width": int, "height": int}]
    ) -> list[DashboardWidget]:
        """Reorder/resize multiple widgets in one transaction."""
        self.get_dashboard(organization_id, dashboard_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.dashboard.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot reorder widgets",
            )

        widgets = []
        for order in widget_orders:
            widget = (
                self._session.query(DashboardWidget)
                .filter(
                    DashboardWidget.id == order["id"],
                    DashboardWidget.dashboard_configuration_id == dashboard_id,
                )
                .first()
            )
            if widget:
                widget.position_x = order.get("x", widget.position_x)
                widget.position_y = order.get("y", widget.position_y)
                widget.width = order.get("width", widget.width)
                widget.height = order.get("height", widget.height)
                widgets.append(widget)

        self._session.flush()
        return widgets

    # =========================================================================
    # REAL-TIME DATA RETRIEVAL
    # =========================================================================

    def get_widget_data(
        self,
        organization_id: UUID,
        dashboard_id: UUID,
        widget_id: UUID,
        user_id: UUID,
        period_start: date | None = None,
        period_end: date | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        """Get real-time data for a single widget."""
        dashboard = self.get_dashboard(organization_id, dashboard_id, user_id)

        widget = (
            self._session.query(DashboardWidget)
            .filter(
                DashboardWidget.id == widget_id,
                DashboardWidget.dashboard_configuration_id == dashboard_id,
            )
            .first()
        )

        if not widget:
            raise AppError(
                status=404,
                code="widget_not_found",
                title="Widget not found",
                detail="Widget not found in dashboard",
            )

        if not widget.is_enabled:
            return {"enabled": False, "data": None}

        # Get metric definition
        metric_def = None
        if widget.metric_definition_id:
            metric_def = self._session.get(MetricDefinition, widget.metric_definition_id)

        # Determine period
        if period_end is None:
            period_end = date.today()
        if period_start is None:
            if metric_def:
                period_start = self._calculate_period_start(period_end, metric_def.time_grain)
            else:
                period_start = period_end - timedelta(days=30)

        if currency is None:
            currency = widget.filters.get("currency") if widget.filters else None
            if currency is None:
                currency = dashboard.default_currency or "USD"

        # Merge filters: dashboard global -> widget -> request
        merged_filters = {}
        if dashboard.global_filters:
            merged_filters.update(dashboard.global_filters)
        if widget.filters:
            merged_filters.update(widget.filters)

        # Determine data source: prefer AggregationRecord for performance, fallback to
        # AnalyticsSnapshot
        if metric_def and metric_def.aggregation_function in ("sum", "avg", "count", "min", "max"):
            data = self._get_aggregated_data(
                organization_id,
                metric_def,
                period_start,
                period_end,
                currency,
                merged_filters,
                widget.group_by_dimensions,
            )
        else:
            data = self._get_snapshot_data(
                organization_id, metric_def, period_start, period_end, currency, merged_filters
            )

        return {
            "enabled": True,
            "widget_id": str(widget_id),
            "widget_type": widget.widget_type,
            "metric_code": metric_def.code if metric_def else None,
            "metric_name": metric_def.name if metric_def else None,
            "title": widget.title,
            "subtitle": widget.subtitle,
            "visualization": {
                "type": widget.widget_type,
                "config": widget.visualization_config,
                "scale": widget.visualization_scale,
            },
            "data": data,
            "period": {
                "start": period_start.isoformat(),
                "end": period_end.isoformat(),
            },
            "currency": currency,
            "drill_down": {
                "dashboard_id": str(widget.drill_down_dashboard_id)
                if widget.drill_down_dashboard_id
                else None,
                "filters": widget.drill_down_filters,
            }
            if widget.drill_down_dashboard_id
            else None,
        }

    def get_dashboard_data(
        self,
        organization_id: UUID,
        dashboard_id: UUID,
        user_id: UUID,
        period_start: date | None = None,
        period_end: date | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        """Get data for all widgets in a dashboard."""
        dashboard = self.get_dashboard(organization_id, dashboard_id, user_id)

        widgets = (
            self._session.query(DashboardWidget)
            .filter(
                DashboardWidget.dashboard_configuration_id == dashboard_id,
                DashboardWidget.is_enabled.is_(True),
            )
            .order_by(DashboardWidget.position_y, DashboardWidget.position_x)
            .all()
        )

        widget_data = []
        for widget in widgets:
            try:
                data = self.get_widget_data(
                    organization_id,
                    dashboard_id,
                    widget.id,
                    user_id,
                    period_start,
                    period_end,
                    currency,
                )
                widget_data.append(
                    {
                        "widget_id": str(widget.id),
                        "position": {"x": widget.position_x, "y": widget.position_y},
                        "size": {"width": widget.width, "height": widget.height},
                        **data,
                    }
                )
            except Exception as e:
                # Include error but continue
                widget_data.append(
                    {
                        "widget_id": str(widget.id),
                        "enabled": False,
                        "error": str(e),
                    }
                )

        return {
            "dashboard_id": str(dashboard_id),
            "dashboard_name": dashboard.name,
            "layout": {
                "type": dashboard.layout_type,
                "config": dashboard.layout_config,
            },
            "global_filters": dashboard.global_filters,
            "default_currency": dashboard.default_currency,
            "widgets": widget_data,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def _get_aggregated_data(
        self,
        organization_id: UUID,
        metric_def: MetricDefinition,
        period_start: date,
        period_end: date,
        currency: str,
        filters: dict[str, Any],
        group_by: list[str] | None,
    ) -> dict[str, Any]:
        """Get data from AggregationRecord for performance."""
        # Build dimension filter
        dim_filters = filters.copy() if filters else {}

        # Determine aggregation type based on period
        days = (period_end - period_start).days
        if days <= 7:
            agg_type = "daily"
        elif days <= 31:
            agg_type = "daily"  # or weekly
        elif days <= 92:
            agg_type = "weekly"
        elif days <= 366:
            agg_type = "monthly"
        else:
            agg_type = "quarterly"

        # Query aggregation records
        query = select(AggregationRecord).where(
            AggregationRecord.organization_id == organization_id,
            AggregationRecord.aggregation_type == agg_type,
            AggregationRecord.period_start >= period_start,
            AggregationRecord.period_end <= period_end,
            AggregationRecord.currency == currency,
        )

        # Apply dimension filters if any
        # This is simplified - in production would use JSONB contains operators
        if dim_filters:
            for key, value in dim_filters.items():
                query = query.where(AggregationRecord.dimension_keys[key].astext == str(value))

        records = list(self._session.scalars(query).all())

        if not records:
            return {"type": "aggregation", "series": [], "summary": None}

        # Build series data
        series = []
        for record in records:
            metric_val = record.metric_values.get(metric_def.code) if record.metric_values else None
            if metric_val:
                point = {
                    "period_start": record.period_start.isoformat(),
                    "period_end": record.period_end.isoformat(),
                    "value": float(metric_val.get("value", 0)),
                    "sample_size": metric_val.get("sample_size"),
                }
                # Add dimension values
                for k, v in record.dimension_keys.items():
                    if k != "period":
                        point[k] = v
                series.append(point)

        # Sort by period
        series.sort(key=lambda x: x["period_start"])

        # Calculate summary
        values = [p["value"] for p in series]
        summary = {
            "total": sum(values),
            "avg": sum(values) / len(values) if values else 0,
            "min": min(values) if values else 0,
            "max": max(values) if values else 0,
            "count": len(values),
        }

        return {
            "type": "aggregation",
            "aggregation_type": agg_type,
            "series": series,
            "summary": summary,
        }

    def _get_snapshot_data(
        self,
        organization_id: UUID,
        metric_def: MetricDefinition | None,
        period_start: date,
        period_end: date,
        currency: str,
        filters: dict[str, Any],
    ) -> dict[str, Any]:
        """Get data from AnalyticsSnapshot for detailed/provenance queries."""
        if not metric_def:
            return {"type": "snapshot", "series": [], "summary": None}

        query = select(AnalyticsSnapshot).where(
            AnalyticsSnapshot.organization_id == organization_id,
            AnalyticsSnapshot.metric_definition_id == metric_def.id,
            AnalyticsSnapshot.period_start >= period_start,
            AnalyticsSnapshot.period_end <= period_end,
            AnalyticsSnapshot.currency == currency,
            AnalyticsSnapshot.status == "computed",
        )

        snapshots = list(self._session.scalars(query).all())

        if not snapshots:
            return {"type": "snapshot", "series": [], "summary": None}

        series = []
        for snap in snapshots:
            point = {
                "period_start": snap.period_start.isoformat(),
                "period_end": snap.period_end.isoformat(),
                "value": float(snap.value),
                "base_currency_value": float(snap.base_currency_value)
                if snap.base_currency_value
                else None,
                "exchange_rate": float(snap.exchange_rate) if snap.exchange_rate else None,
                "sample_size": snap.sample_size,
                "freshness_hours": snap.data_freshness_hours,
                "completeness_pct": snap.completeness_pct,
                "provenance": {
                    "query_hash": snap.source_query_hash,
                    "duration_ms": snap.calculation_duration_ms,
                    "triggered_by": snap.triggered_by,
                },
            }
            if snap.dimension_values:
                for k, v in snap.dimension_values.items():
                    point[k] = v
            series.append(point)

        series.sort(key=lambda x: x["period_start"])

        values = [p["value"] for p in series]
        summary = {
            "total": sum(values),
            "avg": sum(values) / len(values) if values else 0,
            "min": min(values) if values else 0,
            "max": max(values) if values else 0,
            "count": len(values),
        }

        return {
            "type": "snapshot",
            "series": series,
            "summary": summary,
        }

    def _calculate_period_start(self, period_end: date, time_grain: str) -> date:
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
        return period_end - timedelta(days=30)

    def _can_access_dashboard(
        self,
        dashboard: DashboardConfiguration,
        user_id: UUID,
        organization_id: UUID,
    ) -> bool:
        """Check if user can access dashboard."""
        # Owner
        if dashboard.user_id == user_id:
            return True

        # Shared with user
        if dashboard.is_shared and dashboard.shared_with:
            for share in dashboard.shared_with:
                if share.get("user_id") == str(user_id):
                    return True
                if share.get("role_id"):
                    # Would check user's roles
                    pass

        # Public within org (if configured)
        return False

    # =========================================================================
    # P15-040 — MAIN DASHBOARD & NAVIGATION
    # =========================================================================

    def get_main_dashboard(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date | None = None,
        period_end: date | None = None,
        currency: str = "USD",
        business_unit: str | None = None,
    ) -> dict[str, Any]:
        """Get the main BusinessPulse dashboard with aggregated data from all domains."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.dashboard.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access main dashboard",
            )

        # Resolve period boundaries
        period_start, period_end = self._get_period_boundaries(period_start, period_end)

        # Get or create default dashboard for user
        self._session.scalar(
            select(DashboardConfiguration).where(
                DashboardConfiguration.organization_id == organization_id,
                DashboardConfiguration.user_id == user_id,
                DashboardConfiguration.is_default.is_(True),
                DashboardConfiguration.is_deleted.is_(False),
            )
        )

        # Aggregate data from all domains
        financial_summary = self._get_financial_summary(
            organization_id, period_start, period_end, currency
        )
        procurement_summary = self._get_procurement_summary(
            organization_id, period_start, period_end, currency
        )
        supplier_summary = self._get_supplier_summary(
            organization_id, period_start, period_end, currency
        )
        delivery_summary = self._get_delivery_summary(
            organization_id, period_start, period_end, currency
        )
        payment_summary = self._get_payment_summary(
            organization_id, period_start, period_end, currency
        )
        reconciliation_summary = self._get_reconciliation_summary(
            organization_id, period_start, period_end, currency
        )
        discrepancy_summary = self._get_discrepancy_summary(
            organization_id, period_start, period_end, currency
        )
        forecast_summary = self._get_forecast_summary(
            organization_id, period_start, period_end, currency
        )

        # Build navigation structure
        navigation = self._build_navigation(organization_id, user_id)

        return {
            "period": {
                "start": period_start.isoformat(),
                "end": period_end.isoformat(),
            },
            "currency": currency,
            "business_unit": business_unit,
            "financial": financial_summary,
            "procurement": procurement_summary,
            "suppliers": supplier_summary,
            "delivery": delivery_summary,
            "payments": payment_summary,
            "reconciliation": reconciliation_summary,
            "discrepancies": discrepancy_summary,
            "forecasts": forecast_summary,
            "navigation": navigation,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def _get_financial_summary(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> dict[str, Any]:
        """Get financial overview metrics."""
        # Revenue (incoming payments)
        revenue = self._session.scalar(
            select(func.coalesce(func.sum(PaymentRecord.payment_amount), Decimal("0"))).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.payment_type.in_(
                    ["customer_receipt", "incoming_transfer", "refund_received"]
                ),
                PaymentRecord.status.in_(["completed", "settled"]),
                PaymentRecord.payment_date >= period_start,
                PaymentRecord.payment_date <= period_end,
                PaymentRecord.currency == currency,
            )
        ) or Decimal("0")

        # Expenses (outgoing payments)
        expenses = self._session.scalar(
            select(func.coalesce(func.sum(PaymentRecord.payment_amount), Decimal("0"))).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.payment_type.in_(
                    ["supplier_payment", "outgoing_transfer", "expense_payment", "refund_sent"]
                ),
                PaymentRecord.status.in_(["completed", "settled"]),
                PaymentRecord.payment_date >= period_start,
                PaymentRecord.payment_date <= period_end,
                PaymentRecord.currency == currency,
            )
        ) or Decimal("0")

        # Outstanding receivables
        receivables = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "receivable",
            )
        ).all()

        # Outstanding payables
        payables = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "payable",
            )
        ).all()

        # Net cash flow
        net_cash_flow = revenue - expenses

        # Outstanding amounts
        outstanding_receivables = sum(r.obligation_amount - r.allocated_amount for r in receivables)
        outstanding_payables = sum(p.obligation_amount - p.allocated_amount for p in payables)

        # Net position
        net_position = outstanding_receivables - outstanding_payables

        return {
            "revenue": str(revenue),
            "expenses": str(expenses),
            "net_cash_flow": str(net_cash_flow),
            "outstanding_receivables": str(outstanding_receivables),
            "outstanding_payables": str(outstanding_payables),
            "net_position": str(net_position),
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
        }

    def _get_procurement_summary(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> dict[str, Any]:
        """Get procurement overview metrics."""
        pos = self._session.scalars(
            select(PurchaseOrder).where(
                PurchaseOrder.organization_id == organization_id,
                PurchaseOrder.is_deleted.is_(False),
                PurchaseOrder.order_date >= period_start,
                PurchaseOrder.order_date <= period_end,
            )
        ).all()

        invoices = self._session.scalars(
            select(PurchaseInvoice).where(
                PurchaseInvoice.organization_id == organization_id,
                PurchaseInvoice.is_deleted.is_(False),
                PurchaseInvoice.invoice_date >= period_start,
                PurchaseInvoice.invoice_date <= period_end,
            )
        ).all()

        # PO status breakdown
        po_by_status = defaultdict(lambda: {"count": 0, "value": Decimal("0")})
        for po in pos:
            po_by_status[po.status]["count"] += 1
            po_by_status[po.status]["value"] += po.total_amount

        # Invoice status breakdown
        inv_by_status = defaultdict(lambda: {"count": 0, "value": Decimal("0")})
        for inv in invoices:
            inv_by_status[inv.status]["count"] += 1
            inv_by_status[inv.status]["value"] += inv.total_amount

        # Match results
        matches = self._session.scalars(
            select(POInvoiceMatch).where(
                POInvoiceMatch.organization_id == organization_id,
                POInvoiceMatch.is_deleted.is_(False),
            )
        ).all()

        match_results = defaultdict(int)
        for m in matches:
            match_results[m.match_status] += 1

        # Supplier distribution
        supplier_distribution = defaultdict(lambda: {"po_count": 0, "po_value": Decimal("0")})
        for po in pos:
            if po.supplier_entity_id:
                supplier_distribution[po.supplier_entity_id]["po_count"] += 1
                supplier_distribution[po.supplier_entity_id]["po_value"] += po.total_amount

        return {
            "po_count": len(pos),
            "po_value": str(sum(po.total_amount for po in pos)),
            "invoice_count": len(invoices),
            "invoice_value": str(sum(inv.total_amount for inv in invoices)),
            "requisition_count": 0,  # Would query requisitions
            "avg_po_value": str(sum(po.total_amount for po in pos) / len(pos)) if pos else "0",
            "match_rate": len([m for m in matches if m.match_status == "matched"]) / len(matches)
            if matches
            else 0,
            "po_by_status": {
                k: {"count": v["count"], "value": str(v["value"])} for k, v in po_by_status.items()
            },
            "invoice_by_status": {
                k: {"count": v["count"], "value": str(v["value"])} for k, v in inv_by_status.items()
            },
            "match_results": dict(match_results),
            "top_suppliers": [
                {"entity_id": str(sid), "po_count": v["po_count"], "po_value": str(v["po_value"])}
                for sid, v in sorted(
                    supplier_distribution.items(), key=lambda x: x[1]["po_value"], reverse=True
                )[:5]
            ],
        }

    def _get_supplier_summary(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> dict[str, Any]:
        """Get supplier performance summary."""
        # This would be more detailed in production
        return {
            "supplier_count": 0,
            "on_time_delivery_rate": 0,
            "avg_delay_days": 0,
            "discrepancy_rate": 0,
        }

    def _get_delivery_summary(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> dict[str, Any]:
        """Get delivery performance summary."""
        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        total = len(reconciliations)
        on_time = sum(
            1
            for r in reconciliations
            if r.expected_delivery_date
            and r.updated_at
            and r.updated_at.date() <= r.expected_delivery_date
        )
        late = sum(
            1
            for r in reconciliations
            if r.expected_delivery_date
            and r.updated_at
            and r.updated_at.date() > r.expected_delivery_date
        )
        sum(
            1
            for r in reconciliations
            if r.expected_delivery_date
            and r.updated_at
            and date.today() > r.expected_delivery_date
            and r.quantity_received == 0
        )

        on_time_rate = on_time / (on_time + late) if (on_time + late) > 0 else 0

        # Fill rate
        total_ordered = sum(r.quantity_ordered for r in reconciliations)
        total_received = sum(r.quantity_received for r in reconciliations)
        fill_rate = float(total_received / total_ordered) if total_ordered > 0 else 0

        # Rejection rate
        total_inspected = sum(r.quantity_accepted + r.quantity_rejected for r in reconciliations)
        rejection_rate = (
            float(sum(r.quantity_rejected for r in reconciliations) / total_inspected)
            if total_inspected > 0
            else 0
        )

        # Average delivery delay
        delays = []
        for r in reconciliations:
            if r.expected_delivery_date and r.updated_at:
                delay = (r.updated_at.date() - r.expected_delivery_date).days
                delays.append(delay)
        sum(delays) / len(delays) if delays else 0

        # Partial deliveries
        sum(
            1
            for r in reconciliations
            if r.quantity_received > 0 and r.quantity_received < r.quantity_ordered
        )

        # Outstanding deliveries
        sum(1 for r in reconciliations if r.quantity_received < r.quantity_ordered)

        return {
            "total_deliveries": total,
            "total_ordered_qty": str(sum(r.quantity_ordered for r in reconciliations)),
            "total_shipped_qty": str(sum(r.quantity_shipped for r in reconciliations)),
            "total_received_qty": str(sum(r.quantity_received for r in reconciliations)),
            "total_accepted_qty": str(sum(r.quantity_accepted for r in reconciliations)),
            "total_rejected_qty": str(sum(r.quantity_rejected for r in reconciliations)),
            "fill_rate": round(fill_rate, 4),
            "rejection_rate": round(rejection_rate, 4),
            "on_time_rate": round(on_time_rate, 4),
            "avg_delay_days": round(sum(delays) / len(delays), 1) if delays else 0,
            "delivery_status": {
                "on_time": on_time,
                "late": late,
                "not_received": sum(
                    1
                    for r in reconciliations
                    if r.expected_delivery_date
                    and r.updated_at
                    and date.today() > r.expected_delivery_date
                    and r.quantity_received == 0
                ),
                "partial": sum(
                    1
                    for r in reconciliations
                    if r.quantity_received > 0 and r.quantity_received < r.quantity_ordered
                ),
                "outstanding": sum(
                    1 for r in reconciliations if r.quantity_received < r.quantity_ordered
                ),
            },
            "fill_rates": {
                "ordered_to_shipped": float(
                    sum(r.quantity_shipped for r in reconciliations)
                    / sum(r.quantity_ordered for r in reconciliations)
                )
                if sum(r.quantity_ordered for r in reconciliations) > 0
                else 0,
                "shipped_to_received": float(
                    sum(r.quantity_received for r in reconciliations)
                    / sum(r.quantity_shipped for r in reconciliations)
                )
                if sum(r.quantity_shipped for r in reconciliations) > 0
                else 0,
                "received_to_accepted": float(
                    sum(r.quantity_accepted for r in reconciliations)
                    / sum(r.quantity_received for r in reconciliations)
                )
                if sum(r.quantity_received for r in reconciliations) > 0
                else 0,
            },
        }

    def _get_payment_summary(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> dict[str, Any]:
        """Get payment performance summary."""
        payments = self._session.scalars(
            select(PaymentRecord).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.payment_date >= period_start,
                PaymentRecord.payment_date <= period_end,
            )
        ).all()

        obligations = list(
            self._session.scalars(
                select(PaymentObligation).where(
                    PaymentObligation.organization_id == organization_id,
                    PaymentObligation.is_deleted.is_(False),
                    PaymentObligation.due_date >= period_start,
                    PaymentObligation.due_date <= period_end,
                )
            )
        )

        list(
            self._session.scalars(
                select(PaymentAllocation)
                .join(PaymentRecord)
                .where(
                    PaymentRecord.organization_id == organization_id,
                    PaymentAllocation.is_deleted.is_(False),
                    PaymentRecord.payment_date >= period_start,
                    PaymentRecord.payment_date <= period_end,
                )
            )
        )

        settlements = list(
            self._session.scalars(
                select(SettlementRecord).where(
                    SettlementRecord.organization_id == organization_id,
                    SettlementRecord.is_deleted.is_(False),
                    SettlementRecord.settlement_date >= period_start,
                    SettlementRecord.settlement_date <= period_end,
                )
            )
        )

        refunds = list(
            self._session.scalars(
                select(RefundRecord).where(
                    RefundRecord.organization_id == organization_id,
                    RefundRecord.is_deleted.is_(False),
                    RefundRecord.refund_date >= period_start,
                    RefundRecord.refund_date <= period_end,
                )
            )
        )

        reversals = list(
            self._session.scalars(
                select(ReversalRecord).where(
                    ReversalRecord.organization_id == organization_id,
                    ReversalRecord.is_deleted.is_(False),
                    ReversalRecord.reversal_date >= period_start,
                    ReversalRecord.reversal_date <= period_end,
                )
            )
        )

        chargebacks = list(
            self._session.scalars(
                select(ChargebackRecord).where(
                    ChargebackRecord.organization_id == organization_id,
                    ChargebackRecord.is_deleted.is_(False),
                    ChargebackRecord.chargeback_date >= period_start,
                    ChargebackRecord.chargeback_date <= period_end,
                )
            )
        )

        total_payments = len(payments)
        total_amount = sum(p.payment_amount for p in payments)
        successful = sum(1 for p in payments if p.status in ["completed", "settled"])
        failed = sum(1 for p in payments if p.status in ["failed", "cancelled", "rejected"])
        partial = sum(1 for p in payments if p.status == "partial")

        # Obligations
        total_obligations = len(obligations)
        sum(o.obligation_amount for o in obligations)
        allocated = sum(o.allocated_amount for o in obligations)
        outstanding = sum(o.obligation_amount - o.allocated_amount for o in obligations)

        # Settlements
        total_settlements = len(settlements)
        sum(s.settlement_amount for s in settlements)

        # Refunds
        total_refunds = len(refunds)
        sum(r.refund_amount for r in refunds)

        # Reversals
        total_reversals = len(reversals)
        sum(r.reversal_amount for r in reversals)

        # Chargebacks
        total_chargebacks = len(chargebacks)
        sum(c.chargeback_amount for c in chargebacks)

        # Net cash flow
        (
            total_amount
            - sum(r.refund_amount for r in refunds)
            - sum(r.reversal_amount for r in reversals)
            - sum(c.chargeback_amount for c in chargebacks)
        )

        return {
            "total_payments": total_payments,
            "total_amount": str(total_amount),
            "successful_payments": successful,
            "failed_payments": failed,
            "partial_payments": partial,
            "success_rate": successful / total_payments if total_payments > 0 else 0,
            "total_obligations": total_obligations,
            "obligation_amount": str(sum(o.obligation_amount for o in obligations)),
            "allocated_amount": str(allocated),
            "outstanding_amount": str(outstanding),
            "total_settlements": total_settlements,
            "settled_amount": str(sum(s.settlement_amount for s in settlements)),
            "total_refunds": total_refunds,
            "refund_amount": str(sum(r.refund_amount for r in refunds)),
            "total_reversals": total_reversals,
            "reversal_amount": str(sum(r.reversal_amount for r in reversals)),
            "total_chargebacks": total_chargebacks,
            "chargeback_amount": str(sum(c.chargeback_amount for c in chargebacks)),
            "net_cash_flow": str(
                sum(p.payment_amount for p in payments)
                - sum(r.refund_amount for r in refunds)
                - sum(r.reversal_amount for r in reversals)
                - sum(c.chargeback_amount for c in chargebacks)
            ),
        }

    def _get_reconciliation_summary(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> dict[str, Any]:
        """Get bank reconciliation performance summary."""
        sessions = list(
            self._session.scalars(
                select(ReconciliationSession).where(
                    ReconciliationSession.organization_id == organization_id,
                    ReconciliationSession.is_deleted.is_(False),
                    ReconciliationSession.started_at >= period_start,
                    ReconciliationSession.started_at <= period_end,
                )
            )
        )

        if currency:
            sessions = [s for s in sessions if s.currency == currency]

        total_sessions = len(sessions)
        completed = sum(1 for s in sessions if s.status == "completed")
        in_progress = sum(1 for s in sessions if s.status == "in_progress")
        failed = sum(1 for s in sessions if s.status == "failed")

        # Matches
        total_matches = sum(s.matched_count for s in sessions)
        sum(s.auto_matched_count for s in sessions)
        sum(s.manual_matched_count for s in sessions)

        # Exceptions
        sum(s.exception_count for s in sessions)
        sum(s.resolved_exception_count for s in sessions)

        # Time
        session_times = []
        for s in sessions:
            if s.started_at and s.completed_at:
                days = (s.completed_at - s.started_at).total_seconds() / 86400
                session_times.append(days)

        return {
            "total_sessions": total_sessions,
            "completed": completed,
            "in_progress": in_progress,
            "failed": failed,
            "completion_rate": completed / total_sessions if total_sessions > 0 else 0,
            "total_matches": total_matches,
            "auto_match_rate": sum(s.auto_matched_count for s in sessions)
            / sum(s.matched_count for s in sessions)
            if sum(s.matched_count for s in sessions) > 0
            else 0,
            "manual_match_rate": sum(s.manual_matched_count for s in sessions)
            / sum(s.matched_count for s in sessions)
            if sum(s.matched_count for s in sessions) > 0
            else 0,
            "total_exceptions": sum(s.exception_count for s in sessions),
            "exception_resolution_rate": sum(s.resolved_exception_count for s in sessions)
            / sum(s.exception_count for s in sessions)
            if sum(s.exception_count for s in sessions) > 0
            else 0,
            "avg_session_days": sum(session_times) / len(session_times) if session_times else 0,
        }

    def _get_discrepancy_summary(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> dict[str, Any]:
        """Get discrepancy analytics summary."""
        findings = list(
            self._session.scalars(
                select(DiscrepancyFinding).where(
                    DiscrepancyFinding.organization_id == organization_id,
                    DiscrepancyFinding.is_deleted.is_(False),
                    DiscrepancyFinding.detected_at >= period_start,
                    DiscrepancyFinding.detected_at <= period_end,
                )
            )
        )

        if currency:
            findings = [f for f in findings if f.currency == currency]

        # Detection runs
        runs = list(
            self._session.scalars(
                select(DetectionRun).where(
                    DetectionRun.organization_id == organization_id,
                    DetectionRun.is_deleted.is_(False),
                    DetectionRun.started_at >= period_start,
                    DetectionRun.started_at <= period_end,
                )
            )
        )

        # Calculate metrics
        total_findings = len(findings)
        total_exposure = sum(f.financial_exposure or Decimal("0") for f in findings)

        # By category
        by_category = defaultdict(lambda: {"count": 0, "exposure": Decimal("0")})
        for f in findings:
            cat = f.category or "unknown"
            by_category[cat]["count"] += 1
            by_category[cat]["exposure"] += f.financial_exposure or Decimal("0")

        # By type
        by_type = defaultdict(lambda: {"count": 0, "exposure": Decimal("0")})
        for f in findings:
            by_type[f.finding_type]["count"] += 1
            by_type[f.finding_type]["exposure"] += f.financial_exposure or Decimal("0")

        # By severity
        by_severity = defaultdict(lambda: {"count": 0, "exposure": Decimal("0")})
        for f in findings:
            sev = f.severity or "unknown"
            by_severity[sev]["count"] += 1
            by_severity[sev]["exposure"] += f.financial_exposure or Decimal("0")

        # By status
        by_status = defaultdict(int)
        for f in findings:
            by_status[f.status] += 1

        # By confidence
        confidence_buckets = {"high": 0, "medium": 0, "low": 0}
        for f in findings:
            if f.confidence_score:
                if f.confidence_score >= 0.9:
                    confidence_buckets["high"] += 1
                elif f.confidence_score >= 0.7:
                    confidence_buckets["medium"] += 1
                else:
                    confidence_buckets["low"] += 1

        # Detection runs stats
        runs_completed = sum(1 for r in runs if r.status == "completed")
        runs_failed = sum(1 for r in runs if r.status == "failed")
        total_records_scanned = sum(r.records_scanned or 0 for r in runs)
        total_findings_detected = sum(r.findings_count or 0 for r in runs)

        return {
            "total_findings": total_findings,
            "total_exposure": str(total_exposure),
            "detection_run_count": len(runs),
            "runs_completed": runs_completed,
            "runs_failed": runs_failed,
            "records_scanned": total_records_scanned,
            "findings_per_run": total_findings_detected / len(runs) if runs else 0,
            "by_category": {
                k: {"count": v["count"], "exposure": str(v["exposure"])}
                for k, v in by_category.items()
            },
            "by_type": {
                k: {"count": v["count"], "exposure": str(v["exposure"])} for k, v in by_type.items()
            },
            "by_severity": {
                k: {"count": v["count"], "exposure": str(v["exposure"])}
                for k, v in by_severity.items()
            },
            "by_status": dict(by_status),
            "confidence_distribution": confidence_buckets,
            "detection_runs": {
                "total": len(runs),
                "completed": runs_completed,
                "failed": runs_failed,
                "total_records_scanned": total_records_scanned,
            },
        }

    def _get_forecast_summary(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> dict[str, Any]:
        """Get forecasting summary."""
        # This would query ForecastRecord table
        forecasts = list(
            self._session.scalars(
                select(ForecastRecord).where(
                    ForecastRecord.organization_id == organization_id,
                    ForecastRecord.is_deleted.is_(False),
                    ForecastRecord.created_at >= period_start,
                    ForecastRecord.created_at <= period_end,
                )
            )
        )

        if currency:
            forecasts = [f for f in forecasts if f.currency == currency]

        return {
            "total_forecasts": len(forecasts),
            "by_type": self._group_forecasts_by_type(forecasts),
            "avg_confidence": sum(float(f.confidence_level) for f in forecasts) / len(forecasts)
            if forecasts
            else 0,
        }

    def _group_forecasts_by_type(self, forecasts: list) -> dict[str, int]:
        """Group forecasts by type."""
        by_type = defaultdict(int)
        for f in forecasts:
            by_type[f.forecast_type] += 1
        return dict(by_type)

    def _build_navigation(self, organization_id: UUID, user_id: UUID) -> dict[str, Any]:
        """Build navigation structure for the main dashboard."""
        return {
            "sections": [
                {
                    "id": "financial",
                    "label": "Financial Performance",
                    "icon": "chart-line",
                    "children": [
                        {
                            "id": "revenue",
                            "label": "Revenue Analytics",
                            "path": "/businesspulse/financial/revenue",
                        },
                        {
                            "id": "expenses",
                            "label": "Expense Analytics",
                            "path": "/businesspulse/financial/expenses",
                        },
                        {
                            "id": "cash",
                            "label": "Cash Position",
                            "path": "/businesspulse/financial/cash-position",
                        },
                        {
                            "id": "receivables",
                            "label": "Receivables",
                            "path": "/businesspulse/financial/receivables",
                        },
                        {
                            "id": "payables",
                            "label": "Payables",
                            "path": "/businesspulse/financial/payables",
                        },
                        {
                            "id": "cash-flow",
                            "label": "Cash Flow",
                            "path": "/businesspulse/financial/cash-flow",
                        },
                    ],
                },
                {
                    "id": "procurement",
                    "label": "Procurement & Suppliers",
                    "icon": "shopping-cart",
                    "children": [
                        {
                            "id": "performance",
                            "label": "Procurement Performance",
                            "path": "/businesspulse/procurement/performance",
                        },
                        {
                            "id": "suppliers",
                            "label": "Supplier Performance",
                            "path": "/businesspulse/procurement/suppliers/performance",
                        },
                        {
                            "id": "delivery",
                            "label": "Delivery Reliability",
                            "path": "/businesspulse/delivery/suppliers/reliability",
                        },
                        {
                            "id": "prices",
                            "label": "Price Trends",
                            "path": "/businesspulse/procurement/prices/trends",
                        },
                    ],
                },
                {
                    "id": "delivery",
                    "label": "Delivery & Services",
                    "icon": "truck",
                    "children": [
                        {
                            "id": "performance",
                            "label": "Delivery Performance",
                            "path": "/businesspulse/delivery/performance",
                        },
                        {
                            "id": "services",
                            "label": "Service Completion",
                            "path": "/businesspulse/delivery/services/completion",
                        },
                    ],
                },
                {
                    "id": "payments",
                    "label": "Payments & Reconciliation",
                    "icon": "credit-card",
                    "children": [
                        {
                            "id": "performance",
                            "label": "Payment Performance",
                            "path": "/businesspulse/payment/performance",
                        },
                        {
                            "id": "reconciliation",
                            "label": "Reconciliation",
                            "path": "/businesspulse/payment/reconciliation/performance",
                        },
                    ],
                },
                {
                    "id": "discrepancies",
                    "label": "Discrepancies & Risk",
                    "icon": "alert-triangle",
                    "children": [
                        {
                            "id": "analytics",
                            "label": "Discrepancy Analytics",
                            "path": "/businesspulse/discrepancy/analytics",
                        },
                        {
                            "id": "exposure",
                            "label": "Financial Exposure",
                            "path": "/businesspulse/discrepancy/exposure",
                        },
                        {
                            "id": "investigations",
                            "label": "Investigations",
                            "path": "/businesspulse/discrepancy/investigations/performance",
                        },
                        {
                            "id": "risk",
                            "label": "Risk Indicators",
                            "path": "/businesspulse/discrepancy/risk-indicators",
                        },
                    ],
                },
                {
                    "id": "forecasting",
                    "label": "Forecasting & AI",
                    "icon": "crystal-ball",
                    "children": [
                        {
                            "id": "readiness",
                            "label": "Forecasting Readiness",
                            "path": "/businesspulse/forecasting/readiness",
                        },
                        {
                            "id": "cash-flow",
                            "label": "Cash Flow Forecast",
                            "path": "/businesspulse/forecasting/cash-flow",
                        },
                        {
                            "id": "ar-ap",
                            "label": "AR/AP Forecast",
                            "path": "/businesspulse/forecasting/receivables-payables",
                        },
                        {
                            "id": "suppliers",
                            "label": "Supplier Forecast",
                            "path": "/businesspulse/forecasting/supplier-performance",
                        },
                    ],
                },
                {
                    "id": "reports",
                    "label": "Reports & Dashboards",
                    "icon": "file-text",
                    "children": [
                        {
                            "id": "dashboards",
                            "label": "My Dashboards",
                            "path": "/businesspulse/reports",
                        },
                        {
                            "id": "scheduled",
                            "label": "Scheduled Reports",
                            "path": "/businesspulse/reports/scheduled",
                        },
                        {
                            "id": "builder",
                            "label": "Custom Report Builder",
                            "path": "/businesspulse/reports/custom",
                        },
                    ],
                },
            ],
        }

    def _get_period_boundaries(
        self, period_start: date | None, period_end: date | None
    ) -> tuple[date, date]:
        """Resolve period boundaries with defaults."""
        if period_end is None:
            period_end = date.today()
        if period_start is None:
            period_start = period_end - timedelta(days=30)
        return period_start, period_end
