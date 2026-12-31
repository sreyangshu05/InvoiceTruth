"""DiscrepancyIQ API routes."""

from fastapi import APIRouter

from invoicetruth.discrepancyiq.api.routes import (
    detection_rules,
    detection_runs,
    findings,
    investigations,
    risk_calibration,
    taxonomy,
)

discrepancyiq_router = APIRouter(prefix="/api/v1/discrepancyiq", tags=["discrepancyiq"])

discrepancyiq_router.include_router(taxonomy.router, prefix="/taxonomy", tags=["taxonomy"])
discrepancyiq_router.include_router(
    detection_rules.router, prefix="/detection-rules", tags=["detection-rules"]
)
discrepancyiq_router.include_router(
    detection_runs.router, prefix="/detection-runs", tags=["detection-runs"]
)
discrepancyiq_router.include_router(findings.router, prefix="/findings", tags=["findings"])
discrepancyiq_router.include_router(
    investigations.router, prefix="/investigations", tags=["investigations"]
)
discrepancyiq_router.include_router(
    risk_calibration.router, prefix="/risk-calibration", tags=["risk-calibration"]
)
