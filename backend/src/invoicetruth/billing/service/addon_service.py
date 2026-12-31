"""Addon Service.

P19-010 — Feature Flag & Controlled Rollout Engine.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    Addon,
    Plan,
    Price,
    Subscription,
    SubscriptionAddon,
)
from invoicetruth.billing.service.subscription_service import SubscriptionService
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id


class AddonService:
    """Addon management service."""

    def __init__(self, session) -> None:
        self._session = session
        self._subscription = SubscriptionService(session)

    # =========================================================================
    # ADDON MANAGEMENT
    # =========================================================================

    def create_addon(
        self,
        key: str,
        name: str,
        price_id: UUID,
        compatible_plans: list[str] | None = None,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Addon:
        """Create a new addon."""
        # Validate key format
        if not key or not key.replace("-", "").replace("_", "").isalnum():
            raise AppError(
                status=400,
                code="invalid_addon_key",
                title="Invalid addon key",
                detail="Addon key must be alphanumeric with optional hyphens/underscores",
            )

        # Check uniqueness
        existing = self._session.scalar(select(Addon).where(Addon.key == key))
        if existing:
            raise AppError(
                status=409,
                code="addon_key_exists",
                title="Addon key already exists",
                detail=f"Addon with key '{key}' already exists",
            )

        # Validate price
        price = self._session.get(Price, price_id)
        if not price:
            raise AppError(
                status=404,
                code="price_not_found",
                title="Price not found",
                detail="Price not found for addon",
            )

        if price.status != "active":
            raise AppError(
                status=400,
                code="price_not_active",
                title="Price not active",
                detail="Price must be active for addon",
            )

        # Validate compatible plans
        if compatible_plans:
            for plan_key in compatible_plans:
                plan = self._session.scalar(
                    select(Plan).where(Plan.key == plan_key)
                    if hasattr(Plan, "key")
                    else select(Plan).where(Plan.name == plan_key)
                )
                if not plan:
                    raise AppError(
                        status=400,
                        code="invalid_compatible_plan",
                        title="Invalid compatible plan",
                        detail=f"Plan '{plan_key}' not found",
                    )

        addon = Addon(
            id=new_id(),
            key=key,
            name=name,
            description=description,
            compatible_plans=compatible_plans or [],
            price_id=price_id,
            is_active=True,
            metadata=metadata or {},
        )

        self._session.add(addon)
        self._session.flush()
        return addon

    def get_addon(self, addon_id: UUID) -> Addon | None:
        """Get addon by ID."""
        return self._session.get(Addon, addon_id)

    def get_addon_by_key(self, key: str) -> Addon | None:
        """Get addon by key."""
        return self._session.scalar(select(Addon).where(Addon.key == key))

    def list_addons(
        self,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Addon]:
        """List addons."""
        query = select(Addon).order_by(Addon.created_at.desc())

        if is_active is not None:
            query = query.where(Addon.is_active == is_active)

        query = query.limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def update_addon(
        self,
        addon_id: UUID,
        name: str | None = None,
        description: str | None = None,
        compatible_plans: list[str] | None = None,
        is_active: bool | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Addon:
        """Update an addon."""
        addon = self._session.get(Addon, addon_id)
        if not addon:
            raise AppError(
                status=404,
                code="addon_not_found",
                title="Addon not found",
                detail="Addon not found",
            )

        if name is not None:
            addon.name = name
        if description is not None:
            addon.description = description
        if compatible_plans is not None:
            # Validate compatible plans
            for plan_key in compatible_plans:
                plan = self._session.scalar(
                    select(Plan).where(Plan.key == plan_key)
                    if hasattr(Plan, "key")
                    else select(Plan).where(Plan.name == plan_key)
                )
                if not plan:
                    raise AppError(
                        status=400,
                        code="invalid_compatible_plan",
                        title="Invalid compatible plan",
                        detail=f"Plan '{plan_key}' not found",
                    )
            addon.compatible_plans = compatible_plans
        if is_active is not None:
            addon.is_active = is_active
        if metadata is not None:
            addon.metadata = metadata

        addon.updated_at = datetime.now(UTC)
        self._session.flush()
        return addon

    def deactivate_addon(self, addon_id: UUID) -> Addon:
        """Deactivate an addon."""
        addon = self._session.get(Addon, addon_id)
        if not addon:
            raise AppError(
                status=404,
                code="addon_not_found",
                title="Addon not found",
                detail="Addon not found",
            )

        addon.is_active = False
        addon.updated_at = datetime.now(UTC)
        self._session.flush()
        return addon

    def activate_addon(self, addon_id: UUID) -> Addon:
        """Activate an addon."""
        addon = self._session.get(Addon, addon_id)
        if not addon:
            raise AppError(
                status=404,
                code="addon_not_found",
                title="Addon not found",
                detail="Addon not found",
            )

        addon.is_active = True
        addon.updated_at = datetime.now(UTC)
        self._session.flush()
        return addon

    def delete_addon(self, addon_id: UUID) -> bool:
        """Delete an addon (only if no active subscriptions)."""
        addon = self._session.get(Addon, addon_id)
        if not addon:
            raise AppError(
                status=404,
                code="addon_not_found",
                title="Addon not found",
                detail="Addon not found",
            )

        # Check for active subscriptions
        active_subs = self._session.scalar(
            select(func.count(SubscriptionAddon.id)).where(
                SubscriptionAddon.addon_id == addon_id,
                SubscriptionAddon.status == "active",
            )
        )

        if active_subs > 0:
            raise AppError(
                status=400,
                code="addon_has_active_subscriptions",
                title="Cannot delete addon",
                detail="Addon has active subscriptions",
            )

        self._session.delete(addon)
        self._session.flush()
        return True

    # =========================================================================
    # SUBSCRIPTION ADDONS
    # =========================================================================

    def attach_addon(
        self,
        subscription_id: UUID,
        addon_id: UUID,
        quantity: int = 1,
    ) -> SubscriptionAddon:
        """Attach an addon to a subscription."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        addon = self._session.get(Addon, addon_id)
        if not addon:
            raise AppError(
                status=404,
                code="addon_not_found",
                title="Addon not found",
                detail="Addon not found",
            )

        if not addon.is_active:
            raise AppError(
                status=400,
                code="addon_inactive",
                title="Addon inactive",
                detail="Cannot attach inactive addon",
            )

        # Check compatibility
        plan = self._session.get(Plan, subscription.plan_id)
        if plan and addon.compatible_plans:
            # Check if plan is compatible (by key or name)
            pass
            # This would need plan key/name matching logic
            # For now, assume compatible if no explicit incompatibility

        # Check if already attached
        existing = self._session.scalar(
            select(SubscriptionAddon).where(
                SubscriptionAddon.subscription_id == subscription_id,
                SubscriptionAddon.addon_id == addon_id,
            )
        )
        if existing:
            if existing.status == "active":
                raise AppError(
                    status=409,
                    code="addon_already_attached",
                    title="Addon already attached",
                    detail="This addon is already attached to the subscription",
                )
            else:
                # Reactivate
                existing.status = "active"
                existing.quantity = quantity
                existing.current_period_start = datetime.now(UTC)
                existing.current_period_end = self._calculate_period_end(
                    datetime.now(UTC), "month", 1
                )
                self._session.flush()
                return existing

        # Get price for addon
        price = self._session.get(Price, addon.price_id)
        if not price:
            raise AppError(
                status=404,
                code="addon_price_not_found",
                title="Addon price not found",
                detail="Addon price not found",
            )

        # Create subscription addon
        now = datetime.now(UTC)
        period_end = self._calculate_period_end(now, "month", 1)

        sub_addon = SubscriptionAddon(
            id=new_id(),
            subscription_id=subscription_id,
            addon_id=addon_id,
            price_id=addon.price_id,
            price_version=price.version,
            quantity=quantity,
            status="active",
            current_period_start=datetime.now(UTC),
            current_period_end=period_end,
        )

        self._session.add(sub_addon)
        self._session.flush()
        return sub_addon

    def _calculate_period_end(
        self,
        start: datetime,
        interval: str,
        interval_count: int,
    ) -> datetime:
        """Calculate period end date."""
        if interval == "day":
            return start + timedelta(days=interval_count)
        elif interval == "week":
            return start + timedelta(weeks=interval_count)
        elif interval == "month":
            month = start.month - 1 + interval_count
            year = start.year + month // 12
            month = month % 12 + 1
            day = min(
                start.day,
                [
                    31,
                    29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
                    31,
                    30,
                    31,
                    30,
                    31,
                    31,
                    30,
                    31,
                    30,
                    31,
                ][month - 1],
            )
            return start.replace(year=year, month=month, day=day)
        elif interval == "year":
            return start.replace(year=start.year + interval_count)
        return start + timedelta(days=30 * interval_count)

    def detach_addon(
        self,
        subscription_id: UUID,
        addon_id: UUID,
        immediate: bool = False,
    ) -> SubscriptionAddon:
        """Detach an addon from a subscription."""
        sub_addon = self._session.scalar(
            select(SubscriptionAddon).where(
                SubscriptionAddon.subscription_id == subscription_id,
                SubscriptionAddon.addon_id == addon_id,
                SubscriptionAddon.status == "active",
            )
        )

        if not sub_addon:
            raise AppError(
                status=404,
                code="addon_not_attached",
                title="Addon not attached",
                detail="Addon is not attached to this subscription",
            )

        if immediate:
            sub_addon.status = "cancelled"
            sub_addon.cancelled_at = datetime.now(UTC)
            sub_addon.current_period_end = datetime.now(UTC)
        else:
            sub_addon.status = "cancelled"
            sub_addon.cancelled_at = datetime.now(UTC)
            # Keep access until period end

        self._session.flush()
        return sub_addon

    def update_addon_quantity(
        self,
        subscription_id: UUID,
        addon_id: UUID,
        quantity: int,
    ) -> SubscriptionAddon:
        """Update addon quantity for a subscription."""
        sub_addon = self._session.scalar(
            select(SubscriptionAddon).where(
                SubscriptionAddon.subscription_id == subscription_id,
                SubscriptionAddon.addon_id == addon_id,
                SubscriptionAddon.status == "active",
            )
        )

        if not sub_addon:
            raise AppError(
                status=404,
                code="addon_not_attached",
                title="Addon not attached",
                detail="Addon is not attached to this subscription",
            )

        if quantity <= 0:
            raise AppError(
                status=400,
                code="invalid_quantity",
                title="Invalid quantity",
                detail="Quantity must be positive",
            )

        sub_addon.quantity = quantity
        sub_addon.updated_at = datetime.now(UTC)
        self._session.flush()
        return sub_addon

    def get_subscription_addons(
        self,
        subscription_id: UUID,
        status: str | None = None,
    ) -> list[SubscriptionAddon]:
        """Get all addons for a subscription."""
        query = select(SubscriptionAddon).where(
            SubscriptionAddon.subscription_id == subscription_id,
        )

        if status:
            query = query.where(SubscriptionAddon.status == status)

        return list(self._session.scalars(query).all())

    def get_addon_usage(
        self,
        addon_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> dict[str, Any]:
        """Get usage statistics for an addon."""
        if start_date is None:
            start_date = datetime.now(UTC) - timedelta(days=30)
        if end_date is None:
            end_date = datetime.now(UTC)

        # Count active subscriptions
        active_count = (
            self._session.scalar(
                select(func.count(SubscriptionAddon.id)).where(
                    SubscriptionAddon.addon_id == addon_id,
                    SubscriptionAddon.status == "active",
                )
            )
            or 0
        )

        # Total subscriptions ever
        total_count = (
            self._session.scalar(
                select(func.count(SubscriptionAddon.id)).where(
                    SubscriptionAddon.addon_id == addon_id,
                )
            )
            or 0
        )

        # Cancelled count
        cancelled_count = (
            self._session.scalar(
                select(func.count(SubscriptionAddon.id)).where(
                    SubscriptionAddon.addon_id == addon_id,
                    SubscriptionAddon.status == "cancelled",
                )
            )
            or 0
        )

        return {
            "addon_id": str(addon_id),
            "active_subscriptions": active_count,
            "total_subscriptions": total_count,
            "cancelled_subscriptions": cancelled_count,
            "churn_rate": (cancelled_count / total_count * 100) if total_count > 0 else 0,
        }


def get_addon_service(session: Session) -> AddonService:
    """Dependency injection for AddonService."""
    return AddonService(session)
