"""Business identifier & tax identifier management.

P08-009 — Business Identifier & Tax Identifier Management

Implements identifier handling:
- Configurable identifier types
- Format validation per jurisdiction
- Normalization
- Duplicate detection
- Verification status tracking
- Source provenance
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.entitylink.domain.models import Entity, EntityIdentifier
from invoicetruth.entitylink.normalization.tax_id import normalize_tax_id


def manage_identifiers(
    session: Session,
    entity_id: UUID,
    organization_id: UUID,
    new_identifiers: list[dict[str, Any]],
    source: str = "truthocr_extraction",
    source_document_id: UUID | None = None,
    source_extraction_revision: int | None = None,
    actor_user_id: UUID | None = None,
) -> dict[str, Any]:
    """Add or update identifiers for an entity.

    Args:
        session: Database session
        entity_id: Entity to update
        organization_id: Tenant organization
        new_identifiers: List of identifier dicts with keys:
            - identifier_type: type of identifier
            - identifier_value: raw value
            - jurisdiction: ISO country code (optional)
            - is_primary: whether this is primary (optional)
        source: Source of identifier
        source_document_id: Document that provided this identifier
        source_extraction_revision: Extraction revision
        actor_user_id: User performing the action

    Returns:
        Summary of identifiers added/updated
    """

    entity = session.get(Entity, entity_id)
    if not entity:
        raise ValueError(f"Entity {entity_id} not found")

    if entity.organization_id != organization_id:
        raise ValueError("Entity belongs to different organization")

    added = []
    updated = []
    skipped = []

    for ident_data in new_identifiers:
        ident_type = ident_data.get("identifier_type", "").strip()
        ident_value = ident_data.get("identifier_value", "").strip()
        jurisdiction = ident_data.get("jurisdiction", "").strip().upper() or None
        is_primary = ident_data.get("is_primary", False)

        if not ident_type or not ident_value:
            continue

        # Normalize
        normalized_result = normalize_tax_id(
            value=ident_value,
            identifier_type=ident_type,
            jurisdiction=jurisdiction,
        )

        # Check for existing
        existing = session.execute(
            select(EntityIdentifier).where(
                EntityIdentifier.entity_id == entity_id,
                EntityIdentifier.identifier_type == ident_type,
                EntityIdentifier.jurisdiction == jurisdiction,
                EntityIdentifier.normalized_value == normalized_result.normalized,
                EntityIdentifier.is_deleted.is_(False),
            )
        ).scalar_one_or_none()

        if existing:
            if existing.verification_status != normalized_result.verification_status:
                existing.verification_status = normalized_result.verification_status
                existing.format_valid = normalized_result.format_valid
                updated.append(
                    {
                        "type": ident_type,
                        "value": ident_value,
                        "normalized": normalized_result.normalized,
                        "action": "updated",
                    }
                )
            else:
                skipped.append(
                    {
                        "type": ident_type,
                        "value": ident_value,
                        "reason": "already_exists",
                    }
                )
        else:
            ident = EntityIdentifier(
                entity_id=entity_id,
                organization_id=organization_id,
                identifier_type=ident_type,
                identifier_value=ident_value,
                normalized_value=normalized_result.normalized,
                jurisdiction=jurisdiction,
                format_valid=normalized_result.format_valid,
                verification_status=normalized_result.verification_status,
                is_primary=is_primary,
                source=source,
                source_document_id=source_document_id,
                source_extraction_revision=source_extraction_revision,
            )
            session.add(ident)
            added.append(
                {
                    "type": ident_type,
                    "value": ident_value,
                    "normalized": normalized_result.normalized,
                    "jurisdiction": jurisdiction,
                    "is_primary": is_primary,
                    "format_valid": normalized_result.format_valid,
                    "verification_status": normalized_result.verification_status,
                    "action": "added",
                }
            )

    return {
        "entity_id": str(entity_id),
        "added": added,
        "updated": updated,
        "skipped": skipped,
    }


def verify_identifier(
    session: Session,
    identifier_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
    verification_status: str = "verified",
    verification_source: str = "manual",
) -> dict[str, Any]:
    """Mark an identifier as verified."""

    ident = session.get(EntityIdentifier, identifier_id)
    if not ident:
        raise ValueError(f"Identifier {identifier_id} not found")

    if ident.organization_id != organization_id:
        raise ValueError("Identifier belongs to different organization")

    ident.verification_status = verification_status
    ident.verified_by_user_id = actor_user_id
    ident.verified_at = __import__("datetime").datetime.now(__import__("datetime").UTC)
    ident.verification_source = verification_source

    return {
        "identifier_id": str(identifier_id),
        "type": ident.identifier_type,
        "value": ident.identifier_value,
        "status": "verified",
        "verified_by": str(actor_user_id),
    }
