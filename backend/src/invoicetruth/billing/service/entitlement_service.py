"""Entitlement Service.

P19-010 — Feature Flag & Controlled Rollout Engine.
P19-022 — Usage Quota & Limit Enforcement Engine.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    Entitlement,
    Plan,
    Subscription,
)
from invoicetruth.core.ids import new_id


class EntitlementService:
    """Entitlement and feature flag management service."""

    def __init__(self, session) -> None:
        self._session = session

    # =========================================================================
    # ENTITLEMENT MANAGEMENT
    # =========================================================================

    def initialize_entitlements(
        self,
        organization_id: UUID,
        subscription_id: UUID | None = None,
    ) -> list:
        """Initialize entitlements for an organization based on their subscription."""
        subscription = None
        if subscription_id:
            subscription = self._session.get(Subscription, subscription_id)
        else:
            # Get active subscription
            subscription = self._session.scalar(
                select(Subscription)
                .where(
                    Subscription.organization_id == organization_id,
                    Subscription.status.in_(["active", "trialing"]),
                )
                .order_by(Subscription.created_at.desc())
            )

        if not subscription:
            return []

        plan = self._session.get(Plan, subscription.plan_id)
        if not plan:
            return []

        entitlements = []

        # Create entitlements from plan limits
        for limit_key, limit_value in plan.limits.items():
            if limit_value is None or limit_value < 0:
                # Unlimited
                entitlement = self._upsert_entitlement(
                    organization_id,
                    subscription.id,
                    limit_key,
                    None,
                )
                entitlements.append(entitlement)
            else:
                entitlement = self._upsert_entitlement(
                    organization_id,
                    subscription.id,
                    limit_key,
                    limit_value,
                )
                entitlements.append(entitlement)

        return entitlements

    def _upsert_entitlement(
        self,
        organization_id: UUID,
        subscription_id: UUID,
        feature_key: str,
        limit_value: int | None,
    ) -> Any:
        """Create or update entitlement."""
        from invoicetruth.billing.domain.models import Entitlement

        entitlement = self._session.scalar(
            select(Entitlement).where(
                Entitlement.organization_id == organization_id,
                Entitlement.feature_key == feature_key,
            )
        )

        if entitlement:
            entitlement.limit_value = limit_value
            entitlement.subscription_id = subscription_id
            entitlement.updated_at = datetime.now(UTC)
        else:
            entitlement = Entitlement(
                id=new_id(),
                organization_id=organization_id,
                subscription_id=subscription_id,
                feature_key=feature_key,
                limit_value=limit_value,
                current_usage=0,
                status="allowed",
            )
            self._session.add(entitlement)

        self._session.flush()
        return entitlement

    def get_entitlement(
        self,
        organization_id: UUID,
        feature_key: str,
    ) -> Any | None:
        """Get entitlement for organization and feature."""
        from invoicetruth.billing.domain.models import Entitlement

        return self._session.scalar(
            select(Entitlement).where(
                Entitlement.organization_id == organization_id,
                Entitlement.feature_key == feature_key,
            )
        )

    def get_entitlements(
        self,
        organization_id: UUID,
        subscription_id: UUID | None = None,
    ) -> list:
        """Get all entitlements for an organization."""
        from invoicetruth.billing.domain.models import Entitlement

        query = select(Entitlement).where(Entitlement.organization_id == organization_id)

        if subscription_id:
            query = query.where(Entitlement.subscription_id == subscription_id)

        return list(self._session.scalars(query).all())

    def get_entitlement_status(
        self,
        organization_id: UUID,
        feature_key: str,
    ) -> dict[str, Any]:
        """Get entitlement status for a feature."""
        entitlement = self.get_entitlement(organization_id, feature_key)

        if not entitlement:
            return {
                "feature_key": feature_key,
                "enabled": True,
                "limit": None,
                "current_usage": 0,
                "remaining": None,
                "status": "allowed",
            }

        limit = entitlement.limit_value
        current = entitlement.current_usage

        if limit is None:
            return {
                "feature_key": feature_key,
                "enabled": True,
                "limit": None,
                "current_usage": current,
                "remaining": None,
                "status": "allowed",
            }

        max(0, limit - current)
        percentage = (
            (entitlement.current_usage / entitlement.limit_value) * 100
            if entitlement.limit_value
            else 0
        )

        if current >= limit:
            status = "denied"
        elif percentage >= 90:
            status = "soft_limit_exceeded"
        elif percentage >= 75:
            status = "soft_limit_exceeded"
        else:
            status = "allowed"

        return {
            "feature_key": feature_key,
            "enabled": True,
            "limit": limit,
            "current_usage": current,
            "remaining": max(0, limit - current),
            "percentage_used": round(percentage, 2),
            "status": status,
        }

    # =========================================================================
    # QUOTA CONSUMPTION
    # =========================================================================

    def consume_quota(
        self,
        organization_id: UUID,
        feature_key: str,
        quantity: int = 1,
    ) -> bool:
        """Atomically consume quota for a feature."""
        from sqlalchemy import select

        from invoicetruth.billing.domain.models import Entitlement

        entitlement = self._session.scalar(
            select(Entitlement)
            .where(
                Entitlement.organization_id == organization_id,
                Entitlement.feature_key == feature_key,
            )
            .with_for_update()
        )

        if not entitlement:
            # No limit defined - allow
            return True

        if entitlement.limit_value is None:
            # Unlimited
            return True

        if entitlement.current_usage + quantity <= entitlement.limit_value:
            entitlement.current_usage += quantity
            entitlement.checked_at = datetime.now(UTC)
            self._session.flush()
            return True

        # Check if soft limit allows overage
        if entitlement.status == "soft_limit_exceeded":
            entitlement.current_usage += quantity
            entitlement.checked_at = datetime.now(UTC)
            self._session.flush()
            return True

        return False

    def release_quota(
        self,
        organization_id: UUID,
        feature_key: str,
        quantity: int = 1,
    ) -> bool:
        """Release quota (for rollbacks)."""
        from sqlalchemy import select

        from invoicetruth.billing.domain.models import Entitlement

        entitlement = self._session.scalar(
            select(Entitlement)
            .where(
                Entitlement.organization_id == organization_id,
                Entitlement.feature_key == feature_key,
            )
            .with_for_update()
        )

        if not entitlement:
            return True

        if entitlement.current_usage >= quantity:
            entitlement.current_usage -= quantity
            entitlement.updated_at = datetime.now(UTC)
            self._session.flush()
            return True

        return False

    def check_quota(
        self,
        organization_id: UUID,
        feature_key: str,
        requested_quantity: int = 1,
    ) -> dict[str, Any]:
        """Check if quota allows requested usage."""
        entitlement = self._session.scalar(
            select(Entitlement).where(
                Entitlement.organization_id == organization_id,
                Entitlement.feature_key == feature_key,
            )
        )

        if not entitlement:
            return {"allowed": True, "reason": "no_limit"}

        limit = entitlement.limit_value
        current = entitlement.current_usage

        if limit is None:
            return {"allowed": True, "limit": None, "current": 0, "remaining": None}

        if current + requested_quantity <= limit:
            return {
                "allowed": True,
                "limit": limit,
                "current": current,
                "remaining": limit - current - requested_quantity,
            }

        # Check if soft limit allows overage
        if entitlement.status == "soft_limit_exceeded":
            return {
                "allowed": True,
                "limit": limit,
                "current": current,
                "remaining": limit - current - requested_quantity,
                "warning": "Approaching limit",
            }

        return {
            "allowed": False,
            "limit": limit,
            "current": current,
            "remaining": max(0, limit - current),
            "reason": f"Quota exceeded: {current}/{limit}",
        }

    def get_usage_percentage(
        self,
        organization_id: UUID,
        feature_key: str,
    ) -> float:
        """Get usage percentage for a feature."""
        entitlement = self._session.scalar(
            select(Entitlement).where(
                Entitlement.organization_id == organization_id,
                Entitlement.feature_key == feature_key,
            )
        )

        if not entitlement or entitlement.limit_value is None:
            return 0.0

        return (entitlement.current_usage / entitlement.limit_value) * 100

    def is_feature_enabled(
        self,
        organization_id: UUID,
        feature_key: str,
    ) -> bool:
        """Check if a feature is enabled for an organization."""
        entitlement = self._session.scalar(
            select(Entitlement).where(
                Entitlement.organization_id == organization_id,
                Entitlement.feature_key == feature_key,
            )
        )

        if not entitlement:
            return True  # No limit = enabled

        if entitlement.limit_value is None:
            return True  # Unlimited

        if entitlement.current_usage >= entitlement.limit_value:
            return entitlement.status == "soft_limit_exceeded"

        return True

    def reset_usage(
        self,
        organization_id: UUID,
        feature_key: str,
    ) -> bool:
        """Reset usage counter for a feature (e.g., at billing period reset)."""
        from sqlalchemy import select

        from invoicetruth.billing.domain.models import Entitlement

        entitlement = self._session.scalar(
            select(Entitlement).where(
                Entitlement.organization_id == organization_id,
                Entitlement.feature_key == feature_key,
            )
        )

        if entitlement:
            entitlement.current_usage = 0
            entitlement.status = "allowed"
            entitlement.checked_at = datetime.now(UTC)
            self._session.flush()
            return True

        return False

    def reset_all_usage(self, organization_id: UUID) -> int:
        """Reset all usage counters for an organization."""
        from sqlalchemy import update

        from invoicetruth.billing.domain.models import Entitlement

        result = self._session.execute(
            update(Entitlement)
            .where(Entitlement.organization_id == organization_id)
            .values(current_usage=0, status="allowed", checked_at=datetime.now(UTC))
        )

        return result.rowcount

    def get_all_entitlements(self, organization_id: UUID) -> list:
        """Get all entitlements for an organization."""
        from sqlalchemy import select

        from invoicetruth.billing.domain.models import Entitlement

        return list(
            self._session.scalars(
                select(Entitlement).where(Entitlement.organization_id == organization_id)
            ).all()
        )

    def get_quota_report(self, organization_id: UUID) -> list[dict[str, Any]]:
        """Get quota usage report for all features."""
        entitlements = self._session.scalars(
            select(Entitlement).where(Entitlement.organization_id == organization_id)
        ).all()

        report = []
        for entitlement in entitlements:
            limit = entitlement.limit_value

            if limit is None:
                percentage = 0
                status = "unlimited"
            else:
                percentage = (
                    (entitlement.current_usage / entitlement.limit_value) * 100
                    if entitlement.limit_value > 0
                    else 0
                )

                if entitlement.current_usage >= entitlement.limit_value:
                    status = "exceeded"
                elif percentage >= 90:
                    status = "critical"
                elif percentage >= 75:
                    status = "warning"
                else:
                    status = "ok"

            report.append(
                {
                    "feature_key": entitlement.feature_key,
                    "limit": entitlement.limit_value,
                    "current_usage": entitlement.current_usage,
                    "remaining": (entitlement.limit_value - entitlement.current_usage)
                    if entitlement.limit_value
                    else None,
                    "percentage_used": round(percentage, 2),
                    "status": status,
                }
            )

        return report

    def bulk_update_usage(
        self,
        organization_id: UUID,
        usage_data: dict[str, int],
    ) -> int:
        """Bulk update usage for multiple features."""
        from sqlalchemy import select

        from invoicetruth.billing.domain.models import Entitlement

        updated = 0
        for feature_key, quantity in usage_data.items():
            entitlement = self._session.scalar(
                select(Entitlement)
                .where(
                    Entitlement.organization_id == organization_id,
                    Entitlement.feature_key == feature_key,
                )
                .with_for_update()
            )

            if entitlement:
                entitlement.current_usage += quantity
                entitlement.checked_at = datetime.now(UTC)
                updated += 1

        self._session.flush()
        return updated


def get_entitlement_service(session: Session) -> EntitlementService:
    """Dependency injection for EntitlementService."""
    return EntitlementService(session)
