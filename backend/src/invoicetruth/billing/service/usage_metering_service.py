"""Usage Metering Service.

P19-019 — Usage Metering Architecture & Event Model.
P19-020 — Usage Event Collection Engine.
P19-021 — Usage Aggregation & Metering Engine.
P19-022 — Usage Quota & Limit Enforcement Engine.
P19-023 — Usage Forecasting & Threshold Alerts.
P19-024 — Usage Correction, Dispute & Adjustment Management.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    Entitlement,
    Price,
    Subscription,
    UsageAggregate,
    UsageEvent,
)
from invoicetruth.billing.service.entitlement_service import EntitlementService
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.db.models import Organization


class UsageMeteringService:
    """Usage metering and aggregation service."""

    def __init__(self, session) -> None:
        self._session = session
        self._entitlement = EntitlementService(session)

    # =========================================================================
    # USAGE EVENT COLLECTION
    # =========================================================================

    def record_usage_event(
        self,
        organization_id: UUID,
        event_type: str,
        metric_name: str,
        quantity: Decimal = Decimal(1),
        unit: str = "count",
        subscription_id: UUID | None = None,
        idempotency_key: str | None = None,
        source_module: str = "unknown",
        correlation_id: str | None = None,
        billable: bool = True,
        price_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> UsageEvent:
        """Record a usage event."""
        # Generate idempotency key if not provided
        if idempotency_key is None:
            idempotency_key = (
                f"{source_module}:{event_type}:{organization_id}:{datetime.now(UTC).timestamp()}"
            )

        # Check for duplicate
        existing = self._session.scalar(
            select(UsageEvent).where(UsageEvent.idempotency_key == idempotency_key)
        )
        if existing:
            return existing

        # Validate organization
        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        # Determine billability
        if subscription_id:
            subscription = self._session.get(Subscription, subscription_id)
            if not subscription or subscription.organization_id != organization_id:
                raise AppError(
                    status=400,
                    code="invalid_subscription",
                    title="Invalid subscription",
                    detail="Subscription does not belong to organization",
                )

        # Create usage event
        event = UsageEvent(
            id=new_id(),
            organization_id=organization_id,
            subscription_id=subscription_id,
            event_type=event_type,
            metric_name=metric_name,
            quantity=quantity,
            unit=unit,
            idempotency_key=idempotency_key,
            source_module=source_module,
            correlation_id=correlation_id,
            timestamp=datetime.now(UTC),
            received_at=datetime.now(UTC),
            billable=billable,
            price_id=price_id,
            metadata=metadata or {},
        )

        self._session.add(event)
        self._session.flush()

        # Update entitlement if billable
        if billable and subscription_id:
            self._entitlement.consume_quota(organization_id, metric_name, int(quantity))

        return event

    def record_usage_batch(
        self,
        events: list[dict[str, Any]],
    ) -> list[UsageEvent]:
        """Record multiple usage events in batch."""
        recorded = []
        for event_data in events:
            try:
                event = self.record_usage_event(**event_data)
                recorded.append(event)
            except Exception:
                # Log error but continue processing
                pass
        return recorded

    def get_usage_events(
        self,
        organization_id: UUID,
        metric_name: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        billable: bool | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[UsageEvent]:
        """Get usage events with filters."""
        query = select(UsageEvent).where(UsageEvent.organization_id == organization_id)

        if metric_name:
            query = query.where(UsageEvent.metric_name == metric_name)
        if start_date:
            query = query.where(UsageEvent.timestamp >= start_date)
        if end_date:
            query = query.where(UsageEvent.timestamp <= end_date)
        if billable is not None:
            query = query.where(UsageEvent.billable == billable)

        query = query.order_by(UsageEvent.timestamp.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    # =========================================================================
    # USAGE AGGREGATION
    # =========================================================================

    def aggregate_usage(
        self,
        organization_id: UUID,
        period_start: date,
        period_end: date,
        subscription_id: UUID | None = None,
    ) -> list[UsageAggregate]:
        """Aggregate usage events for a billing period."""
        # Get billable events for the period
        query = select(UsageEvent).where(
            UsageEvent.organization_id == organization_id,
            UsageEvent.billable.is_(True),
            UsageEvent.timestamp >= datetime.combine(period_start, datetime.min.time(), tzinfo=UTC),
            UsageEvent.timestamp <= datetime.combine(period_end, datetime.max.time(), tzinfo=UTC),
        )

        if subscription_id:
            query = query.where(UsageEvent.subscription_id == subscription_id)

        events = list(self._session.scalars(query).all())

        if not events:
            return []

        # Group by metric, subscription, price
        aggregates = {}
        for event in events:
            key = (event.metric_name, event.subscription_id, event.price_id)
            if key not in aggregates:
                aggregates[key] = {
                    "metric_name": event.metric_name,
                    "subscription_id": event.subscription_id,
                    "price_id": event.price_id,
                    "total_quantity": Decimal(0),
                    "events": [],
                }
            aggregates[key]["total_quantity"] += event.quantity
            aggregates[key]["events"].append(event)

        # Create aggregate records
        aggregates_created = []
        for key, data in aggregates.items():
            metric_name, subscription_id, price_id = key

            # Get price for rate calculation
            price = self._session.get(Price, price_id) if price_id else None

            aggregate = UsageAggregate(
                id=new_id(),
                organization_id=organization_id,
                subscription_id=data["subscription_id"],
                price_id=price_id,
                metric_name=metric_name,
                period_start=datetime.combine(period_start, datetime.min.time(), tzinfo=UTC),
                period_end=datetime.combine(period_end, datetime.max.time(), tzinfo=UTC),
                aggregation_period="billing_period",
                total_quantity=data["total_quantity"],
                billable_quantity=data["total_quantity"],
                unit_price=price.amount if price else Decimal(0),
                overage_price=price.overage_price if price else None,
                included_units=price.included_units if price else None,
                currency=price.currency if price else "INR",
                aggregation_version=1,
                is_finalized=False,
            )

            # Calculate billable quantity (after included units)
            if price and price.included_units:
                included_used = min(data["total_quantity"], price.included_units)
                overage = max(Decimal(0), data["total_quantity"] - price.included_units)
                aggregate.included_units_used = included_used
                aggregate.overage_units = overage
            else:
                aggregate.billable_quantity = data["total_quantity"]

            # Calculate amounts
            if price:
                aggregate.unit_price = price.amount
                if price.overage_price:
                    aggregate.overage_price = price.overage_price

            aggregate.base_amount = price.amount if price else Decimal(0)
            if price and price.overage_price and aggregate.overage_units > 0:
                aggregate.overage_amount = (aggregate.overage_units * price.overage_price).quantize(
                    Decimal("0.01")
                )
            else:
                aggregate.overage_amount = Decimal(0)

            aggregate.total_amount = aggregate.base_amount + aggregate.overage_amount

            self._session.add(aggregate)
            aggregates_created.append(aggregate)

        self._session.flush()
        return aggregates_created

    def finalize_aggregates(
        self,
        organization_id: UUID,
        period_end: date,
    ) -> int:
        """Mark aggregates as finalized for a period."""
        result = self._session.execute(
            sa.update(UsageAggregate)
            .where(
                UsageAggregate.organization_id == organization_id,
                UsageAggregate.period_end
                <= datetime.combine(period_end, datetime.max.time(), tzinfo=UTC),
                UsageAggregate.is_finalized.is_(False),
            )
            .values(is_finalized=True, updated_at=datetime.now(UTC))
        )
        return result.rowcount

    def get_usage_aggregates(
        self,
        organization_id: UUID,
        subscription_id: UUID | None = None,
        metric_name: str | None = None,
        period_start: date | None = None,
        period_end: date | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[UsageAggregate]:
        """Get usage aggregates with filters."""
        query = select(UsageAggregate).where(UsageAggregate.organization_id == organization_id)

        if subscription_id:
            query = query.where(UsageAggregate.subscription_id == subscription_id)
        if metric_name:
            query = query.where(UsageAggregate.metric_name == metric_name)
        if period_start:
            query = query.where(UsageAggregate.period_start >= period_start)
        if period_end:
            query = query.where(UsageAggregate.period_end <= period_end)

        query = query.order_by(UsageAggregate.period_start.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def get_usage_summary(
        self,
        organization_id: UUID,
        period_start: date,
        period_end: date,
    ) -> dict[str, Any]:
        """Get usage summary for a period."""
        aggregates = self.get_usage_aggregates(
            organization_id, period_start=period_start, period_end=period_end
        )

        summary = {
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "by_metric": {},
            "total_events": 0,
            "total_billable": Decimal(0),
        }

        for agg in aggregates:
            metric = agg.metric_name
            if metric not in summary["by_metric"]:
                summary["by_metric"][metric] = {
                    "total_quantity": Decimal(0),
                    "billable_quantity": Decimal(0),
                    "overage_quantity": Decimal(0),
                    "total_amount": Decimal(0),
                }

            summary["by_metric"][metric]["total_quantity"] += agg.total_quantity
            summary["by_metric"][metric]["billable_quantity"] += agg.billable_quantity
            summary["by_metric"][metric]["overage_quantity"] += agg.overage_units
            summary["by_metric"][metric]["total_amount"] += agg.total_amount
            summary["total_events"] += int(agg.total_quantity)
            summary["total_billable"] += agg.total_amount

        return summary

    # =========================================================================
    # QUOTA ENFORCEMENT
    # =========================================================================

    def check_quota(
        self,
        organization_id: UUID,
        metric_name: str,
        requested_quantity: int = 1,
    ) -> dict[str, Any]:
        """Check if quota allows requested usage."""
        # Get current entitlement
        entitlement = self._session.scalar(
            select(Entitlement).where(
                Entitlement.organization_id == organization_id,
                Entitlement.feature_key == metric_name,
            )
        )

        if not entitlement:
            # No limit defined - allow
            return {
                "allowed": True,
                "limit": None,
                "current_usage": 0,
                "remaining": None,
            }

        if entitlement.limit_value is None:
            # Unlimited
            return {
                "allowed": True,
                "limit": None,
                "current_usage": entitlement.current_usage,
                "remaining": None,
            }

        current = entitlement.current_usage
        limit = entitlement.limit_value
        requested = requested_quantity

        if current + requested <= limit:
            return {
                "allowed": True,
                "limit": limit,
                "current_usage": current,
                "remaining": limit - current - requested,
            }

        # Check if soft limit allows overage
        if entitlement.status == "soft_limit_exceeded":
            return {
                "allowed": True,
                "limit": limit,
                "current_usage": current,
                "remaining": limit - current - requested,
                "warning": "Approaching limit",
            }

        return {
            "allowed": False,
            "limit": limit,
            "current_usage": current,
            "remaining": max(0, limit - current),
            "reason": f"Quota exceeded: {current}/{limit} used",
        }

    def enforce_quota(
        self,
        organization_id: UUID,
        metric_name: str,
        quantity: int = 1,
    ) -> bool:
        """Enforce quota - returns True if allowed, raises if not."""
        result = self.check_quota(organization_id, metric_name, quantity)
        if not result["allowed"]:
            raise AppError(
                status=429,
                code="quota_exceeded",
                title="Quota exceeded",
                detail=result.get("reason", f"Quota exceeded for {metric_name}"),
            )
        return True

    def consume_quota(
        self,
        organization_id: UUID,
        metric_name: str,
        quantity: int = 1,
    ) -> bool:
        """Atomically consume quota."""
        entitlement = self._session.scalar(
            select(Entitlement)
            .where(
                Entitlement.organization_id == organization_id,
                Entitlement.feature_key == metric_name,
            )
            .with_for_update()
        )

        if not entitlement or entitlement.limit_value is None:
            return True

        if entitlement.current_usage + quantity <= entitlement.limit_value:
            entitlement.current_usage += quantity
            entitlement.checked_at = datetime.now(UTC)
            return True

        # Check soft limit
        if entitlement.status == "soft_limit_exceeded":
            entitlement.current_usage += quantity
            entitlement.checked_at = datetime.now(UTC)
            return True

        return False

    def get_quota_status(
        self,
        organization_id: UUID,
    ) -> list[dict[str, Any]]:
        """Get quota status for all metrics."""
        entitlements = list(
            self._session.scalars(
                select(Entitlement).where(Entitlement.organization_id == organization_id)
            ).all()
        )

        return [
            {
                "metric": e.feature_key,
                "limit": e.limit_value,
                "current_usage": e.current_usage,
                "remaining": (e.limit_value - e.current_usage) if e.limit_value else None,
                "status": e.status,
            }
            for e in entitlements
        ]

    # =========================================================================
    # USAGE FORECASTING
    # =========================================================================

    def forecast_usage(
        self,
        organization_id: UUID,
        metric_name: str,
        days_ahead: int = 30,
    ) -> dict[str, Any]:
        """Forecast usage based on historical data."""
        # Get historical data for last 90 days
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=90)

        aggregates = self.get_usage_aggregates(
            organization_id=organization_id,
            metric_name=metric_name,
            period_start=start_date.date(),
            period_end=end_date.date(),
            limit=1000,
        )

        if not aggregates:
            return {
                "metric": metric_name,
                "forecast": [],
                "predicted_total": 0,
                "confidence": "low",
            }

        # Simple linear forecast based on daily average
        daily_totals = {}
        for agg in aggregates:
            days = (agg.period_end - agg.period_start).days + 1
            agg.total_quantity / days if days > 0 else agg.total_quantity

            for i in range(days):
                day = agg.period_start + timedelta(days=i)
                day_key = day.date().isoformat()
                if day_key not in daily_totals:
                    daily_totals[day_key] = Decimal(0)
                daily_totals[day_key] += agg.total_quantity / days

        # Calculate average daily usage
        if daily_totals:
            avg_daily = sum(daily_totals.values()) / len(daily_totals)
        else:
            avg_daily = Decimal(0)

        # Forecast
        forecast = []
        for i in range(days_ahead):
            forecast_date = date.today() + timedelta(days=i + 1)
            forecast.append(
                {
                    "date": forecast_date.isoformat(),
                    "predicted_usage": float(avg_daily),
                }
            )

        return {
            "metric": metric_name,
            "forecast": forecast,
            "predicted_total": float(avg_daily * days_ahead),
            "confidence": "medium" if len(aggregates) > 30 else "low",
            "avg_daily_usage": float(avg_daily),
        }

    def check_threshold_alerts(
        self,
        organization_id: UUID,
    ) -> list[dict[str, Any]]:
        """Check for threshold alerts across all metrics."""
        alerts = []

        # Get all entitlements with limits
        entitlements = list(
            self._session.scalars(
                select(Entitlement).where(
                    Entitlement.organization_id == organization_id,
                    Entitlement.limit_value.isnot(None),
                )
            ).all()
        )

        for entitlement in entitlements:
            limit = entitlement.limit_value
            current = entitlement.current_usage

            if limit == 0:
                continue

            percentage = (current / limit) * 100

            if percentage >= 100:
                alerts.append(
                    {
                        "metric": entitlement.feature_key,
                        "level": "critical",
                        "percentage": percentage,
                        "message": (
                            f"Quota exceeded: {entitlement.current_usage}/{entitlement.limit_value}"
                        ),
                    }
                )
            elif percentage >= 90:
                alerts.append(
                    {
                        "metric": entitlement.feature_key,
                        "level": "warning",
                        "percentage": percentage,
                        "message": (
                            f"90% quota used: {entitlement.current_usage}/{entitlement.limit_value}"
                        ),
                    }
                )
            elif percentage >= 75:
                alerts.append(
                    {
                        "metric": entitlement.feature_key,
                        "level": "info",
                        "percentage": percentage,
                        "message": (
                            f"75% quota used: {entitlement.current_usage}/{entitlement.limit_value}"
                        ),
                    }
                )

        return alerts

    # =========================================================================
    # USAGE CORRECTION & DISPUTES
    # =========================================================================

    def correct_usage(
        self,
        organization_id: UUID,
        event_id: UUID,
        corrected_quantity: Decimal,
        reason: str,
        corrected_by: UUID,
    ) -> UsageEvent:
        """Correct a usage event (creates correction record)."""
        event = self._session.get(UsageEvent, event_id)
        if not event:
            raise AppError(
                status=404,
                code="usage_event_not_found",
                title="Usage event not found",
                detail="Usage event not found",
            )

        if event.organization_id != organization_id:
            raise AppError(
                status=403,
                code="access_denied",
                title="Access denied",
                detail="Cannot correct usage event for another organization",
            )

        # Create correction record (would be a separate table in production)
        # For now, update the event and track correction in metadata
        old_quantity = event.quantity
        event.quantity = corrected_quantity
        event.metadata = event.metadata or {}
        event.metadata["corrections"] = event.metadata.get("corrections", []) + [
            {
                "old_quantity": float(old_quantity),
                "new_quantity": float(corrected_quantity),
                "reason": reason,
                "corrected_by": str(corrected_by),
                "corrected_at": datetime.now(UTC).isoformat(),
            }
        ]

        # Update aggregates if billable
        if event.billable and event.subscription_id:
            self._recalculate_aggregates(
                event.organization_id, event.subscription_id, event.metric_name
            )

        self._session.flush()
        return event

    def _recalculate_aggregates(
        self,
        organization_id: UUID,
        subscription_id: UUID,
        metric_name: str,
    ) -> None:
        """Recalculate aggregates after correction."""
        # This would recalculate affected aggregates
        # Implementation depends on aggregation strategy
        pass

    def dispute_usage(
        self,
        organization_id: UUID,
        event_id: UUID,
        reason: str,
        disputed_by: UUID,
    ) -> UsageEvent:
        """Mark a usage event as disputed."""
        event = self._session.get(UsageEvent, event_id)
        if not event:
            raise AppError(
                status=404,
                code="usage_event_not_found",
                title="Usage event not found",
                detail="Usage event not found",
            )

        if event.organization_id != organization_id:
            raise AppError(
                status=403,
                code="access_denied",
                title="Access denied",
                detail="Cannot dispute usage event for another organization",
            )

        event.metadata = event.metadata or {}
        event.metadata["disputes"] = event.metadata.get("disputes", []) + [
            {
                "reason": reason,
                "disputed_by": str(disputed_by),
                "disputed_at": datetime.now(UTC).isoformat(),
                "status": "open",
            }
        ]

        self._session.flush()
        return event

    def resolve_dispute(
        self,
        organization_id: UUID,
        event_id: UUID,
        resolution: str,
        resolved_by: UUID,
    ) -> UsageEvent:
        """Resolve a usage dispute."""
        event = self._session.get(UsageEvent, event_id)
        if not event:
            raise AppError(
                status=404,
                code="usage_event_not_found",
                title="Usage event not found",
                detail="Usage event not found",
            )

        if "disputes" in (event.metadata or {}):
            for dispute in event.metadata["disputes"]:
                if dispute.get("status") == "open":
                    dispute["status"] = "resolved"
                    dispute["resolution"] = resolution
                    dispute["resolved_by"] = str(resolved_by)
                    dispute["resolved_at"] = datetime.now(UTC).isoformat()
                    break

        self._session.flush()
        return event


def get_usage_metering_service(session: Session) -> UsageMeteringService:
    """Dependency injection for UsageMeteringService."""
    return UsageMeteringService(session)
