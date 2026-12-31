from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from invoicetruth.core.config import get_settings
from invoicetruth.db.session import check_database
from invoicetruth.truthocr.observability.metrics import (
    TruthOCRHealthChecker,
    generate_metrics,
    get_metrics_content_type,
)

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ReadyResponse(BaseModel):
    status: str
    database: str


@router.get("/healthz", response_model=HealthResponse)
def liveness() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok", service=settings.service_name, version=settings.service_version
    )


@router.get("/readyz", response_model=ReadyResponse)
def readiness(response: Response) -> ReadyResponse:
    database_ok = check_database()
    payload = ReadyResponse(
        status="ok" if database_ok else "unavailable",
        database="up" if database_ok else "down",
    )
    if not database_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return payload


@router.get("/metrics")
def metrics() -> Response:
    """Prometheus metrics endpoint for TruthOCR."""
    return Response(
        content=generate_metrics(),
        media_type=get_metrics_content_type(),
    )


@router.get("/healthz/detailed")
def detailed_health() -> dict[str, Any]:
    """Detailed health check with all component checks."""
    checker = TruthOCRHealthChecker(lambda: None)  # Session factory not used in basic checks
    result = checker.run_all_checks()
    return result
