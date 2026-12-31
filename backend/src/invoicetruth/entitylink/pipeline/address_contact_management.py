"""Address & contact identity management.

P08-010 — Address & Contact Identity Management

Supports:
- Multiple addresses (billing, shipping, registered, branch)
- Multiple contacts (phone, email, fax, website, contact person)
- Address/contact history
- Verification status
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.entitylink.domain.models import Entity, EntityAddress, EntityContact
from invoicetruth.entitylink.normalization.address import normalize_address
from invoicetruth.entitylink.normalization.email import normalize_email
from invoicetruth.entitylink.normalization.phone import normalize_phone


def manage_addresses(
    session: Session,
    entity_id: UUID,
    organization_id: UUID,
    new_addresses: list[dict[str, Any]],
    source: str = "truthocr_extraction",
    source_document_id: UUID | None = None,
    source_extraction_revision: int | None = None,
    actor_user_id: UUID | None = None,
) -> dict[str, Any]:
    """Add or update addresses for an entity.

    Args:
        session: Database session
        entity_id: Entity to update
        organization_id: Tenant organization
        new_addresses: List of address dicts with keys:
            - address_type: billing | shipping | registered | branch | operational | other
            - line1, line2, city, state, postal_code, country
            - is_primary: bool (optional)
        source: Source of address
        source_document_id: Document that provided this address
        source_extraction_revision: Extraction revision
        actor_user_id: User performing the action

    Returns:
        Summary of addresses added/updated
    """

    entity = session.get(Entity, entity_id)
    if not entity:
        raise ValueError(f"Entity {entity_id} not found")

    if entity.organization_id != organization_id:
        raise ValueError("Entity belongs to different organization")

    added = []
    updated = []
    skipped = []

    for addr_data in new_addresses:
        addr_type = addr_data.get("address_type", "operational")
        line1 = addr_data.get("line1", "").strip()
        line2 = addr_data.get("line2", "").strip() if addr_data.get("line2") else None
        city = addr_data.get("city", "").strip()
        state = addr_data.get("state", "").strip() if addr_data.get("state") else None
        postal_code = (
            addr_data.get("postal_code", "").strip() if addr_data.get("postal_code") else None
        )
        country = addr_data.get("country", "").strip()
        is_primary = addr_data.get("is_primary", False)

        if not line1 or not city or not country:
            skipped.append({"reason": "missing_required_fields", "data": addr_data})
            continue

        # Normalize
        normalized = normalize_address(line1, line2, city, state, postal_code, country)

        if normalized.confidence < 0.3:
            skipped.append(
                {"reason": "low_confidence", "confidence": normalized.confidence, "data": addr_data}
            )
            continue

        # Check for existing
        existing = session.execute(
            select(EntityAddress).where(
                EntityAddress.entity_id == entity_id,
                EntityAddress.normalized_full == normalized.normalized_full,
                EntityAddress.is_deleted.is_(False),
            )
        ).scalar_one_or_none()

        if existing:
            if is_primary and not existing.is_primary:
                # Set as primary, unset others
                session.execute(
                    select(EntityAddress).where(
                        EntityAddress.entity_id == entity_id,
                        EntityAddress.is_primary.is_(True),
                    )
                )
                existing.is_primary = True
                updated.append(
                    {
                        "type": addr_type,
                        "normalized_full": normalized.normalized_full,
                        "action": "updated",
                    }
                )
            else:
                skipped.append({"reason": "already_exists"})
        else:
            address = EntityAddress(
                entity_id=entity_id,
                organization_id=organization_id,
                address_type=addr_type,
                line1=normalized.normalized_line1,
                line2=normalized.normalized_line2,
                city=normalized.normalized_city,
                state=normalized.normalized_state,
                postal_code=normalized.normalized_postal_code,
                country=normalized.normalized_country,
                normalized_full=normalized.normalized_full,
                is_primary=is_primary,
                source=source,
                source_document_id=source_document_id,
                source_extraction_revision=source_extraction_revision,
            )
            session.add(address)
            added.append(
                {
                    "type": addr_type,
                    "normalized_full": normalized.normalized_full,
                    "confidence": normalized.confidence,
                    "action": "added",
                }
            )

    return {"entity_id": str(entity_id), "added": added, "updated": updated, "skipped": skipped}


def manage_contacts(
    session: Session,
    entity_id: UUID,
    organization_id: UUID,
    new_contacts: list[dict[str, Any]],
    source: str = "truthocr_extraction",
    source_document_id: UUID | None = None,
    source_extraction_revision: int | None = None,
    actor_user_id: UUID | None = None,
) -> dict[str, Any]:
    """Add or update contacts for an entity.

    Args:
        session: Database session
        entity_id: Entity to update
        organization_id: Tenant organization
        new_contacts: List of contact dicts with keys:
            - contact_type: email | phone | fax | website | contact_person
            - value: contact value
            - contact_role: billing | shipping | accounts_payable | accounts_receivable |
              general | authorized_rep
            - person_name, person_title (for contact_person type)
            - is_primary: bool (optional)
        source: Source of contact
        source_document_id: Document that provided this contact
        source_extraction_revision: Extraction revision
        actor_user_id: User performing the action

    Returns:
        Summary of contacts added/updated
    """

    entity = session.get(Entity, entity_id)
    if not entity:
        raise ValueError(f"Entity {entity_id} not found")

    if entity.organization_id != organization_id:
        raise ValueError("Entity belongs to different organization")

    added = []
    updated = []
    skipped = []

    for contact_data in new_contacts:
        contact_type = contact_data.get("contact_type", "").strip()
        value = contact_data.get("value", "").strip()
        contact_role = contact_data.get("contact_role", "general")
        person_name = (
            contact_data.get("person_name", "").strip() if contact_data.get("person_name") else None
        )
        person_title = (
            contact_data.get("person_title", "").strip()
            if contact_data.get("person_title")
            else None
        )
        is_primary = contact_data.get("is_primary", False)

        if not contact_type or not value:
            skipped.append({"reason": "missing_required_fields", "data": contact_data})
            continue

        # Normalize based on type
        if contact_type == "email":
            norm_result = normalize_email(value)
            normalized = norm_result.normalized
            if not norm_result.is_valid:
                skipped.append({"reason": "invalid_email", "data": contact_data})
                continue
        elif contact_type == "phone":
            norm_result = normalize_phone(value)
            normalized = norm_result.normalized
            if not norm_result.is_valid:
                skipped.append({"reason": "invalid_phone", "data": contact_data})
                continue
        else:
            normalized = value.strip().lower()

        # Check for existing
        existing = session.execute(
            select(EntityContact).where(
                EntityContact.entity_id == entity_id,
                EntityContact.contact_type == contact_type,
                EntityContact.normalized_value == normalized,
                EntityContact.is_deleted.is_(False),
            )
        ).scalar_one_or_none()

        if existing:
            updated.append({"type": contact_type, "value": value, "action": "updated"})
        else:
            contact = EntityContact(
                entity_id=entity_id,
                organization_id=organization_id,
                contact_type=contact_type,
                value=value,
                normalized_value=normalized,
                contact_role=contact_role,
                person_name=person_name,
                person_title=person_title,
                is_primary=is_primary,
                source=source,
                source_document_id=source_document_id,
                source_extraction_revision=source_extraction_revision,
            )
            session.add(contact)
            added.append(
                {
                    "type": contact_type,
                    "value": value,
                    "normalized": normalized,
                    "action": "added",
                }
            )

    return {"entity_id": str(entity_id), "added": added, "updated": updated, "skipped": skipped}


def verify_address(
    session: Session,
    address_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
) -> dict[str, Any]:
    """Mark an address as verified."""

    addr = session.get(EntityAddress, address_id)
    if not addr:
        raise ValueError(f"Address {address_id} not found")

    if addr.organization_id != organization_id:
        raise ValueError("Address belongs to different organization")

    addr.verified = True

    return {"address_id": str(address_id), "status": "verified", "verified_by": str(actor_user_id)}


def verify_contact(
    session: Session,
    contact_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
) -> dict[str, Any]:
    """Mark a contact as verified."""

    contact = session.get(EntityContact, contact_id)
    if not contact:
        raise ValueError(f"Contact {contact_id} not found")

    if contact.organization_id != organization_id:
        raise ValueError("Contact belongs to different organization")

    contact.verified = True

    return {"contact_id": str(contact_id), "status": "verified", "verified_by": str(actor_user_id)}
