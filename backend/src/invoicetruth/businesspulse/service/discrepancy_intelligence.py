"""BusinessPulse Discrepancy & Risk Intelligence Service.

P15-026 — Financial Discrepancy Analytics
P15-027 — Financial Exposure & Potential Loss Analytics
P15-028 — Investigation Performance & Resolution Analytics
P15-029 — Business Risk Indicator Framework

Discrepancy and risk analytics using DiscrepancyIQ data.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.discrepancyiq.domain.models import (
    CorrectiveAction,
    DetectionRun,
    DiscrepancyCategory,
    DiscrepancyFinding,
    DiscrepancyType,
    EvidenceReference,
    InvestigationCase,
    InvestigationDecision,
    InvestigationNote,
    ResolutionRecord,
)


class DiscrepancyIntelligenceService:
    """Discrepancy and risk analytics using verified InvoiceTruth data."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # P15-026 — FINANCIAL DISCREPANCY ANALYTICS
    # =========================================================================

    def get_discrepancy_analytics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get comprehensive financial discrepancy analytics."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.discrepancy.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access discrepancy analytics",
            )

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

        list(
            self._session.scalars(
                select(DiscrepancyCategory).where(
                    DiscrepancyCategory.organization_id == organization_id,
                    DiscrepancyCategory.is_deleted.is_(False),
                )
            )
        )

        list(
            self._session.scalars(
                select(DiscrepancyType).where(
                    DiscrepancyType.organization_id == organization_id,
                    DiscrepancyType.is_deleted.is_(False),
                )
            )
        )

        total_findings = len(findings)
        total_exposure = sum(f.financial_exposure or Decimal("0") for f in findings)

        by_category = defaultdict(lambda: {"count": 0, "exposure": Decimal("0")})
        for f in findings:
            cat = f.category or "unknown"
            by_category[cat]["count"] += 1
            by_category[cat]["exposure"] += f.financial_exposure or Decimal("0")

        by_type = defaultdict(lambda: {"count": 0, "exposure": Decimal("0")})
        for f in findings:
            by_type[f.finding_type]["count"] += 1
            by_type[f.finding_type]["exposure"] += f.financial_exposure or Decimal("0")

        by_severity = defaultdict(lambda: {"count": 0, "exposure": Decimal("0")})
        for f in findings:
            sev = f.severity or "unknown"
            by_severity[sev]["count"] += 1
            by_severity[sev]["exposure"] += f.financial_exposure or Decimal("0")

        by_status = defaultdict(int)
        for f in findings:
            by_status[f.status] += 1

        confidence_buckets = {"high": 0, "medium": 0, "low": 0}
        for f in findings:
            if f.confidence_score:
                if f.confidence_score >= 0.9:
                    confidence_buckets["high"] += 1
                elif f.confidence_score >= 0.7:
                    confidence_buckets["medium"] += 1
                else:
                    confidence_buckets["low"] += 1

        runs_completed = sum(1 for r in runs if r.status == "completed")
        runs_failed = sum(1 for r in runs if r.status == "failed")
        total_records_scanned = sum(r.records_scanned or 0 for r in runs)
        total_findings_detected = sum(r.findings_count or 0 for r in runs)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_findings": total_findings,
                "total_exposure": str(total_exposure),
                "detection_runs": len(runs),
                "runs_completed": runs_completed,
                "runs_failed": runs_failed,
                "records_scanned": total_records_scanned,
                "findings_per_run": total_findings_detected / len(runs) if runs else 0,
            },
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
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_discrepancy_trends(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Track discrepancy trends over time."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.discrepancy.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access discrepancy trends",
            )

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

        monthly = defaultdict(
            lambda: {"count": 0, "exposure": Decimal("0"), "by_severity": defaultdict(int)}
        )

        for f in findings:
            month_key = f.detected_at.replace(day=1)
            m = monthly[month_key]
            m["count"] += 1
            m["exposure"] += f.financial_exposure or Decimal("0")
            m["by_severity"][f.severity or "unknown"] += 1

        results = []
        for month, data in sorted(monthly.items()):
            results.append(
                {
                    "month": month.isoformat(),
                    "total_findings": data["count"],
                    "total_exposure": str(data["exposure"]),
                    "by_severity": dict(data["by_severity"]),
                }
            )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "monthly_trends": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_discrepancy_by_source_module(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze discrepancies by originating source module."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.discrepancy.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access discrepancy analytics",
            )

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

        source_modules = defaultdict(lambda: {"count": 0, "exposure": Decimal("0")})

        for f in findings:
            evidence_refs = self._session.scalars(
                select(EvidenceReference).where(
                    EvidenceReference.evidence_record_id == f.evidence_record_id,
                )
            ).all()

            modules = set(ref.source_module for ref in evidence_refs)
            for module in modules:
                source_modules[module]["count"] += 1
                source_modules[module]["exposure"] += f.financial_exposure or Decimal("0")

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "source_modules": {
                k: {"count": v["count"], "exposure": str(v["exposure"])}
                for k, v in source_modules.items()
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-027 — FINANCIAL EXPOSURE & POTENTIAL LOSS ANALYTICS
    # =========================================================================

    def get_financial_exposure(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Build financial exposure reporting."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.exposure.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access financial exposure",
            )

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

        exposure_by_category = defaultdict(Decimal)
        for f in findings:
            cat = f.category or "unknown"
            exposure_by_category[cat] += f.financial_exposure or Decimal("0")

        exposure_by_type = defaultdict(Decimal)
        for f in findings:
            exposure_by_type[f.finding_type] += f.financial_exposure or Decimal("0")

        exposure_by_status = defaultdict(Decimal)
        for f in findings:
            exposure_by_status[f.status] += f.financial_exposure or Decimal("0")

        confirmed_exposure = sum(
            f.financial_exposure or Decimal("0") for f in findings if f.status == "confirmed"
        )
        potential_exposure = sum(
            f.financial_exposure or Decimal("0")
            for f in findings
            if f.status in ["open", "under_investigation"]
        )
        resolved_exposure = sum(
            f.financial_exposure or Decimal("0") for f in findings if f.status == "resolved"
        )

        top_findings = sorted(
            findings, key=lambda f: f.financial_exposure or Decimal("0"), reverse=True
        )[:10]

        entity_exposure = defaultdict(Decimal)
        for f in findings:
            if f.supplier_entity_id:
                entity_exposure[f.supplier_entity_id] += f.financial_exposure or Decimal("0")

        top_entities = sorted(entity_exposure.items(), key=lambda x: x[1], reverse=True)[:10]

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_findings": len(findings),
                "total_exposure": str(sum(f.financial_exposure or Decimal("0") for f in findings)),
                "confirmed_exposure": str(confirmed_exposure),
                "potential_exposure": str(potential_exposure),
                "resolved_exposure": str(resolved_exposure),
            },
            "exposure_by_category": {k: str(v) for k, v in exposure_by_category.items()},
            "exposure_by_type": {k: str(v) for k, v in exposure_by_type.items()},
            "exposure_by_status": {k: str(v) for k, v in exposure_by_status.items()},
            "top_findings": [
                {
                    "finding_id": str(f.id),
                    "type": f.finding_type,
                    "category": f.category,
                    "exposure": str(f.financial_exposure),
                    "status": f.status,
                    "detected_at": f.detected_at.isoformat(),
                }
                for f in top_findings
            ],
            "top_entities": [
                {"entity_id": str(eid), "exposure": str(exp)} for eid, exp in top_entities
            ],
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_exposure_by_category(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get detailed exposure breakdown by category."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.exposure.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access exposure by category",
            )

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

        category_details = defaultdict(
            lambda: {
                "count": 0,
                "exposure": Decimal("0"),
                "by_type": defaultdict(lambda: {"count": 0, "exposure": Decimal("0")}),
                "by_severity": defaultdict(lambda: {"count": 0, "exposure": Decimal("0")}),
                "by_status": defaultdict(int),
            }
        )

        for f in findings:
            cat = f.category or "unknown"
            cat_details = category_details[cat]
            cat_details["count"] += 1
            cat_details["exposure"] += f.financial_exposure or Decimal("0")
            cat_details["by_type"][f.finding_type]["count"] += 1
            cat_details["by_type"][f.finding_type]["exposure"] += f.financial_exposure or Decimal(
                "0"
            )
            cat_details["by_severity"][f.severity or "unknown"]["count"] += 1
            cat_details["by_severity"][f.severity or "unknown"]["exposure"] += (
                f.financial_exposure or Decimal("0")
            )
            cat_details["by_status"][f.status] += 1

        results = []
        for cat, details in category_details.items():
            results.append(
                {
                    "category": cat,
                    "count": details["count"],
                    "exposure": str(details["exposure"]),
                    "by_type": {
                        k: {"count": v["count"], "exposure": str(v["exposure"])}
                        for k, v in details["by_type"].items()
                    },
                    "by_severity": {
                        k: {"count": v["count"], "exposure": str(v["exposure"])}
                        for k, v in details["by_severity"].items()
                    },
                    "by_status": dict(details["by_status"]),
                }
            )

        results.sort(key=lambda x: Decimal(x["exposure"]), reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "categories": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_potential_loss_analytics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze potential loss scenarios."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.exposure.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access potential loss analytics",
            )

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

        overbilling = sum(
            f.financial_exposure or Decimal("0")
            for f in findings
            if f.finding_type in ["overbilling", "duplicate_invoice", "price_variance"]
        )

        duplicate_payment = sum(
            f.financial_exposure or Decimal("0")
            for f in findings
            if f.finding_type in ["duplicate_payment", "duplicate_invoice"]
        )

        unsupported = sum(
            f.financial_exposure or Decimal("0")
            for f in findings
            if f.finding_type in ["unsupported_payment", "missing_receipt"]
        )

        unreceived = sum(
            f.financial_exposure or Decimal("0")
            for f in findings
            if f.finding_type in ["short_shipment", "missing_delivery", "partial_delivery"]
        )

        unaccepted = sum(
            f.financial_exposure or Decimal("0")
            for f in findings
            if f.finding_type in ["service_not_rendered", "milestone_not_met"]
        )

        unexplained = sum(
            f.financial_exposure or Decimal("0")
            for f in findings
            if f.finding_type in ["unexplained_deduction", "unauthorized_charge"]
        )

        refunds = sum(
            f.financial_exposure or Decimal("0")
            for f in findings
            if f.finding_type in ["refund_due", "overpayment"]
        )

        total_potential = sum(f.financial_exposure or Decimal("0") for f in findings)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_potential_exposure": str(total_potential),
                "confirmed_loss": str(
                    sum(
                        f.financial_exposure or Decimal("0")
                        for f in findings
                        if f.status == "confirmed"
                    )
                ),
                "potential_exposure": str(
                    sum(
                        f.financial_exposure or Decimal("0")
                        for f in findings
                        if f.status in ["open", "under_investigation"]
                    )
                ),
            },
            "breakdown": {
                "overbilling_exposure": str(overbilling),
                "duplicate_payment_exposure": str(duplicate_payment),
                "unsupported_payment_exposure": str(unsupported),
                "unreceived_goods_exposure": str(unreceived),
                "unaccepted_service_exposure": str(unaccepted),
                "unexplained_deductions": str(unexplained),
                "outstanding_refunds": str(refunds),
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_exposure_trends(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Track exposure trends over time."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.exposure.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access exposure trends",
            )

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

        monthly = defaultdict(
            lambda: {
                "total_exposure": Decimal("0"),
                "confirmed": Decimal("0"),
                "potential": Decimal("0"),
                "resolved": Decimal("0"),
            }
        )

        for f in findings:
            month = f.detected_at.replace(day=1)
            m = monthly[month]
            exp = f.financial_exposure or Decimal("0")
            m["total_exposure"] += exp
            if f.status == "confirmed":
                m["confirmed"] += exp
            elif f.status in ["open", "under_investigation"]:
                m["potential"] += exp
            elif f.status == "resolved":
                m["resolved"] += exp

        results = []
        for month, data in sorted(monthly.items()):
            results.append(
                {
                    "month": month.isoformat(),
                    "total_exposure": str(data["total_exposure"]),
                    "confirmed_exposure": str(data["confirmed"]),
                    "potential_exposure": str(data["potential"]),
                    "resolved_exposure": str(data["resolved"]),
                }
            )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "monthly_trends": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_double_counting_prevention(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Verify no double-counting in exposure calculations."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.exposure.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access double-counting prevention",
            )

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

        source_records = defaultdict(list)
        for f in findings:
            if f.evidence_record_id:
                source_records[f.evidence_record_id].append(f)

        overlapping = {k: v for k, v in source_records.items() if len(v) > 1}

        double_counted = Decimal("0")
        for _, findings_list in overlapping.items():
            exposures = [f.financial_exposure or Decimal("0") for f in findings_list]
            total = sum(exposures)
            max_single = max(exposures)
            double_counted += total - max_single

        overlapping_details = []
        for record_id, findings_list in overlapping.items():
            exposures = [f.financial_exposure or Decimal("0") for f in findings_list]
            total = sum(exposures)
            max_single = max(exposures)
            overlapping_details.append(
                {
                    "evidence_record_id": str(record_id),
                    "finding_count": len(findings_list),
                    "total_exposure": str(total),
                    "max_single_exposure": str(max_single),
                }
            )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_findings": len(findings),
            "source_records_with_multiple_findings": len(overlapping),
            "potential_double_counted_exposure": str(double_counted),
            "overlapping_details": overlapping_details,
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-028 — INVESTIGATION PERFORMANCE & RESOLUTION ANALYTICS
    # =========================================================================

    def get_investigation_performance(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze discrepancy investigation performance."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.investigation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access investigation analytics",
            )

        cases = list(
            self._session.scalars(
                select(InvestigationCase).where(
                    InvestigationCase.organization_id == organization_id,
                    InvestigationCase.is_deleted.is_(False),
                    InvestigationCase.opened_at >= period_start,
                    InvestigationCase.opened_at <= period_end,
                )
            )
        )

        total_cases = len(cases)
        open_cases = sum(1 for c in cases if c.status == "open")
        closed_cases = sum(1 for c in cases if c.status == "closed")
        overdue_cases = sum(
            1 for c in cases if c.due_date and c.due_date < date.today() and c.status != "closed"
        )

        resolution_times = []
        for c in cases:
            if c.closed_at and c.opened_at:
                days = (c.closed_at - c.opened_at).days
                resolution_times.append(days)

        sum(resolution_times) / len(resolution_times) if resolution_times else 0
        (sorted(resolution_times)[len(resolution_times) // 2] if resolution_times else 0)

        escalated = sum(1 for c in cases if c.escalated)
        reopened = sum(1 for c in cases if c.reopened_count and c.reopened_count > 0)

        assignee_stats = defaultdict(lambda: {"total": 0, "closed": 0, "overdue": 0})
        for c in cases:
            if c.assignee_user_id:
                assignee_stats[c.assignee_user_id]["total"] += 1
                if c.status == "closed":
                    assignee_stats[c.assignee_user_id]["closed"] += 1
                if c.due_date and c.due_date < date.today() and c.status != "closed":
                    assignee_stats[c.assignee_user_id]["overdue"] += 1

        category_stats = defaultdict(lambda: {"total": 0, "avg_resolution_days": []})
        for c in cases:
            if c.category:
                category_stats[c.category]["total"] += 1
                if c.closed_at and c.opened_at:
                    category_stats[c.category]["avg_resolution_days"].append(
                        (c.closed_at - c.opened_at).days
                    )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_cases": total_cases,
                "open_cases": open_cases,
                "closed_cases": closed_cases,
                "overdue_cases": overdue_cases,
                "avg_resolution_days": round(sum(resolution_times) / len(resolution_times), 1)
                if resolution_times
                else 0,
                "median_resolution_days": sorted(resolution_times)[len(resolution_times) // 2]
                if resolution_times
                else 0,
                "escalation_rate": escalated / total_cases if total_cases > 0 else 0,
                "reopened_rate": reopened / total_cases if total_cases > 0 else 0,
            },
            "by_category": {
                k: {
                    "total": v["total"],
                    "avg_resolution_days": sum(v["avg_resolution_days"])
                    / len(v["avg_resolution_days"])
                    if v["avg_resolution_days"]
                    else 0,
                }
                for k, v in category_stats.items()
            },
            "by_assignee": {str(k): v for k, v in assignee_stats.items()},
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_resolution_outcomes(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze investigation resolution outcomes."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.investigation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access resolution outcomes",
            )

        decisions = list(
            self._session.scalars(
                select(InvestigationDecision).where(
                    InvestigationDecision.organization_id == organization_id,
                    InvestigationDecision.is_deleted.is_(False),
                    InvestigationDecision.decided_at >= period_start,
                    InvestigationDecision.decided_at <= period_end,
                )
            )
        )

        outcomes = defaultdict(int)
        for d in decisions:
            outcomes[d.decision] += 1

        actions = list(
            self._session.scalars(
                select(CorrectiveAction).where(
                    CorrectiveAction.organization_id == organization_id,
                    CorrectiveAction.is_deleted.is_(False),
                    CorrectiveAction.created_at >= period_start,
                    CorrectiveAction.created_at <= period_end,
                )
            )
        )

        action_status = defaultdict(int)
        for a in actions:
            action_status[a.status] += 1

        resolutions = list(
            self._session.scalars(
                select(ResolutionRecord).where(
                    ResolutionRecord.organization_id == organization_id,
                    ResolutionRecord.is_deleted.is_(False),
                    ResolutionRecord.resolved_at >= period_start,
                    ResolutionRecord.resolved_at <= period_end,
                )
            )
        )

        resolution_types = defaultdict(int)
        exposure_recovered = Decimal("0")
        for r in resolutions:
            resolution_types[r.resolution_type] += 1
            if r.exposure_recovered:
                exposure_recovered += r.exposure_recovered

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "decisions": dict(outcomes),
            "corrective_actions": {
                "total": len(actions),
                "by_status": dict(action_status),
            },
            "resolutions": {
                "total": len(resolutions),
                "by_type": dict(resolution_types),
                "exposure_recovered": str(exposure_recovered),
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_investigation_duration_analytics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze investigation duration distributions."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.investigation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access investigation duration analytics",
            )

        cases = list(
            self._session.scalars(
                select(InvestigationCase).where(
                    InvestigationCase.organization_id == organization_id,
                    InvestigationCase.is_deleted.is_(False),
                    InvestigationCase.opened_at >= period_start,
                    InvestigationCase.opened_at <= period_end,
                )
            )
        )

        durations = []
        for c in cases:
            if c.closed_at and c.opened_at:
                days = (c.closed_at - c.opened_at).days
                durations.append(days)

        if not durations:
            return {"message": "No closed cases in period"}

        buckets = {"0_7": 0, "8_14": 0, "15_30": 0, "31_60": 0, "61_90": 0, "90_plus": 0}
        for d in durations:
            if d <= 7:
                buckets["0_7"] += 1
            elif d <= 14:
                buckets["8_14"] += 1
            elif d <= 30:
                buckets["15_30"] += 1
            elif d <= 60:
                buckets["31_60"] += 1
            elif d <= 90:
                buckets["61_90"] += 1
            else:
                buckets["90_plus"] += 1

        avg_duration = sum(durations) / len(durations)
        median = sorted(durations)[len(durations) // 2]

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_cases": len(durations),
            "avg_duration_days": round(avg_duration, 1),
            "median_duration_days": median,
            "max_duration_days": max(durations),
            "min_duration_days": min(durations),
            "distribution": buckets,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_pending_evidence_requests(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Track pending evidence requests in investigations."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.investigation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access evidence requests",
            )

        notes = list(
            self._session.scalars(
                select(InvestigationNote).where(
                    InvestigationNote.organization_id == organization_id,
                    InvestigationNote.is_deleted.is_(False),
                    InvestigationNote.created_at >= period_start,
                    InvestigationNote.created_at <= period_end,
                    InvestigationNote.note_type == "evidence_request",
                )
            )
        )

        pending = [n for n in notes if not n.resolved]
        resolved = [n for n in notes if n.resolved]

        by_assignee = defaultdict(lambda: {"pending": 0, "resolved": 0})
        for n in notes:
            if n.assignee_user_id:
                if n.resolved:
                    by_assignee[n.assignee_user_id]["resolved"] += 1
                else:
                    by_assignee[n.assignee_user_id]["pending"] += 1

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_requests": len(notes),
            "pending": len(pending),
            "resolved": len(resolved),
            "resolution_rate": len(resolved) / len(notes) if notes else 0,
            "by_assignee": {str(k): v for k, v in by_assignee.items()},
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-029 — BUSINESS RISK INDICATOR FRAMEWORK
    # =========================================================================

    def get_risk_indicators(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get comprehensive business risk indicators."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.risk.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access risk indicators",
            )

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

        supplier_exposure = defaultdict(Decimal)
        for f in findings:
            if f.supplier_entity_id:
                supplier_exposure[f.supplier_entity_id] += f.financial_exposure or Decimal("0")

        total_exposure = sum(supplier_exposure.values())
        top_supplier_share = (
            max(supplier_exposure.values()) / total_exposure if total_exposure > 0 else 0
        )

        finding_types = defaultdict(int)
        for f in findings:
            finding_types[f.finding_type] += 1
        recurring_types = sum(1 for count in finding_types.values() if count > 1)

        from invoicetruth.paymatch.domain.models import PaymentRecord

        failed_payments = (
            self._session.scalar(
                select(func.count(PaymentRecord.id)).where(
                    PaymentRecord.organization_id == organization_id,
                    PaymentRecord.is_deleted.is_(False),
                    PaymentRecord.status.in_(["failed", "cancelled", "rejected"]),
                    PaymentRecord.payment_date >= period_start,
                    PaymentRecord.payment_date <= period_end,
                )
            )
            or 0
        )

        from invoicetruth.deliveryproof.domain.models import FulfilmentReconciliation

        late_deliveries = (
            self._session.scalar(
                select(func.count(FulfilmentReconciliation.id)).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                    FulfilmentReconciliation.expected_delivery_date is not None,
                    FulfilmentReconciliation.updated_at is not None,
                    FulfilmentReconciliation.updated_at
                    > FulfilmentReconciliation.expected_delivery_date,
                )
            )
            or 0
        )

        from invoicetruth.paymatch.domain.models import BankTransaction

        unmatched_transactions = (
            self._session.scalar(
                select(func.count(BankTransaction.id)).where(
                    BankTransaction.organization_id == organization_id,
                    BankTransaction.is_deleted.is_(False),
                    BankTransaction.matched_obligation_id is None,
                    BankTransaction.transaction_date >= period_start,
                    BankTransaction.transaction_date <= period_end,
                )
            )
            or 0
        )

        investigation_cases = (
            self._session.scalar(
                select(func.count(InvestigationCase.id)).where(
                    InvestigationCase.organization_id == organization_id,
                    InvestigationCase.is_deleted.is_(False),
                    InvestigationCase.status == "open",
                    InvestigationCase.opened_at <= period_end,
                )
            )
            or 0
        )

        overdue_investigations = (
            self._session.scalar(
                select(func.count(InvestigationCase.id)).where(
                    InvestigationCase.organization_id == organization_id,
                    InvestigationCase.is_deleted.is_(False),
                    InvestigationCase.status == "open",
                    InvestigationCase.due_date < date.today(),
                )
            )
            or 0
        )

        supplier_exposure = defaultdict(Decimal)
        for f in findings:
            if f.supplier_entity_id:
                supplier_exposure[f.supplier_entity_id] += f.financial_exposure or Decimal("0")

        total_exposure = sum(supplier_exposure.values())
        top_supplier_share = (
            max(supplier_exposure.values()) / total_exposure if total_exposure > 0 else 0
        )

        finding_types = defaultdict(int)
        for f in findings:
            finding_types[f.finding_type] += 1
        recurring_types = sum(1 for count in finding_types.values() if count > 1)

        financial_risk = min(100, float(len(findings)) * 2)
        concentration_risk = min(100, top_supplier_share * 200)
        discrepancy_risk = min(100, len(findings) * 1.5)
        payment_risk = min(100, failed_payments * 5)
        delivery_risk = min(100, late_deliveries * 3)
        data_quality_risk = min(100, unmatched_transactions * 2)
        process_risk = min(100, investigation_cases * 2 + overdue_investigations * 3)

        overall_risk = (
            financial_risk
            + concentration_risk
            + discrepancy_risk
            + payment_risk
            + delivery_risk
            + data_quality_risk
            + process_risk
        ) / 7

        risk_level = "low"
        if overall_risk >= 70:
            risk_level = "critical"
        elif overall_risk >= 50:
            risk_level = "high"
        elif overall_risk >= 30:
            risk_level = "medium"

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "overall_risk_score": round(overall_risk, 1),
            "risk_level": risk_level,
            "indicators": {
                "financial_exposure": {
                    "score": round(financial_risk, 1),
                    "total_findings": len(findings),
                    "total_exposure": str(
                        sum(f.financial_exposure or Decimal("0") for f in findings)
                    ),
                },
                "supplier_concentration": {
                    "score": round(concentration_risk, 1),
                    "top_supplier_share_pct": round(top_supplier_share * 100, 1),
                },
                "discrepancy_recurrence": {
                    "score": round(discrepancy_risk, 1),
                    "recurring_types": recurring_types,
                },
                "payment_exceptions": {
                    "score": round(payment_risk, 1),
                    "failed_payments": failed_payments,
                },
                "delivery_reliability": {
                    "score": round(delivery_risk, 1),
                    "late_deliveries": late_deliveries,
                },
                "data_quality": {
                    "score": round(data_quality_risk, 1),
                    "unmatched_transactions": unmatched_transactions,
                },
                "process_bottlenecks": {
                    "score": round(process_risk, 1),
                    "open_investigations": investigation_cases,
                    "overdue_investigations": overdue_investigations,
                },
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_risk_indicator_definitions(
        self,
        organization_id: UUID,
        user_id: UUID,
    ) -> dict[str, Any]:
        """Get definitions and metadata for all risk indicators."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.risk.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access risk indicator definitions",
            )

        return {
            "indicators": [
                {
                    "id": "financial_exposure",
                    "name": "Financial Exposure Risk",
                    "description": "Risk from confirmed and potential financial discrepancies",
                    "calculation_method": (
                        "Count of discrepancy findings weighted by severity and exposure amount"
                    ),
                    "data_sources": ["discrepancy_findings"],
                    "observation_period": "rolling_30_days",
                    "thresholds": {"low": 0, "medium": 20, "high": 50, "critical": 70},
                },
                {
                    "id": "supplier_concentration",
                    "name": "Supplier Concentration Risk",
                    "description": "Risk from over-reliance on single suppliers",
                    "calculation_method": "Top supplier share of total discrepancy exposure",
                    "data_sources": ["discrepancy_findings", "purchase_orders"],
                    "observation_period": "rolling_90_days",
                    "thresholds": {"low": 0, "medium": 30, "high": 60, "critical": 80},
                },
                {
                    "id": "discrepancy_recurrence",
                    "name": "Discrepancy Recurrence Risk",
                    "description": "Risk from recurring discrepancy patterns",
                    "calculation_method": "Count of discrepancy types occurring more than once",
                    "data_sources": ["discrepancy_findings"],
                    "observation_period": "rolling_90_days",
                    "thresholds": {"low": 0, "medium": 5, "high": 10, "critical": 20},
                },
                {
                    "id": "payment_exceptions",
                    "name": "Payment Exception Risk",
                    "description": "Risk from failed or delayed payments",
                    "calculation_method": "Count of failed/cancelled/rejected payments",
                    "data_sources": ["payment_records"],
                    "observation_period": "rolling_30_days",
                    "thresholds": {"low": 0, "medium": 5, "high": 15, "critical": 30},
                },
                {
                    "id": "delivery_reliability",
                    "name": "Delivery Reliability Risk",
                    "description": "Risk from late or incomplete deliveries",
                    "calculation_method": "Count of late deliveries vs expected dates",
                    "data_sources": ["fulfilment_reconciliations"],
                    "observation_period": "rolling_30_days",
                    "thresholds": {"low": 0, "medium": 10, "high": 25, "critical": 50},
                },
                {
                    "id": "data_quality",
                    "name": "Data Quality Risk",
                    "description": "Risk from poor data quality in reconciliation",
                    "calculation_method": "Count of unmatched bank transactions",
                    "data_sources": ["bank_transactions", "reconciliation_sessions"],
                    "observation_period": "rolling_30_days",
                    "thresholds": {"low": 0, "medium": 20, "high": 50, "critical": 100},
                },
                {
                    "id": "process_bottlenecks",
                    "name": "Process Bottleneck Risk",
                    "description": "Risk from operational bottlenecks and overdue investigations",
                    "calculation_method": "Open + overdue investigation cases",
                    "data_sources": ["investigation_cases"],
                    "observation_period": "rolling_30_days",
                    "thresholds": {"low": 0, "medium": 10, "high": 25, "critical": 50},
                },
            ],
        }
