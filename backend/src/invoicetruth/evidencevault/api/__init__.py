"""EvidenceVault API routes."""

from __future__ import annotations

from fastapi import APIRouter

from invoicetruth.evidencevault.api.routes import (
    audit,
    collections,
    dashboard,
    exports,
    governance,
    records,
    references,
    relationships,
    verification,
    versions,
)

evidencevault_router = APIRouter(prefix="/api/v1/evidencevault", tags=["evidencevault"])

evidencevault_router.include_router(records.router, prefix="/records", tags=["records"])
evidencevault_router.include_router(references.router, prefix="/references", tags=["references"])
evidencevault_router.include_router(versions.router, prefix="/versions", tags=["versions"])
evidencevault_router.include_router(
    relationships.router, prefix="/relationships", tags=["relationships"]
)
evidencevault_router.include_router(collections.router, prefix="/collections", tags=["collections"])
evidencevault_router.include_router(
    verification.router, prefix="/verification", tags=["verification"]
)
evidencevault_router.include_router(audit.router, prefix="/audit", tags=["audit"])
evidencevault_router.include_router(governance.router, prefix="/governance", tags=["governance"])
evidencevault_router.include_router(exports.router, prefix="/exports", tags=["exports"])
evidencevault_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
