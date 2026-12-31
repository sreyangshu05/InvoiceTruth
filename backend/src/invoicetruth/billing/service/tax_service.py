"""Tax Service.

P19-028 — Tax Calculation & Jurisdiction Configuration.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    GSTSupplyType,
    TaxConfiguration,
    TaxExemption,
    TaxJurisdiction,
    TaxRate,
)
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.db.models import Organization


class TaxService:
    """Tax calculation and configuration service."""

    def __init__(self, session) -> None:
        self._session = session

    # =========================================================================
    # TAX CONFIGURATION
    # =========================================================================

    def get_tax_configuration(self, organization_id: UUID) -> TaxConfiguration | None:
        """Get tax configuration for an organization."""
        return self._session.get(TaxConfiguration, organization_id)

    def create_tax_configuration(
        self,
        organization_id: UUID,
        tax_inclusive: bool = False,
        default_tax_rate: Decimal | None = None,
        default_tax_code: str | None = None,
        tax_jurisdiction: str = "india",
        gstin: str | None = None,
        pan: str | None = None,
        tax_exempt: bool = False,
        tax_exempt_reason: str | None = None,
        tax_exempt_certificate: str | None = None,
        tax_exempt_expires: date | None = None,
        place_of_supply: str | None = None,
        is_sez: bool = False,
        sez_zone: str | None = None,
        is_export_oriented: bool = False,
        default_hsn_code: str | None = None,
        default_sac_code: str | None = None,
        custom_tax_rates: dict[str, Any] | None = None,
        created_by: UUID | None = None,
    ) -> TaxConfiguration:
        """Create or update tax configuration for an organization."""
        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        # Validate GSTIN format if provided
        if gstin:
            import re

            if not re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$", gstin):
                raise AppError(
                    status=400,
                    code="invalid_gstin",
                    title="Invalid GSTIN",
                    detail="GSTIN format is invalid",
                )

        config = self._session.get(TaxConfiguration, organization_id)

        if config:
            # Update existing
            config.tax_inclusive = tax_inclusive
            config.default_tax_rate = default_tax_rate
            config.default_tax_code = default_tax_code
            config.tax_jurisdiction = tax_jurisdiction
            config.gstin = gstin
            config.pan = pan
            config.tax_exempt = tax_exempt
            config.tax_exempt_reason = tax_exempt_reason
            config.tax_exempt_certificate = tax_exempt_certificate
            config.tax_exempt_expires = tax_exempt_expires
            config.place_of_supply = place_of_supply
            config.is_sez = is_sez
            config.sez_zone = sez_zone
            config.is_export_oriented = is_export_oriented
            config.default_hsn_code = default_hsn_code
            config.default_sac_code = default_sac_code
            config.custom_tax_rates = custom_tax_rates
            config.updated_at = datetime.now(UTC)
            config.updated_by = created_by
        else:
            config = TaxConfiguration(
                id=new_id(),
                organization_id=organization_id,
                tax_inclusive=tax_inclusive,
                default_tax_rate=default_tax_rate,
                default_tax_code=default_tax_code,
                tax_jurisdiction=tax_jurisdiction,
                gstin=gstin,
                pan=pan,
                tax_exempt=tax_exempt,
                tax_exempt_reason=tax_exempt_reason,
                tax_exempt_certificate=tax_exempt_certificate,
                tax_exempt_expires=tax_exempt_expires,
                place_of_supply=place_of_supply,
                is_sez=is_sez,
                sez_zone=sez_zone,
                is_export_oriented=is_export_oriented,
                default_hsn_code=default_hsn_code,
                default_sac_code=default_sac_code,
                custom_tax_rates=custom_tax_rates or {},
                created_by=created_by or UUID("00000000-0000-0000-0000-000000000000"),
            )
            self._session.add(config)

        self._session.flush()
        return config

    def update_tax_configuration(
        self,
        organization_id: UUID,
        **kwargs,
    ) -> TaxConfiguration:
        """Update tax configuration."""
        config = self.get_tax_configuration(organization_id)
        if not config:
            raise AppError(
                status=404,
                code="tax_config_not_found",
                title="Tax configuration not found",
                detail="Tax configuration not found for organization",
            )

        for key, value in kwargs.items():
            if hasattr(config, key):
                setattr(config, key, value)

        config.updated_at = datetime.now(UTC)
        self._session.flush()
        return config

    def validate_gstin(self, gstin: str) -> bool:
        """Validate GSTIN format and checksum."""
        import re

        # Basic format validation
        if not re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$", gstin):
            return False

        # TODO: Implement checksum validation
        return True

    def verify_gstin(self, gstin: str) -> dict[str, Any]:
        """Verify GSTIN with government portal (placeholder)."""
        # In production, this would call the GST API
        is_valid = self.validate_gstin(gstin)
        return {
            "valid": is_valid,
            "gstin": gstin,
            "verified_at": datetime.now(UTC).isoformat() if is_valid else None,
        }

    # =========================================================================
    # TAX RATES
    # =========================================================================

    def get_tax_rate(
        self,
        jurisdiction: str,
        tax_type: str,
        supply_type: str = "services",
    ) -> TaxRate | None:
        """Get tax rate for jurisdiction, type, and supply type."""
        return self._session.scalar(
            select(TaxRate).where(
                TaxRate.jurisdiction == jurisdiction,
                TaxRate.tax_type == tax_type,
                TaxRate.is_active.is_(True),
            )
        )

    def get_tax_rates(
        self,
        jurisdiction: str | None = None,
        tax_type: str | None = None,
        is_active: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> list[TaxRate]:
        """Get tax rates with optional filters."""
        query = select(TaxRate).where(TaxRate.is_active == is_active)

        if jurisdiction:
            query = query.where(TaxRate.jurisdiction == jurisdiction)
        if tax_type:
            query = query.where(TaxRate.tax_type == tax_type)

        query = query.order_by(TaxRate.jurisdiction, TaxRate.tax_type).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def create_tax_rate(
        self,
        jurisdiction: str,
        tax_type: str,
        rate: Decimal,
        name: str,
        description: str | None = None,
        hsn_code: str | None = None,
        sac_code: str | None = None,
        applicable_from: date | None = None,
        applicable_to: date | None = None,
        is_default: bool = False,
    ) -> TaxRate:
        """Create a new tax rate."""
        if rate < 0 or rate > 1:
            raise AppError(
                status=400,
                code="invalid_rate",
                title="Invalid tax rate",
                detail="Tax rate must be between 0 and 1",
            )

        if jurisdiction not in ("india", "us", "eu", "uk", "singapore", "australia"):
            raise AppError(
                status=400,
                code="invalid_jurisdiction",
                title="Invalid jurisdiction",
                detail="Unsupported jurisdiction",
            )

        if tax_type not in ("cgst", "sgst", "igst", "vat", "gst", "sales_tax"):
            raise AppError(
                status=400,
                code="invalid_tax_type",
                title="Invalid tax type",
                detail="Unsupported tax type",
            )

        if applicable_from is None:
            applicable_from = date.today()

        tax_rate = TaxRate(
            id=new_id(),
            jurisdiction=jurisdiction,
            tax_type=tax_type,
            rate=rate,
            name=name,
            description=description,
            hsn_code=hsn_code,
            sac_code=sac_code,
            applicable_from=applicable_from,
            applicable_to=applicable_to,
            is_default=is_default,
            is_active=True,
        )

        self._session.add(tax_rate)
        self._session.flush()
        return tax_rate

    def update_tax_rate(
        self,
        rate_id: UUID,
        rate: Decimal | None = None,
        name: str | None = None,
        description: str | None = None,
        is_active: bool | None = None,
    ) -> TaxRate:
        """Update a tax rate."""
        tax_rate = self._session.get(TaxRate, rate_id)
        if not tax_rate:
            raise AppError(
                status=404,
                code="tax_rate_not_found",
                title="Tax rate not found",
                detail="Tax rate not found",
            )

        if rate is not None:
            if rate < 0 or rate > 1:
                raise AppError(
                    status=400,
                    code="invalid_rate",
                    title="Invalid tax rate",
                    detail="Tax rate must be between 0 and 1",
                )
            tax_rate.rate = rate

        if name is not None:
            tax_rate.name = name
        if description is not None:
            tax_rate.description = description
        if is_active is not None:
            tax_rate.is_active = is_active

        tax_rate.updated_at = datetime.now(UTC)
        self._session.flush()
        return tax_rate

    def delete_tax_rate(self, rate_id: UUID) -> bool:
        """Delete a tax rate (soft delete)."""
        tax_rate = self._session.get(TaxRate, rate_id)
        if not tax_rate:
            raise AppError(
                status=404,
                code="tax_rate_not_found",
                title="Tax rate not found",
                detail="Tax rate not found",
            )

        tax_rate.is_active = False
        self._session.flush()
        return True

    # =========================================================================
    # TAX JURISDICTIONS
    # =========================================================================

    def create_tax_jurisdiction(
        self,
        jurisdiction: str,
        code: str,
        name: str,
        country_code: str = "IN",
        state_code: str | None = None,
        gst_state_code: str | None = None,
        is_union_territory: bool = False,
        is_sez: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> TaxJurisdiction:
        """Create a tax jurisdiction."""
        jurisdiction_obj = TaxJurisdiction(
            id=new_id(),
            jurisdiction=jurisdiction,
            code=code.upper(),
            name=name,
            country_code=country_code,
            state_code=state_code,
            gst_state_code=gst_state_code,
            is_union_territory=is_union_territory,
            is_sez=is_sez,
            metadata=metadata or {},
        )

        self._session.add(jurisdiction_obj)
        self._session.flush()
        return jurisdiction_obj

    def get_tax_jurisdiction(self, jurisdiction: str, code: str) -> TaxJurisdiction | None:
        """Get tax jurisdiction by code."""
        return self._session.scalar(
            select(TaxJurisdiction).where(
                TaxJurisdiction.jurisdiction == jurisdiction,
                TaxJurisdiction.code == code.upper(),
            )
        )

    def list_tax_jurisdictions(
        self,
        jurisdiction: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[TaxJurisdiction]:
        """List tax jurisdictions."""
        query = select(TaxJurisdiction)

        if jurisdiction:
            query = query.where(TaxJurisdiction.jurisdiction == jurisdiction)

        query = query.order_by(TaxJurisdiction.name).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    # =========================================================================
    # GST SUPPLY TYPES
    # =========================================================================

    def create_gst_supply_type(
        self,
        supply_type: str,
        name: str,
        description: str | None = None,
        default_rate: Decimal = Decimal("0.18"),
        cgst_rate: Decimal | None = None,
        sgst_rate: Decimal | None = None,
        igst_rate: Decimal | None = None,
        cgst_rate_reverse: Decimal | None = None,
        sgst_rate_reverse: Decimal | None = None,
        igst_rate_reverse: Decimal | None = None,
        hsn_code: str | None = None,
        sac_code: str | None = None,
    ) -> GSTSupplyType:
        """Create a GST supply type."""
        if supply_type not in ("goods", "services", "exports", "sez", "exempt"):
            raise AppError(
                status=400,
                code="invalid_supply_type",
                title="Invalid supply type",
                detail="Supply type must be one of: goods, services, exports, sez, exempt",
            )

        if default_rate < 0 or default_rate > 1:
            raise AppError(
                status=400,
                code="invalid_rate",
                title="Invalid default rate",
                detail="Default rate must be between 0 and 1",
            )

        supply = GSTSupplyType(
            id=new_id(),
            supply_type=supply_type,
            name=name,
            description=description,
            default_rate=default_rate,
            cgst_rate=cgst_rate,
            sgst_rate=sgst_rate,
            igst_rate=igst_rate,
            cgst_rate_reverse=cgst_rate_reverse,
            sgst_rate_reverse=sgst_rate_reverse,
            igst_rate_reverse=igst_rate_reverse,
            hsn_code=hsn_code,
            sac_code=sac_code,
            is_active=True,
        )

        self._session.add(supply)
        self._session.flush()
        return supply

    def get_gst_supply_types(self, is_active: bool = True) -> list[GSTSupplyType]:
        """Get all GST supply types."""
        query = select(GSTSupplyType).where(GSTSupplyType.is_active == is_active)
        query = query.order_by(GSTSupplyType.name)
        return list(self._session.scalars(query).all())

    def get_gst_rate(
        self,
        supply_type: str,
        from_state: str,
        to_state: str,
        is_export: bool = False,
        is_sez: bool = False,
    ) -> dict[str, Any]:
        """Get GST rate breakdown for a transaction."""
        supply = self._session.scalar(
            select(GSTSupplyType).where(
                GSTSupplyType.supply_type == supply_type,
                GSTSupplyType.is_active.is_(True),
            )
        )

        if not supply:
            raise AppError(
                status=404,
                code="supply_type_not_found",
                title="GST supply type not found",
                detail=f"GST supply type '{supply_type}' not found",
            )

        # Determine GST type
        if is_export:
            gst_type = "export"
            rate = Decimal("0.00")
        elif is_sez:
            gst_type = "sez"
            rate = Decimal("0.00")
        elif from_state == to_state:
            gst_type = "intra_state"
            rate = supply.default_rate
        else:
            gst_type = "inter_state"
            rate = supply.default_rate

        # Calculate tax breakdown
        if gst_type == "intra_state":
            cgst = supply.cgst_rate or (rate / 2)
            sgst = supply.sgst_rate or (rate / 2)
            igst = Decimal("0.00")
        elif gst_type == "inter_state":
            cgst = Decimal("0.00")
            sgst = Decimal("0.00")
            igst = supply.igst_rate or rate
        else:
            cgst = Decimal("0.00")
            sgst = Decimal("0.00")
            igst = Decimal("0.00")

        return {
            "gst_type": gst_type,
            "rate": rate,
            "cgst": cgst.quantize(Decimal("0.0001")),
            "sgst": sgst.quantize(Decimal("0.0001")),
            "igst": igst.quantize(Decimal("0.0001")),
            "total_rate": rate,
            "hsn_code": supply.hsn_code,
            "sac_code": supply.sac_code,
        }

    # =========================================================================
    # TAX EXEMPTIONS
    # =========================================================================

    def create_tax_exemption(
        self,
        organization_id: UUID,
        exemption_type: str,
        certificate_number: str | None = None,
        certificate_expiry: date | None = None,
        authority: str | None = None,
        description: str | None = None,
        applicable_from: date | None = None,
        applicable_to: date | None = None,
    ) -> TaxExemption:
        """Create a tax exemption for an organization."""
        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        if exemption_type not in ("exempt", "sez", "export", "reverse_charge", "composition"):
            raise AppError(
                status=400,
                code="invalid_exemption_type",
                title="Invalid exemption type",
                detail=(
                    "Exemption type must be one of: exempt, sez, "
                    "export, reverse_charge, composition"
                ),
            )

        if applicable_from is None:
            applicable_from = date.today()

        exemption = TaxExemption(
            id=new_id(),
            organization_id=organization_id,
            exemption_type=exemption_type,
            certificate_number=certificate_number,
            certificate_expiry=certificate_expiry,
            authority=authority,
            description=description,
            applicable_from=applicable_from,
            applicable_to=applicable_to,
            is_active=True,
        )

        self._session.add(exemption)
        self._session.flush()
        return exemption

    def get_tax_exemptions(
        self,
        organization_id: UUID,
        is_active: bool = True,
    ) -> list[TaxExemption]:
        """Get tax exemptions for an organization."""
        query = select(TaxExemption).where(
            TaxExemption.organization_id == organization_id,
        )

        if is_active is not None:
            query = query.where(TaxExemption.is_active == is_active)

        query = query.order_by(TaxExemption.created_at.desc())
        return list(self._session.scalars(query).all())

    def revoke_tax_exemption(
        self,
        exemption_id: UUID,
    ) -> bool:
        """Revoke a tax exemption."""
        exemption = self._session.get(TaxExemption, exemption_id)
        if not exemption:
            raise AppError(
                status=404,
                code="exemption_not_found",
                title="Tax exemption not found",
                detail="Tax exemption not found",
            )

        exemption.is_active = False
        self._session.flush()
        return True

    # =========================================================================
    # TAX CALCULATION
    # =========================================================================

    def calculate_tax(
        self,
        amount: Decimal,
        organization_id: UUID,
        from_state: str,
        to_state: str,
        supply_type: str = "services",
        is_export: bool = False,
        is_sez: bool = False,
    ) -> dict[str, Any]:
        """Calculate tax for an amount."""
        # Get organization tax config
        config = self.get_tax_configuration(organization_id)

        if config and config.tax_exempt:
            return {
                "taxable_amount": amount,
                "tax_amount": Decimal("0.00"),
                "tax_breakdown": [],
                "total_amount": amount,
                "exempt": True,
                "exemption_reason": config.tax_exempt_reason,
            }

        # Get organization state for place of supply
        from invoicetruth.db.models import Organization

        self._session.get(Organization, organization_id)

        # Determine place of supply
        # For B2B services: location of recipient
        # For this example, use to_state as recipient state

        # Get organization's state (supplier state)

        # Determine supply type for GST
        gst_supply = self._session.scalar(
            select(GSTSupplyType).where(
                GSTSupplyType.supply_type == supply_type,
                GSTSupplyType.is_active.is_(True),
            )
        )

        if not gst_supply:
            # Default to 18% for services
            default_rate = Decimal("0.18")
        else:
            default_rate = gst_supply.default_rate

        # Determine GST type
        if is_export:
            gst_type = "export"
            rate = Decimal("0.00")
        elif from_state == to_state:
            gst_type = "intra_state"
            rate = default_rate
        else:
            gst_type = "inter_state"
            rate = default_rate

        # Calculate tax
        taxable_amount = amount
        tax_amount = (taxable_amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        breakdown = []
        if gst_type == "intra_state":
            cgst = (taxable_amount * (rate / 2)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            sgst = (tax_amount - cgst).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            breakdown.append({"type": "CGST", "rate": float(rate / 2), "amount": cgst})
            breakdown.append({"type": "SGST", "rate": float(rate / 2), "amount": sgst})
        elif gst_type == "inter_state":
            breakdown.append({"type": "IGST", "rate": float(rate), "amount": tax_amount})
        elif gst_type == "export":
            tax_amount = Decimal("0.00")

        total_amount = (taxable_amount + tax_amount).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        return {
            "taxable_amount": taxable_amount,
            "tax_amount": tax_amount,
            "tax_breakdown": breakdown,
            "total_amount": total_amount,
            "gst_type": gst_type,
            "rate": float(rate),
            "exempt": False,
        }

    def calculate_gst(
        self,
        amount: Decimal,
        from_state: str,
        to_state: str,
        supply_type: str = "services",
        is_export: bool = False,
    ) -> dict[str, Any]:
        """Calculate GST for a transaction."""
        # Get supply type config
        supply = self._session.scalar(
            select(GSTSupplyType).where(
                GSTSupplyType.supply_type == supply_type,
                GSTSupplyType.is_active.is_(True),
            )
        )

        if not supply:
            default_rate = Decimal("0.18")
        else:
            default_rate = supply.default_rate

        # Determine GST type
        if is_export:
            gst_type = "export"
            rate = Decimal("0.00")
        elif from_state == to_state:
            gst_type = "intra_state"
            rate = default_rate
        else:
            gst_type = "inter_state"
            rate = default_rate

        # Calculate
        taxable_amount = amount
        tax_amount = (taxable_amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        breakdown = []
        if gst_type == "intra_state":
            cgst = (taxable_amount * (rate / 2)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            sgst = (tax_amount - cgst).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            breakdown = [
                {"type": "CGST", "rate": float(rate / 2), "amount": cgst},
                {"type": "SGST", "rate": float(rate / 2), "amount": sgst},
            ]
        elif gst_type == "inter_state":
            breakdown = [
                {"type": "IGST", "rate": float(rate), "amount": tax_amount},
            ]
        elif gst_type == "export":
            tax_amount = Decimal("0.00")
            breakdown = []

        total_amount = (taxable_amount + tax_amount).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        return {
            "taxable_amount": taxable_amount,
            "tax_amount": tax_amount,
            "tax_breakdown": breakdown,
            "total_amount": total_amount,
            "gst_type": gst_type,
            "rate": float(rate),
        }

    def get_applicable_tax_rate(
        self,
        organization_id: UUID,
        from_state: str,
        to_state: str,
        supply_type: str = "services",
    ) -> Decimal:
        """Get applicable tax rate for a transaction."""
        config = self.get_tax_configuration(organization_id)

        if config and config.tax_exempt:
            return Decimal("0.00")

        if config and config.default_tax_rate:
            base_rate = config.default_tax_rate
        else:
            # Default to 18% GST for services
            base_rate = Decimal("0.18")

        # For intra-state, rate is split between CGST and SGST
        # For inter-state, full rate is IGST
        # The base_rate is the total rate

        return base_rate


def get_tax_service(session: Session) -> TaxService:
    """Dependency injection for TaxService."""
    return TaxService(session)
