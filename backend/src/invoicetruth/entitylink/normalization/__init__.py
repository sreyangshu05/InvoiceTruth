"""EntityLink identity data normalization engine.

P08-007 — Identity Data Normalization Engine

STATUS: Implemented against the existing InvoiceTruth foundation.

Deterministic normalization for:
- Business names (case, whitespace, punctuation, legal suffixes, abbreviations)
- Addresses (formatting, country/region)
- Phone numbers
- Email addresses
- Tax identifiers (per jurisdiction)
- Unicode and multilingual business names

Preserves both raw and normalized values. Normalization is deterministic,
testable, reversible through preserved source values.
"""

from __future__ import annotations

from .address import AddressNormalizationResult, normalize_address
from .email import EmailNormalizationResult, normalize_email
from .engine import NormalizationResult, normalize_entity_data
from .identifier import IdentifierNormalizationResult, normalize_identifier
from .name import (
    BusinessNameNormalizationResult,
    expand_abbreviations,
    normalize_business_name,
    normalize_legal_suffixes,
)
from .phone import PhoneNormalizationResult, normalize_phone
from .tax_id import TaxIdNormalizationResult, normalize_tax_id

__all__ = [
    "normalize_entity_data",
    "NormalizationResult",
    "normalize_business_name",
    "normalize_legal_suffixes",
    "expand_abbreviations",
    "BusinessNameNormalizationResult",
    "normalize_address",
    "AddressNormalizationResult",
    "normalize_phone",
    "PhoneNormalizationResult",
    "normalize_email",
    "EmailNormalizationResult",
    "normalize_tax_id",
    "TaxIdNormalizationResult",
    "normalize_identifier",
    "IdentifierNormalizationResult",
]
