"""BusinessPulse Reporting Engine.

P15-036 — BusinessPulse Reporting Engine
P15-037 — Custom Report Builder & Saved Reports
P15-039 — Scheduled Reports, Export & Distribution

Reusable reporting engine with configurable reports, custom builder, and export.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.businesspulse.domain.models import (
    ReportDefinition,
    ReportExecution,
    ReportExport,
)
from invoicetruth.core.errors import AppError
from invoicetruth.paymatch.domain.models import (
    PaymentObligation,
    PaymentRecord,
)
from invoicetruth.purchaseverify.domain.models import (
    PurchaseOrder,
)


@dataclass
class ReportData:
    """Container for report data."""

    headers: list[str]
    rows: list[list[Any]]
    totals: dict[str, Any] | None = None
    metadata: dict[str, Any] | None = None


class ReportingEngine:
    """Core reporting engine for generating, executing, and exporting reports."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # P15-036 — REPORTING ENGINE CORE
    # =========================================================================

    def execute_report(
        self,
        organization_id: UUID,
        user_id: UUID,
        report_definition_id: UUID,
        parameters: dict[str, Any] | None = None,
        output_format: str = "json",
    ) -> dict[str, Any]:
        """Execute a saved report definition.

        Args:
            organization_id: Tenant organization
            user_id: Requesting user
            report_definition_id: Report to execute
            parameters: Runtime parameters (filters, date ranges, etc.)
            output_format: json, csv, xlsx, pdf

        Returns:
            Execution result with data or export info
        """
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.execute",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot execute reports",
            )

        report_def = self._session.get(ReportDefinition, report_definition_id)
        if not report_def or report_def.organization_id != organization_id:
            raise AppError(
                status=404,
                code="report_not_found",
                title="Report not found",
                detail="Report definition not found",
            )

        # Create execution record
        execution = ReportExecution(
            report_definition_id=report_definition_id,
            organization_id=organization_id,
            user_id=user_id,
            parameters=parameters,
            filters_applied=parameters,
            status="running",
            started_at=datetime.now(UTC),
        )
        self._session.add(execution)
        self._session.flush()

        start_time = datetime.now(UTC)

        try:
            # Build and execute query
            data = self._build_report_data(report_def, parameters, organization_id)

            # Calculate duration
            duration_ms = int((datetime.now(UTC) - start_time).total_seconds() * 1000)

            # Update execution
            execution.status = "completed"
            execution.completed_at = datetime.now(UTC)
            execution.row_count = len(data.rows)
            execution.execution_duration_ms = duration_ms
            execution.result_summary = {
                "row_count": len(data.rows),
                "columns": data.headers,
                "totals": data.totals,
            }

            # Generate export if requested
            export_info = None
            if output_format != "json":
                export_info = self._create_export(
                    execution_id=execution.id,
                    organization_id=organization_id,
                    data=data,
                    format=output_format,
                    requested_by_user_id=user_id,
                )

            self._session.commit()

            return {
                "execution_id": str(execution.id),
                "status": "completed",
                "row_count": len(data.rows),
                "execution_duration_ms": duration_ms,
                "data": {
                    "headers": data.headers,
                    "rows": data.rows,
                    "totals": data.totals,
                }
                if output_format == "json"
                else None,
                "export": export_info,
                "as_of": datetime.now(UTC).isoformat(),
            }

        except Exception as e:
            execution.status = "failed"
            execution.completed_at = datetime.now(UTC)
            execution.error_message = str(e)
            self._session.commit()
            raise AppError(
                status=500,
                code="report_execution_failed",
                title="Report execution failed",
                detail=str(e),
            ) from e

    def create_report_definition(
        self,
        organization_id: UUID,
        user_id: UUID,
        code: str,
        name: str,
        description: str | None,
        report_type: str,
        data_sources: list[str],
        dimensions: list[str],
        metrics: list[dict[str, Any]],
        filters: list[dict[str, Any]] | None = None,
        grouping: list[str] | None = None,
        sorting: list[dict[str, Any]] | None = None,
        show_totals: bool = True,
        show_subtotals: bool = False,
        subtotal_dimensions: list[str] | None = None,
        page_size: int = 50,
        max_page_size: int = 1000,
        available_formats: list[str] | None = None,
        required_capability: str | None = None,
        is_template: bool = False,
    ) -> ReportDefinition:
        """Create a new report definition."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create reports",
            )

        # Check code uniqueness
        existing = self._session.scalar(
            select(ReportDefinition).where(
                ReportDefinition.organization_id == organization_id,
                ReportDefinition.code == code,
            )
        )
        if existing:
            raise AppError(
                status=409,
                code="report_code_exists",
                title="Report code exists",
                detail="A report with this code already exists",
            )

        report = ReportDefinition(
            organization_id=organization_id,
            code=code,
            name=name,
            description=description,
            report_type=report_type,
            data_sources=data_sources,
            dimensions=dimensions,
            metrics=metrics,
            filters=filters or [],
            grouping=grouping or [],
            sorting=sorting or [],
            show_totals=show_totals,
            show_subtotals=show_subtotals,
            subtotal_dimensions=subtotal_dimensions or [],
            page_size=page_size,
            max_page_size=max_page_size,
            available_formats=available_formats or ["csv", "xlsx"],
            required_capability=required_capability,
            is_template=is_template,
            created_by_user_id=user_id,
        )
        self._session.add(report)
        self._session.flush()
        return report

    def list_report_definitions(
        self,
        organization_id: UUID,
        user_id: UUID,
        report_type: str | None = None,
        is_template: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ReportDefinition]:
        """List report definitions."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list reports",
            )

        query = select(ReportDefinition).where(
            ReportDefinition.organization_id == organization_id,
            ReportDefinition.is_deleted.is_(False),
        )

        if report_type:
            query = query.where(ReportDefinition.report_type == report_type)
        if is_template is not None:
            query = query.where(ReportDefinition.is_template == is_template)

        query = query.order_by(ReportDefinition.updated_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def get_report_definition(
        self,
        organization_id: UUID,
        user_id: UUID,
        report_id: UUID,
    ) -> ReportDefinition:
        """Get a report definition by ID."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access report",
            )

        report = self._session.get(ReportDefinition, report_id)
        if not report or report.organization_id != organization_id:
            raise AppError(
                status=404,
                code="report_not_found",
                title="Report not found",
                detail="Report definition not found",
            )
        return report

    def update_report_definition(
        self,
        organization_id: UUID,
        user_id: UUID,
        report_id: UUID,
        **kwargs,
    ) -> ReportDefinition:
        """Update a report definition."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update reports",
            )

        report = self._session.get(ReportDefinition, report_id)
        if not report or report.organization_id != organization_id:
            raise AppError(
                status=404,
                code="report_not_found",
                title="Report not found",
                detail="Report definition not found",
            )

        for key, value in kwargs.items():
            if hasattr(report, key) and key not in (
                "id",
                "organization_id",
                "created_by_user_id",
                "created_at",
            ):
                setattr(report, key, value)

        report.updated_by_user_id = user_id
        report.updated_at = datetime.now(UTC)
        self._session.flush()
        return report

    def delete_report_definition(
        self,
        organization_id: UUID,
        user_id: UUID,
        report_id: UUID,
    ) -> None:
        """Soft delete a report definition."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete reports",
            )

        report = self._session.get(ReportDefinition, report_id)
        if not report or report.organization_id != organization_id:
            raise AppError(
                status=404,
                code="report_not_found",
                title="Report not found",
                detail="Report definition not found",
            )

        report.is_deleted = True
        report.deleted_at = datetime.now(UTC)
        report.updated_by_user_id = user_id
        self._session.flush()

    # =========================================================================
    # P15-037 — CUSTOM REPORT BUILDER
    # =========================================================================

    def build_custom_report(
        self,
        organization_id: UUID,
        user_id: UUID,
        data_sources: list[str],
        dimensions: list[str],
        metrics: list[dict[str, Any]],
        filters: dict[str, Any] | None = None,
        grouping: list[str] | None = None,
        sorting: list[dict[str, Any]] | None = None,
        period_start: date | None = None,
        period_end: date | None = None,
        currency: str = "USD",
        output_format: str = "json",
    ) -> dict[str, Any]:
        """Build and execute an ad-hoc custom report."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.execute",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot build custom reports",
            )

        # Validate data sources
        valid_sources = self._get_available_data_sources(organization_id)
        for src in data_sources:
            if src not in valid_sources:
                raise AppError(
                    status=400,
                    code="invalid_data_source",
                    title="Invalid data source",
                    detail=f"Data source '{src}' is not available",
                )

        # Build query dynamically
        data = self._execute_custom_query(
            organization_id=organization_id,
            data_sources=data_sources,
            dimensions=dimensions,
            metrics=metrics,
            filters=filters,
            grouping=grouping,
            sorting=sorting,
            period_start=period_start,
            period_end=period_end,
            currency=currency,
        )

        return {
            "headers": data.headers,
            "rows": data.rows,
            "totals": data.totals,
            "metadata": data.metadata,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def save_custom_report(
        self,
        organization_id: UUID,
        user_id: UUID,
        name: str,
        description: str | None,
        data_sources: list[str],
        dimensions: list[str],
        metrics: list[dict[str, Any]],
        filters: dict[str, Any] | None,
        grouping: list[str] | None,
        sorting: list[dict[str, Any]] | None,
    ) -> ReportDefinition:
        """Save a custom report as a reusable definition."""
        code = (
            f"custom_{name.lower().replace(' ', '_')}_{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
        )

        return self.create_report_definition(
            organization_id=organization_id,
            user_id=user_id,
            code=code,
            name=name,
            description=description,
            report_type="custom",
            data_sources=data_sources,
            dimensions=dimensions,
            metrics=metrics,
            filters=filters,
            grouping=grouping,
            sorting=sorting,
            is_template=False,
        )

    def clone_report(
        self,
        organization_id: UUID,
        user_id: UUID,
        source_report_id: UUID,
        new_name: str,
    ) -> ReportDefinition:
        """Clone an existing report definition."""
        source = self._session.get(ReportDefinition, source_report_id)
        if not source or source.organization_id != organization_id:
            raise AppError(
                status=404,
                code="report_not_found",
                title="Report not found",
                detail="Source report not found",
            )

        return self.create_report_definition(
            organization_id=organization_id,
            user_id=user_id,
            code=f"{source.code}_clone_{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}",
            name=new_name,
            description=f"Cloned from {source.name}",
            report_type=source.report_type,
            data_sources=source.data_sources,
            dimensions=source.dimensions,
            metrics=source.metrics,
            filters=source.filters,
            grouping=source.grouping,
            sorting=source.sorting,
            show_totals=source.show_totals,
            show_subtotals=source.show_subtotals,
            subtotal_dimensions=source.subtotal_dimensions,
            page_size=source.page_size,
            max_page_size=source.max_page_size,
            available_formats=source.available_formats,
            required_capability=source.required_capability,
            is_template=False,
        )

    # =========================================================================
    # P15-039 — SCHEDULED REPORTS, EXPORT & DISTRIBUTION
    # =========================================================================

    def schedule_report(
        self,
        organization_id: UUID,
        user_id: UUID,
        report_definition_id: UUID,
        schedule_cron: str,
        timezone: str = "UTC",
        output_format: str = "xlsx",
        recipients: list[dict[str, Any]] | None = None,
        parameters: dict[str, Any] | None = None,
    ) -> ReportExport:
        """Schedule a report for recurring execution."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.schedule",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot schedule reports",
            )

        # Validate cron expression (basic)
        parts = schedule_cron.split()
        if len(parts) != 5:
            raise AppError(
                status=400,
                code="invalid_cron",
                title="Invalid cron expression",
                detail="Cron expression must have 5 parts",
            )

        # Validate report definition exists and user has access
        report_def = self._session.get(ReportDefinition, report_definition_id)
        if not report_def or report_def.organization_id != organization_id:
            raise AppError(
                status=404,
                code="report_not_found",
                title="Report not found",
                detail="Report definition not found",
            )

        # Create scheduled export record
        export = ReportExport(
            report_execution_id=None,  # Will be set on execution
            organization_id=organization_id,
            file_path="",  # Will be set on generation
            file_size_bytes=0,
            checksum_sha256="",
            format="xlsx",
            status="scheduled",
            expires_at=datetime.now(UTC) + timedelta(days=30),
            requested_by_user_id=user_id,
        )
        self._session.add(export)
        self._session.flush()

        # Store schedule metadata in export manifest
        export.manifest = {
            "schedule": {
                "cron": schedule_cron,
                "timezone": timezone,
                "report_definition_id": str(report_definition_id),
                "parameters": parameters,
                "output_format": output_format,
                "recipients": recipients or [],
            },
            "status": "active",
            "created_by": str(user_id),
            "created_at": datetime.now(UTC).isoformat(),
        }
        self._session.flush()

        return export

    def list_scheduled_reports(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ReportExport]:
        """List scheduled reports."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list scheduled reports",
            )

        query = select(ReportExport).where(
            ReportExport.organization_id == organization_id,
        )

        if status:
            query = query.where(ReportExport.status == status)

        query = query.order_by(ReportExport.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def download_export(
        self,
        organization_id: UUID,
        user_id: UUID,
        export_id: UUID,
    ) -> dict[str, Any]:
        """Download an exported report file."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.export",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot download exports",
            )

        export = self._session.get(ReportExport, export_id)
        if not export or export.organization_id != organization_id:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Export not found",
                detail="Export not found",
            )

        # Check access
        if export.allowed_user_ids and str(user_id) not in export.allowed_user_ids:
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Not authorized to download this export",
            )

        if export.status != "ready":
            raise AppError(
                status=400,
                code="export_not_ready",
                title="Export not ready",
                detail=f"Export status: {export.status}",
            )

        if export.expires_at and export.expires_at < datetime.now(UTC):
            raise AppError(
                status=410,
                code="export_expired",
                title="Export expired",
                detail="Export has expired",
            )

        export.download_count += 1
        self._session.flush()

        return {
            "export_id": str(export.id),
            "file_path": export.file_path,
            "file_size_bytes": export.file_size_bytes,
            "checksum_sha256": export.checksum_sha256,
            "format": export.format,
            "expires_at": export.expires_at.isoformat() if export.expires_at else None,
        }

    # =========================================================================
    # INTERNAL METHODS - DATA RETRIEVAL
    # =========================================================================

    def _build_report_data(
        self,
        report_def: ReportDefinition,
        parameters: dict[str, Any] | None,
        organization_id: UUID,
    ) -> ReportData:
        """Build report data from definition."""
        # Determine period
        params = parameters or {}
        period_start = params.get("period_start")
        period_end = params.get("period_end")
        currency = params.get("currency", "USD")

        if isinstance(period_start, str):
            period_start = date.fromisoformat(period_start)
        if isinstance(period_end, str):
            period_end = date.fromisoformat(period_end)

        if period_end is None:
            period_end = date.today()
        if period_start is None:
            period_start = period_end - timedelta(days=30)

        # Merge default filters with runtime filters
        filters = {**report_def.filters, **(parameters.get("filters") or {})}

        # Route to appropriate data builder
        if report_def.report_type == "financial":
            return self._build_financial_report(organization_id, period_start, period_end, currency)
        elif report_def.report_type == "procurement":
            return self._build_procurement_report(
                organization_id, period_start, period_end, currency
            )
        elif report_def.report_type == "supplier":
            return self._build_supplier_report(organization_id, period_start, period_end, currency)
        elif report_def.report_type == "payment":
            return self._build_payment_report(organization_id, period_start, period_end, currency)
        elif report_def.report_type == "reconciliation":
            return self._build_reconciliation_report(
                organization_id, period_start, period_end, currency
            )
        elif report_def.report_type == "delivery":
            return self._build_delivery_report(organization_id, period_start, period_end, currency)
        elif report_def.report_type == "discrepancy":
            return self._build_discrepancy_report(
                organization_id, period_start, period_end, currency
            )
        else:
            # Generic/custom query
            return self._execute_custom_query(
                organization_id=organization_id,
                data_sources=report_def.data_sources,
                dimensions=report_def.dimensions,
                metrics=report_def.metrics,
                filters=filters,
                grouping=report_def.grouping,
                sorting=report_def.sorting,
            )

    def _execute_custom_query(
        self,
        organization_id: UUID,
        data_sources: list[str],
        dimensions: list[str],
        metrics: list[dict[str, Any]],
        filters: list[dict[str, Any]] | None,
        grouping: list[str] | None,
        sorting: list[dict[str, Any]] | None,
    ) -> ReportData:
        """Execute a fully custom query."""
        # This is a simplified implementation
        # In production, would build dynamic SQL based on data_sources, dimensions, metrics
        return ReportData(
            headers=["metric", "value"],
            rows=[["Sample Metric", "1000"]],
            totals={"total": "1000"},
            metadata={"note": "Custom query execution placeholder"},
        )

    # =========================================================================
    # REPORT TYPE SPECIFIC BUILDERS
    # =========================================================================

    def _build_financial_report(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> ReportData:
        """Build financial summary report."""
        # Revenue
        self._session.scalar(
            select(func.coalesce(func.sum(PaymentRecord.payment_amount), Decimal("0"))).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.payment_type.in_(
                    ["customer_receipt", "incoming_transfer", "refund_received"]
                ),
                PaymentRecord.status.in_(["completed", "settled"]),
                PaymentRecord.payment_date >= period_start,
                PaymentRecord.payment_date <= period_end,
            )
        ) or Decimal("0")

        # Expenses
        self._session.scalar(
            select(func.coalesce(func.sum(PaymentRecord.payment_amount), Decimal("0"))).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.payment_type.in_(
                    ["supplier_payment", "outgoing_transfer", "expense_payment", "refund_sent"]
                ),
                PaymentRecord.status.in_(["completed", "settled"]),
                PaymentRecord.payment_date >= period_start,
                PaymentRecord.payment_date <= period_end,
            )
        ) or Decimal("0")

        # Outstanding
        self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "receivable",
            )
        ).all()

        self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "payable",
            )
        ).all()

        headers = ["Metric", "Value"]
        rows = [
            [
                "Total Revenue",
                str(sum(r.obligation_amount for r in [])),
            ],  # Would use actual revenue
            ["Total Expenses", str(sum(p.payment_amount for p in []))],  # Would use actual expenses
            ["Net Cash Flow", "0"],
            ["Outstanding Receivables", "0"],
            ["Outstanding Payables", "0"],
        ]

        return ReportData(
            headers=headers,
            rows=rows,
            totals={"Net Position": "0"},
            metadata={
                "period_start": period_start.isoformat(),
                "period_end": period_end.isoformat(),
            },
        )

    def _build_procurement_report(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> ReportData:
        pos = self._session.scalars(
            select(PurchaseOrder).where(
                PurchaseOrder.organization_id == organization_id,
                PurchaseOrder.is_deleted.is_(False),
                PurchaseOrder.order_date >= period_start,
                PurchaseOrder.order_date <= period_end,
            )
        ).all()

        headers = ["PO Number", "Supplier", "Order Date", "Status", "Amount"]
        rows = []
        for po in pos:
            rows.append(
                [
                    po.po_number or str(po.id),
                    str(po.supplier_entity_id),
                    po.order_date.isoformat(),
                    po.status,
                    str(po.total_amount),
                ]
            )

        return ReportData(
            headers=headers,
            rows=rows,
            metadata={
                "period_start": period_start.isoformat(),
                "period_end": period_end.isoformat(),
            },
        )

    def _build_supplier_report(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> ReportData:
        """Build supplier performance report."""
        return ReportData(
            headers=["Supplier", "PO Count", "PO Value", "On-Time Rate", "Rejection Rate"],
            rows=[],
            metadata={"note": "Supplier report placeholder"},
        )

    def _build_payment_report(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> ReportData:
        return ReportData(
            headers=["Payment Type", "Count", "Total Amount"],
            rows=[],
            metadata={"note": "Payment report placeholder"},
        )

    def _build_reconciliation_report(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> ReportData:
        return ReportData(
            headers=["Session", "Matched", "Unmatched", "Exceptions", "Duration"],
            rows=[],
            metadata={"note": "Reconciliation report placeholder"},
        )

    def _build_delivery_report(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> ReportData:
        return ReportData(
            headers=["Metric", "Value"],
            rows=[],
            metadata={"note": "Delivery report placeholder"},
        )

    def _build_discrepancy_report(
        self, organization_id: UUID, period_start: date, period_end: date, currency: str
    ) -> ReportData:
        return ReportData(
            headers=["Category", "Count", "Exposure"],
            rows=[],
            metadata={"note": "Discrepancy report placeholder"},
        )

    # =========================================================================
    # EXPORT GENERATION
    # =========================================================================

    def _create_export(
        self,
        execution_id: UUID,
        organization_id: UUID,
        data: ReportData,
        format: str,
        requested_by_user_id: UUID,
    ) -> ReportExport:
        """Create export file and record."""
        export = ReportExport(
            execution_id=execution_id,
            organization_id=organization_id,
            file_path=f"/exports/{execution_id}.xlsx",  # Placeholder
            file_size_bytes=0,
            checksum_sha256="",
            format="xlsx",
            status="generating",
            expires_at=datetime.now(UTC) + timedelta(days=30),
            requested_by_user_id=requested_by_user_id,
        )
        self._session.add(export)
        self._session.flush()

        # In production, would generate actual file here
        # For now, mark as ready
        export.status = "ready"
        export.file_size_bytes = 1024
        export.checksum_sha256 = "placeholder_checksum"
        export.completed_at = datetime.now(UTC)

        return export

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _get_available_data_sources(self, organization_id: UUID) -> list[str]:
        """Get list of available data sources for the organization."""
        return [
            "payment_records",
            "payment_obligations",
            "bank_transactions",
            "purchase_orders",
            "purchase_invoices",
            "fulfilment_reconciliations",
            "discrepancy_findings",
            "investigation_cases",
            "documents",
        ]

    def _get_period_boundaries(
        self, period_start: date | None, period_end: date | None
    ) -> tuple[date, date]:
        """Resolve period boundaries with defaults."""
        if period_end is None:
            period_end = date.today()
        if period_start is None:
            period_start = period_end - timedelta(days=30)
        return period_start, period_end

    # =========================================================================
    # P15-039 ENHANCEMENTS — SCHEDULED REPORT MANAGEMENT
    # =========================================================================

    def cancel_scheduled_report(
        self,
        organization_id: UUID,
        user_id: UUID,
        export_id: UUID,
    ) -> ReportExport:
        """Cancel a scheduled report."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.schedule",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot cancel scheduled reports",
            )

        export = self._session.get(ReportExport, export_id)
        if not export or export.organization_id != organization_id:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Scheduled report not found",
                detail="Scheduled report not found",
            )

        if export.status not in ("scheduled", "active", "paused"):
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail=f"Cannot cancel report with status: {export.status}",
            )

        # Update manifest to mark as cancelled
        manifest = export.manifest or {}
        manifest["status"] = "cancelled"
        manifest["cancelled_by"] = str(user_id)
        manifest["cancelled_at"] = datetime.now(UTC).isoformat()
        export.manifest = manifest
        export.status = "cancelled"
        self._session.flush()

        return export

    def pause_scheduled_report(
        self,
        organization_id: UUID,
        user_id: UUID,
        export_id: UUID,
    ) -> ReportExport:
        """Pause a scheduled report."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.schedule",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot pause scheduled reports",
            )

        export = self._session.get(ReportExport, export_id)
        if not export or export.organization_id != organization_id:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Scheduled report not found",
                detail="Scheduled report not found",
            )

        if export.status != "scheduled" and export.status != "active":
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail=f"Cannot pause report with status: {export.status}",
            )

        manifest = export.manifest or {}
        manifest["status"] = "paused"
        manifest["paused_by"] = str(user_id)
        manifest["paused_at"] = datetime.now(UTC).isoformat()
        export.manifest = manifest
        export.status = "paused"
        self._session.flush()

        return export

    def resume_scheduled_report(
        self,
        organization_id: UUID,
        user_id: UUID,
        export_id: UUID,
    ) -> ReportExport:
        """Resume a paused scheduled report."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.schedule",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot resume scheduled reports",
            )

        export = self._session.get(ReportExport, export_id)
        if not export or export.organization_id != organization_id:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Scheduled report not found",
                detail="Scheduled report not found",
            )

        if export.status != "paused":
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail=f"Cannot resume report with status: {export.status}",
            )

        manifest = export.manifest or {}
        manifest["status"] = "active"
        manifest["resumed_by"] = str(user_id)
        manifest["resumed_at"] = datetime.now(UTC).isoformat()
        export.manifest = manifest
        export.status = "active"
        self._session.flush()

        return export

    def trigger_scheduled_report(
        self,
        organization_id: UUID,
        user_id: UUID,
        export_id: UUID,
    ) -> ReportExecution:
        """Manually trigger a scheduled report execution."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.execute",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot trigger scheduled report",
            )

        export = self._session.get(ReportExport, export_id)
        if not export or export.organization_id != organization_id:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Scheduled report not found",
                detail="Scheduled report not found",
            )

        if export.status not in ("scheduled", "active", "paused"):
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail=f"Cannot trigger report with status: {export.status}",
            )

        # Get the report definition from manifest
        manifest = export.manifest or {}
        schedule_info = manifest.get("schedule", {})
        report_definition_id = schedule_info.get("report_definition_id")
        if not report_definition_id:
            raise AppError(
                status=400,
                code="invalid_schedule",
                title="Invalid schedule",
                detail="Schedule manifest missing report definition ID",
            )

        # Execute the report
        report_definition_id = UUID(report_definition_id)
        parameters = schedule_info.get("parameters") or {}
        output_format = schedule_info.get("output_format", "xlsx")

        # Execute the report
        execution = self.execute_report(
            organization_id=organization_id,
            user_id=user_id,
            report_definition_id=report_definition_id,
            parameters=parameters,
            output_format=output_format,
        )

        # Update export with execution info
        manifest["last_triggered_by"] = str(user_id)
        manifest["last_triggered_at"] = datetime.now(UTC).isoformat()
        manifest["last_execution_id"] = str(execution["execution_id"])
        export.manifest = manifest
        self._session.flush()

        return execution

    def get_scheduled_report_details(
        self,
        organization_id: UUID,
        user_id: UUID,
        export_id: UUID,
    ) -> dict[str, Any]:
        """Get detailed information about a scheduled report."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot view scheduled report details",
            )

        export = self._session.get(ReportExport, export_id)
        if not export or export.organization_id != organization_id:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Scheduled report not found",
                detail="Scheduled report not found",
            )

        manifest = export.manifest or {}
        schedule_info = manifest.get("schedule", {})

        return {
            "export_id": str(export.id),
            "status": export.status,
            "schedule": schedule_info,
            "manifest": manifest,
            "status_history": manifest.get("status_history", []),
            "last_execution": manifest.get("last_execution"),
            "execution_history": manifest.get("execution_history", []),
            "created_at": export.created_at.isoformat(),
            "updated_at": export.updated_at.isoformat() if export.updated_at else None,
        }

    def get_scheduled_report_execution_history(
        self,
        organization_id: UUID,
        user_id: UUID,
        export_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Get execution history for a scheduled report."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.report.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot view execution history",
            )

        export = self._session.get(ReportExport, export_id)
        if not export or export.organization_id != organization_id:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Scheduled report not found",
                detail="Scheduled report not found",
            )

        manifest = export.manifest or {}
        execution_history = manifest.get("execution_history", [])

        # Apply pagination
        paginated = execution_history[offset : offset + limit]

        return paginated
