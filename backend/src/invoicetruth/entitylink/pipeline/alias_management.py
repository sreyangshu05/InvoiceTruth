"""Alias & trading name management.

P08-008 — Alias & Trading Name Management

Supports:
- Trading names
- Former names
- Brand names
- Common abbreviations
- Transliteration variants
- Document-specific name variations
- User-confirmed aliases

Records source and confirmation status. Does NOT automatically promote
unverified OCR variations into permanent aliases.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.entitylink.domain.models import Entity, EntityAlias


def manage_aliases(
    session: Session,
    entity_id: UUID,
    organization_id: UUID,
    new_aliases: list[dict[str, Any]],
    source: str = "truthocr_extraction",
    source_document_id: UUID | None = None,
    source_extraction_revision: int | None = None,
    actor_user_id: UUID | None = None,
) -> dict[str, Any]:
    """Add or update aliases for an entity.

    Args:
        session: Database session
        entity_id: Entity to update
        organization_id: Tenant organization
        new_aliases: List of alias dicts with keys: alias, alias_type, confirmation_status
        source: Source of alias (manual, truthocr_extraction, external_import, user_confirmed)
        source_document_id: Document that provided this alias
        source_extraction_revision: Extraction revision
        actor_user_id: User performing the action

    Returns:
        Summary of aliases added/updated
    """
    from invoicetruth.entitylink.normalization.name import normalize_business_name

    entity = session.get(Entity, entity_id)
    if not entity:
        raise ValueError(f"Entity {entity_id} not found")

    if entity.organization_id != organization_id:
        raise ValueError("Entity belongs to different organization")

    added = []
    updated = []
    skipped = []

    for alias_data in new_aliases:
        alias_text = alias_data.get("alias", "").strip()
        if not alias_text:
            continue

        alias_type = alias_data.get("alias_type", "trading_name")
        confirmation_status = alias_data.get("confirmation_status", "unconfirmed")

        # Normalize alias
        normalized = normalize_business_name(alias_text)
        norm_alias = normalized.normalized

        # Check for existing alias

        existing = session.execute(
            select(EntityAlias).where(
                EntityAlias.entity_id == entity_id,
                EntityAlias.normalized_alias == normalized.normalized,
                EntityAlias.is_deleted.is_(False),
            )
        ).scalar_one_or_none()

        if existing:
            # Update if confirmation status changed
            if existing.confirmation_status != confirmation_status:
                existing.confirmation_status = confirmation_status
                existing.source = alias_data.get("source", existing.source)
                if source_document_id:
                    existing.source_document_id = source_document_id
                if source_extraction_revision:
                    existing.source_extraction_revision = source_extraction_revision
                updated.append(
                    {
                        "alias": alias_text,
                        "normalized": norm_alias,
                        "type": alias_type,
                        "confirmation_status": confirmation_status,
                        "action": "updated",
                    }
                )
            else:
                skipped.append(
                    {
                        "alias": alias_text,
                        "reason": "already_exists",
                    }
                )
        else:
            # Create new alias
            alias = EntityAlias(
                entity_id=entity_id,
                organization_id=organization_id,
                alias=alias_text,
                normalized_alias=norm_alias,
                alias_type=alias_type,
                source=source,
                source_document_id=source_document_id,
                source_extraction_revision=source_extraction_revision,
                confirmation_status=confirmation_status,
            )
            session.add(alias)
            added.append(
                {
                    "alias": alias_text,
                    "normalized": norm_alias,
                    "type": alias_type,
                    "confirmation_status": confirmation_status,
                    "action": "added",
                }
            )

    return {
        "entity_id": str(entity_id),
        "added": added,
        "updated": updated,
        "skipped": skipped,
    }


def confirm_alias(
    session: Session,
    alias_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
) -> dict[str, Any]:
    """Confirm an alias (mark as user_confirmed)."""

    alias = session.get(EntityAlias, alias_id)
    if not alias:
        raise ValueError(f"Alias {alias_id} not found")

    if alias.organization_id != organization_id:
        raise ValueError("Alias belongs to different organization")

    if alias.confirmation_status == "confirmed":
        return {"status": "already_confirmed"}

    alias.confirmation_status = "confirmed"
    alias.confirmed_by_user_id = actor_user_id
    alias.confirmed_at = __import__("datetime").datetime.now(__import__("datetime").UTC)
    alias.alias_type = "user_confirmed"

    return {
        "alias_id": str(alias_id),
        "alias": alias.alias,
        "status": "confirmed",
        "confirmed_by": str(actor_user_id),
    }


def reject_alias(
    session: Session,
    alias_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
) -> dict[str, Any]:
    """Reject an alias (mark as rejected)."""

    alias = session.get(EntityAlias, alias_id)
    if not alias:
        raise ValueError(f"Alias {alias_id} not found")

    if alias.organization_id != organization_id:
        raise ValueError("Alias belongs to different organization")

    alias.confirmation_status = "rejected"

    return {
        "alias_id": str(alias_id),
        "alias": alias.alias,
        "status": "rejected",
    }
