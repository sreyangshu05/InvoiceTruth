"""AdminControl Billing Admin Service.

P17-033 — Subscription Administration Integration.
P17-034 — Usage & Resource Limit Administration.
P17-035 — Administrative Billing & Subscription Controls.
P17-036 — Platform Usage & Operational Analytics.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import distinct, func, select

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.domain.models import (
    Entitlement,
    Plan,
    Price,
    Subscription,
    UsageAggregate,
    UsageEvent,
)
from invoicetruth.billing.service.subscription_service import SubscriptionService
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.db.models import Organization, User


class BillingAdminService:
    """Billing and subscription administration service."""

    def __init__(self, session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # SUBSCRIPTION ADMINISTRATION
    # =========================================================================

    def get_organization_subscription(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
    ) -> dict[str, Any]:
        """Get organization subscription status."""
        if not self._has_platform_capability(actor_user_id, "billing.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read subscription information",
            )

        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        subscription = self._session.scalar(
            select(Subscription)
            .where(Subscription.organization_id == organization_id)
            .order_by(Subscription.created_at.desc())
        )
        if subscription is None:
            return {
                "organization_id": str(organization_id),
                "organization_name": org.name,
                "subscription": None,
                "usage": {},
                "limits": {},
            }

        plan = self._session.get(Plan, subscription.plan_id)
        price = self._session.get(Price, subscription.price_id)
        usage = self._usage_totals(
            organization_id,
            subscription.current_period_start,
            subscription.current_period_end,
        )
        limits = dict(plan.limits or {}) if plan else {}
        entitlements = self._session.scalars(
            select(Entitlement).where(Entitlement.organization_id == organization_id)
        ).all()
        for entitlement in entitlements:
            limits[entitlement.feature_key] = entitlement.limit_value

        return {
            "organization_id": str(organization_id),
            "organization_name": org.name,
            "subscription": {
                "id": str(subscription.id),
                "plan": plan.name if plan else "Unknown",
                "plan_id": str(subscription.plan_id),
                "status": subscription.status,
                "billing_cycle": price.billing_interval if price else None,
                "currency": price.currency if price else None,
                "current_period_start": subscription.current_period_start.isoformat(),
                "current_period_end": subscription.current_period_end.isoformat(),
                "trial_ends_at": subscription.trial_end.isoformat()
                if subscription.trial_end
                else None,
                "cancel_at_period_end": subscription.cancel_at_period_end,
                "cancelled_at": subscription.cancelled_at.isoformat()
                if subscription.cancelled_at
                else None,
            },
            "usage": usage,
            "limits": limits,
        }

    def list_organization_subscriptions(
        self,
        actor_user_id: UUID,
        status: str | None = None,
        plan: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List all organization subscriptions."""
        if not self._has_platform_capability(actor_user_id, "billing.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list subscriptions",
            )

        query = select(Subscription).order_by(Subscription.created_at.desc())
        if status:
            query = query.where(Subscription.status == status)
        if plan:
            query = query.join(Plan, Plan.id == Subscription.plan_id).where(Plan.name == plan)

        subscriptions = self._session.scalars(query.limit(limit).offset(offset)).all()
        rows: list[dict[str, Any]] = []
        for subscription in subscriptions:
            organization = self._session.get(Organization, subscription.organization_id)
            plan_record = self._session.get(Plan, subscription.plan_id)
            price = self._session.get(Price, subscription.price_id)
            rows.append(
                {
                    "id": str(subscription.id),
                    "organization_id": str(subscription.organization_id),
                    "name": organization.name if organization else "Unknown organization",
                    "slug": organization.slug if organization else "",
                    "organization_status": organization.status if organization else "unknown",
                    "plan": plan_record.name if plan_record else "Unknown",
                    "billing_cycle": price.billing_interval if price else None,
                    "subscription_status": subscription.status,
                    "current_period_start": subscription.current_period_start.isoformat(),
                    "current_period_end": subscription.current_period_end.isoformat(),
                    "cancel_at_period_end": subscription.cancel_at_period_end,
                    "created_at": subscription.created_at.isoformat()
                    if subscription.created_at
                    else None,
                }
            )
        return rows

    def update_subscription(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        plan: str | None = None,
        billing_cycle: str | None = None,
        trial_ends_at: datetime | None = None,
    ) -> dict[str, Any]:
        """Update organization subscription (admin override)."""
        if not self._has_platform_capability(actor_user_id, "billing.admin"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot modify subscriptions",
            )

        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        subscription = self._session.scalar(
            select(Subscription)
            .where(Subscription.organization_id == organization_id)
            .order_by(Subscription.created_at.desc())
        )
        if subscription is None:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="This organization has no billing subscription to update",
            )

        current_price = self._session.get(Price, subscription.price_id)
        target_plan = self._session.get(Plan, subscription.plan_id)
        if plan:
            target_plans = self._session.scalars(
                select(Plan).where(
                    func.lower(Plan.name) == plan.strip().lower(),
                    Plan.status == "active",
                )
            ).all()
            if not target_plans:
                raise AppError(
                    status=404,
                    code="plan_not_found",
                    title="Plan not found",
                    detail="No active billing plan matches that name",
                )
            if len(target_plans) > 1:
                raise AppError(
                    status=409,
                    code="plan_name_ambiguous",
                    title="Plan name is ambiguous",
                    detail="Use a plan name that identifies one active plan",
                )
            target_plan = target_plans[0]

        cycle = billing_cycle or (current_price.billing_interval if current_price else None)
        cycle_aliases = {"monthly": "month", "annually": "year", "yearly": "year"}
        if cycle:
            cycle = cycle_aliases.get(cycle.lower(), cycle.lower())

        target_price = current_price
        if target_plan and cycle:
            price_query = select(Price).where(
                Price.plan_id == target_plan.id,
                Price.billing_interval == cycle,
                Price.status == "active",
                Price.type == "recurring",
            )
            if current_price:
                price_query = price_query.where(Price.currency == current_price.currency)
            target_price = self._session.scalar(price_query.order_by(Price.version.desc()).limit(1))
            if target_price is None:
                raise AppError(
                    status=404,
                    code="price_not_found",
                    title="Price not found",
                    detail="No active recurring price matches this plan and billing cycle",
                )

        if (
            target_plan
            and target_price
            and (target_plan.id != subscription.plan_id or target_price.id != subscription.price_id)
        ):
            service = SubscriptionService(self._session)
            if current_price is None or target_price.amount >= current_price.amount:
                service.upgrade_subscription(
                    subscription.id,
                    target_plan.id,
                    target_price.id,
                    immediate=True,
                    created_by=actor_user_id,
                )
            else:
                service.downgrade_subscription(
                    subscription.id,
                    target_plan.id,
                    target_price.id,
                    immediate=False,
                    created_by=actor_user_id,
                )

        if trial_ends_at is not None:
            if subscription.status != "trialing":
                raise AppError(
                    status=400,
                    code="not_trialing",
                    title="Subscription is not trialing",
                    detail="Only a trialing subscription can change its trial end",
                )
            if trial_ends_at <= datetime.now(UTC):
                raise AppError(
                    status=400,
                    code="invalid_trial_end",
                    title="Invalid trial end",
                    detail="Trial end must be in the future",
                )
            subscription.trial_end = trial_ends_at
            subscription.current_period_end = trial_ends_at
            subscription.updated_at = datetime.now(UTC)

        self._session.flush()
        return {
            "organization_id": str(organization_id),
            "subscription_id": str(subscription.id),
            "updated": True,
            "plan": target_plan.name if target_plan else None,
            "billing_cycle": target_price.billing_interval if target_price else None,
            "trial_ends_at": subscription.trial_end.isoformat() if subscription.trial_end else None,
        }

    def cancel_subscription(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        reason: str,
        immediate: bool = False,
    ) -> dict[str, Any]:
        """Cancel an organization's subscription."""
        if not self._has_platform_capability(actor_user_id, "billing.cancel"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot cancel subscriptions",
            )

        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        subscription = self._session.scalar(
            select(Subscription)
            .where(Subscription.organization_id == organization_id)
            .order_by(Subscription.created_at.desc())
        )
        if subscription is None:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="This organization has no billing subscription to cancel",
            )
        cancelled = SubscriptionService(self._session).cancel_subscription(
            subscription_id=subscription.id,
            immediate=immediate,
            reason=reason,
            created_by=actor_user_id,
        )
        return {
            "organization_id": str(organization_id),
            "subscription_id": str(cancelled.id),
            "status": cancelled.status,
            "cancelled_at": cancelled.cancelled_at.isoformat() if cancelled.cancelled_at else None,
            "cancel_at_period_end": cancelled.cancel_at_period_end,
            "immediate": immediate,
            "reason": reason,
        }

    # =========================================================================
    # USAGE & RESOURCE LIMIT ADMINISTRATION
    # =========================================================================

    def get_organization_usage(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
    ) -> dict[str, Any]:
        """Get organization usage for a period."""
        if not self._has_platform_capability(actor_user_id, "billing.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read usage data",
            )

        if period_end is None:
            period_end = datetime.now(UTC)
        if period_start is None:
            period_start = period_end - timedelta(days=30)

        org = self._session.get(Organization, organization_id)
        if org is None:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        subscription = self._session.scalar(
            select(Subscription)
            .where(Subscription.organization_id == organization_id)
            .order_by(Subscription.created_at.desc())
        )
        plan = self._session.get(Plan, subscription.plan_id) if subscription else None
        usage = self._usage_totals(organization_id, period_start, period_end)
        limits = dict(plan.limits or {}) if plan else {}
        overages: dict[str, float] = {}
        for entitlement in self._session.scalars(
            select(Entitlement).where(Entitlement.organization_id == organization_id)
        ).all():
            usage.setdefault(entitlement.feature_key, entitlement.current_usage)
            limits[entitlement.feature_key] = entitlement.limit_value
            if entitlement.limit_value is not None:
                overages[entitlement.feature_key] = max(
                    0, entitlement.current_usage - entitlement.limit_value
                )

        return {
            "organization_id": str(organization_id),
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "usage": usage,
            "limits": limits,
            "overages": overages,
        }

    def get_platform_usage_summary(
        self,
        actor_user_id: UUID,
        days: int = 30,
    ) -> dict[str, Any]:
        """Get platform-wide usage summary."""
        if not self._has_platform_capability(actor_user_id, "billing.analytics"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read platform analytics",
            )

        since = datetime.now(UTC) - timedelta(days=days)

        total_orgs = (
            self._session.scalar(
                select(func.count(Organization.id)).where(
                    Organization.is_deleted.is_(False),
                    Organization.created_at <= datetime.now(UTC),
                )
            )
            or 0
        )

        active_orgs = (
            self._session.scalar(
                select(func.count(Organization.id)).where(
                    Organization.is_deleted.is_(False),
                    Organization.status == "active",
                )
            )
            or 0
        )

        metric_totals = self._session.execute(
            select(UsageAggregate.metric_name, func.sum(UsageAggregate.total_quantity))
            .where(UsageAggregate.period_end >= since)
            .group_by(UsageAggregate.metric_name)
        ).all()
        totals = {name: float(quantity or 0) for name, quantity in metric_totals}
        org_totals = self._session.execute(
            select(UsageAggregate.organization_id, func.sum(UsageAggregate.total_quantity))
            .where(UsageAggregate.period_end >= since)
            .group_by(UsageAggregate.organization_id)
            .order_by(func.sum(UsageAggregate.total_quantity).desc())
            .limit(10)
        ).all()
        top_organizations = []
        for org_id, quantity in org_totals:
            org = self._session.get(Organization, org_id)
            if org:
                top_organizations.append(
                    {
                        "organization_id": str(org.id),
                        "organization_name": org.name,
                        "usage": float(quantity or 0),
                    }
                )

        return {
            "period_days": days,
            "total_organizations": total_orgs,
            "active_organizations": active_orgs,
            "totals": totals,
            "by_module": totals,
            "top_organizations": top_organizations,
        }

    def set_usage_limits(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        limits: dict[str, Any],
    ) -> dict[str, Any]:
        """Set usage limits for an organization."""
        if not self._has_platform_capability(actor_user_id, "billing.admin"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot set usage limits",
            )

        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        # Validate limits
        valid_keys = (
            "documents_per_month",
            "api_calls_per_month",
            "storage_gb",
            "max_users",
            "ocr_pages_per_month",
        )
        for key in limits:
            if key not in valid_keys:
                raise AppError(
                    status=400,
                    code="invalid_limit_key",
                    title="Invalid limit key",
                    detail=f"Unknown limit: {key}",
                )

        subscription = self._session.scalar(
            select(Subscription)
            .where(
                Subscription.organization_id == organization_id,
                Subscription.status.in_(("active", "trialing", "past_due")),
            )
            .order_by(Subscription.created_at.desc())
        )
        current = {
            entitlement.feature_key: entitlement
            for entitlement in self._session.scalars(
                select(Entitlement).where(Entitlement.organization_id == organization_id)
            ).all()
        }
        now = datetime.now(UTC)
        for key, value in limits.items():
            entitlement = current.get(key)
            if entitlement is None:
                entitlement = Entitlement(
                    id=new_id(),
                    organization_id=organization_id,
                    subscription_id=subscription.id if subscription else None,
                    feature_key=key,
                    limit_value=value,
                    current_usage=0,
                    status="allowed",
                )
                self._session.add(entitlement)
            else:
                entitlement.limit_value = value
                if subscription:
                    entitlement.subscription_id = subscription.id
                entitlement.status = (
                    "hard_limit_exceeded"
                    if value is not None and entitlement.current_usage > value
                    else "allowed"
                )
                entitlement.updated_at = now
        self._session.flush()
        return {
            "organization_id": str(organization_id),
            "limits": {
                key: current[key].limit_value if key in current else value
                for key, value in limits.items()
            },
            "updated_at": now.isoformat(),
        }

    def get_organizations_over_limit(
        self,
        actor_user_id: UUID,
        limit_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get organizations exceeding their usage limits."""
        if not self._has_platform_capability(actor_user_id, "billing.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot view over-limit organizations",
            )

        query = (
            select(Entitlement, Organization)
            .join(Organization, Organization.id == Entitlement.organization_id)
            .where(
                Organization.is_deleted.is_(False),
                Entitlement.limit_value.is_not(None),
                Entitlement.current_usage > Entitlement.limit_value,
            )
        )
        if limit_type:
            query = query.where(Entitlement.feature_key == limit_type)
        return [
            {
                "organization_id": str(org.id),
                "organization_name": org.name,
                "limit_type": entitlement.feature_key,
                "current_usage": entitlement.current_usage,
                "limit": entitlement.limit_value,
                "overage": entitlement.current_usage - entitlement.limit_value,
                "status": entitlement.status,
            }
            for entitlement, org in self._session.execute(query).all()
        ]

    # =========================================================================
    # PLATFORM USAGE & OPERATIONAL ANALYTICS
    # =========================================================================

    def get_platform_analytics(
        self,
        actor_user_id: UUID,
        days: int = 30,
    ) -> dict[str, Any]:
        """Get platform-wide operational analytics."""
        if not self._has_platform_capability(actor_user_id, "analytics.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read platform analytics",
            )

        since = datetime.now(UTC) - timedelta(days=days)

        # Active organizations
        total_orgs = (
            self._session.scalar(
                select(func.count(Organization.id)).where(
                    Organization.is_deleted.is_(False),
                )
            )
            or 0
        )

        active_orgs = (
            self._session.scalar(
                select(func.count(Organization.id)).where(
                    Organization.is_deleted.is_(False),
                    Organization.status == "active",
                )
            )
            or 0
        )

        from invoicetruth.db.models import Document

        doc_count = (
            self._session.scalar(
                select(func.count(Document.id)).where(
                    Document.created_at >= since,
                )
            )
            or 0
        )

        # User activity

        active_users = (
            self._session.scalar(
                select(func.count(User.id)).where(
                    User.is_deleted.is_(False),
                    User.account_status == "active",
                    User.last_login_at >= since,
                )
            )
            or 0
        )

        return {
            "period_days": days,
            "organizations": {
                "total": total_orgs,
                "active": active_orgs,
                "inactive": total_orgs - active_orgs,
            },
            "users": {
                "active_in_period": active_users,
            },
            "activity": {
                "documents_processed": doc_count,
            },
            "module_adoption": self._module_usage_stats(since),
            "generated_at": datetime.now(UTC).isoformat(),
        }

    def get_module_adoption(
        self,
        actor_user_id: UUID,
        days: int = 30,
    ) -> dict[str, Any]:
        """Get module adoption metrics."""
        if not self._has_platform_capability(actor_user_id, "analytics.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read module adoption",
            )

        since = datetime.now(UTC) - timedelta(days=days)

        return {
            "period_days": days,
            "modules": self._module_usage_stats(since),
        }

    def get_organization_adoption(
        self,
        actor_user_id: UUID,
        organization_id: UUID,
        days: int = 30,
    ) -> dict[str, Any]:
        """Get module adoption for a specific organization."""
        if not self._has_platform_capability(actor_user_id, "analytics.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read organization adoption",
            )

        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        module_rows = self._module_usage_stats(
            datetime.now(UTC) - timedelta(days=days),
            organization_id=organization_id,
        )
        return {
            "organization_id": str(organization_id),
            "organization_name": org.name,
            "period_days": days,
            "modules": {
                module: {
                    "has_usage": stats["active_organizations"] > 0,
                    "usage": stats["total_usage"],
                    "events": stats["events"],
                }
                for module, stats in module_rows.items()
            },
        }

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _usage_totals(
        self,
        organization_id: UUID,
        period_start: datetime,
        period_end: datetime,
    ) -> dict[str, float]:
        totals = self._session.execute(
            select(UsageAggregate.metric_name, func.sum(UsageAggregate.total_quantity))
            .where(
                UsageAggregate.organization_id == organization_id,
                UsageAggregate.period_start < period_end,
                UsageAggregate.period_end > period_start,
            )
            .group_by(UsageAggregate.metric_name)
        ).all()
        return {metric_name: float(quantity or 0) for metric_name, quantity in totals}

    def _module_usage_stats(
        self,
        since: datetime,
        organization_id: UUID | None = None,
    ) -> dict[str, dict[str, Any]]:
        query = select(
            UsageEvent.source_module,
            func.count(distinct(UsageEvent.organization_id)),
            func.sum(UsageEvent.quantity),
            func.count(UsageEvent.id),
        ).where(
            UsageEvent.timestamp >= since,
            UsageEvent.source_module.is_not(None),
        )
        if organization_id:
            query = query.where(UsageEvent.organization_id == organization_id)
        query = query.group_by(UsageEvent.source_module)
        return {
            str(source_module).strip().lower().replace("-", "_"): {
                "active_organizations": int(active_organizations or 0),
                "total_usage": float(total_usage or 0),
                "events": int(events or 0),
            }
            for source_module, active_organizations, total_usage, events in self._session.execute(
                query
            ).all()
            if source_module
        }

    def _has_platform_capability(self, user_id: UUID, capability: str) -> bool:
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)
