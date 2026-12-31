"""Revenue Analytics Service.

P19-042 — Revenue Analytics & Subscription Intelligence.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    BillingAccount,
    ChurnEvent,
    Invoice,
    MRRMovement,
    PaymentAttempt,
    Price,
    Refund,
    RevenueSnapshot,
    Subscription,
    SubscriptionHistory,
    UsageAggregate,
)
from invoicetruth.billing.service.subscription_service import SubscriptionService
from invoicetruth.core.ids import new_id


class RevenueAnalyticsService:
    """Revenue analytics and subscription intelligence service."""

    def __init__(self, session) -> None:
        self._session = session
        self._subscription = SubscriptionService(session)

    # =========================================================================
    # REVENUE SNAPSHOTS
    # =========================================================================

    def generate_daily_snapshot(
        self,
        organization_id: UUID | None = None,
        snapshot_date: date | None = None,
    ) -> RevenueSnapshot:
        """Generate daily revenue snapshot."""
        if snapshot_date is None:
            snapshot_date = date.today()

        # Check if snapshot already exists
        existing = None
        if organization_id:
            existing = self._session.scalar(
                select(RevenueSnapshot).where(
                    RevenueSnapshot.organization_id == organization_id,
                    RevenueSnapshot.date == snapshot_date,
                )
            )
        else:
            existing = self._session.scalar(
                select(RevenueSnapshot).where(
                    RevenueSnapshot.organization_id.is_(None),
                    RevenueSnapshot.date == snapshot_date,
                )
            )

        if existing:
            return self._update_snapshot(existing, snapshot_date, organization_id)

        return self._create_snapshot(snapshot_date, organization_id)

    def _create_snapshot(
        self,
        snapshot_date: date,
        organization_id: UUID | None,
    ) -> RevenueSnapshot:
        """Create a new revenue snapshot."""
        snapshot = RevenueSnapshot(
            id=new_id(),
            organization_id=organization_id,
            date=snapshot_date,
            snapshot_type="daily",
        )

        self._calculate_metrics(snapshot, snapshot_date, organization_id)
        self._session.add(snapshot)
        self._session.flush()
        return snapshot

    def _update_snapshot(
        self,
        snapshot: RevenueSnapshot,
        snapshot_date: date,
        organization_id: UUID | None,
    ) -> RevenueSnapshot:
        """Update existing snapshot."""
        self._calculate_metrics(snapshot, snapshot_date, snapshot.organization_id)
        snapshot.created_at = datetime.now(UTC)
        self._session.flush()
        return snapshot

    def _calculate_metrics(
        self,
        snapshot: RevenueSnapshot,
        snapshot_date: date,
        organization_id: UUID | None,
    ) -> None:
        """Calculate all metrics for snapshot."""
        organization_filter = (
            [Subscription.organization_id == organization_id] if organization_id else []
        )

        # Time boundaries
        datetime.combine(snapshot_date, datetime.min.time(), tzinfo=UTC)
        datetime.combine(snapshot_date, datetime.max.time(), tzinfo=UTC)
        month_start = snapshot_date.replace(day=1)
        datetime.combine(month_start, datetime.min.time(), tzinfo=UTC)
        month_end = (
            month_start.replace(month=month_start.month + 1)
            if month_start.month < 12
            else month_start.replace(year=month_start.year + 1, month=1)
        )
        datetime.combine(month_end, datetime.max.time(), tzinfo=UTC) - timedelta(seconds=1)

        # Base subscription query
        sub_query = select(Subscription).where(Subscription.status == "active")
        if snapshot.organization_id:
            sub_query = sub_query.where(Subscription.organization_id == snapshot.organization_id)

        active_subs = list(self._session.scalars(sub_query).all())

        # MRR Calculation
        mrr = Decimal(0)
        new_mrr = Decimal(0)
        expansion_mrr = Decimal(0)
        contraction_mrr = Decimal(0)
        churned_mrr = Decimal(0)
        reactivation_mrr = Decimal(0)
        proration_mrr = Decimal(0)

        new_subs = 0
        churned_subs = 0
        reactivated_subs = 0
        upgraded_subs = 0
        downgraded_subs = 0

        for sub in active_subs:
            price = self._session.get(Price, sub.price_id)
            if not price:
                continue

            monthly_amount = self._calculate_monthly_amount(price, sub.quantity)
            mrr += monthly_amount

            # Check if subscription was created today
            if sub.created_at.date() == snapshot_date:
                new_subs += 1
                new_mrr += monthly_amount

            # Check for upgrades/downgrades today
            history = self._session.scalars(
                select(SubscriptionHistory).where(
                    SubscriptionHistory.subscription_id == sub.id,
                    func.date(SubscriptionHistory.created_at) == snapshot_date,
                )
            ).all()

            for h in history:
                if h.action == "upgraded":
                    upgraded_subs += 1
                    expansion_mrr += h.proration_amount or Decimal(0)
                elif h.action == "downgraded":
                    downgraded_subs += 1
                    contraction_mrr += h.proration_credit or Decimal(0)
                elif h.action == "cancelled":
                    churned_subs += 1
                    churned_mrr += monthly_amount
                elif h.action == "reactivated":
                    reactivated_subs += 1
                    reactivation_mrr += monthly_amount

        # Churned subscriptions (cancelled today)
        churned_today = list(
            self._session.scalars(
                select(Subscription).where(
                    Subscription.status == "cancelled",
                    func.date(Subscription.cancelled_at) == snapshot_date,
                    *organization_filter,
                )
            ).all()
        )

        churned_subs = len(churned_today)
        for sub in churned_today:
            price = self._session.get(Price, sub.price_id)
            if price:
                churned_mrr += self._calculate_monthly_amount(price, sub.quantity)

        # Revenue calculations
        # Invoices issued today
        invoice_query = select(Invoice).where(
            Invoice.issue_date == snapshot_date,
        )
        if organization_id:
            invoice_query = invoice_query.where(Invoice.organization_id == organization_id)

        invoices_today = list(self._session.scalars(invoice_query).all())

        gross_revenue = Decimal(0)
        net_revenue = Decimal(0)
        refunded_revenue = Decimal(0)
        usage_revenue = Decimal(0)
        overage_revenue = Decimal(0)
        subscription_revenue = Decimal(0)

        for inv in invoices_today:
            gross_revenue += inv.total_amount
            net_revenue += inv.total_amount - inv.discount_amount
            if inv.status == "void":
                refunded_revenue += inv.total_amount

        # Payments received today
        payment_query = select(PaymentAttempt).where(
            PaymentAttempt.status.in_(["captured", "settled"]),
            func.date(PaymentAttempt.completed_at) == snapshot_date,
        )
        if organization_id:
            # Join with billing account
            payment_query = payment_query.join(
                BillingAccount, PaymentAttempt.billing_account_id == BillingAccount.id
            ).where(BillingAccount.organization_id == organization_id)

        payments_today = list(self._session.scalars(payment_query).all())
        for pay in payments_today:
            if pay.invoice_id:
                subscription_revenue += pay.amount
            else:
                usage_revenue += pay.amount

        # Refunds today
        refund_query = select(Refund).where(
            Refund.status == "succeeded",
            func.date(Refund.completed_at) == snapshot_date,
        )
        if organization_id:
            refund_query = refund_query.join(Invoice, Refund.invoice_id == Invoice.id).where(
                Invoice.organization_id == organization_id
            )

        refunds_today = list(self._session.scalars(refund_query).all())
        for ref in refunds_today:
            refunded_revenue += ref.amount

        # Usage revenue (from usage aggregates)
        usage_query = select(UsageAggregate).where(
            UsageAggregate.period_start <= snapshot_date,
            UsageAggregate.period_end >= snapshot_date,
        )
        if organization_id:
            usage_query = usage_query.where(UsageAggregate.organization_id == organization_id)

        usage_aggregates = list(self._session.scalars(usage_query).all())
        for agg in usage_aggregates:
            usage_revenue += agg.total_amount
            overage_revenue += agg.overage_amount

        subscription_revenue = sum(
            self._calculate_monthly_amount(
                self._session.get(Price, sub.price_id),
                sub.quantity,
            )
            for sub in active_subs
            if self._session.get(Price, sub.price_id)
        )

        # Counts
        len(active_subs)
        trialing = sum(1 for s in active_subs if s.status == "trialing")
        past_due = sum(1 for s in active_subs if s.status == "past_due")
        paused = sum(1 for s in active_subs if s.status == "paused")

        # Cancelled today
        cancelled_today = sum(1 for s in churned_today)

        # ARR
        arr = mrr * 12

        # Averages
        active_count = sum(1 for s in active_subs if s.status == "active")
        arpu = (mrr / active_count) if active_count > 0 else Decimal(0)
        arpa = (mrr / len(active_subs)) if len(active_subs) > 0 else Decimal(0)

        # Churn rates
        Decimal(0)
        revenue_churn_rate = Decimal(0)
        if mrr > 0:
            revenue_churn_rate = (churned_mrr / mrr * 100).quantize(Decimal("0.01"))

        # Payment recovery
        recovered_mrr = Decimal(0)  # Would track recovered subscriptions
        payment_recovery_rate = Decimal(0)

        # Outstanding receivables
        overdue_query = select(func.coalesce(func.sum(Invoice.amount_due), 0)).where(
            Invoice.status.in_(["open", "partially_paid"]),
            Invoice.due_date < date.today(),
        )
        if organization_id:
            overdue_query = overdue_query.where(Invoice.organization_id == organization_id)

        overdue_receivables = self._session.scalar(overdue_query) or Decimal(0)

        outstanding_query = select(func.coalesce(func.sum(Invoice.amount_due), 0)).where(
            Invoice.status.in_(["open", "partially_paid"]),
        )
        if organization_id:
            outstanding_query = outstanding_query.where(Invoice.organization_id == organization_id)

        outstanding_receivables = self._session.scalar(outstanding_query) or Decimal(0)

        # Update snapshot
        snapshot.mrr = mrr
        snapshot.arr = arr
        snapshot.new_mrr = new_mrr
        snapshot.expansion_mrr = expansion_mrr
        snapshot.contraction_mrr = contraction_mrr
        snapshot.churned_mrr = churned_mrr
        snapshot.reactivation_mrr = reactivation_mrr
        snapshot.proration_mrr = proration_mrr

        snapshot.active_subscriptions = active_count
        snapshot.trialing_subscriptions = trialing
        snapshot.past_due_subscriptions = past_due
        snapshot.paused_subscriptions = paused
        snapshot.pending_cancellation_subscriptions = 0
        snapshot.cancelled_subscriptions = cancelled_today
        snapshot.expired_subscriptions = 0

        snapshot.new_subscriptions = new_subs
        snapshot.churned_subscriptions = churned_subs
        snapshot.reactivated_subscriptions = reactivated_subs
        snapshot.upgraded_subscriptions = upgraded_subs
        snapshot.downgraded_subscriptions = downgraded_subs

        snapshot.gross_revenue = gross_revenue
        snapshot.net_revenue = net_revenue
        snapshot.refunded_revenue = refunded_revenue
        snapshot.recognized_revenue = subscription_revenue
        snapshot.deferred_revenue = Decimal(0)  # Would calculate from future periods

        snapshot.usage_revenue = usage_revenue
        snapshot.overage_revenue = overage_revenue
        snapshot.subscription_revenue = subscription_revenue

        snapshot.arpu = arpu
        snapshot.arpa = arpa
        snapshot.ltv_estimate = Decimal(0)  # Would calculate from historical data

        snapshot.logo_churn_rate = Decimal(0)
        snapshot.revenue_churn_rate = revenue_churn_rate
        snapshot.net_revenue_retention = Decimal(0)
        snapshot.gross_revenue_retention = Decimal(0)

        snapshot.payment_recovery_rate = payment_recovery_rate
        snapshot.recovered_mrr = recovered_mrr

        snapshot.outstanding_receivables = outstanding_receivables
        snapshot.overdue_receivables = overdue_receivables

    def _calculate_monthly_amount(self, price: Price, quantity: int) -> Decimal:
        """Calculate monthly recurring amount for a price."""
        if price.billing_interval == "month":
            return price.amount * quantity
        elif price.billing_interval == "year":
            return (price.amount * quantity) / 12
        elif price.billing_interval == "week":
            return price.amount * quantity * 4.33
        elif price.billing_interval == "day":
            return price.amount * quantity * 30
        return price.amount * quantity

    def generate_snapshots_for_range(
        self,
        start_date: date,
        end_date: date,
        organization_id: UUID | None = None,
    ) -> int:
        """Generate snapshots for a date range."""
        current = start_date
        count = 0

        while current <= end_date:
            try:
                self.generate_daily_snapshot(organization_id, current)
                count += 1
            except Exception:
                pass
            current += timedelta(days=1)

        return count

    # =========================================================================
    # MRR MOVEMENTS
    # =========================================================================

    def record_mrr_movement(
        self,
        organization_id: UUID,
        subscription_id: UUID,
        movement_type: str,
        amount: Decimal,
        mrr_before: Decimal,
        mrr_after: Decimal,
        metadata: dict[str, Any] | None = None,
    ) -> MRRMovement:
        """Record an MRR movement event."""
        movement = MRRMovement(
            id=new_id(),
            organization_id=organization_id,
            subscription_id=subscription_id,
            date=date.today(),
            movement_type=movement_type,
            amount=amount,
            mrr_before=mrr_before,
            mrr_after=mrr_after,
            metadata=metadata or {},
        )

        self._session.add(movement)
        self._session.flush()
        return movement

    def get_mrr_movements(
        self,
        organization_id: UUID | None = None,
        subscription_id: UUID | None = None,
        movement_type: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[MRRMovement]:
        """Get MRR movements with filters."""
        query = select(MRRMovement)

        if organization_id:
            query = query.where(MRRMovement.organization_id == organization_id)
        if subscription_id:
            query = query.where(MRRMovement.subscription_id == subscription_id)
        if movement_type:
            query = query.where(MRRMovement.movement_type == movement_type)
        if start_date:
            query = query.where(MRRMovement.date >= start_date)
        if end_date:
            query = query.where(MRRMovement.date <= end_date)

        query = (
            query.order_by(MRRMovement.date.desc(), MRRMovement.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(query).all())

    def get_mrr_waterfall(
        self,
        organization_id: UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[str, Any]:
        """Get MRR waterfall analysis."""
        query = select(MRRMovement)

        if organization_id:
            query = query.where(MRRMovement.organization_id == organization_id)
        if start_date:
            query = query.where(MRRMovement.date >= start_date)
        if end_date:
            query = query.where(MRRMovement.date <= end_date)

        movements = list(self._session.scalars(query).all())

        waterfall = {
            "starting_mrr": Decimal(0),
            "new_business": Decimal(0),
            "expansion": Decimal(0),
            "contraction": Decimal(0),
            "churn": Decimal(0),
            "reactivation": Decimal(0),
            "proration": Decimal(0),
            "ending_mrr": Decimal(0),
        }

        # Get starting MRR from first snapshot in period
        if start_date:
            first_snapshot = self._session.scalar(
                select(RevenueSnapshot)
                .where(
                    RevenueSnapshot.date >= start_date,
                )
                .order_by(RevenueSnapshot.date)
            )
            if first_snapshot:
                waterfall["starting_mrr"] = first_snapshot.mrr

        for movement in movements:
            if movement.movement_type == "new_business":
                waterfall["new_business"] += movement.amount
            elif movement.movement_type == "expansion":
                waterfall["expansion"] += movement.amount
            elif movement.movement_type == "contraction":
                waterfall["contraction"] += movement.amount
            elif movement.movement_type == "churn":
                waterfall["churn"] += movement.amount
            elif movement.movement_type == "reactivation":
                waterfall["reactivation"] += movement.amount
            elif movement.movement_type == "proration":
                waterfall["proration"] += movement.amount

        waterfall["ending_mrr"] = (
            waterfall["starting_mrr"]
            + waterfall["new_business"]
            + waterfall["expansion"]
            - waterfall["contraction"]
            - waterfall["churn"]
            + waterfall["reactivation"]
            + waterfall["proration"]
        )

        return waterfall

    # =========================================================================
    # CHURN ANALYSIS
    # =========================================================================

    def record_churn_event(
        self,
        organization_id: UUID,
        subscription_id: UUID,
        churn_type: str,
        mrr_lost: Decimal,
        reason: str | None = None,
        feedback: str | None = None,
    ) -> ChurnEvent:
        """Record a churn event."""
        event = ChurnEvent(
            id=new_id(),
            organization_id=organization_id,
            subscription_id=subscription_id,
            churn_date=date.today(),
            churn_type=churn_type,
            mrr_lost=mrr_lost,
            reason=reason,
            feedback=feedback,
        )

        self._session.add(event)
        self._session.flush()
        return event

    def get_churn_events(
        self,
        organization_id: UUID | None = None,
        churn_type: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[ChurnEvent]:
        """Get churn events with filters."""
        query = select(ChurnEvent)

        if organization_id:
            query = query.where(ChurnEvent.organization_id == organization_id)
        if churn_type:
            query = query.where(ChurnEvent.churn_type == churn_type)
        if start_date:
            query = query.where(ChurnEvent.churn_date >= start_date)
        if end_date:
            query = query.where(ChurnEvent.churn_date <= end_date)

        query = query.order_by(ChurnEvent.churn_date.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def get_churn_analysis(
        self,
        organization_id: UUID,
        start_date: date,
        end_date: date,
    ) -> dict[str, Any]:
        """Get churn analysis for a period."""
        events = self.get_churn_events(
            organization_id, start_date=start_date, end_date=end_date, limit=10000
        )

        analysis = {
            "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "total_churned": len(events),
            "by_type": {},
            "by_reason": {},
            "total_mrr_lost": Decimal(0),
            "average_mrr_lost": Decimal(0),
        }

        for event in events:
            if event.churn_type not in analysis["by_type"]:
                analysis["by_type"][event.churn_type] = {"count": 0, "mrr_lost": Decimal(0)}
            analysis["by_type"][event.churn_type]["count"] += 1
            analysis["by_type"][event.churn_type]["mrr_lost"] += event.mrr_lost

            if event.reason:
                if event.reason not in analysis["by_reason"]:
                    analysis["by_reason"][event.reason] = {"count": 0, "mrr_lost": Decimal(0)}
                analysis["by_reason"][event.reason]["count"] += 1
                analysis["by_reason"][event.reason]["mrr_lost"] += event.mrr_lost

            analysis["total_mrr_lost"] += event.mrr_lost

        if events:
            analysis["average_mrr_lost"] = analysis["total_mrr_lost"] / len(events)

        return analysis

    # =========================================================================
    # COHORT ANALYSIS
    # =========================================================================

    def get_cohort_analysis(
        self,
        organization_id: UUID | None = None,
        cohort_month: date | None = None,
    ) -> dict[str, Any]:
        """Get cohort retention analysis."""
        # This would analyze retention by signup cohort
        # For now, return placeholder
        return {
            "cohorts": [],
            "message": "Cohort analysis requires additional implementation",
        }

    # =========================================================================
    # LTV ESTIMATION
    # =========================================================================

    def estimate_ltv(
        self,
        organization_id: UUID | None = None,
        plan_id: UUID | None = None,
    ) -> Decimal:
        """Estimate customer lifetime value."""
        # Simplified LTV = ARPU / Monthly Churn Rate
        # In production, would use more sophisticated model

        # Get average MRR per user
        query = select(func.avg(RevenueSnapshot.arpu)).where(
            RevenueSnapshot.date >= date.today() - timedelta(days=30)
        )
        if organization_id:
            query = query.where(RevenueSnapshot.organization_id == organization_id)

        avg_arpu = self._session.scalar(query) or Decimal(0)

        # Get average churn rate
        churn_query = select(func.avg(RevenueSnapshot.revenue_churn_rate)).where(
            RevenueSnapshot.date >= date.today() - timedelta(days=30)
        )
        if organization_id:
            churn_query = churn_query.where(RevenueSnapshot.organization_id == organization_id)

        avg_churn = self._session.scalar(churn_query) or Decimal("0.05")  # Default 5%

        if avg_churn > 0:
            ltv = (avg_arpu / (avg_churn / 100)).quantize(Decimal("0.01"))
        else:
            ltv = Decimal(0)

        return ltv

    # =========================================================================
    # EXPORT & REPORTING
    # =========================================================================

    def export_revenue_data(
        self,
        organization_id: UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        format: str = "json",
    ) -> dict[str, Any] | str:
        """Export revenue data for reporting."""
        if start_date is None:
            start_date = date.today() - timedelta(days=30)
        if end_date is None:
            end_date = date.today()

        snapshots = list(
            self._session.scalars(
                select(RevenueSnapshot)
                .where(
                    RevenueSnapshot.date >= start_date,
                    RevenueSnapshot.date <= end_date,
                )
                .order_by(RevenueSnapshot.date)
            ).all()
        )

        if organization_id:
            snapshots = [s for s in snapshots if s.organization_id == organization_id]

        data = {
            "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "snapshots": [
                {
                    "date": s.date.isoformat(),
                    "organization_id": str(s.organization_id) if s.organization_id else None,
                    "mrr": float(s.mrr),
                    "arr": float(s.arr),
                    "new_mrr": float(s.new_mrr),
                    "expansion_mrr": float(s.expansion_mrr),
                    "contraction_mrr": float(s.contraction_mrr),
                    "churned_mrr": float(s.churned_mrr),
                    "reactivation_mrr": float(s.reactivation_mrr),
                    "active_subscriptions": s.active_subscriptions,
                    "new_subscriptions": s.new_subscriptions,
                    "churned_subscriptions": s.churned_subscriptions,
                    "gross_revenue": float(s.gross_revenue),
                    "net_revenue": float(s.net_revenue),
                    "refunded_revenue": float(s.refunded_revenue),
                }
                for s in snapshots
            ],
        }

        if format == "csv":
            import csv
            import io

            output = io.StringIO()
            if data["snapshots"]:
                writer = csv.DictWriter(output, fieldnames=data["snapshots"][0].keys())
                writer.writeheader()
                writer.writerows(data["snapshots"])
            return output.getvalue()

        return data


def get_revenue_analytics_service(session: Session) -> RevenueAnalyticsService:
    """Dependency injection for RevenueAnalyticsService."""
    return RevenueAnalyticsService(session)
