"""Discount service shim.

DiscountService is implemented in coupon_service.py (P19-008).
This shim keeps imports from ``invoicetruth.billing.service.discount_service``
working across the API routes.
"""

from invoicetruth.billing.service.coupon_service import DiscountService, get_discount_service

__all__ = ["DiscountService", "get_discount_service"]
