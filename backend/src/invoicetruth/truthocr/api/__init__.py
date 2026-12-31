"""TruthOCR API package.

P07-021 — TruthOCR Processing API & Frontend Integration Contract

Public exports for API routes.
"""

from __future__ import annotations

from invoicetruth.truthocr.api.routes import router as truthocr_router

__all__ = ["truthocr_router"]
