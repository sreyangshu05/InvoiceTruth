"""Coupon Service.

P19-009 — Pricing Page & Public Plan Comparison Interface.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    Coupon,
    CouponRedemption,
    Discount,
    Price,
    Subscription,
)
from invoicetruth.billing.service.subscription_service import SubscriptionService
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id


class CouponService:
    """Coupon and promotional code management service."""

    def __init__(self, session) -> None:
        self._session = session
        self._subscription = SubscriptionService(session)

    # =========================================================================
    # COUPON MANAGEMENT
    # =========================================================================

    def create_coupon(
        self,
        code: str,
        name: str,
        discount_type: str,
        discount_value: Decimal,
        currency: str | None = None,
        duration: str = "forever",
        duration_months: int | None = None,
        max_redemptions: int | None = None,
        applies_to: str = "all_plans",
        plan_ids: list[UUID] | None = None,
        first_payment_only: bool = False,
        minimum_amount: Decimal | None = None,
        valid_from: datetime | None = None,
        valid_until: datetime | None = None,
        description: str | None = None,
        created_by: UUID | None = None,
    ) -> Coupon:
        """Create a new coupon."""
        # Validate code format
        if not code or not code.replace("-", "").replace("_", "").isalnum():
            raise AppError(
                status=400,
                code="invalid_coupon_code",
                title="Invalid coupon code",
                detail="Coupon code must be alphanumeric with optional hyphens/underscores",
            )

        # Check uniqueness
        existing = self._session.scalar(select(Coupon).where(Coupon.code == code.upper()))
        if existing:
            raise AppError(
                status=409,
                code="coupon_code_exists",
                title="Coupon code already exists",
                detail="A coupon with this code already exists",
            )

        # Validate discount type
        if discount_type not in ("percentage", "fixed_amount", "free_trial_extension"):
            raise AppError(
                status=400,
                code="invalid_discount_type",
                title="Invalid discount type",
                detail="Discount type must be percentage, fixed_amount, or free_trial_extension",
            )

        if discount_value <= 0:
            raise AppError(
                status=400,
                code="invalid_discount_value",
                title="Invalid discount value",
                detail="Discount value must be positive",
            )

        if discount_type == "percentage" and discount_value > 100:
            raise AppError(
                status=400,
                code="invalid_percentage",
                title="Invalid percentage",
                detail="Percentage discount cannot exceed 100%",
            )

        if duration not in ("once", "repeating", "forever"):
            raise AppError(
                status=400,
                code="invalid_duration",
                title="Invalid duration",
                detail="Duration must be one of: once, repeating, forever",
            )

        if duration == "repeating" and not duration_months:
            raise AppError(
                status=400,
                code="duration_months_required",
                title="Duration months required",
                detail="duration_months is required for repeating duration",
            )

        if applies_to not in ("all_plans", "specific_plans", "all_products"):
            raise AppError(
                status=400,
                code="invalid_applies_to",
                title="Invalid applies_to",
                detail="applies_to must be one of: all_plans, specific_plans, all_products",
            )

        if applies_to == "specific_plans" and not plan_ids:
            raise AppError(
                status=400,
                code="plan_ids_required",
                title="Plan IDs required",
                detail="plan_ids required when applies_to is specific_plans",
            )

        if valid_from is None:
            valid_from = datetime.now(UTC)

        if valid_until and valid_until <= valid_from:
            raise AppError(
                status=400,
                code="invalid_dates",
                title="Invalid dates",
                detail="valid_until must be after valid_from",
            )

        coupon = Coupon(
            id=new_id(),
            code=code.upper(),
            name=name,
            description=description,
            discount_type=discount_type,
            discount_value=discount_value,
            currency=currency,
            duration=duration,
            duration_months=duration_months,
            max_redemptions=max_redemptions,
            redemption_count=0,
            applies_to=applies_to,
            plan_ids=plan_ids or [],
            first_payment_only=first_payment_only,
            minimum_amount=minimum_amount,
            valid_from=valid_from,
            valid_until=valid_until,
            is_active=True,
            created_by=created_by or UUID("00000000-0000-0000-0000-000000000000"),
        )

        self._session.add(coupon)
        self._session.flush()
        return coupon

    def get_coupon(self, coupon_id: UUID) -> Coupon | None:
        """Get coupon by ID."""
        return self._session.get(Coupon, coupon_id)

    def get_coupon_by_code(self, code: str) -> Coupon | None:
        """Get coupon by code."""
        return self._session.scalar(select(Coupon).where(Coupon.code == code.upper()))

    def list_coupons(
        self,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Coupon]:
        """List coupons with optional filters."""
        query = select(Coupon).order_by(Coupon.created_at.desc())

        if is_active is not None:
            query = query.where(Coupon.is_active == is_active)

        query = query.limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def update_coupon(
        self,
        coupon_id: UUID,
        name: str | None = None,
        description: str | None = None,
        discount_value: Decimal | None = None,
        duration: str | None = None,
        duration_months: int | None = None,
        max_redemptions: int | None = None,
        applies_to: str | None = None,
        plan_ids: list[UUID] | None = None,
        is_active: bool | None = None,
        valid_until: datetime | None = None,
    ) -> Coupon:
        """Update a coupon."""
        coupon = self._session.get(Coupon, coupon_id)
        if not coupon:
            raise AppError(
                status=404,
                code="coupon_not_found",
                title="Coupon not found",
                detail="Coupon not found",
            )

        if name is not None:
            coupon.name = name
        if description is not None:
            coupon.description = description
        if discount_value is not None:
            if discount_value <= 0:
                raise AppError(
                    status=400,
                    code="invalid_discount_value",
                    title="Invalid discount value",
                    detail="Discount value must be positive",
                )
            if coupon.discount_type == "percentage" and discount_value > 100:
                raise AppError(
                    status=400,
                    code="invalid_percentage",
                    title="Invalid percentage",
                    detail="Percentage discount cannot exceed 100%",
                )
            coupon.discount_value = discount_value
        if duration is not None:
            if duration not in ("once", "repeating", "forever"):
                raise AppError(
                    status=400,
                    code="invalid_duration",
                    title="Invalid duration",
                    detail="Duration must be one of: once, repeating, forever",
                )
            coupon.duration = duration
        if duration_months is not None:
            coupon.duration_months = duration_months
        if max_redemptions is not None:
            if max_redemptions < 0:
                raise AppError(
                    status=400,
                    code="invalid_max_redemptions",
                    title="Invalid max redemptions",
                    detail="Max redemptions cannot be negative",
                )
            coupon.max_redemptions = max_redemptions
        if applies_to is not None:
            if applies_to not in ("all_plans", "specific_plans", "all_products"):
                raise AppError(
                    status=400,
                    code="invalid_applies_to",
                    title="Invalid applies_to",
                    detail="applies_to must be one of: all_plans, specific_plans, all_products",
                )
            coupon.applies_to = applies_to
        if plan_ids is not None:
            coupon.plan_ids = plan_ids
        if is_active is not None:
            coupon.is_active = is_active
        if valid_until is not None:
            coupon.valid_until = valid_until

        coupon.updated_at = datetime.now(UTC)
        self._session.flush()
        return coupon

    def deactivate_coupon(self, coupon_id: UUID) -> Coupon:
        """Deactivate a coupon."""
        coupon = self._session.get(Coupon, coupon_id)
        if not coupon:
            raise AppError(
                status=404,
                code="coupon_not_found",
                title="Coupon not found",
                detail="Coupon not found",
            )

        coupon.is_active = False
        coupon.updated_at = datetime.now(UTC)
        self._session.flush()
        return coupon

    def delete_coupon(self, coupon_id: UUID) -> bool:
        """Delete a coupon (only if no redemptions)."""
        coupon = self._session.get(Coupon, coupon_id)
        if not coupon:
            raise AppError(
                status=404,
                code="coupon_not_found",
                title="Coupon not found",
                detail="Coupon not found",
            )

        if coupon.redemption_count > 0:
            raise AppError(
                status=400,
                code="coupon_has_redemptions",
                title="Cannot delete coupon with redemptions",
                detail="Coupon has been redeemed and cannot be deleted",
            )

        self._session.delete(coupon)
        self._session.flush()
        return True

    # =========================================================================
    # COUPON VALIDATION & REDEMPTION
    # =========================================================================

    def validate_coupon(
        self,
        code: str,
        billing_account_id: UUID,
        plan_id: UUID | None = None,
        amount: Decimal | None = None,
    ) -> Coupon:
        """Validate a coupon code for use."""
        coupon = self.get_coupon_by_code(code)
        if not coupon:
            raise AppError(
                status=404,
                code="coupon_not_found",
                title="Coupon not found",
                detail="Invalid coupon code",
            )

        if not coupon.is_active:
            raise AppError(
                status=400,
                code="coupon_inactive",
                title="Coupon inactive",
                detail="This coupon is no longer active",
            )

        datetime.now(UTC)

        if coupon.valid_from > datetime.now(UTC):
            raise AppError(
                status=400,
                code="coupon_not_yet_valid",
                title="Coupon not yet valid",
                detail="This coupon is not yet valid",
            )

        if coupon.valid_until and coupon.valid_until < datetime.now(UTC):
            raise AppError(
                status=400,
                code="coupon_expired",
                title="Coupon expired",
                detail="This coupon has expired",
            )

        if coupon.max_redemptions and coupon.redemption_count >= coupon.max_redemptions:
            raise AppError(
                status=400,
                code="coupon_maxed_out",
                title="Coupon maxed out",
                detail="This coupon has reached its maximum redemptions",
            )

        if coupon.applies_to == "specific_plans" and plan_id:
            if plan_id not in coupon.plan_ids:
                raise AppError(
                    status=400,
                    code="coupon_not_applicable",
                    title="Coupon not applicable",
                    detail="This coupon cannot be applied to the selected plan",
                )

        if coupon.minimum_amount and amount and amount < coupon.minimum_amount:
            raise AppError(
                status=400,
                code="minimum_amount_not_met",
                title="Minimum amount not met",
                detail=(
                    f"This coupon requires a minimum amount of "
                    f"{coupon.minimum_amount} "
                    f"{coupon.currency or 'INR'}"
                ),
            )

        return coupon

    def redeem_coupon(
        self,
        coupon_id: UUID,
        subscription_id: UUID,
        billing_account_id: UUID,
        invoice_id: UUID | None = None,
    ) -> CouponRedemption:
        """Redeem a coupon for a subscription."""
        coupon = self._session.get(Coupon, coupon_id)
        if not coupon:
            raise AppError(
                status=404,
                code="coupon_not_found",
                title="Coupon not found",
                detail="Coupon not found",
            )

        # Validate
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        # Check if already redeemed for this subscription
        existing = self._session.scalar(
            select(CouponRedemption).where(
                CouponRedemption.coupon_id == coupon_id,
                CouponRedemption.subscription_id == subscription_id,
            )
        )
        if existing:
            raise AppError(
                status=400,
                code="already_redeemed",
                title="Already redeemed",
                detail="This coupon has already been redeemed for this subscription",
            )

        # Calculate discount amount
        discount_amount = self._calculate_discount_amount(coupon, subscription)

        # Create redemption record
        redemption = CouponRedemption(
            id=new_id(),
            coupon_id=coupon_id,
            subscription_id=subscription_id,
            billing_account_id=billing_account_id,
            discount_amount=discount_amount,
            invoice_id=None,
            redeemed_at=datetime.now(UTC),
        )

        self._session.add(redemption)

        # Apply discount to subscription
        self._apply_discount_to_subscription(subscription_id, coupon, discount_amount)

        # Increment redemption count
        coupon.redemption_count += 1
        coupon.updated_at = datetime.now(UTC)

        self._session.flush()
        return redemption

    def _calculate_discount_amount(
        self,
        coupon: Coupon,
        subscription: Subscription,
    ) -> Decimal:
        """Calculate discount amount for a subscription."""
        price = self._session.get(Price, subscription.price_id)
        if not price:
            return Decimal(0)

        base_amount = price.amount * subscription.quantity

        if coupon.discount_type == "percentage":
            return (base_amount * coupon.discount_value / 100).quantize(Decimal("0.01"))
        elif coupon.discount_type == "fixed_amount":
            return min(coupon.discount_value, base_amount)
        elif coupon.discount_type == "free_trial_extension":
            # Handled separately - extends trial
            return Decimal(0)

        return Decimal(0)

    def _apply_discount_to_subscription(
        self,
        subscription_id: UUID,
        coupon: Coupon,
        discount_amount: Decimal,
    ) -> Discount:
        """Apply discount to subscription."""
        self._session.get(Subscription, subscription_id)

        if coupon.duration == "repeating":
            pass
        elif coupon.duration == "forever":
            pass  # None = forever

        discount = Discount(
            id=new_id(),
            subscription_id=subscription_id,
            coupon_id=coupon.id,
            discount_type=coupon.discount_type,
            discount_value=coupon.discount_value,
            currency=coupon.currency,
            duration=coupon.duration,
            duration_months=coupon.duration_months,
            start_date=date.today(),
            end_date=coupon.valid_until.date() if coupon.valid_until else None,
            is_active=True,
        )

        self._session.add(discount)
        return discount

    def get_redemptions(
        self,
        coupon_id: UUID | None = None,
        subscription_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list:
        """Get coupon redemptions."""
        query = select(CouponRedemption)

        if coupon_id:
            query = query.where(CouponRedemption.coupon_id == coupon_id)
        if subscription_id:
            query = query.where(CouponRedemption.subscription_id == subscription_id)

        query = query.order_by(CouponRedemption.redeemed_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def get_coupon_stats(self, coupon_id: UUID) -> dict[str, Any]:
        """Get coupon statistics."""
        coupon = self._session.get(Coupon, coupon_id)
        if not coupon:
            raise AppError(
                status=404,
                code="coupon_not_found",
                title="Coupon not found",
                detail="Coupon not found",
            )

        redemptions = list(
            self._session.scalars(
                select(CouponRedemption).where(CouponRedemption.coupon_id == coupon_id)
            ).all()
        )

        total_discount = sum(r.discount_amount for r in redemptions)

        return {
            "coupon_id": str(coupon.id),
            "code": coupon.code,
            "name": coupon.name,
            "total_redemptions": coupon.redemption_count,
            "max_redemptions": coupon.max_redemptions,
            "remaining_redemptions": (coupon.max_redemptions - coupon.redemption_count)
            if coupon.max_redemptions
            else None,
            "total_discount_given": total_discount,
            "is_active": coupon.is_active,
            "valid_from": coupon.valid_from.isoformat(),
            "valid_until": coupon.valid_until.isoformat() if coupon.valid_until else None,
        }


class DiscountService:
    """Discount management service."""

    def __init__(self, session) -> None:
        self._session = session

    def get_discount(self, discount_id: UUID) -> Discount | None:
        """Get discount by ID."""
        return self._session.get(Discount, discount_id)

    def get_subscription_discounts(self, subscription_id: UUID) -> list[Discount]:
        """Get all active discounts for a subscription."""
        return list(
            self._session.scalars(
                select(Discount)
                .where(
                    Discount.subscription_id == subscription_id,
                    Discount.is_active.is_(True),
                )
                .order_by(Discount.created_at.desc())
            ).all()
        )

    def create_discount(
        self,
        subscription_id: UUID,
        discount_type: str,
        discount_value: Decimal,
        currency: str | None = None,
        duration: str = "forever",
        duration_months: int | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> Discount:
        """Create a discount for a subscription."""
        from invoicetruth.billing.domain.models import Subscription

        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        if discount_type not in ("percentage", "fixed_amount", "free_trial_extension"):
            raise AppError(
                status=400,
                code="invalid_discount_type",
                title="Invalid discount type",
                detail="Discount type must be percentage, fixed_amount, or free_trial_extension",
            )

        if discount_value <= 0:
            raise AppError(
                status=400,
                code="invalid_discount_value",
                title="Invalid discount value",
                detail="Discount value must be positive",
            )

        if discount_type == "percentage" and discount_value > 100:
            raise AppError(
                status=400,
                code="invalid_percentage",
                title="Invalid percentage",
                detail="Percentage discount cannot exceed 100%",
            )

        if duration not in ("once", "repeating", "forever"):
            raise AppError(
                status=400,
                code="invalid_duration",
                title="Invalid duration",
                detail="Duration must be one of: once, repeating, forever",
            )

        if duration == "repeating" and not duration_months:
            raise AppError(
                status=400,
                code="duration_months_required",
                title="Duration months required",
                detail="duration_months is required for repeating duration",
            )

        if start_date is None:
            start_date = date.today()

        if end_date and end_date < start_date:
            raise AppError(
                status=400,
                code="invalid_end_date",
                title="Invalid end date",
                detail="End date must be after start date",
            )

        discount = Discount(
            id=new_id(),
            subscription_id=subscription_id,
            discount_type=discount_type,
            discount_value=discount_value,
            currency=currency,
            duration=duration,
            duration_months=duration_months,
            start_date=start_date,
            end_date=end_date,
            is_active=True,
        )

        self._session.add(discount)
        self._session.flush()
        return discount

    def update_discount(
        self,
        discount_id: UUID,
        discount_value: Decimal | None = None,
        duration: str | None = None,
        duration_months: int | None = None,
        end_date: date | None = None,
        is_active: bool | None = None,
    ) -> Discount:
        """Update a discount."""
        discount = self._session.get(Discount, discount_id)
        if not discount:
            raise AppError(
                status=404,
                code="discount_not_found",
                title="Discount not found",
                detail="Discount not found",
            )

        if discount_value is not None:
            if discount_value <= 0:
                raise AppError(
                    status=400,
                    code="invalid_discount_value",
                    title="Invalid discount value",
                    detail="Discount value must be positive",
                )
            discount.discount_value = discount_value

        if duration is not None:
            if duration not in ("once", "repeating", "forever"):
                raise AppError(
                    status=400,
                    code="invalid_duration",
                    title="Invalid duration",
                    detail="Duration must be one of: once, repeating, forever",
                )
            discount.duration = duration

        if duration_months is not None:
            discount.duration_months = duration_months

        if end_date is not None:
            discount.end_date = end_date

        if is_active is not None:
            discount.is_active = is_active

        discount.updated_at = datetime.now(UTC)
        self._session.flush()
        return discount

    def cancel_discount(self, discount_id: UUID) -> Discount:
        """Cancel a discount."""
        discount = self._session.get(Discount, discount_id)
        if not discount:
            raise AppError(
                status=404,
                code="discount_not_found",
                title="Discount not found",
                detail="Discount not found",
            )

        discount.is_active = False
        discount.end_date = date.today()
        discount.updated_at = datetime.now(UTC)
        self._session.flush()
        return discount

    def calculate_discount_amount(
        self,
        discount: Discount,
        base_amount: Decimal,
    ) -> Decimal:
        """Calculate discount amount for a base amount."""
        if discount.discount_type == "percentage":
            return (base_amount * discount.discount_value / 100).quantize(Decimal("0.01"))
        elif discount.discount_type == "fixed_amount":
            return min(discount.discount_value, base_amount)
        return Decimal(0)

    def is_discount_valid(self, discount: Discount, current_date: date | None = None) -> bool:
        """Check if a discount is currently valid."""
        if not discount.is_active:
            return False

        if current_date is None:
            current_date = date.today()

        if discount.start_date > current_date:
            return False

        if discount.end_date and discount.end_date < current_date:
            return False

        if discount.duration == "repeating" and discount.duration_months:
            # Check if within duration
            from dateutil.relativedelta import relativedelta

            max_end = discount.start_date + relativedelta(months=discount.duration_months)
            if current_date > max_end:
                return False

        return True

    def get_active_discounts_for_subscription(self, subscription_id: UUID) -> list[Discount]:
        """Get all active discounts for a subscription."""
        return list(
            self._session.scalars(
                select(Discount)
                .where(
                    Discount.subscription_id == subscription_id,
                    Discount.is_active.is_(True),
                )
                .order_by(Discount.created_at.desc())
            ).all()
        )


def get_coupon_service(session: Session) -> CouponService:
    """Dependency injection for CouponService."""
    return CouponService(session)


def get_discount_service(session: Session) -> DiscountService:
    """Dependency injection for DiscountService."""
    return DiscountService(session)
