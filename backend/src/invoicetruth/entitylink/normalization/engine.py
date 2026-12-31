"""EntityLink normalization engine orchestration.

P08-007 — Identity Data Normalization Engine

Coordinates all normalization functions for entity identity data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from invoicetruth.entitylink.normalization.address import (
    AddressNormalizationResult,
    normalize_address,
)
from invoicetruth.entitylink.normalization.email import (
    EmailNormalizationResult,
    normalize_email,
)
from invoicetruth.entitylink.normalization.identifier import (
    IdentifierNormalizationResult,
    normalize_identifier,
)
from invoicetruth.entitylink.normalization.name import (
    BusinessNameNormalizationResult,
    normalize_business_name,
)
from invoicetruth.entitylink.normalization.phone import (
    PhoneNormalizationResult,
    normalize_phone,
)
from invoicetruth.entitylink.normalization.tax_id import (
    TaxIdNormalizationResult,
    normalize_tax_id,
)


@dataclass(frozen=True)
class NormalizationResult:
    """Complete normalization result for entity identity data."""

    # Name
    legal_name: BusinessNameNormalizationResult | None = None
    aliases: list[BusinessNameNormalizationResult] = field(default_factory=list)

    # Addresses
    addresses: list[AddressNormalizationResult] = field(default_factory=list)

    # Contact
    phones: list[PhoneNormalizationResult] = field(default_factory=list)
    emails: list[EmailNormalizationResult] = field(default_factory=list)

    # Identifiers
    tax_ids: list[TaxIdNormalizationResult] = field(default_factory=list)
    identifiers: list[IdentifierNormalizationResult] = field(default_factory=list)

    # Overall quality
    overall_confidence: float = 0.0
    warnings: list[str] = field(default_factory=list)


def normalize_entity_data(
    *,
    legal_name: str | None = None,
    aliases: list[str] | None = None,
    addresses: list[dict[str, Any]] | None = None,
    phones: list[str] | None = None,
    emails: list[str] | None = None,
    tax_ids: list[dict[str, str]] | None = None,
    identifiers: list[dict[str, str]] | None = None,
) -> NormalizationResult:
    """Normalize all provided entity identity data.

    Args:
        legal_name: Entity legal name
        aliases: List of alias/trading names
        addresses: List of address dicts with keys: line1, line2, city, state, postal_code, country
        phones: List of phone numbers
        emails: List of email addresses
        tax_ids: List of dicts with keys: type, value, jurisdiction
        identifiers: List of dicts with keys: type, value, jurisdiction

    Returns:
        NormalizationResult with all normalized values and confidence scores.
    """
    result = NormalizationResult()
    confidence_scores: list[float] = []
    warnings: list[str] = []

    # Legal name
    if legal_name:
        name_result = normalize_business_name(legal_name)
        result = NormalizationResult(
            legal_name=name_result,
            aliases=result.aliases,
            addresses=result.addresses,
            phones=result.phones,
            emails=result.emails,
            tax_ids=result.tax_ids,
            identifiers=result.identifiers,
            overall_confidence=0.0,
            warnings=result.warnings,
        )
        confidence_scores.append(name_result.confidence)
        if name_result.warning:
            warnings.append(f"Legal name: {name_result.warning}")

    # Aliases
    if aliases:
        alias_results = []
        for alias in aliases:
            alias_result = normalize_business_name(alias)
            alias_results.append(alias_result)
            confidence_scores.append(alias_result.confidence)
            if alias_result.warning:
                warnings.append(f"Alias '{alias}': {alias_result.warning}")
        result = NormalizationResult(
            legal_name=result.legal_name,
            aliases=alias_results,
            addresses=result.addresses,
            phones=result.phones,
            emails=result.emails,
            tax_ids=result.tax_ids,
            identifiers=result.identifiers,
            overall_confidence=0.0,
            warnings=warnings,
        )

    # Addresses
    address_results = []
    if addresses:
        for addr in addresses:
            addr_result = normalize_address(
                line1=addr.get("line1", ""),
                line2=addr.get("line2"),
                city=addr.get("city", ""),
                state=addr.get("state"),
                postal_code=addr.get("postal_code"),
                country=addr.get("country", ""),
            )
            address_results.append(addr_result)
            confidence_scores.append(addr_result.confidence)
            if addr_result.warning:
                warnings.append(f"Address: {addr_result.warning}")
    result = NormalizationResult(
        legal_name=result.legal_name,
        aliases=result.aliases,
        addresses=address_results,
        phones=result.phones,
        emails=result.emails,
        tax_ids=result.tax_ids,
        identifiers=result.identifiers,
        overall_confidence=0.0,
        warnings=warnings,
    )

    # Phones
    phone_results = []
    if phones:
        for phone in phones:
            phone_result = normalize_phone(phone)
            phone_results.append(phone_result)
            confidence_scores.append(phone_result.confidence)
            if phone_result.warning:
                warnings.append(f"Phone '{phone}': {phone_result.warning}")
    result = NormalizationResult(
        legal_name=result.legal_name,
        aliases=result.aliases,
        addresses=result.addresses,
        phones=phone_results,
        emails=result.emails,
        tax_ids=result.tax_ids,
        identifiers=result.identifiers,
        overall_confidence=0.0,
        warnings=warnings,
    )

    # Emails
    email_results = []
    if emails:
        for email in emails:
            email_result = normalize_email(email)
            email_results.append(email_result)
            confidence_scores.append(email_result.confidence)
            if email_result.warning:
                warnings.append(f"Email '{email}': {email_result.warning}")
    result = NormalizationResult(
        legal_name=result.legal_name,
        aliases=result.aliases,
        addresses=result.addresses,
        phones=result.phones,
        emails=email_results,
        tax_ids=result.tax_ids,
        identifiers=result.identifiers,
        overall_confidence=0.0,
        warnings=warnings,
    )

    # Tax IDs
    tax_id_results = []
    if tax_ids:
        for tax_id in tax_ids:
            tax_result = normalize_tax_id(
                value=tax_id.get("value", ""),
                identifier_type=tax_id.get("type", "tax_id"),
                jurisdiction=tax_id.get("jurisdiction"),
            )
            tax_id_results.append(tax_result)
            confidence_scores.append(tax_result.confidence)
            if tax_result.warning:
                warnings.append(f"Tax ID '{tax_id.get('value')}': {tax_result.warning}")
    result = NormalizationResult(
        legal_name=result.legal_name,
        aliases=result.aliases,
        addresses=result.addresses,
        phones=result.phones,
        emails=result.emails,
        tax_ids=tax_id_results,
        identifiers=result.identifiers,
        overall_confidence=0.0,
        warnings=warnings,
    )

    # Other identifiers
    identifier_results = []
    if identifiers:
        for ident in identifiers:
            ident_result = normalize_identifier(
                value=ident.get("value", ""),
                identifier_type=ident.get("type", "custom"),
                jurisdiction=ident.get("jurisdiction"),
            )
            identifier_results.append(ident_result)
            confidence_scores.append(ident_result.confidence)
            if ident_result.warning:
                warnings.append(f"Identifier '{ident.get('value')}': {ident_result.warning}")
    result = NormalizationResult(
        legal_name=result.legal_name,
        aliases=result.aliases,
        addresses=result.addresses,
        phones=result.phones,
        emails=result.emails,
        tax_ids=result.tax_ids,
        identifiers=identifier_results,
        overall_confidence=0.0,
        warnings=warnings,
    )

    # Overall confidence (average of all scores)
    if confidence_scores:
        result = NormalizationResult(
            legal_name=result.legal_name,
            aliases=result.aliases,
            addresses=result.addresses,
            phones=result.phones,
            emails=result.emails,
            tax_ids=result.tax_ids,
            identifiers=result.identifiers,
            overall_confidence=sum(confidence_scores) / len(confidence_scores),
            warnings=warnings,
        )

    return result
