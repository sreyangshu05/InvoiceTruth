"""EvidenceVault Governance service."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.evidencevault.domain.models import (
    AuditEvent,
    EvidenceRecord,
    LegalHold,
    RetentionPolicy,
)
from invoicetruth.evidencevault.engine.retention import RetentionEngine
from invoicetruth.evidencevault.repository.governance import (
    LegalHoldRepository,
    RetentionPolicyRepository,
)


class GovernanceService:
    """Service for retention policies and legal holds."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._retention_repo = RetentionPolicyRepository(session)
        self._legal_hold_repo = LegalHoldRepository(session)
        self._retention_engine = RetentionEngine(session)
        self._auth = AuthorizationService(session)

    def _record_audit(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        action: str,
        resource_type: str,
        resource_id: UUID,
        new_values: dict[str, Any] | None = None,
        reason_code: str | None = None,
    ) -> None:
        self._session.add(
            AuditEvent(
                organization_id=organization_id,
                actor_user_id=user_id,
                actor_type="human_user",
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                outcome="success",
                source_module="evidencevault",
                new_values=new_values,
                reason_code=reason_code,
            )
        )
        self._session.flush()

    # --- Retention Policies ---

    def create_retention_policy(
        self,
        organization_id: UUID,
        user_id: UUID,
        evidence_category: str,
        retention_days: int,
        description: str | None = None,
        legal_hold_exempt: bool = False,
        applies_to_all_sources: bool = True,
        source_modules: list[str] | None = None,
    ) -> RetentionPolicy:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="retention.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot manage retention policies",
            )

        try:
            policy = self._retention_engine.create_retention_policy(
                organization_id=organization_id,
                evidence_category=evidence_category,
                retention_days=retention_days,
                created_by_user_id=user_id,
                description=description,
                legal_hold_exempt=legal_hold_exempt,
                applies_to_all_sources=applies_to_all_sources,
                source_modules=source_modules,
            )
            self._record_audit(
                organization_id=organization_id,
                user_id=user_id,
                action="retention_policy_created",
                resource_type="retention_policy",
                resource_id=policy.id,
                new_values={
                    "evidence_category": evidence_category,
                    "retention_days": retention_days,
                    "version_number": policy.version_number,
                },
            )
            return policy
        except ValueError as exc:
            raise AppError(
                status=422,
                code="invalid_retention_policy",
                title="Invalid retention policy",
                detail=str(exc),
            ) from exc

    def get_policy(self, organization_id: UUID, policy_id: UUID, user_id: UUID) -> RetentionPolicy:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="retention.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read retention policies",
            )

        policy = self._retention_repo.get_by_id(organization_id, policy_id)
        if not policy:
            raise AppError(
                status=404,
                code="policy_not_found",
                title="Policy not found",
                detail="Retention policy not found",
            )
        return policy

    def get_active_policy(
        self, organization_id: UUID, evidence_category: str, user_id: UUID
    ) -> RetentionPolicy | None:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="retention.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read retention policies",
            )

        return self._retention_engine.get_active_policy(organization_id, evidence_category)

    def list_policies(
        self,
        organization_id: UUID,
        user_id: UUID,
        evidence_category: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[RetentionPolicy]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="retention.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read retention policies",
            )

        return self._retention_engine.list_policies(
            organization_id, evidence_category, is_active, limit, offset
        )

    def update_policy(
        self,
        organization_id: UUID,
        policy_id: UUID,
        user_id: UUID,
        retention_days: int | None = None,
        legal_hold_exempt: bool | None = None,
        description: str | None = None,
    ) -> RetentionPolicy:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,  # Need to get from policy
            capability="retention.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update retention policies",
            )

        policy = self._retention_repo.get_by_id(organization_id, policy_id)
        if not policy:
            raise AppError(
                status=404,
                code="policy_not_found",
                title="Policy not found",
                detail="Retention policy not found",
            )

        # Check permissions with correct org
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=policy.organization_id,
            capability="retention.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update retention policies",
            )

        try:
            updated = self._retention_engine.create_new_version(
                policy,
                retention_days=retention_days,
                legal_hold_exempt=legal_hold_exempt,
                description=description,
                created_by_user_id=user_id,
            )
        except ValueError as exc:
            raise AppError(
                status=422,
                code="invalid_retention_policy",
                title="Invalid retention policy",
                detail=str(exc),
            ) from exc
        self._record_audit(
            organization_id=organization_id,
            user_id=user_id,
            action="retention_policy_updated",
            resource_type="retention_policy",
            resource_id=updated.id,
            new_values={
                "evidence_category": updated.evidence_category,
                "retention_days": updated.retention_days,
                "version_number": updated.version_number,
            },
        )
        return updated

    def create_new_version(
        self,
        organization_id: UUID,
        policy_id: UUID,
        user_id: UUID,
        retention_days: int | None = None,
        legal_hold_exempt: bool | None = None,
        description: str | None = None,
    ) -> RetentionPolicy:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="retention.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create retention policy versions",
            )

        policy = self._retention_repo.get_by_id(organization_id, policy_id)
        if not policy:
            raise AppError(
                status=404,
                code="policy_not_found",
                title="Policy not found",
                detail="Retention policy not found",
            )

        try:
            updated = self._retention_engine.create_new_version(
                policy,
                retention_days,
                legal_hold_exempt,
                description,
                created_by_user_id=user_id,
            )
        except ValueError as exc:
            raise AppError(
                status=422,
                code="invalid_retention_policy",
                title="Invalid retention policy",
                detail=str(exc),
            ) from exc
        self._record_audit(
            organization_id=organization_id,
            user_id=user_id,
            action="retention_policy_updated",
            resource_type="retention_policy",
            resource_id=updated.id,
            new_values={
                "evidence_category": updated.evidence_category,
                "retention_days": updated.retention_days,
                "version_number": updated.version_number,
            },
        )
        return updated

    def deactivate_policy(
        self, organization_id: UUID, policy_id: UUID, user_id: UUID
    ) -> RetentionPolicy:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="retention.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot deactivate retention policies",
            )

        policy = self._retention_repo.get_by_id(organization_id, policy_id)
        if not policy:
            raise AppError(
                status=404,
                code="policy_not_found",
                title="Policy not found",
                detail="Retention policy not found",
            )

        policy = self._retention_engine.deactivate_policy(policy)
        self._record_audit(
            organization_id=organization_id,
            user_id=user_id,
            action="retention_policy_updated",
            resource_type="retention_policy",
            resource_id=policy.id,
            new_values={"is_active": False, "version_number": policy.version_number},
        )
        return policy

    def check_retention_compliance(self, organization_id: UUID, user_id: UUID) -> dict[str, Any]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="retention.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot check retention compliance",
            )

        return self._retention_engine.check_retention_compliance(organization_id)

    def get_expired_evidence(
        self, organization_id: UUID, user_id: UUID, limit: int = 100
    ) -> list[EvidenceRecord]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence",
            )

        return self._retention_engine.get_expired_evidence(organization_id, limit)

    # --- Legal Holds ---

    def create_legal_hold(
        self,
        organization_id: UUID,
        user_id: UUID,
        name: str,
        reason: str,
        scope_definition: dict,
        starts_at: datetime | None = None,
        ends_at: datetime | None = None,
    ) -> LegalHold:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="legal_hold.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create legal holds",
            )

        try:
            hold = self._retention_engine.create_legal_hold(
                organization_id=organization_id,
                name=name,
                reason=reason,
                scope_definition=scope_definition,
                requested_by_user_id=user_id,
                starts_at=starts_at,
                ends_at=ends_at,
            )
            self._record_audit(
                organization_id=organization_id,
                user_id=user_id,
                action="legal_hold_requested",
                resource_type="legal_hold",
                resource_id=hold.id,
                new_values={"scope_definition": hold.scope_definition},
            )
            return hold
        except (TypeError, ValueError) as exc:
            raise AppError(
                status=422,
                code="invalid_legal_hold_scope",
                title="Invalid legal hold",
                detail=str(exc),
            ) from exc

    def get_legal_hold(self, organization_id: UUID, hold_id: UUID, user_id: UUID) -> LegalHold:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="legal_hold.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read legal holds",
            )

        hold = self._legal_hold_repo.get_by_id(organization_id, hold_id)
        if not hold:
            raise AppError(
                status=404,
                code="hold_not_found",
                title="Legal hold not found",
                detail="Legal hold not found",
            )
        return hold

    def list_legal_holds(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[LegalHold]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="legal_hold.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read legal holds",
            )

        return self._legal_hold_repo.list_holds(organization_id, status, limit, offset)

    def activate_legal_hold(self, organization_id: UUID, hold_id: UUID, user_id: UUID) -> LegalHold:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="legal_hold.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot activate legal holds",
            )

        hold = self._legal_hold_repo.get_by_id(organization_id, hold_id)
        if not hold:
            raise AppError(
                status=404,
                code="hold_not_found",
                title="Legal hold not found",
                detail="Legal hold not found",
            )

        try:
            hold = self._retention_engine.activate_legal_hold(hold, user_id)
            self._record_audit(
                organization_id=organization_id,
                user_id=user_id,
                action="legal_hold_applied",
                resource_type="legal_hold",
                resource_id=hold.id,
                new_values={"status": hold.status},
            )
            return hold
        except ValueError as exc:
            raise AppError(
                status=409,
                code="legal_hold_approval_conflict",
                title="Legal hold cannot be approved",
                detail=str(exc),
            ) from exc

    def reject_legal_hold(
        self, organization_id: UUID, hold_id: UUID, user_id: UUID, reason: str | None = None
    ) -> LegalHold:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="legal_hold.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot reject legal holds",
            )

        hold = self._legal_hold_repo.get_by_id(organization_id, hold_id)
        if not hold:
            raise AppError(
                status=404,
                code="hold_not_found",
                title="Legal hold not found",
                detail="Legal hold not found",
            )

        try:
            hold = self._retention_engine.reject_legal_hold(hold, reason)
        except ValueError as exc:
            raise AppError(
                status=409,
                code="legal_hold_rejection_conflict",
                title="Legal hold cannot be rejected",
                detail=str(exc),
            ) from exc
        self._record_audit(
            organization_id=organization_id,
            user_id=user_id,
            action="legal_hold_rejected",
            resource_type="legal_hold",
            resource_id=hold.id,
            new_values={"status": hold.status},
            reason_code="rejected",
        )
        return hold

    def release_legal_hold(
        self,
        organization_id: UUID,
        hold_id: UUID,
        user_id: UUID,
        reason: str | None = None,
    ) -> LegalHold:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="legal_hold.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot release legal holds",
            )

        hold = self._legal_hold_repo.get_by_id(organization_id, hold_id)
        if not hold:
            raise AppError(
                status=404,
                code="hold_not_found",
                title="Legal hold not found",
                detail="Legal hold not found",
            )

        try:
            hold = self._retention_engine.release_legal_hold(hold, user_id, reason)
            self._record_audit(
                organization_id=organization_id,
                user_id=user_id,
                action="legal_hold_released",
                resource_type="legal_hold",
                resource_id=hold.id,
                new_values={"status": hold.status},
                reason_code="released",
            )
            return hold
        except ValueError as exc:
            raise AppError(
                status=409,
                code="legal_hold_release_conflict",
                title="Legal hold cannot be released",
                detail=str(exc),
            ) from exc

    def update_legal_hold_scope(
        self,
        organization_id: UUID,
        hold_id: UUID,
        user_id: UUID,
        scope_definition: dict,
    ) -> LegalHold:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="legal_hold.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update legal hold scope",
            )

        hold = self._legal_hold_repo.get_by_id(organization_id, hold_id)
        if not hold:
            raise AppError(
                status=404,
                code="hold_not_found",
                title="Legal hold not found",
                detail="Legal hold not found",
            )

        try:
            hold = self._retention_engine.update_legal_hold_scope(hold, scope_definition, user_id)
        except ValueError as exc:
            code = (
                "legal_hold_update_conflict"
                if "cannot be narrowed" in str(exc)
                else "invalid_legal_hold_scope"
            )
            status = 409 if code == "legal_hold_update_conflict" else 422
            raise AppError(
                status=status,
                code=code,
                title="Legal hold scope cannot be updated",
                detail=str(exc),
            ) from exc
        except TypeError as exc:
            raise AppError(
                status=422,
                code="invalid_legal_hold_scope",
                title="Invalid legal hold scope",
                detail=str(exc),
            ) from exc
        self._record_audit(
            organization_id=organization_id,
            user_id=user_id,
            action="legal_hold_scope_updated",
            resource_type="legal_hold",
            resource_id=hold.id,
            new_values={"scope_definition": hold.scope_definition},
        )
        return hold

    def get_active_holds(
        self, organization_id: UUID, user_id: UUID, evidence_record_id: UUID | None = None
    ) -> list[LegalHold]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="legal_hold.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read legal holds",
            )

        return self._retention_engine.get_active_holds(organization_id, evidence_record_id)

    def get_expiring_holds(
        self, organization_id: UUID, user_id: UUID, within_days: int = 30
    ) -> list[LegalHold]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="legal_hold.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read legal holds",
            )

        return self._retention_engine.get_expiring_holds(organization_id, within_days)

    def is_under_legal_hold(
        self, organization_id: UUID, user_id: UUID, evidence_record_id: UUID
    ) -> bool:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot check legal hold status",
            )

        return self._retention_engine.is_under_legal_hold(organization_id, evidence_record_id)
