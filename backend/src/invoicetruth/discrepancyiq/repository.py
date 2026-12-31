"""DiscrepancyIQ database repositories.

P12-004 through P12-012 — Repository layer for DiscrepancyIQ.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.orm import Session

from invoicetruth.discrepancyiq.domain.models import (
    AnomalyScore,
    CorrectiveAction,
    DetectionResult,
    DetectionRule,
    DetectionRuleVersionHistory,
    DetectionRun,
    DiscrepancyAuditEvent,
    DiscrepancyCategory,
    DiscrepancyFinding,
    DiscrepancyType,
    EvidenceReference,
    FalsePositiveRecord,
    InvestigationCase,
    InvestigationDecision,
    InvestigationNote,
    InvestigationTask,
    ResolutionRecord,
    RiskAssessment,
)


class DiscrepancyCategoryRepository:
    """Repository for discrepancy categories."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, category: DiscrepancyCategory) -> DiscrepancyCategory:
        self._session.add(category)
        self._session.flush()
        return category

    def get_by_id(self, organization_id: UUID, category_id: UUID) -> DiscrepancyCategory | None:
        return self._session.scalar(
            select(DiscrepancyCategory).where(
                DiscrepancyCategory.id == category_id,
                DiscrepancyCategory.organization_id == organization_id,
            )
        )

    def get_by_code(self, organization_id: UUID, code: str) -> DiscrepancyCategory | None:
        return self._session.scalar(
            select(DiscrepancyCategory).where(
                DiscrepancyCategory.organization_id == organization_id,
                DiscrepancyCategory.code == code,
            )
        )

    def list_categories(
        self,
        organization_id: UUID,
        is_active: bool | None = None,
        parent_category_id: UUID | None = None,
    ) -> list[DiscrepancyCategory]:
        stmt = select(DiscrepancyCategory).where(
            DiscrepancyCategory.organization_id == organization_id,
        )
        if is_active is not None:
            stmt = stmt.where(DiscrepancyCategory.is_active == is_active)
        if parent_category_id is not None:
            stmt = stmt.where(DiscrepancyCategory.parent_category_id == parent_category_id)
        stmt = stmt.order_by(DiscrepancyCategory.sort_order, DiscrepancyCategory.code)
        return list(self._session.scalars(stmt))

    def update(self, category: DiscrepancyCategory) -> DiscrepancyCategory:
        self._session.flush()
        return category

    def soft_delete(self, category: DiscrepancyCategory) -> None:
        category.is_active = False
        self._session.flush()


class DiscrepancyTypeRepository:
    """Repository for discrepancy types."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, dtype: DiscrepancyType) -> DiscrepancyType:
        self._session.add(dtype)
        self._session.flush()
        return dtype

    def get_by_id(self, organization_id: UUID, type_id: UUID) -> DiscrepancyType | None:
        return self._session.scalar(
            select(DiscrepancyType).where(
                DiscrepancyType.id == type_id,
                DiscrepancyType.organization_id == organization_id,
            )
        )

    def get_by_code(self, organization_id: UUID, code: str) -> DiscrepancyType | None:
        return self._session.scalar(
            select(DiscrepancyType).where(
                DiscrepancyType.organization_id == organization_id,
                DiscrepancyType.code == code,
            )
        )

    def list_types(
        self,
        organization_id: UUID,
        category_id: UUID | None = None,
        is_active: bool | None = None,
    ) -> list[DiscrepancyType]:
        stmt = select(DiscrepancyType).where(
            DiscrepancyType.organization_id == organization_id,
        )
        if category_id:
            stmt = stmt.where(DiscrepancyType.category_id == category_id)
        if is_active is not None:
            stmt = stmt.where(DiscrepancyType.is_active == is_active)
        stmt = stmt.order_by(DiscrepancyType.sort_order, DiscrepancyType.code)
        return list(self._session.scalars(stmt))

    def update(self, dtype: DiscrepancyType) -> DiscrepancyType:
        self._session.flush()
        return dtype


class DetectionRuleRepository:
    """Repository for detection rules."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, rule: DetectionRule) -> DetectionRule:
        self._session.add(rule)
        self._session.flush()
        return rule

    def get_by_id(self, organization_id: UUID, rule_id: UUID) -> DetectionRule | None:
        return self._session.scalar(
            select(DetectionRule).where(
                DetectionRule.id == rule_id,
                DetectionRule.organization_id == organization_id,
            )
        )

    def get_by_code_and_version(
        self, organization_id: UUID, code: str, version: int
    ) -> DetectionRule | None:
        return self._session.scalar(
            select(DetectionRule).where(
                DetectionRule.organization_id == organization_id,
                DetectionRule.code == code,
                DetectionRule.version == version,
            )
        )

    def get_latest_version(self, organization_id: UUID, code: str) -> DetectionRule | None:
        return self._session.scalar(
            select(DetectionRule)
            .where(
                DetectionRule.organization_id == organization_id,
                DetectionRule.code == code,
                DetectionRule.is_active.is_(True),
            )
            .order_by(desc(DetectionRule.version))
        )

    def list_rules(
        self,
        organization_id: UUID,
        discrepancy_type_id: UUID | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[DetectionRule], int]:
        stmt = select(DetectionRule).where(
            DetectionRule.organization_id == organization_id,
        )
        if discrepancy_type_id:
            stmt = stmt.where(DetectionRule.discrepancy_type_id == discrepancy_type_id)
        if is_active is not None:
            stmt = stmt.where(DetectionRule.is_active == is_active)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(DetectionRule.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def update(self, rule: DetectionRule) -> DetectionRule:
        self._session.flush()
        return rule

    def add_version_history(
        self, history: DetectionRuleVersionHistory
    ) -> DetectionRuleVersionHistory:
        self._session.add(history)
        self._session.flush()
        return history

    def update_next_run(self, rule_id: UUID, next_run: datetime | None) -> None:
        rule = self._session.get(DetectionRule, rule_id)
        if rule:
            rule.next_run_at = next_run
            self._session.flush()

    def update_last_run(self, rule_id: UUID, last_run: datetime) -> None:
        rule = self._session.get(DetectionRule, rule_id)
        if rule:
            rule.last_run_at = last_run
            self._session.flush()


class DetectionRunRepository:
    """Repository for detection runs."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, run: DetectionRun) -> DetectionRun:
        self._session.add(run)
        self._session.flush()
        return run

    def get_by_id(self, organization_id: UUID, run_id: UUID) -> DetectionRun | None:
        return self._session.scalar(
            select(DetectionRun).where(
                DetectionRun.id == run_id,
                DetectionRun.organization_id == organization_id,
            )
        )

    def update(self, run: DetectionRun) -> DetectionRun:
        self._session.flush()
        return run

    def list_runs(
        self,
        organization_id: UUID,
        status: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[DetectionRun], int]:
        stmt = select(DetectionRun).where(
            DetectionRun.organization_id == organization_id,
        )
        if status:
            stmt = stmt.where(DetectionRun.status == status)
        if start_date:
            stmt = stmt.where(DetectionRun.started_at >= start_date)
        if end_date:
            stmt = stmt.where(DetectionRun.started_at <= end_date)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(DetectionRun.started_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total


class DetectionResultRepository:
    """Repository for detection results."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, result: DetectionResult) -> DetectionResult:
        self._session.add(result)
        self._session.flush()
        return result

    def create_bulk(self, results: list[DetectionResult]) -> list[DetectionResult]:
        self._session.add_all(results)
        self._session.flush()
        return results

    def get_by_id(self, organization_id: UUID, result_id: UUID) -> DetectionResult | None:
        return self._session.scalar(
            select(DetectionResult).where(
                DetectionResult.id == result_id,
                DetectionResult.organization_id == organization_id,
            )
        )

    def get_by_run(
        self,
        organization_id: UUID,
        run_id: UUID,
        is_discrepancy: bool | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[DetectionResult], int]:
        stmt = select(DetectionResult).where(
            DetectionResult.detection_run_id == run_id,
            DetectionResult.organization_id == organization_id,
        )
        if is_discrepancy is not None:
            stmt = stmt.where(DetectionResult.is_discrepancy == is_discrepancy)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(DetectionResult.evaluated_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def get_by_source_entity(
        self,
        organization_id: UUID,
        source_entity_type: str,
        source_entity_id: UUID,
    ) -> list[DetectionResult]:
        return list(
            self._session.scalars(
                select(DetectionResult)
                .where(
                    DetectionResult.organization_id == organization_id,
                    DetectionResult.source_entity_type == source_entity_type,
                    DetectionResult.source_entity_id == source_entity_id,
                )
                .order_by(desc(DetectionResult.evaluated_at))
            )
        )

    def update(self, result: DetectionResult) -> DetectionResult:
        self._session.flush()
        return result


class DiscrepancyFindingRepository:
    """Repository for discrepancy findings."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, finding: DiscrepancyFinding) -> DiscrepancyFinding:
        self._session.add(finding)
        self._session.flush()
        return finding

    def get_by_id(self, organization_id: UUID, finding_id: UUID) -> DiscrepancyFinding | None:
        return self._session.scalar(
            select(DiscrepancyFinding).where(
                DiscrepancyFinding.id == finding_id,
                DiscrepancyFinding.organization_id == organization_id,
                DiscrepancyFinding.is_deleted.is_(False),
            )
        )

    def get_by_number(
        self, organization_id: UUID, finding_number_normalized: str
    ) -> DiscrepancyFinding | None:
        return self._session.scalar(
            select(DiscrepancyFinding).where(
                DiscrepancyFinding.organization_id == organization_id,
                DiscrepancyFinding.finding_number_normalized == finding_number_normalized,
                DiscrepancyFinding.is_deleted.is_(False),
            )
        )

    def list_findings(
        self,
        organization_id: UUID,
        discrepancy_type_id: UUID | None = None,
        discrepancy_category_id: UUID | None = None,
        severity: str | None = None,
        status: str | None = None,
        assigned_to_user_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        supplier_entity_id: UUID | None = None,
        customer_entity_id: UUID | None = None,
        financial_account_id: UUID | None = None,
        min_impact_amount: Decimal | None = None,
        max_impact_amount: Decimal | None = None,
        detection_method: str | None = None,
        has_ai_explanation: bool | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[DiscrepancyFinding], int]:
        stmt = select(DiscrepancyFinding).where(
            DiscrepancyFinding.organization_id == organization_id,
            DiscrepancyFinding.is_deleted.is_(False),
        )

        if discrepancy_type_id:
            stmt = stmt.where(DiscrepancyFinding.discrepancy_type_id == discrepancy_type_id)
        if discrepancy_category_id:
            stmt = stmt.where(DiscrepancyFinding.discrepancy_category_id == discrepancy_category_id)
        if severity:
            stmt = stmt.where(DiscrepancyFinding.severity == severity)
        if status:
            stmt = stmt.where(DiscrepancyFinding.status == status)
        if assigned_to_user_id:
            stmt = stmt.where(DiscrepancyFinding.assigned_to_user_id == assigned_to_user_id)
        if start_date:
            stmt = stmt.where(DiscrepancyFinding.detected_at >= start_date)
        if end_date:
            stmt = stmt.where(DiscrepancyFinding.detected_at <= end_date)
        if supplier_entity_id:
            stmt = stmt.where(
                or_(
                    and_(
                        DiscrepancyFinding.primary_entity_type == "supplier",
                        DiscrepancyFinding.primary_entity_id == supplier_entity_id,
                    ),
                    and_(
                        DiscrepancyFinding.related_entity_type == "supplier",
                        DiscrepancyFinding.related_entity_id == supplier_entity_id,
                    ),
                )
            )
        if customer_entity_id:
            stmt = stmt.where(
                or_(
                    and_(
                        DiscrepancyFinding.primary_entity_type == "customer",
                        DiscrepancyFinding.primary_entity_id == customer_entity_id,
                    ),
                    and_(
                        DiscrepancyFinding.related_entity_type == "customer",
                        DiscrepancyFinding.related_entity_id == customer_entity_id,
                    ),
                )
            )
        if financial_account_id:
            # Would need to join with payment records
            pass
        if min_impact_amount is not None:
            stmt = stmt.where(DiscrepancyFinding.impact_amount >= min_impact_amount)
        if max_impact_amount is not None:
            stmt = stmt.where(DiscrepancyFinding.impact_amount <= max_impact_amount)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(DiscrepancyFinding.detected_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def update(self, finding: DiscrepancyFinding) -> DiscrepancyFinding:
        self._session.flush()
        return finding

    def soft_delete(self, finding: DiscrepancyFinding) -> None:
        finding.is_deleted = True
        finding.deleted_at = datetime.now(finding.created_at.tzinfo)
        self._session.flush()

    def get_stats(
        self,
        organization_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> dict:
        """Get dashboard statistics."""
        base_stmt = select(DiscrepancyFinding).where(
            DiscrepancyFinding.organization_id == organization_id,
            DiscrepancyFinding.is_deleted.is_(False),
        )
        if start_date:
            base_stmt = base_stmt.where(DiscrepancyFinding.detected_at >= start_date)
        if end_date:
            base_stmt = base_stmt.where(DiscrepancyFinding.detected_at <= end_date)

        total = self._session.scalar(select(func.count()).select_from(base_stmt.subquery())) or 0

        critical = (
            self._session.scalar(
                select(func.count()).select_from(
                    base_stmt.where(DiscrepancyFinding.severity == "critical").subquery()
                )
            )
            or 0
        )

        high = (
            self._session.scalar(
                select(func.count()).select_from(
                    base_stmt.where(DiscrepancyFinding.severity == "high").subquery()
                )
            )
            or 0
        )

        pending_review = (
            self._session.scalar(
                select(func.count()).select_from(
                    base_stmt.where(DiscrepancyFinding.status == "pending_review").subquery()
                )
            )
            or 0
        )

        confirmed = (
            self._session.scalar(
                select(func.count()).select_from(
                    base_stmt.where(DiscrepancyFinding.status == "confirmed").subquery()
                )
            )
            or 0
        )

        # Financial impact (avoid cartesian product with subquery)
        impact_filters = [
            DiscrepancyFinding.organization_id == organization_id,
            DiscrepancyFinding.is_deleted.is_(False),
            DiscrepancyFinding.status == "confirmed",
        ]
        exposure_filters = [
            DiscrepancyFinding.organization_id == organization_id,
            DiscrepancyFinding.is_deleted.is_(False),
            DiscrepancyFinding.potential_exposure_amount.isnot(None),
        ]
        if start_date:
            impact_filters.append(DiscrepancyFinding.detected_at >= start_date)
            exposure_filters.append(DiscrepancyFinding.detected_at >= start_date)
        if end_date:
            impact_filters.append(DiscrepancyFinding.detected_at <= end_date)
            exposure_filters.append(DiscrepancyFinding.detected_at <= end_date)

        impact_sum = self._session.scalar(
            select(func.sum(DiscrepancyFinding.impact_amount)).where(*impact_filters)
        ) or Decimal("0")

        exposure_sum = self._session.scalar(
            select(func.sum(DiscrepancyFinding.potential_exposure_amount)).where(*exposure_filters)
        ) or Decimal("0")

        # By category
        category_counts = dict(
            self._session.execute(
                select(DiscrepancyFinding.discrepancy_category_id, func.count())
                .where(
                    DiscrepancyFinding.organization_id == organization_id,
                    DiscrepancyFinding.is_deleted.is_(False),
                )
                .group_by(DiscrepancyFinding.discrepancy_category_id)
            ).all()
        )

        # By severity
        severity_counts = dict(
            self._session.execute(
                select(DiscrepancyFinding.severity, func.count())
                .where(
                    DiscrepancyFinding.organization_id == organization_id,
                    DiscrepancyFinding.is_deleted.is_(False),
                )
                .group_by(DiscrepancyFinding.severity)
            ).all()
        )

        # By status
        status_counts = dict(
            self._session.execute(
                select(DiscrepancyFinding.status, func.count())
                .where(
                    DiscrepancyFinding.organization_id == organization_id,
                    DiscrepancyFinding.is_deleted.is_(False),
                )
                .group_by(DiscrepancyFinding.status)
            ).all()
        )

        return {
            "total_open_findings": total,
            "critical_findings": critical,
            "high_severity_findings": high,
            "pending_review": pending_review,
            "confirmed_findings": confirmed,
            "total_confirmed_impact": impact_sum,
            "total_potential_exposure": exposure_sum,
            "findings_by_category": category_counts,
            "findings_by_severity": severity_counts,
            "findings_by_status": status_counts,
        }


class EvidenceReferenceRepository:
    """Repository for evidence references."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, evidence: EvidenceReference) -> EvidenceReference:
        self._session.add(evidence)
        self._session.flush()
        return evidence

    def get_by_finding(self, organization_id: UUID, finding_id: UUID) -> list[EvidenceReference]:
        return list(
            self._session.scalars(
                select(EvidenceReference)
                .where(
                    EvidenceReference.finding_id == finding_id,
                    EvidenceReference.organization_id == organization_id,
                )
                .order_by(EvidenceReference.added_at)
            )
        )

    def update(self, evidence: EvidenceReference) -> EvidenceReference:
        self._session.flush()
        return evidence


class InvestigationCaseRepository:
    """Repository for investigation cases."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, case: InvestigationCase) -> InvestigationCase:
        self._session.add(case)
        self._session.flush()
        return case

    def get_by_id(self, organization_id: UUID, case_id: UUID) -> InvestigationCase | None:
        return self._session.scalar(
            select(InvestigationCase).where(
                InvestigationCase.id == case_id,
                InvestigationCase.organization_id == organization_id,
                InvestigationCase.is_deleted.is_(False),
            )
        )

    def get_by_number(
        self, organization_id: UUID, case_number_normalized: str
    ) -> InvestigationCase | None:
        return self._session.scalar(
            select(InvestigationCase).where(
                InvestigationCase.organization_id == organization_id,
                InvestigationCase.case_number_normalized == case_number_normalized,
                InvestigationCase.is_deleted.is_(False),
            )
        )

    def list_cases(
        self,
        organization_id: UUID,
        status: str | None = None,
        priority: str | None = None,
        case_type: str | None = None,
        assigned_to_user_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[InvestigationCase], int]:
        stmt = select(InvestigationCase).where(
            InvestigationCase.organization_id == organization_id,
            InvestigationCase.is_deleted.is_(False),
        )
        if status:
            stmt = stmt.where(InvestigationCase.status == status)
        if priority:
            stmt = stmt.where(InvestigationCase.priority == priority)
        if case_type:
            stmt = stmt.where(InvestigationCase.case_type == case_type)
        if assigned_to_user_id:
            stmt = stmt.where(InvestigationCase.assigned_to_user_id == assigned_to_user_id)
        if start_date:
            stmt = stmt.where(InvestigationCase.opened_at >= start_date)
        if end_date:
            stmt = stmt.where(InvestigationCase.opened_at <= end_date)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(InvestigationCase.opened_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def update(self, case: InvestigationCase) -> InvestigationCase:
        self._session.flush()
        return case

    def soft_delete(self, case: InvestigationCase) -> None:
        case.is_deleted = True
        case.deleted_at = datetime.now(case.created_at.tzinfo)
        self._session.flush()

    def add_finding(self, case: InvestigationCase, finding_id: UUID) -> InvestigationCase:
        if str(finding_id) not in case.finding_ids:
            case.finding_ids = list(case.finding_ids) + [str(finding_id)]
            self._session.flush()
        return case

    def remove_finding(self, case: InvestigationCase, finding_id: UUID) -> InvestigationCase:
        case.finding_ids = [fid for fid in case.finding_ids if fid != str(finding_id)]
        self._session.flush()
        return case


class InvestigationTaskRepository:
    """Repository for investigation tasks."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, task: InvestigationTask) -> InvestigationTask:
        self._session.add(task)
        self._session.flush()
        return task

    def get_by_id(self, organization_id: UUID, task_id: UUID) -> InvestigationTask | None:
        return self._session.scalar(
            select(InvestigationTask).where(
                InvestigationTask.id == task_id,
                InvestigationTask.organization_id == organization_id,
            )
        )

    def list_tasks(
        self,
        organization_id: UUID,
        case_id: UUID | None = None,
        status: str | None = None,
        assigned_to_user_id: UUID | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[InvestigationTask], int]:
        stmt = select(InvestigationTask).where(
            InvestigationTask.organization_id == organization_id,
        )
        if case_id:
            stmt = stmt.where(InvestigationTask.case_id == case_id)
        if status:
            stmt = stmt.where(InvestigationTask.status == status)
        if assigned_to_user_id:
            stmt = stmt.where(InvestigationTask.assigned_to_user_id == assigned_to_user_id)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(InvestigationTask.priority.desc(), InvestigationTask.created_at)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def update(self, task: InvestigationTask) -> InvestigationTask:
        self._session.flush()
        return task


class InvestigationNoteRepository:
    """Repository for investigation notes."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, note: InvestigationNote) -> InvestigationNote:
        self._session.add(note)
        self._session.flush()
        return note

    def get_by_case(
        self,
        organization_id: UUID,
        case_id: UUID,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[InvestigationNote], int]:
        stmt = select(InvestigationNote).where(
            InvestigationNote.organization_id == organization_id,
            InvestigationNote.case_id == case_id,
        )

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(InvestigationNote.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def get_by_task(
        self,
        organization_id: UUID,
        task_id: UUID,
    ) -> list[InvestigationNote]:
        return list(
            self._session.scalars(
                select(InvestigationNote)
                .where(
                    InvestigationNote.organization_id == organization_id,
                    InvestigationNote.task_id == task_id,
                )
                .order_by(desc(InvestigationNote.created_at))
            )
        )

    def get_by_finding(
        self,
        organization_id: UUID,
        finding_id: UUID,
    ) -> list[InvestigationNote]:
        return list(
            self._session.scalars(
                select(InvestigationNote)
                .where(
                    InvestigationNote.organization_id == organization_id,
                    InvestigationNote.finding_id == finding_id,
                )
                .order_by(desc(InvestigationNote.created_at))
            )
        )


class InvestigationDecisionRepository:
    """Repository for investigation decisions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, decision: InvestigationDecision) -> InvestigationDecision:
        self._session.add(decision)
        self._session.flush()
        return decision

    def get_by_case(
        self,
        organization_id: UUID,
        case_id: UUID,
    ) -> list[InvestigationDecision]:
        return list(
            self._session.scalars(
                select(InvestigationDecision)
                .where(
                    InvestigationDecision.organization_id == organization_id,
                    InvestigationDecision.case_id == case_id,
                )
                .order_by(desc(InvestigationDecision.decided_at))
            )
        )

    def get_by_finding(
        self,
        organization_id: UUID,
        finding_id: UUID,
    ) -> list[InvestigationDecision]:
        return list(
            self._session.scalars(
                select(InvestigationDecision)
                .where(
                    InvestigationDecision.organization_id == organization_id,
                    InvestigationDecision.finding_id == finding_id,
                )
                .order_by(desc(InvestigationDecision.decided_at))
            )
        )


class CorrectiveActionRepository:
    """Repository for corrective actions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, action: CorrectiveAction) -> CorrectiveAction:
        self._session.add(action)
        self._session.flush()
        return action

    def get_by_id(self, organization_id: UUID, action_id: UUID) -> CorrectiveAction | None:
        return self._session.scalar(
            select(CorrectiveAction).where(
                CorrectiveAction.id == action_id,
                CorrectiveAction.organization_id == organization_id,
            )
        )

    def list_actions(
        self,
        organization_id: UUID,
        case_id: UUID | None = None,
        finding_id: UUID | None = None,
        status: str | None = None,
        assigned_to_user_id: UUID | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[CorrectiveAction], int]:
        stmt = select(CorrectiveAction).where(
            CorrectiveAction.organization_id == organization_id,
        )
        if case_id:
            stmt = stmt.where(CorrectiveAction.case_id == case_id)
        if finding_id:
            stmt = stmt.where(CorrectiveAction.finding_id == finding_id)
        if status:
            stmt = stmt.where(CorrectiveAction.status == status)
        if assigned_to_user_id:
            stmt = stmt.where(CorrectiveAction.assigned_to_user_id == assigned_to_user_id)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(CorrectiveAction.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def update(self, action: CorrectiveAction) -> CorrectiveAction:
        self._session.flush()
        return action


class ResolutionRecordRepository:
    """Repository for resolution records."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, resolution: ResolutionRecord) -> ResolutionRecord:
        self._session.add(resolution)
        self._session.flush()
        return resolution

    def get_by_finding(self, organization_id: UUID, finding_id: UUID) -> ResolutionRecord | None:
        return self._session.scalar(
            select(ResolutionRecord).where(
                ResolutionRecord.organization_id == organization_id,
                ResolutionRecord.finding_id == finding_id,
            )
        )

    def get_by_case(self, organization_id: UUID, case_id: UUID) -> ResolutionRecord | None:
        return self._session.scalar(
            select(ResolutionRecord).where(
                ResolutionRecord.organization_id == organization_id,
                ResolutionRecord.case_id == case_id,
            )
        )


class RiskAssessmentRepository:
    """Repository for risk assessments."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, assessment: RiskAssessment) -> RiskAssessment:
        self._session.add(assessment)
        self._session.flush()
        return assessment

    def get_by_finding(self, organization_id: UUID, finding_id: UUID) -> RiskAssessment | None:
        return self._session.scalar(
            select(RiskAssessment).where(
                RiskAssessment.organization_id == organization_id,
                RiskAssessment.finding_id == finding_id,
            )
        )

    def get_by_case(self, organization_id: UUID, case_id: UUID) -> RiskAssessment | None:
        return self._session.scalar(
            select(RiskAssessment).where(
                RiskAssessment.organization_id == organization_id,
                RiskAssessment.case_id == case_id,
            )
        )

    def update(self, assessment: RiskAssessment) -> RiskAssessment:
        self._session.flush()
        return assessment


class AnomalyScoreRepository:
    """Repository for anomaly scores."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, score: AnomalyScore) -> AnomalyScore:
        self._session.add(score)
        self._session.flush()
        return score

    def create_bulk(self, scores: list[AnomalyScore]) -> list[AnomalyScore]:
        self._session.add_all(scores)
        self._session.flush()
        return scores

    def get_by_entity(
        self,
        organization_id: UUID,
        entity_type: str,
        entity_id: UUID,
    ) -> list[AnomalyScore]:
        return list(
            self._session.scalars(
                select(AnomalyScore)
                .where(
                    AnomalyScore.organization_id == organization_id,
                    AnomalyScore.entity_type == entity_type,
                    AnomalyScore.entity_id == entity_id,
                )
                .order_by(desc(AnomalyScore.calculated_at))
            )
        )

    def get_by_run(
        self,
        organization_id: UUID,
        run_id: UUID,
    ) -> list[AnomalyScore]:
        return list(
            self._session.scalars(
                select(AnomalyScore)
                .where(
                    AnomalyScore.organization_id == organization_id,
                    AnomalyScore.detection_run_id == run_id,
                )
                .order_by(desc(AnomalyScore.score))
            )
        )


class FalsePositiveRecordRepository:
    """Repository for false positive records."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, record: FalsePositiveRecord) -> FalsePositiveRecord:
        self._session.add(record)
        self._session.flush()
        return record

    def get_by_rule(
        self,
        organization_id: UUID,
        rule_id: UUID,
        limit: int = 100,
    ) -> list[FalsePositiveRecord]:
        return list(
            self._session.scalars(
                select(FalsePositiveRecord)
                .where(
                    FalsePositiveRecord.organization_id == organization_id,
                    FalsePositiveRecord.detection_rule_id == rule_id,
                )
                .order_by(desc(FalsePositiveRecord.decided_at))
                .limit(limit)
            )
        )

    def get_false_positive_rate(
        self,
        organization_id: UUID,
        rule_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> Decimal:
        """Calculate false positive rate for a rule."""
        stmt = (
            select(
                func.count(FalsePositiveRecord.id).label("fp_count"),
                func.count(DetectionResult.id).label("total_count"),
            )
            .select_from(
                DetectionResult.__table__.outerjoin(
                    FalsePositiveRecord,
                    DetectionResult.id == FalsePositiveRecord.detection_result_id,
                )
            )
            .where(
                DetectionResult.organization_id == organization_id,
                DetectionResult.detection_rule_id == rule_id,
            )
        )

        if start_date:
            stmt = stmt.where(DetectionResult.evaluated_at >= start_date)
        if end_date:
            stmt = stmt.where(DetectionResult.evaluated_at <= end_date)

        result = self._session.execute(stmt).first()
        if result and result.total_count > 0:
            return Decimal(result.fp_count) / Decimal(result.total_count)
        return Decimal("0")


class DiscrepancyAuditEventRepository:
    """Repository for audit events."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, event: DiscrepancyAuditEvent) -> DiscrepancyAuditEvent:
        self._session.add(event)
        self._session.flush()
        return event

    def get_by_entity(
        self,
        organization_id: UUID,
        entity_type: str,
        entity_id: UUID,
    ) -> list[DiscrepancyAuditEvent]:
        return list(
            self._session.scalars(
                select(DiscrepancyAuditEvent)
                .where(
                    DiscrepancyAuditEvent.organization_id == organization_id,
                    DiscrepancyAuditEvent.entity_type == entity_type,
                    DiscrepancyAuditEvent.entity_id == entity_id,
                )
                .order_by(desc(DiscrepancyAuditEvent.occurred_at))
            )
        )

    def get_by_correlation_id(
        self,
        organization_id: UUID,
        correlation_id: str,
    ) -> list[DiscrepancyAuditEvent]:
        return list(
            self._session.scalars(
                select(DiscrepancyAuditEvent)
                .where(
                    DiscrepancyAuditEvent.organization_id == organization_id,
                    DiscrepancyAuditEvent.correlation_id == correlation_id,
                )
                .order_by(DiscrepancyAuditEvent.occurred_at)
            )
        )
