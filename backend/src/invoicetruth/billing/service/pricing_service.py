"""Pricing service shim.

PricingService is implemented in product_service.py (P19-007 / P19-008).
This shim keeps imports from ``invoicetruth.billing.service.pricing_service``
working across the API routes and subscription service.
"""

from invoicetruth.billing.service.product_service import PricingService, get_pricing_service

__all__ = ["PricingService", "get_pricing_service"]
