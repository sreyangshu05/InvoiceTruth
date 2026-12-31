"""BusinessPulse Forecasting Engines API Routes.

P15-031 to P15-033 — Forecasting Engines.

REST API for cash flow forecasting, receivables/payables forecasting,
and supplier performance forecasting.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.businesspulse.service.forecasting_engines import CashFlowForecastingEngine
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/organizations", tags=["businesspulse-forecasting"])


# =============================================================================
# SCHEMAS
# =============================================================================


class ForecastRequest(BaseModel):
    horizon_months: int = Field(3, ge=1, le=12)
    confidence_level: float = Field(0.95, ge=0.8, le=0.99)
    model_type: str = Field(
        "auto",
        pattern="^(auto|arima|prophet|lstm|linear_regression|exponential_smoothing|monte_carlo)$",
    )
    scenario_params: dict[str, Any] | None = None


class ForecastResultItem(BaseModel):
    period_start: str
    period_end: str
    predicted_value: str
    confidence_lower: str | None
    confidence_upper: str | None
    confidence_level: float


class CashFlowForecastResponse(BaseModel):
    forecast_id: UUID
    forecast_type: str
    horizon_months: int
    confidence_level: float
    model_used: str
    model_version: str
    generated_at: datetime
    forecast: list[ForecastResultItem]
    assumptions: dict[str, Any]
    model_metrics: dict[str, Any]
    as_of: datetime


class ForecastListResponse(BaseModel):
    forecasts: list[dict[str, Any]]
    total: int
    as_of: datetime


class ForecastDetailResponse(BaseModel):
    forecast_id: UUID
    forecast_type: str
    horizon: int
    model_type: str
    model_version: str
    confidence_level: float
    status: str
    generated_at: datetime
    validated_at: datetime | None
    assumptions: dict[str, Any]
    scenario_parameters: dict[str, Any] | None
    mae: str | None
    rmse: str | None
    mape: str | None
    as_of: datetime


# P15-032 — Receivables & Payables Forecasting Schemas


class ReceivablesForecastResponse(BaseModel):
    forecast_id: UUID
    forecast_type: str
    horizon_months: int
    confidence_level: float
    model_used: str
    model_version: str
    generated_at: datetime
    forecast: list[ForecastResultItem]
    assumptions: dict[str, Any]
    model_metrics: dict[str, Any]
    as_of: datetime


class PayablesForecastResponse(BaseModel):
    forecast_id: UUID
    forecast_type: str
    horizon_months: int
    confidence_level: float
    model_used: str
    model_version: str
    generated_at: datetime
    forecast: list[ForecastResultItem]
    assumptions: dict[str, Any]
    model_metrics: dict[str, Any]
    as_of: datetime


class ReceivablesForecastRequest(BaseModel):
    horizon_months: int = Field(3, ge=1, le=12)
    confidence_level: float = Field(0.95, ge=0.8, le=0.99)
    model_type: str = Field(
        "auto",
        pattern="^(auto|arima|prophet|lstm|linear_regression|exponential_smoothing|monte_carlo)$",
    )
    scenario_params: dict[str, Any] | None = None


class PayablesForecastRequest(BaseModel):
    horizon_months: int = Field(3, ge=1, le=12)
    confidence_level: float = Field(0.95, ge=0.8, le=0.99)
    model_type: str = Field(
        "auto",
        pattern="^(auto|arima|prophet|lstm|linear_regression|exponential_smoothing|monte_carlo)$",
    )
    scenario_params: dict[str, Any] | None = None


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_cash_flow_forecasting_engine(
    db: Session = Depends(get_session),
) -> CashFlowForecastingEngine:
    return CashFlowForecastingEngine(db)


# =============================================================================
# P15-031 — CASH FLOW FORECASTING ENGINE
# =============================================================================


@router.post(
    "/{organization_id}/businesspulse/forecasting/cash-flow",
    response_model=CashFlowForecastResponse,
)
def generate_cash_flow_forecast(
    organization_id: UUID,
    request: Request,
    payload: ForecastRequest,
    db: Session = Depends(get_session),
    forecasting_engine: CashFlowForecastingEngine = Depends(
        lambda db=Depends(get_session): CashFlowForecastingEngine(db)
    ),
) -> CashFlowForecastResponse:
    """Generate cash flow forecast with confidence intervals."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.forecast.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access cash flow forecasting",
        )

    return forecasting_engine.generate_cash_flow_forecast(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        horizon_months=payload.horizon_months,
        confidence_level=payload.confidence_level,
        model_type=payload.model_type,
        scenario_params=payload.scenario_params,
    )


@router.get(
    "/{organization_id}/businesspulse/forecasting/cash-flow/{forecast_id}",
    response_model=ForecastDetailResponse,
)
def get_cash_flow_forecast(
    organization_id: UUID,
    forecast_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    forecasting_engine: CashFlowForecastingEngine = Depends(
        lambda db=Depends(get_session): CashFlowForecastingEngine(db)
    ),
) -> ForecastDetailResponse:
    """Retrieve a stored cash flow forecast."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.forecast.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access cash flow forecast",
        )

    return forecasting_engine.get_cash_flow_forecast(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        forecast_id=forecast_id,
    )


@router.get(
    "/{organization_id}/businesspulse/forecasting/cash-flow",
    response_model=ForecastListResponse,
)
def list_cash_flow_forecasts(
    organization_id: UUID,
    request: Request,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    forecasting_engine: CashFlowForecastingEngine = Depends(
        lambda db=Depends(get_session): CashFlowForecastingEngine(db)
    ),
) -> ForecastListResponse:
    """List cash flow forecasts for an organization."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.forecast.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot list cash flow forecasts",
        )

    return forecasting_engine.list_cash_flow_forecasts(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        status=status,
        limit=limit,
        offset=offset,
    )


# =============================================================================
# P15-032 — RECEIVABLES & PAYABLES FORECASTING
# =============================================================================


@router.post(
    "/{organization_id}/businesspulse/forecasting/receivables",
    response_model=ReceivablesForecastResponse,
)
def generate_receivables_forecast(
    organization_id: UUID,
    request: Request,
    payload: ReceivablesForecastRequest,
    db: Session = Depends(get_session),
    forecasting_engine: CashFlowForecastingEngine = Depends(
        lambda db=Depends(get_session): CashFlowForecastingEngine(db)
    ),
) -> ReceivablesForecastResponse:
    """Generate receivables forecast with expected collections."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.forecast.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access receivables forecasting",
        )

    return forecasting_engine.generate_receivables_forecast(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        horizon_months=payload.horizon_months,
        confidence_level=payload.confidence_level,
        model_type=payload.model_type,
        scenario_params=payload.scenario_params,
    )


@router.post(
    "/{organization_id}/businesspulse/forecasting/payables",
    response_model=PayablesForecastResponse,
)
def generate_payables_forecast(
    organization_id: UUID,
    request: Request,
    payload: PayablesForecastRequest,
    db: Session = Depends(get_session),
    forecasting_engine: CashFlowForecastingEngine = Depends(
        lambda db=Depends(get_session): CashFlowForecastingEngine(db)
    ),
) -> PayablesForecastResponse:
    """Generate payables forecast with expected payments."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.forecast.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access payables forecasting",
        )

    return forecasting_engine.generate_payables_forecast(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        horizon_months=payload.horizon_months,
        confidence_level=payload.confidence_level,
        model_type=payload.model_type,
        scenario_params=payload.scenario_params,
    )


# =============================================================================
# P15-033 — SUPPLIER PERFORMANCE FORECASTING
# =============================================================================


class SupplierPerformanceForecastRequest(BaseModel):
    horizon_months: int = Field(3, ge=1, le=12)
    confidence_level: float = Field(0.95, ge=0.8, le=0.99)
    model_type: str = Field(
        "auto",
        pattern="^(auto|arima|prophet|lstm|linear_regression|exponential_smoothing|monte_carlo)$",
    )
    supplier_entity_id: UUID | None = None
    scenario_params: dict[str, Any] | None = None


class SupplierPerformanceForecastResponse(BaseModel):
    forecast_id: UUID
    forecast_type: str
    horizon_months: int
    confidence_level: float
    model_used: str
    model_version: str
    generated_at: datetime
    forecast: list[ForecastResultItem]
    assumptions: dict[str, Any]
    model_metrics: dict[str, Any]
    as_of: datetime


@router.post(
    "/{organization_id}/businesspulse/forecasting/supplier-performance",
    response_model=SupplierPerformanceForecastResponse,
)
def generate_supplier_performance_forecast(
    organization_id: UUID,
    request: Request,
    payload: SupplierPerformanceForecastRequest,
    db: Session = Depends(get_session),
    forecasting_engine: CashFlowForecastingEngine = Depends(
        lambda db=Depends(get_session): CashFlowForecastingEngine(db)
    ),
) -> SupplierPerformanceForecastResponse:
    """Generate supplier performance forecast with delivery delays, payment disputes,
    and invoice discrepancies."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.forecast.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access supplier performance forecasting",
        )

    return forecasting_engine.generate_supplier_performance_forecast(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        horizon_months=payload.horizon_months,
        confidence_level=payload.confidence_level,
        model_type=payload.model_type,
        supplier_entity_id=payload.supplier_entity_id,
        scenario_params=payload.scenario_params,
    )
