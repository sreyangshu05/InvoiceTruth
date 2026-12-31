"""Candidate normalization pipeline stage.

P08-007 — Identity Data Normalization Engine (Pipeline Integration)

Applies deterministic normalization to identity candidates.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.entitylink.domain.models import IdentityCandidate
from invoicetruth.entitylink.normalization.engine import normalize_entity_data


def normalize_candidate(
    session: Session,
    candidate_id: UUID,
) -> dict[str, Any]:
    """Apply normalization to an identity candidate.

    Reads the candidate, normalizes all identity fields,
    and updates the candidate with normalized values.

    Args:
        session: Database session
        candidate_id: Identity candidate to normalize

    Returns:
        Normalization result summary
    """

    candidate = session.get(IdentityCandidate, candidate_id)
    if not candidate:
        raise ValueError(f"Candidate {candidate_id} not found")

    # Collect all data for normalization
    aliases = []
    # Could fetch aliases from related tables if they exist

    addresses = []
    if candidate.raw_address:
        addresses.append({"line1": candidate.raw_address})

    phones = []
    if candidate.raw_phone:
        phones.append(candidate.raw_phone)

    emails = []
    if candidate.raw_email:
        emails.append(candidate.raw_email)

    tax_ids = []
    if candidate.raw_tax_id:
        tax_ids.append({"type": "tax_id", "value": candidate.raw_tax_id})

    identifiers = []
    if candidate.raw_registration_number:
        identifiers.append({"type": "registration", "value": candidate.raw_registration_number})

    # Normalize
    normalized = normalize_entity_data(
        legal_name=candidate.raw_name,
        aliases=aliases if aliases else None,
        addresses=addresses if addresses else None,
        phones=phones if phones else None,
        emails=emails if emails else None,
        tax_ids=tax_ids if tax_ids else None,
        identifiers=identifiers if identifiers else None,
    )

    # Update candidate with normalized values
    if normalized.legal_name:
        candidate.normalized_name = normalized.legal_name.normalized

    if normalized.addresses:
        candidate.normalized_address = normalized.addresses[0].normalized_full

    if normalized.tax_ids:
        candidate.normalized_tax_id = normalized.tax_ids[0].normalized

    if normalized.identifiers:
        candidate.normalized_registration_number = normalized.identifiers[0].normalized

    return {
        "candidate_id": str(candidate.id),
        "normalized_name": normalized.legal_name.normalized if normalized.legal_name else None,
        "normalized_address": normalized.addresses[0].normalized_full
        if normalized.addresses
        else None,
        "normalized_tax_id": normalized.tax_ids[0].normalized if normalized.tax_ids else None,
        "overall_confidence": normalized.overall_confidence,
        "warnings": normalized.warnings,
    }
