"""Billing Tax API Routes.

P19-028 — Tax Calculation & Jurisdiction Configuration.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.service.tax_service import TaxService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing", tags=["billing-tax"])


# =============================================================================
# SCHEMAS
# =============================================================================


class TaxConfigurationResponse(BaseModel):
    id: UUID
    organization_id: UUID
    tax_inclusive: bool
    default_tax_rate: str | None
    default_tax_code: str | None
    tax_jurisdiction: str
    gstin: str | None
    gstin_verified: bool
    gstin_verified_at: str | None
    pan: str | None
    tax_exempt: bool
    tax_exempt_reason: str | None
    tax_exempt_certificate: str | None
    tax_exempt_expires: str | None
    place_of_supply: str | None
    is_sez: bool
    sez_zone: str | None
    is_export_oriented: bool
    default_hsn_code: str | None
    default_sac_code: str | None
    custom_tax_rates: dict[str, Any] | None
    created_at: str
    updated_at: str


class TaxConfigurationCreateRequest(BaseModel):
    tax_inclusive: bool = False
    default_tax_rate: Decimal | None = Field(default=None, ge=0, le=1)
    default_tax_code: str | None = None
    tax_jurisdiction: str = "india"
    gstin: str | None = None
    pan: str | None = None
    tax_exempt: bool = False
    tax_exempt_reason: str | None = None
    tax_exempt_certificate: str | None = None
    tax_exempt_expires: date | None = None
    place_of_supply: str | None = None
    is_sez: bool = False
    sez_zone: str | None = None
    is_export_oriented: bool = False
    default_hsn_code: str | None = None
    default_sac_code: str | None = None
    custom_tax_rates: dict[str, Any] | None = None


class TaxConfigurationUpdateRequest(BaseModel):
    tax_inclusive: bool | None = None
    default_tax_rate: Decimal | None = Field(default=None, ge=0, le=1)
    default_tax_code: str | None = None
    tax_jurisdiction: str | None = None
    gstin: str | None = None
    pan: str | None = None
    tax_exempt: bool | None = None
    tax_exempt_reason: str | None = None
    tax_exempt_certificate: str | None = None
    tax_exempt_expires: date | None = None
    place_of_supply: str | None = None
    is_sez: bool | None = None
    sez_zone: str | None = None
    is_export_oriented: bool | None = None
    default_hsn_code: str | None = None
    default_sac_code: str | None = None
    custom_tax_rates: dict[str, Any] | None = None


class TaxRateResponse(BaseModel):
    id: UUID
    jurisdiction: str
    tax_type: str
    rate: str
    name: str
    description: str | None
    hsn_code: str | None
    sac_code: str | None
    applicable_from: str
    applicable_to: str | None
    is_default: bool
    is_active: bool
    created_at: str
    updated_at: str


class TaxRateCreateRequest(BaseModel):
    jurisdiction: str = Field(pattern="^(india|us|eu|uk|singapore|australia)$")
    tax_type: str = Field(pattern="^(cgst|sgst|igst|vat|gst|sales_tax)$")
    rate: Decimal = Field(gt=0, le=1)
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    hsn_code: str | None = None
    sac_code: str | None = None
    applicable_from: date | None = None
    applicable_to: date | None = None
    is_default: bool = False


class TaxRateUpdateRequest(BaseModel):
    rate: Decimal | None = Field(default=None, gt=0, le=1)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    is_active: bool | None = None


class TaxJurisdictionResponse(BaseModel):
    id: UUID
    jurisdiction: str
    code: str
    name: str
    country_code: str
    state_code: str | None
    gst_state_code: str | None
    is_union_territory: bool
    is_sez: bool
    created_at: str
    updated_at: str


class TaxJurisdictionCreateRequest(BaseModel):
    jurisdiction: str = Field(pattern="^(india|us|eu|uk|singapore|australia)$")
    code: str = Field(min_length=1, max_length=10)
    name: str = Field(min_length=1, max_length=100)
    country_code: str = "IN"
    state_code: str | None = None
    gst_state_code: str | None = None
    is_union_territory: bool = False
    is_sez: bool = False


class GSTSupplyTypeResponse(BaseModel):
    id: UUID
    supply_type: str
    name: str
    description: str | None
    default_rate: str
    cgst_rate: str | None
    sgst_rate: str | None
    igst_rate: str | None
    cgst_rate_reverse: str | None
    sgst_rate_reverse: str | None
    igst_rate_reverse: str | None
    hsn_code: str | None
    sac_code: str | None
    is_active: bool


class GSTSupplyTypeCreateRequest(BaseModel):
    supply_type: str = Field(pattern="^(goods|services|exports|sez|exempt)$")
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    default_rate: Decimal = Field(ge=0, le=1)
    cgst_rate: Decimal | None = None
    sgst_rate: Decimal | None = None
    igst_rate: Decimal | None = None
    cgst_rate_reverse: Decimal | None = None
    sgst_rate_reverse: Decimal | None = None
    igst_rate_reverse: Decimal | None = None
    hsn_code: str | None = None
    sac_code: str | None = None


class TaxCalculationRequest(BaseModel):
    amount: Decimal = Field(gt=0)
    from_state: str = Field(min_length=2, max_length=50)
    to_state: str = Field(min_length=2, max_length=50)
    supply_type: str = "services"
    is_export: bool = False
    is_sez: bool = False


class TaxCalculationResponse(BaseModel):
    taxable_amount: str
    tax_amount: str
    tax_breakdown: list[dict[str, Any]]
    total_amount: str
    gst_type: str
    rate: float
    exempt: bool
    exemption_reason: str | None


class GSTVerificationResponse(BaseModel):
    valid: bool
    gstin: str
    verified_at: str | None


class TaxExemptionResponse(BaseModel):
    id: UUID
    organization_id: UUID
    exemption_type: str
    certificate_number: str | None
    certificate_expiry: str | None
    authority: str | None
    description: str | None
    applicable_from: str
    applicable_to: str | None
    is_active: bool
    created_at: str
    updated_at: str


class TaxExemptionCreateRequest(BaseModel):
    organization_id: UUID
    exemption_type: str = Field(pattern="^(exempt|sez|export|reverse_charge|composition)$")
    certificate_number: str | None = None
    certificate_expiry: date | None = None
    authority: str | None = None
    description: str | None = None
    applicable_from: date | None = None
    applicable_to: date | None = None


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_tax_service(
    db: Session = Depends(get_session),
) -> TaxService:
    return TaxService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# TAX CONFIGURATION ENDPOINTS
# =========================================================================

router = APIRouter(prefix="/api/v1/billing", tags=["billing-tax"])


@router.get("/tax/config", response_model=TaxConfigurationResponse)
def get_tax_configuration(
    request: Request,
    organization_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TaxConfigurationResponse:
    """Get tax configuration for an organization."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.config.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read tax configuration",
        )

    org_id = organization_id or tenant.organization_id

    config = tax_service.get_tax_configuration(org_id)
    if not config:
        raise AppError(
            status=404,
            code="tax_config_not_found",
            title="Tax configuration not found",
            detail="Tax configuration not found for organization",
        )

    return TaxConfigurationResponse(
        id=config.id,
        organization_id=config.organization_id,
        tax_inclusive=config.tax_inclusive,
        default_tax_rate=str(config.default_tax_rate) if config.default_tax_rate else None,
        default_tax_code=config.default_tax_code,
        tax_jurisdiction=config.tax_jurisdiction,
        gstin=config.gstin,
        gstin_verified=config.gstin_verified,
        gstin_verified_at=config.gstin_verified_at.isoformat()
        if config.gstin_verified_at
        else None,
        pan=config.pan,
        tax_exempt=config.tax_exempt,
        tax_exempt_reason=config.tax_exempt_reason,
        tax_exempt_certificate=config.tax_exempt_certificate,
        tax_exempt_expires=config.tax_exempt_expires.isoformat()
        if config.tax_exempt_expires
        else None,
        place_of_supply=config.place_of_supply,
        is_sez=config.is_sez,
        sez_zone=config.sez_zone,
        is_export_oriented=config.is_export_oriented,
        default_hsn_code=config.default_hsn_code,
        default_sac_code=config.default_sac_code,
        custom_tax_rates=config.custom_tax_rates,
        created_at=config.created_at.isoformat(),
        updated_at=config.updated_at.isoformat(),
    )


@router.post("/tax/config", response_model=TaxConfigurationResponse, status_code=201)
def create_tax_configuration(
    request: Request,
    config_data: TaxConfigurationCreateRequest,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TaxConfigurationResponse:
    """Create or update tax configuration for an organization."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.config.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create tax configuration",
        )

    config = tax_service.create_tax_configuration(
        organization_id=tenant.organization_id,
        tax_inclusive=config_data.tax_inclusive,
        default_tax_rate=config_data.default_tax_rate,
        default_tax_code=config_data.default_tax_code,
        tax_jurisdiction=config_data.tax_jurisdiction,
        gstin=config_data.gstin,
        pan=config_data.pan,
        tax_exempt=config_data.tax_exempt,
        tax_exempt_reason=config_data.tax_exempt_reason,
        tax_exempt_certificate=config_data.tax_exempt_certificate,
        tax_exempt_expires=config_data.tax_exempt_expires,
        place_of_supply=config_data.place_of_supply,
        is_sez=config_data.is_sez,
        sez_zone=config_data.sez_zone,
        is_export_oriented=config_data.is_export_oriented,
        default_hsn_code=config_data.default_hsn_code,
        default_sac_code=config_data.default_sac_code,
        custom_tax_rates=config_data.custom_tax_rates,
        created_by=tenant.user_id,
    )

    return TaxConfigurationResponse(
        id=config.id,
        organization_id=config.organization_id,
        tax_inclusive=config.tax_inclusive,
        default_tax_rate=str(config.default_tax_rate) if config.default_tax_rate else None,
        default_tax_code=config.default_tax_code,
        tax_jurisdiction=config.tax_jurisdiction,
        gstin=config.gstin,
        gstin_verified=config.gstin_verified,
        gstin_verified_at=config.gstin_verified_at.isoformat()
        if config.gstin_verified_at
        else None,
        pan=config.pan,
        tax_exempt=config.tax_exempt,
        tax_exempt_reason=config.tax_exempt_reason,
        tax_exempt_certificate=config.tax_exempt_certificate,
        tax_exempt_expires=config.tax_exempt_expires.isoformat()
        if config.tax_exempt_expires
        else None,
        place_of_supply=config.place_of_supply,
        is_sez=config.is_sez,
        sez_zone=config.sez_zone,
        is_export_oriented=config.is_export_oriented,
        default_hsn_code=config.default_hsn_code,
        default_sac_code=config.default_sac_code,
        custom_tax_rates=config.custom_tax_rates,
        created_at=config.created_at.isoformat(),
        updated_at=config.updated_at.isoformat(),
    )


@router.patch("/tax/config", response_model=TaxConfigurationResponse)
def update_tax_configuration(
    request: Request,
    config_data: TaxConfigurationUpdateRequest,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TaxConfigurationResponse:
    """Update tax configuration."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.config.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update tax configuration",
        )

    config = tax_service.update_tax_configuration(
        organization_id=tenant.organization_id,
        **{k: v for k, v in config_data.model_dump().items() if v is not None},
    )

    return TaxConfigurationResponse(
        id=config.id,
        organization_id=config.organization_id,
        tax_inclusive=config.tax_inclusive,
        default_tax_rate=str(config.default_tax_rate) if config.default_tax_rate else None,
        default_tax_code=config.default_tax_code,
        tax_jurisdiction=config.tax_jurisdiction,
        gstin=config.gstin,
        gstin_verified=config.gstin_verified,
        gstin_verified_at=config.gstin_verified_at.isoformat()
        if config.gstin_verified_at
        else None,
        pan=config.pan,
        tax_exempt=config.tax_exempt,
        tax_exempt_reason=config.tax_exempt_reason,
        tax_exempt_certificate=config.tax_exempt_certificate,
        tax_exempt_expires=config.tax_exempt_expires.isoformat()
        if config.tax_exempt_expires
        else None,
        place_of_supply=config.place_of_supply,
        is_sez=config.is_sez,
        sez_zone=config.sez_zone,
        is_export_oriented=config.is_export_oriented,
        default_hsn_code=config.default_hsn_code,
        default_sac_code=config.default_sac_code,
        custom_tax_rates=config.custom_tax_rates,
        created_at=config.created_at.isoformat(),
        updated_at=config.updated_at.isoformat(),
    )


@router.post("/tax/gstin/verify", response_model=GSTVerificationResponse)
def verify_gstin(
    request: Request,
    gstin: str = Query(..., min_length=15, max_length=15),
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> GSTVerificationResponse:
    """Verify a GSTIN."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.gstin.verify",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot verify GSTIN",
        )

    result = tax_service.verify_gstin(gstin)
    return GSTVerificationResponse(**result)


# =========================================================================
# TAX CALCULATION
# =========================================================================


@router.post("/tax/calculate", response_model=TaxCalculationResponse)
def calculate_tax(
    request: Request,
    calc_data: TaxCalculationRequest,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TaxCalculationResponse:
    """Calculate tax for an amount."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.calculate",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot calculate tax",
        )

    result = tax_service.calculate_tax(
        amount=calc_data.amount,
        organization_id=tenant.organization_id,
        from_state=calc_data.from_state,
        to_state=calc_data.to_state,
        supply_type=calc_data.supply_type,
        is_export=calc_data.is_export,
        is_sez=calc_data.is_sez,
    )

    return TaxCalculationResponse(**result)


@router.post("/tax/calculate-gst", response_model=TaxCalculationResponse)
def calculate_gst(
    request: Request,
    calc_data: TaxCalculationRequest,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TaxCalculationResponse:
    """Calculate GST for a transaction."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.calculate",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot calculate GST",
        )

    result = tax_service.calculate_gst(
        amount=calc_data.amount,
        from_state=calc_data.from_state,
        to_state=calc_data.to_state,
        supply_type=calc_data.supply_type,
        is_export=calc_data.is_export,
    )

    return TaxCalculationResponse(**result)


@router.get("/tax/rate", response_model=dict[str, str])
def get_applicable_tax_rate(
    request: Request,
    from_state: str = Query(..., min_length=2, max_length=50),
    to_state: str = Query(..., min_length=2, max_length=50),
    supply_type: str = Query("services"),
    organization_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, str]:
    """Get applicable tax rate for a transaction."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.rate.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read tax rates",
        )

    org_id = organization_id or tenant.organization_id
    rate = tax_service.get_applicable_tax_rate(org_id, from_state, to_state, supply_type)

    return {"rate": str(rate)}


# =========================================================================
# TAX RATES & JURISDICTIONS
# =========================================================================


@router.get("/tax/rates", response_model=list[TaxRateResponse])
def list_tax_rates(
    request: Request,
    jurisdiction: str | None = Query(None, pattern="^(india|us|eu|uk|singapore|australia)$"),
    tax_type: str | None = Query(None, pattern="^(cgst|sgst|igst|vat|gst|sales_tax)$"),
    is_active: bool = Query(True),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[TaxRateResponse]:
    """List tax rates."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.rate.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read tax rates",
        )

    rates = tax_service.get_tax_rates(
        jurisdiction=jurisdiction,
        tax_type=tax_type,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )

    return [
        TaxRateResponse(
            id=r.id,
            jurisdiction=r.jurisdiction,
            tax_type=r.tax_type,
            rate=str(r.rate),
            name=r.name,
            description=r.description,
            hsn_code=r.hsn_code,
            sac_code=r.sac_code,
            applicable_from=r.applicable_from.isoformat(),
            applicable_to=r.applicable_to.isoformat() if r.applicable_to else None,
            is_default=r.is_default,
            is_active=r.is_active,
            created_at=r.created_at.isoformat(),
            updated_at=r.updated_at.isoformat(),
        )
        for r in rates
    ]


@router.post("/tax/rates", response_model=TaxRateResponse, status_code=201)
def create_tax_rate(
    request: Request,
    rate_data: TaxRateCreateRequest,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TaxRateResponse:
    """Create a tax rate."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.rate.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create tax rates",
        )

    rate = tax_service.create_tax_rate(
        jurisdiction=rate_data.jurisdiction,
        tax_type=rate_data.tax_type,
        rate=rate_data.rate,
        name=rate_data.name,
        description=rate_data.description,
        hsn_code=rate_data.hsn_code,
        sac_code=rate_data.sac_code,
        applicable_from=rate_data.applicable_from,
        applicable_to=rate_data.applicable_to,
        is_default=rate_data.is_default,
    )

    return TaxRateResponse(
        id=rate.id,
        jurisdiction=rate.jurisdiction,
        tax_type=rate.tax_type,
        rate=str(rate.rate),
        name=rate.name,
        description=rate.description,
        hsn_code=rate.hsn_code,
        sac_code=rate.sac_code,
        applicable_from=rate.applicable_from.isoformat(),
        applicable_to=rate.applicable_to.isoformat() if rate.applicable_to else None,
        is_default=rate.is_default,
        is_active=rate.is_active,
        created_at=rate.created_at.isoformat(),
        updated_at=rate.updated_at.isoformat(),
    )


@router.patch("/tax/rates/{rate_id}", response_model=TaxRateResponse)
def update_tax_rate(
    rate_id: UUID,
    request: Request,
    rate_data: TaxRateUpdateRequest,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TaxRateResponse:
    """Update a tax rate."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.rate.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update tax rates",
        )

    rate = tax_service.update_tax_rate(
        rate_id=rate_id,
        rate=rate_data.rate,
        name=rate_data.name,
        description=rate_data.description,
        is_active=rate_data.is_active,
    )

    return TaxRateResponse(
        id=rate.id,
        jurisdiction=rate.jurisdiction,
        tax_type=rate.tax_type,
        rate=str(rate.rate),
        name=rate.name,
        description=rate.description,
        hsn_code=rate.hsn_code,
        sac_code=rate.sac_code,
        applicable_from=rate.applicable_from.isoformat(),
        applicable_to=rate.applicable_to.isoformat() if rate.applicable_to else None,
        is_default=rate.is_default,
        is_active=rate.is_active,
        created_at=rate.created_at.isoformat(),
        updated_at=rate.updated_at.isoformat(),
    )


@router.delete("/tax/rates/{rate_id}", response_model=dict[str, bool])
def delete_tax_rate(
    rate_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Delete a tax rate (soft delete)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.rate.delete",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot delete tax rates",
        )

    deleted = tax_service.delete_tax_rate(rate_id)
    return {"deleted": deleted}


@router.get("/tax/jurisdictions", response_model=list[TaxJurisdictionResponse])
def list_tax_jurisdictions(
    request: Request,
    jurisdiction: str | None = Query(None, pattern="^(india|us|eu|uk|singapore|australia)$"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[TaxJurisdictionResponse]:
    """List tax jurisdictions."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.jurisdiction.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read tax jurisdictions",
        )

    jurisdictions = tax_service.list_tax_jurisdictions(
        jurisdiction=jurisdiction,
        limit=limit,
        offset=offset,
    )

    return [
        TaxJurisdictionResponse(
            id=j.id,
            jurisdiction=j.jurisdiction,
            code=j.code,
            name=j.name,
            country_code=j.country_code,
            state_code=j.state_code,
            gst_state_code=j.gst_state_code,
            is_union_territory=j.is_union_territory,
            is_sez=j.is_sez,
            created_at=j.created_at.isoformat(),
            updated_at=j.updated_at.isoformat(),
        )
        for j in jurisdictions
    ]


@router.post("/tax/jurisdictions", response_model=TaxJurisdictionResponse, status_code=201)
def create_tax_jurisdiction(
    request: Request,
    jurisdiction_data: TaxJurisdictionCreateRequest,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TaxJurisdictionResponse:
    """Create a tax jurisdiction."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.jurisdiction.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create tax jurisdictions",
        )

    jurisdiction = tax_service.create_tax_jurisdiction(
        jurisdiction=jurisdiction_data.jurisdiction,
        code=jurisdiction_data.code,
        name=jurisdiction_data.name,
        country_code=jurisdiction_data.country_code,
        state_code=jurisdiction_data.state_code,
        gst_state_code=jurisdiction_data.gst_state_code,
        is_union_territory=jurisdiction_data.is_union_territory,
        is_sez=jurisdiction_data.is_sez,
    )

    return TaxJurisdictionResponse(
        id=jurisdiction.id,
        jurisdiction=jurisdiction.jurisdiction,
        code=jurisdiction.code,
        name=jurisdiction.name,
        country_code=jurisdiction.country_code,
        state_code=jurisdiction.state_code,
        gst_state_code=jurisdiction.gst_state_code,
        is_union_territory=jurisdiction.is_union_territory,
        is_sez=jurisdiction.is_sez,
        created_at=jurisdiction.created_at.isoformat(),
        updated_at=jurisdiction.updated_at.isoformat(),
    )


# =========================================================================
# GST SUPPLY TYPES
# =========================================================================


@router.get("/tax/gst/supply-types", response_model=list[GSTSupplyTypeResponse])
def list_gst_supply_types(
    request: Request,
    is_active: bool = Query(True),
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[GSTSupplyTypeResponse]:
    """List GST supply types."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.supply_type.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read GST supply types",
        )

    supply_types = tax_service.get_gst_supply_types(is_active)
    return [
        GSTSupplyTypeResponse(
            id=s.id,
            supply_type=s.supply_type,
            name=s.name,
            description=s.description,
            default_rate=str(s.default_rate),
            cgst_rate=str(s.cgst_rate) if s.cgst_rate else None,
            sgst_rate=str(s.sgst_rate) if s.sgst_rate else None,
            igst_rate=str(s.igst_rate) if s.igst_rate else None,
            cgst_rate_reverse=str(s.cgst_rate_reverse) if s.cgst_rate_reverse else None,
            sgst_rate_reverse=str(s.sgst_rate_reverse) if s.sgst_rate_reverse else None,
            igst_rate_reverse=str(s.igst_rate_reverse) if s.igst_rate_reverse else None,
            hsn_code=s.hsn_code,
            sac_code=s.sac_code,
            is_active=s.is_active,
            created_at=s.created_at.isoformat(),
            updated_at=s.updated_at.isoformat(),
        )
        for s in supply_types
    ]


@router.post("/tax/gst/supply-types", response_model=GSTSupplyTypeResponse, status_code=201)
def create_gst_supply_type(
    request: Request,
    supply_data: GSTSupplyTypeCreateRequest,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> GSTSupplyTypeResponse:
    """Create a GST supply type."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.supply_type.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create GST supply types",
        )

    supply = tax_service.create_gst_supply_type(
        supply_type=supply_data.supply_type,
        name=supply_data.name,
        description=supply_data.description,
        default_rate=supply_data.default_rate,
        cgst_rate=supply_data.cgst_rate,
        sgst_rate=supply_data.sgst_rate,
        igst_rate=supply_data.igst_rate,
        cgst_rate_reverse=supply_data.cgst_rate_reverse,
        sgst_rate_reverse=supply_data.sgst_rate_reverse,
        igst_rate_reverse=supply_data.igst_rate_reverse,
        hsn_code=supply_data.hsn_code,
        sac_code=supply_data.sac_code,
    )

    return GSTSupplyTypeResponse(
        id=supply.id,
        supply_type=supply.supply_type,
        name=supply.name,
        description=supply.description,
        default_rate=str(supply.default_rate),
        cgst_rate=str(supply.cgst_rate) if supply.cgst_rate else None,
        sgst_rate=str(supply.sgst_rate) if supply.sgst_rate else None,
        igst_rate=str(supply.igst_rate) if supply.igst_rate else None,
        cgst_rate_reverse=str(supply.cgst_rate_reverse) if supply.cgst_rate_reverse else None,
        sgst_rate_reverse=str(supply.sgst_rate_reverse) if supply.sgst_rate_reverse else None,
        igst_rate_reverse=str(supply.igst_rate_reverse) if supply.igst_rate_reverse else None,
        hsn_code=supply.hsn_code,
        sac_code=supply.sac_code,
        is_active=supply.is_active,
        created_at=supply.created_at.isoformat(),
        updated_at=supply.updated_at.isoformat(),
    )


# =========================================================================
# TAX EXEMPTIONS
# =========================================================================


@router.post("/tax/exemptions", response_model=TaxExemptionResponse, status_code=201)
def create_tax_exemption(
    request: Request,
    exemption_data: TaxExemptionCreateRequest,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TaxExemptionResponse:
    """Create a tax exemption."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.exemption.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create tax exemptions",
        )

    if exemption_data.applicable_from is None:
        exemption_data.applicable_from = date.today()

    exemption = tax_service.create_tax_exemption(
        organization_id=exemption_data.organization_id,
        exemption_type=exemption_data.exemption_type,
        certificate_number=exemption_data.certificate_number,
        certificate_expiry=exemption_data.certificate_expiry,
        authority=exemption_data.authority,
        description=exemption_data.description,
        applicable_from=exemption_data.applicable_from,
        applicable_to=exemption_data.applicable_to,
    )

    return TaxExemptionResponse(
        id=exemption.id,
        organization_id=exemption.organization_id,
        exemption_type=exemption.exemption_type,
        certificate_number=exemption.certificate_number,
        certificate_expiry=exemption.certificate_expiry.isoformat()
        if exemption.certificate_expiry
        else None,
        authority=exemption.authority,
        description=exemption.description,
        applicable_from=exemption.applicable_from.isoformat(),
        applicable_to=exemption.applicable_to.isoformat() if exemption.applicable_to else None,
        is_active=exemption.is_active,
        created_at=exemption.created_at.isoformat(),
        updated_at=exemption.updated_at.isoformat(),
    )


@router.get("/tax/exemptions", response_model=list[TaxExemptionResponse])
def list_tax_exemptions(
    request: Request,
    organization_id: UUID | None = Query(None),
    is_active: bool = Query(True),
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[TaxExemptionResponse]:
    """List tax exemptions."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.exemption.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read tax exemptions",
        )

    org_id = organization_id or tenant.organization_id

    exemptions = tax_service.get_tax_exemptions(org_id, is_active)
    return [
        TaxExemptionResponse(
            id=e.id,
            organization_id=e.organization_id,
            exemption_type=e.exemption_type,
            certificate_number=e.certificate_number,
            certificate_expiry=e.certificate_expiry.isoformat() if e.certificate_expiry else None,
            authority=e.authority,
            description=e.description,
            applicable_from=e.applicable_from.isoformat(),
            applicable_to=e.applicable_to.isoformat() if e.applicable_to else None,
            is_active=e.is_active,
            created_at=e.created_at.isoformat(),
            updated_at=e.updated_at.isoformat(),
        )
        for e in exemptions
    ]


@router.post("/tax/exemptions/{exemption_id}/revoke", response_model=dict[str, bool])
def revoke_tax_exemption(
    exemption_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    tax_service: TaxService = Depends(get_tax_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Revoke a tax exemption."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.tax.exemption.revoke",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot revoke tax exemptions",
        )

    revoked = tax_service.revoke_tax_exemption(exemption_id)
    return {"revoked": revoked}


def get_tax_service(
    db: Session = Depends(get_session),
) -> TaxService:
    return TaxService(db)
