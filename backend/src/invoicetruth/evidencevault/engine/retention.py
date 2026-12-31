"""EvidenceVault Retention Engine.

Manages retention policies and legal holds.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.evidencevault.domain.models import (
    EvidenceRecord,
    LegalHold,
    RetentionPolicy,
)
from invoicetruth.evidencevault.repository.governance import (
    LegalHoldRepository,
    RetentionPolicyRepository,
)

_SCOPE_KEYS = {"all", "evidence_ids", "categories", "date_range", "entities", "modules"}
_EVIDENCE_CATEGORIES = {
    "financial_document",
    "procurement_record",
    "delivery_evidence",
    "payment_evidence",
    "banking_record",
    "identity_evidence",
    "approval_record",
    "investigation_record",
    "communication_record",
    "system_generated_record",
    "other",
}
_SOURCE_MODULES = {
    "documenthub",
    "truthocr",
    "entitylink",
    "purchaseverify",
    "deliveryproof",
    "paymatch",
    "discrepancyiq",
    "workflowflow",
    "external",
}


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def validate_legal_hold_scope(scope: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize the scope format enforced by legal holds."""
    if not isinstance(scope, dict) or not scope:
        raise ValueError("A legal hold needs a non-empty scope definition.")
    unknown = set(scope) - _SCOPE_KEYS
    if unknown:
        raise ValueError(f"Unsupported legal hold scope keys: {', '.join(sorted(unknown))}")
    if scope.get("all") is True:
        if len(scope) != 1:
            raise ValueError("The all-records scope cannot be combined with other filters.")
        return {"all": True}

    normalized: dict[str, Any] = {}
    for key in ("evidence_ids", "categories", "modules"):
        if key not in scope:
            continue
        value = scope[key]
        if not isinstance(value, list) or not value:
            raise ValueError(f"Legal hold scope '{key}' must be a non-empty list.")
        if key == "evidence_ids":
            normalized[key] = sorted({str(UUID(str(item))) for item in value})
        elif key == "categories":
            candidates = {str(item) for item in value}
            if not candidates <= _EVIDENCE_CATEGORIES:
                raise ValueError("Legal hold scope contains an unknown evidence category.")
            normalized[key] = sorted(candidates)
        else:
            candidates = {str(item) for item in value}
            if not candidates <= _SOURCE_MODULES:
                raise ValueError("Legal hold scope contains an unknown source module.")
            normalized[key] = sorted(candidates)

    if "entities" in scope:
        entities = scope["entities"]
        if not isinstance(entities, list) or not entities:
            raise ValueError("Legal hold scope 'entities' must be a non-empty list.")
        normalized_entities = []
        for entity in entities:
            if not isinstance(entity, dict) or set(entity) != {"type", "id"}:
                raise ValueError("Each legal hold entity must contain exactly 'type' and 'id'.")
            entity_type = entity["type"]
            if not isinstance(entity_type, str) or not entity_type or len(entity_type) > 64:
                raise ValueError("Legal hold entity type must contain 1 to 64 characters.")
            normalized_entities.append({"type": entity_type, "id": str(UUID(str(entity["id"])))})
        normalized["entities"] = normalized_entities

    if "date_range" in scope:
        date_range = scope["date_range"]
        if not isinstance(date_range, dict) or not date_range or set(date_range) - {"from", "to"}:
            raise ValueError("Legal hold date_range must contain 'from' and/or 'to'.")
        parsed = {}
        for key, value in date_range.items():
            if not isinstance(value, str):
                raise ValueError("Legal hold date_range values must be ISO datetime strings.")
            parsed[key] = _aware(datetime.fromisoformat(value)).isoformat()
        start = datetime.fromisoformat(parsed["from"]) if "from" in parsed else None
        end = datetime.fromisoformat(parsed["to"]) if "to" in parsed else None
        if start is not None and end is not None and start > end:
            raise ValueError("Legal hold date_range 'from' must not be after 'to'.")
        normalized["date_range"] = parsed

    if not normalized:
        raise ValueError("A legal hold needs at least one supported scope filter.")
    return normalized


def _scope_matches(scope: dict[str, Any], record: EvidenceRecord) -> bool:
    # Legacy active holds with an empty/malformed scope fail closed to the
    # organization-wide hold so a serialization mismatch cannot remove coverage.
    try:
        scope = validate_legal_hold_scope(scope)
    except (TypeError, ValueError):
        return True
    if scope.get("all") is True:
        return True
    if "evidence_ids" in scope and str(record.id) not in scope["evidence_ids"]:
        return False
    if "categories" in scope and record.category not in scope["categories"]:
        return False
    if "modules" in scope and record.source_module not in scope["modules"]:
        return False
    if "entities" in scope:
        record_entities = {
            (record.source_entity_type, str(record.source_entity_id)),
            (record.related_entity_type, str(record.related_entity_id)),
        }
        if not any((item["type"], item["id"]) in record_entities for item in scope["entities"]):
            return False
    if "date_range" in scope:
        registered_at = _aware(record.registered_at)
        date_range = scope["date_range"]
        start = datetime.fromisoformat(date_range["from"]) if "from" in date_range else None
        end = datetime.fromisoformat(date_range["to"]) if "to" in date_range else None
        if start is not None and registered_at < start:
            return False
        if end is not None and registered_at > end:
            return False
    return True


class RetentionEngine:
    """Manages evidence retention policies and legal holds."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._retention_repo = RetentionPolicyRepository(session)
        self._legal_hold_repo = LegalHoldRepository(session)

    # --- Retention Policy Management ---

    def create_retention_policy(
        self,
        organization_id: UUID,
        evidence_category: str,
        retention_days: int,
        created_by_user_id: UUID,
        description: str | None = None,
        legal_hold_exempt: bool = False,
        applies_to_all_sources: bool = True,
        source_modules: list[str] | None = None,
    ) -> RetentionPolicy:
        """Create a new retention policy version."""
        if legal_hold_exempt:
            raise ValueError("Retention policies cannot exempt records from an active legal hold.")
        # Get current active policy
        current = self._retention_repo.get_active_policy(organization_id, evidence_category)

        version_number = 1
        previous_version_id = None
        if current:
            version_number = current.version_number + 1
            previous_version_id = current.id
            current.is_active = False

        policy = RetentionPolicy(
            organization_id=organization_id,
            evidence_category=evidence_category,
            retention_days=retention_days,
            legal_hold_exempt=legal_hold_exempt,
            description=description,
            applies_to_all_sources=applies_to_all_sources,
            source_modules=source_modules,
            version_number=version_number,
            previous_version_id=previous_version_id,
            is_active=True,
            created_by_user_id=created_by_user_id,
        )
        self._session.add(policy)
        self._session.flush()
        return policy

    def get_active_policy(
        self, organization_id: UUID, evidence_category: str
    ) -> RetentionPolicy | None:
        """Get the currently active retention policy for a category."""
        return self._retention_repo.get_active_policy(organization_id, evidence_category)

    def list_policies(
        self,
        organization_id: UUID,
        evidence_category: str | None = None,
        is_active: bool | None = None,
    ) -> list[RetentionPolicy]:
        return self._retention_repo.list_policies(organization_id, evidence_category, is_active)

    def deactivate_policy(self, policy: RetentionPolicy) -> RetentionPolicy:
        return self._retention_repo.deactivate(policy)

    def create_new_version(
        self,
        policy: RetentionPolicy,
        retention_days: int | None = None,
        legal_hold_exempt: bool | None = None,
        description: str | None = None,
        created_by_user_id: UUID | None = None,
    ) -> RetentionPolicy:
        """Create a new version of an existing policy."""
        if legal_hold_exempt:
            raise ValueError("Retention policies cannot exempt records from an active legal hold.")
        return self.create_retention_policy(
            organization_id=policy.organization_id,
            evidence_category=policy.evidence_category,
            retention_days=policy.retention_days if retention_days is None else retention_days,
            created_by_user_id=created_by_user_id or policy.created_by_user_id,
            description=description or policy.description,
            legal_hold_exempt=legal_hold_exempt
            if legal_hold_exempt is not None
            else policy.legal_hold_exempt,
            applies_to_all_sources=policy.applies_to_all_sources,
            source_modules=policy.source_modules,
        )

    # --- Retention Evaluation ---

    def calculate_retention_expiry(
        self,
        evidence_record: EvidenceRecord,
    ) -> datetime | None:
        """Calculate when an evidence record expires based on retention policy."""
        policy = self._retention_repo.get_active_policy(
            evidence_record.organization_id,
            evidence_record.category,
        )
        if not policy:
            return None  # No policy = no expiry

        # Check if policy applies to this source
        if not policy.applies_to_all_sources and policy.source_modules:
            if evidence_record.source_module not in policy.source_modules:
                return None

        # An active legal hold always takes precedence over the retention policy.
        holds = self._legal_hold_repo.get_active_holds(evidence_record.organization_id)
        if any(_scope_matches(hold.scope_definition, evidence_record) for hold in holds):
            return None

        # Calculate expiry from registration date
        return _aware(evidence_record.registered_at) + timedelta(days=policy.retention_days)

    def is_expired(self, evidence_record: EvidenceRecord) -> bool:
        """Check if evidence record has expired."""
        expiry = self.calculate_retention_expiry(evidence_record)
        if expiry is None:
            return False
        return datetime.now(UTC) > _aware(expiry)

    def get_expired_evidence(self, organization_id: UUID, limit: int = 100) -> list[EvidenceRecord]:
        """Get all expired evidence records for an organization."""
        if not 1 <= limit <= 1000:
            raise ValueError("Expired-evidence limit must be between 1 and 1000.")
        stmt = select(EvidenceRecord).where(
            EvidenceRecord.organization_id == organization_id,
            EvidenceRecord.is_deleted.is_(False),
        )
        records = self._session.scalars(
            stmt.order_by(EvidenceRecord.registered_at).limit(1000)
        ).all()

        expired = []
        for record in records:
            if self.is_expired(record):
                expired.append(record)
                if len(expired) >= limit:
                    break
        return expired

    # --- Legal Hold Management ---

    def create_legal_hold(
        self,
        organization_id: UUID,
        name: str,
        reason: str,
        scope_definition: dict,
        requested_by_user_id: UUID,
        starts_at: datetime | None = None,
        ends_at: datetime | None = None,
    ) -> LegalHold:
        """Create a new legal hold."""
        normalized_scope = validate_legal_hold_scope(scope_definition)
        start = _aware(starts_at) if starts_at else datetime.now(UTC)
        end = _aware(ends_at) if ends_at else None
        if end is not None and end < start:
            raise ValueError("A legal hold cannot end before it starts.")
        hold = LegalHold(
            organization_id=organization_id,
            name=name,
            reason=reason,
            scope_definition=normalized_scope,
            requested_by_user_id=requested_by_user_id,
            starts_at=start,
            ends_at=end,
            status="pending_approval",
        )
        self._session.add(hold)
        self._session.flush()
        return hold

    def activate_legal_hold(self, hold: LegalHold, approver_user_id: UUID) -> LegalHold:
        """Activate a legal hold after approval."""
        return self._legal_hold_repo.activate(hold, approver_user_id)

    def reject_legal_hold(self, hold: LegalHold, reason: str | None = None) -> LegalHold:
        return self._legal_hold_repo.reject(hold, reason)

    def release_legal_hold(
        self, hold: LegalHold, releaser_user_id: UUID, reason: str | None = None
    ) -> LegalHold:
        return self._legal_hold_repo.release(hold, releaser_user_id, reason)

    def update_legal_hold_scope(
        self, hold: LegalHold, scope_definition: dict, user_id: UUID
    ) -> LegalHold:
        return self._legal_hold_repo.update_scope(
            hold, validate_legal_hold_scope(scope_definition), user_id
        )

    def get_active_holds(
        self, organization_id: UUID, evidence_record_id: UUID | None = None
    ) -> list[LegalHold]:
        holds = self._legal_hold_repo.get_active_holds(organization_id)
        if evidence_record_id is None:
            return holds
        record = self._session.get(EvidenceRecord, evidence_record_id)
        if record is None or record.organization_id != organization_id:
            return []
        return [hold for hold in holds if _scope_matches(hold.scope_definition, record)]

    def get_expiring_holds(self, organization_id: UUID, within_days: int = 30) -> list[LegalHold]:
        if not 0 <= within_days <= 365:
            raise ValueError("Expiring-hold window must be between 0 and 365 days.")
        return self._legal_hold_repo.get_expiring_holds(organization_id, within_days)

    def is_under_legal_hold(self, organization_id: UUID, evidence_record_id: UUID) -> bool:
        """Check if an evidence record is under active legal hold."""
        holds = self._legal_hold_repo.get_active_holds(organization_id)
        record = self._session.get(EvidenceRecord, evidence_record_id)
        return (
            record is not None
            and record.organization_id == organization_id
            and any(_scope_matches(hold.scope_definition, record) for hold in holds)
        )

    def check_retention_compliance(self, organization_id: UUID) -> dict[str, Any]:
        """Check retention compliance for an organization."""
        expired = self.get_expired_evidence(organization_id, limit=1000)
        active_holds = self._legal_hold_repo.get_active_holds(organization_id)

        return {
            "expired_count": len(expired),
            "active_holds_count": len(active_holds),
            "expired_details": [
                {
                    "id": str(r.id),
                    "title": r.title,
                    "category": r.category,
                    "registered_at": r.registered_at.isoformat(),
                }
                for r in expired[:50]  # Limit details
            ],
            "active_holds": [
                {
                    "id": str(h.id),
                    "name": h.name,
                    "status": h.status,
                    "starts_at": h.starts_at.isoformat(),
                    "ends_at": h.ends_at.isoformat() if h.ends_at else None,
                }
                for h in active_holds
            ],
        }
