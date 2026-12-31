"""Identity candidate ingestion from TruthOCR.

P08-006 — TruthOCR-to-EntityLink Integration Contract

Consumes TruthOCR structured extraction results and creates
identity candidates for supplier, customer, and other roles.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.entitylink.domain.models import IdentityCandidate
from invoicetruth.entitylink.normalization.engine import normalize_entity_data
from invoicetruth.truthocr.domain.models import (
    DocumentClassification,
    FieldExtraction,
    StructuredExtraction,
)


def ingest_identity_candidates(
    session: Session,
    extraction: StructuredExtraction,
    document_id: UUID,
    organization_id: UUID,
) -> list[IdentityCandidate]:
    """Create identity candidates from a structured extraction.

    Extracts supplier, customer, and other party identities from
    the structured extraction and normalizes them.

    Args:
        session: Database session
        extraction: StructuredExtraction to process
        document_id: Source document ID
        organization_id: Tenant organization ID

    Returns:
        List of created IdentityCandidate records
    """
    candidates = []
    extraction_data = extraction.extraction_data
    schema_name = extraction.schema_name

    # Define role fields per schema
    role_fields = {
        "invoice_v1": [
            (
                "supplier",
                "supplier_name",
                "supplier_address",
                "supplier_tax_id",
                "supplier_registration_number",
            ),
            (
                "customer",
                "customer_name",
                "customer_address",
                "customer_tax_id",
                "customer_registration_number",
            ),
        ],
        "credit_note_v1": [
            ("supplier", "supplier_name", "supplier_address", "supplier_tax_id", None),
            ("customer", "customer_name", "customer_address", "customer_tax_id", None),
        ],
        "debit_note_v1": [
            ("supplier", "supplier_name", "supplier_address", "supplier_tax_id", None),
            ("customer", "customer_name", "customer_address", "customer_tax_id", None),
        ],
        "purchase_order_v1": [
            ("supplier", "supplier_name", "supplier_address", "supplier_tax_id", None),
            ("customer", "buyer_name", "buyer_address", "buyer_tax_id", None),
        ],
        "sales_order_v1": [
            ("supplier", "seller_name", "seller_address", "seller_tax_id", None),
            ("customer", "buyer_name", "buyer_address", "buyer_tax_id", None),
        ],
        "delivery_challan_v1": [
            ("supplier", "sender_name", "sender_address", "sender_tax_id", None),
            ("customer", "receiver_name", "receiver_address", "receiver_tax_id", None),
        ],
        "goods_receipt_v1": [
            ("supplier", "supplier_name", "supplier_address", None, None),
            ("customer", "receiver_name", "receiver_address", None, None),
        ],
        "proof_of_delivery_v1": [
            ("supplier", "sender_name", None, None, None),
            ("customer", "receiver_name", "receiver_address", None, None),
        ],
        "receipt_v1": [
            ("supplier", "payee_name", "payee_address", None, None),
            ("customer", "payer_name", "payer_address", None, None),
        ],
        "payment_confirmation_v1": [
            ("supplier", "payee_name", None, None, None),
            ("customer", "payer_name", None, None, None),
        ],
        "expense_v1": [
            ("supplier", "employee_name", None, None, None),
            ("customer", None, None, None, None),  # expense has no customer
        ],
        "contract_v1": [
            ("supplier", "party_a_name", "party_a_address", "party_a_tax_id", None),
            ("customer", "party_b_name", "party_b_address", "party_b_tax_id", None),
        ],
        "service_agreement_v1": [
            (
                "supplier",
                "service_provider_name",
                "service_provider_address",
                "service_provider_tax_id",
                None,
            ),
            ("customer", "client_name", "client_address", "client_tax_id", None),
        ],
    }

    roles = role_fields.get(schema_name, [])
    if not roles:
        return candidates

    # Get field extractions for provenance
    field_extractions = (
        session.execute(
            select(FieldExtraction).where(FieldExtraction.structured_extraction_id == extraction.id)
        )
        .scalars()
        .all()
    )

    # Build field provenance map
    field_provenance = {}
    for fe in field_extractions:
        field_provenance[fe.field_name] = {
            "source_page": fe.source_page,
            "source_bbox": fe.source_bbox,
            "source_snippet": fe.source_snippet,
            "extraction_method": fe.extraction_method,
            "provider": fe.provider,
            "confidence": fe.confidence,
        }

    # Get classification for role hints
    session.execute(
        select(DocumentClassification)
        .where(DocumentClassification.ocr_job_id == extraction.ocr_job_id)
        .order_by(DocumentClassification.created_at.desc())
    ).scalar_one_or_none()

    for role_name, name_field, addr_field, tax_field, reg_field in roles:
        raw_name = extraction_data.get(name_field)
        if not raw_name:
            continue

        # Normalize the identity data
        normalized = normalize_entity_data(
            legal_name=raw_name,
            addresses=[extraction_data.get(addr_field)]
            if extraction_data.get(addr_field)
            else None,
            tax_ids=[
                {
                    "type": "tax_id",
                    "value": extraction_data.get(tax_field, ""),
                    "jurisdiction": "auto",
                }
            ]
            if extraction_data.get(tax_field)
            else None,
            identifiers=[
                {
                    "type": "registration",
                    "value": extraction_data.get(reg_field, ""),
                    "jurisdiction": "auto",
                }
            ]
            if extraction_data.get(reg_field)
            else None,
        )

        # Create candidate
        candidate = IdentityCandidate(
            organization_id=organization_id,
            document_id=document_id,
            structured_extraction_id=extraction.id,
            extraction_revision=extraction.revision if hasattr(extraction, "revision") else 1,
            candidate_role=role_name,
            raw_name=raw_name,
            normalized_name=normalized.legal_name.normalized if normalized.legal_name else "",
            raw_address=extraction_data.get(addr_field),
            normalized_address=normalized.addresses[0].normalized_full
            if normalized.addresses
            else None,
            raw_tax_id=extraction_data.get(tax_field),
            normalized_tax_id=normalized.tax_ids[0].normalized if normalized.tax_ids else None,
            raw_registration_number=extraction_data.get(reg_field),
            raw_email=None,
            raw_phone=None,
            # Provenance
            source_page=field_provenance.get(name_field, {}).get("source_page"),
            source_bbox=field_provenance.get(name_field, {}).get("source_bbox"),
            source_snippet=field_provenance.get(name_field, {}).get("source_snippet"),
            extraction_confidence=field_provenance.get(name_field, {}).get("confidence"),
        )

        candidates.append(candidate)

    # Bulk insert
    if candidates:
        session.add_all(candidates)
        session.flush()

    return candidates
