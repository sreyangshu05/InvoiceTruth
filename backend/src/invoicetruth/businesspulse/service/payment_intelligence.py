"""BusinessPulse Payment & Reconciliation Intelligence Service.

P15-022 — Payment Performance & Settlement Analytics
P15-023 — Payment Delay & Collection Efficiency Analytics
P15-024 — Bank Reconciliation Performance Analytics
P15-025 — Reconciliation Accuracy & Data Quality Analytics

Payment and reconciliation analytics using PayMatch data.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.paymatch.domain.models import (
    BankTransaction,
    ChargebackRecord,
    PaymentAllocation,
    PaymentObligation,
    PaymentRecord,
    ReconciliationException,
    ReconciliationMatch,
    ReconciliationSession,
    RefundRecord,
    ReversalRecord,
    SettlementRecord,
)


class PaymentIntelligenceService:
    """Payment and reconciliation analytics using verified InvoiceTruth data."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # P15-022 — PAYMENT PERFORMANCE & SETTLEMENT ANALYTICS
    # =========================================================================

    def get_payment_performance(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get comprehensive payment performance metrics."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.payment.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access payment analytics",
            )

        # Payment records
        payments = list(
            self._session.scalars(
                select(PaymentRecord).where(
                    PaymentRecord.organization_id == organization_id,
                    PaymentRecord.is_deleted.is_(False),
                    PaymentRecord.payment_date >= period_start,
                    PaymentRecord.payment_date <= period_end,
                )
            )
        )

        if currency:
            payments = [p for p in payments if p.currency == currency]

        # Payment obligations
        obligations = list(
            self._session.scalars(
                select(PaymentObligation).where(
                    PaymentObligation.organization_id == organization_id,
                    PaymentObligation.is_deleted.is_(False),
                    PaymentObligation.due_date >= period_start,
                    PaymentObligation.due_date <= period_end,
                )
            )
        )

        if currency:
            obligations = [o for o in obligations if o.currency == currency]

        # Allocations
        list(
            self._session.scalars(
                select(PaymentAllocation)
                .join(PaymentRecord)
                .where(
                    PaymentRecord.organization_id == organization_id,
                    PaymentAllocation.is_deleted.is_(False),
                    PaymentRecord.payment_date >= period_start,
                    PaymentRecord.payment_date <= period_end,
                )
            )
        )

        # Settlements
        settlements = list(
            self._session.scalars(
                select(SettlementRecord).where(
                    SettlementRecord.organization_id == organization_id,
                    SettlementRecord.is_deleted.is_(False),
                    SettlementRecord.settlement_date >= period_start,
                    SettlementRecord.settlement_date <= period_end,
                )
            )
        )

        if currency:
            settlements = [s for s in settlements if s.currency == currency]

        # Refunds
        refunds = list(
            self._session.scalars(
                select(RefundRecord).where(
                    RefundRecord.organization_id == organization_id,
                    RefundRecord.is_deleted.is_(False),
                    RefundRecord.refund_date >= period_start,
                    RefundRecord.refund_date <= period_end,
                )
            )
        )

        if currency:
            refunds = [r for r in refunds if r.currency == currency]

        # Reversals
        reversals = list(
            self._session.scalars(
                select(ReversalRecord).where(
                    ReversalRecord.organization_id == organization_id,
                    ReversalRecord.is_deleted.is_(False),
                    ReversalRecord.reversal_date >= period_start,
                    ReversalRecord.reversal_date <= period_end,
                )
            )
        )

        if currency:
            reversals = [r for r in reversals if r.currency == currency]

        # Chargebacks
        chargebacks = list(
            self._session.scalars(
                select(ChargebackRecord).where(
                    ChargebackRecord.organization_id == organization_id,
                    ChargebackRecord.is_deleted.is_(False),
                    ChargebackRecord.chargeback_date >= period_start,
                    ChargebackRecord.chargeback_date <= period_end,
                )
            )
        )

        if currency:
            chargebacks = [c for c in chargebacks if c.currency == currency]

        # Calculate metrics
        total_payments = len(payments)
        total_amount = sum(p.payment_amount for p in payments)
        successful = sum(1 for p in payments if p.status in ["completed", "settled"])
        failed = sum(1 for p in payments if p.status in ["failed", "cancelled", "rejected"])
        partial = sum(1 for p in payments if p.status == "partial")

        # Obligations
        total_obligations = len(obligations)
        obligation_amount = sum(o.obligation_amount for o in obligations)
        allocated = sum(o.allocated_amount for o in obligations)
        outstanding = obligation_amount - allocated

        # Settlements
        total_settlements = len(settlements)
        settled_amount = sum(s.settlement_amount for s in settlements)

        # Refunds
        total_refunds = len(refunds)
        refund_amount = sum(r.refund_amount for r in refunds)

        # Reversals
        total_reversals = len(reversals)
        reversal_amount = sum(r.reversal_amount for r in reversals)

        # Chargebacks
        total_chargebacks = len(chargebacks)
        chargeback_amount = sum(c.chargeback_amount for c in chargebacks)

        # Net cash flow
        net_flow = total_amount - refund_amount - reversal_amount - chargeback_amount

        # By payment type
        by_type = defaultdict(lambda: {"count": 0, "amount": Decimal("0")})
        for p in payments:
            by_type[p.payment_type]["count"] += 1
            by_type[p.payment_type]["amount"] += p.payment_amount

        # By financial account
        by_account = defaultdict(lambda: {"count": 0, "amount": Decimal("0")})
        for p in payments:
            by_account[str(p.financial_account_id)]["count"] += 1
            by_account[str(p.financial_account_id)]["amount"] += p.payment_amount

        # By status
        by_status = defaultdict(lambda: {"count": 0, "amount": Decimal("0")})
        for p in payments:
            by_status[p.status]["count"] += 1
            by_status[p.status]["amount"] += p.payment_amount

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_payments": total_payments,
                "total_amount": str(total_amount),
                "successful_payments": successful,
                "failed_payments": failed,
                "partial_payments": partial,
                "success_rate": successful / total_payments if total_payments > 0 else 0,
                "total_obligations": total_obligations,
                "obligation_amount": str(obligation_amount),
                "allocated_amount": str(allocated),
                "outstanding_amount": str(outstanding),
                "total_settlements": total_settlements,
                "settled_amount": str(settled_amount),
                "total_refunds": total_refunds,
                "refund_amount": str(refund_amount),
                "total_reversals": total_reversals,
                "reversal_amount": str(reversal_amount),
                "total_chargebacks": total_chargebacks,
                "chargeback_amount": str(chargeback_amount),
                "net_cash_flow": str(net_flow),
            },
            "by_payment_type": {
                k: {"count": v["count"], "amount": str(v["amount"])} for k, v in by_type.items()
            },
            "by_financial_account": {
                k: {"count": v["count"], "amount": str(v["amount"])} for k, v in by_account.items()
            },
            "by_status": {
                k: {"count": v["count"], "amount": str(v["amount"])} for k, v in by_status.items()
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_settlement_analytics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze settlement performance and verification."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.payment.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access settlement analytics",
            )

        settlements = list(
            self._session.scalars(
                select(SettlementRecord).where(
                    SettlementRecord.organization_id == organization_id,
                    SettlementRecord.is_deleted.is_(False),
                    SettlementRecord.settlement_date >= period_start,
                    SettlementRecord.settlement_date <= period_end,
                )
            )
        )

        if currency:
            settlements = [s for s in settlements if s.currency == currency]

        # By status
        by_status = defaultdict(lambda: {"count": 0, "amount": Decimal("0")})
        for s in settlements:
            by_status[s.status]["count"] += 1
            by_status[s.status]["amount"] += s.settlement_amount

        # By settlement type
        by_type = defaultdict(lambda: {"count": 0, "amount": Decimal("0")})
        for s in settlements:
            by_type[s.settlement_type]["count"] += 1
            by_type[s.settlement_type]["amount"] += s.settlement_amount

        # Verification status
        verified = sum(1 for s in settlements if s.verified)
        unverified = sum(1 for s in settlements if not s.verified)

        # Evidence linkage
        with_evidence = sum(1 for s in settlements if s.evidence_id)
        without_evidence = sum(1 for s in settlements if not s.evidence_id)

        total_amount = sum(s.settlement_amount for s in settlements)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_settlements": len(settlements),
                "total_amount": str(total_amount),
                "verified_count": verified,
                "unverified_count": unverified,
                "verification_rate": verified / len(settlements) if settlements else 0,
                "with_evidence": with_evidence,
                "without_evidence": without_evidence,
            },
            "by_status": {
                k: {"count": v["count"], "amount": str(v["amount"])} for k, v in by_status.items()
            },
            "by_type": {
                k: {"count": v["count"], "amount": str(v["amount"])} for k, v in by_type.items()
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_payment_exception_analysis(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze payment exceptions and failures."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.payment.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access payment exceptions",
            )

        # Failed payments
        failed_payments = list(
            self._session.scalars(
                select(PaymentRecord).where(
                    PaymentRecord.organization_id == organization_id,
                    PaymentRecord.is_deleted.is_(False),
                    PaymentRecord.status.in_(["failed", "cancelled", "rejected"]),
                    PaymentRecord.payment_date >= period_start,
                    PaymentRecord.payment_date <= period_end,
                )
            )
        )

        if currency:
            failed_payments = [p for p in failed_payments if p.currency == currency]

        # Group by error class
        by_error = defaultdict(lambda: {"count": 0, "amount": Decimal("0")})
        for p in failed_payments:
            error_class = p.error_class or "unknown"
            by_error[error_class]["count"] += 1
            by_error[error_class]["amount"] += p.payment_amount

        # Chargebacks
        chargebacks = list(
            self._session.scalars(
                select(ChargebackRecord).where(
                    ChargebackRecord.organization_id == organization_id,
                    ChargebackRecord.is_deleted.is_(False),
                    ChargebackRecord.chargeback_date >= period_start,
                    ChargebackRecord.chargeback_date <= period_end,
                )
            )
        )

        if currency:
            chargebacks = [c for c in chargebacks if c.currency == currency]

        # Reversals
        reversals = list(
            self._session.scalars(
                select(ReversalRecord).where(
                    ReversalRecord.organization_id == organization_id,
                    ReversalRecord.is_deleted.is_(False),
                    ReversalRecord.reversal_date >= period_start,
                    ReversalRecord.reversal_date <= period_end,
                )
            )
        )

        if currency:
            reversals = [r for r in reversals if r.currency == currency]

        # Refunds
        refunds = list(
            self._session.scalars(
                select(RefundRecord).where(
                    RefundRecord.organization_id == organization_id,
                    RefundRecord.is_deleted.is_(False),
                    RefundRecord.refund_date >= period_start,
                    RefundRecord.refund_date <= period_end,
                )
            )
        )

        if currency:
            refunds = [r for r in refunds if r.currency == currency]

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_failed_payments": len(failed_payments),
                "total_failed_amount": str(sum(p.payment_amount for p in failed_payments)),
                "total_chargebacks": len(chargebacks),
                "total_chargeback_amount": str(sum(c.chargeback_amount for c in chargebacks)),
                "total_reversals": len(reversals),
                "total_reversal_amount": str(sum(r.reversal_amount for r in reversals)),
                "total_refunds": len(refunds),
                "total_refund_amount": str(sum(r.refund_amount for r in refunds)),
            },
            "failures_by_error_class": {
                k: {"count": v["count"], "amount": str(v["amount"])} for k, v in by_error.items()
            },
            "chargeback_reasons": self._get_chargeback_reasons(chargebacks),
            "as_of": datetime.now(UTC).isoformat(),
        }

    def _get_chargeback_reasons(self, chargebacks: list) -> dict[str, int]:
        """Get chargeback reason breakdown."""
        reasons = defaultdict(int)
        for c in chargebacks:
            reason = c.reason_code or "unknown"
            reasons[reason] += 1
        return dict(reasons)

    # =========================================================================
    # P15-023 — PAYMENT DELAY & COLLECTION EFFICIENCY ANALYTICS
    # =========================================================================

    def get_payment_delay_analytics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze payment timing and delays."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.payment.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access payment delay analytics",
            )

        # Completed/settled payments with due date
        payments = list(
            self._session.scalars(
                select(PaymentRecord).where(
                    PaymentRecord.organization_id == organization_id,
                    PaymentRecord.is_deleted.is_(False),
                    PaymentRecord.status.in_(["completed", "settled"]),
                    PaymentRecord.payment_date >= period_start,
                    PaymentRecord.payment_date <= period_end,
                    PaymentRecord.due_date is not None,
                )
            )
        )

        if currency:
            payments = [p for p in payments if p.currency == currency]

        # Calculate days to payment
        payment_delays = []
        for p in payments:
            if p.due_date:
                days = (p.payment_date - p.due_date).days
                payment_delays.append(
                    {
                        "payment_id": str(p.id),
                        "days_delay": days,
                        "amount": p.payment_amount,
                        "currency": p.currency,
                        "payment_type": p.payment_type,
                    }
                )

        if not payment_delays:
            return {"message": "No payments with due dates in period"}

        delays = [d["days_delay"] for d in payment_delays]
        sum(delays) / len(delays)
        median_delay = sorted(delays)[len(delays) // 2]
        max_delay = max(delays)
        min_delay = min(delays)

        # On-time vs late
        on_time = sum(1 for d in delays if d <= 0)
        late = sum(1 for d in delays if d > 0)
        late_1_7 = sum(1 for d in delays if 1 <= d <= 7)
        late_8_30 = sum(1 for d in delays if 8 <= d <= 30)
        late_31_plus = sum(1 for d in delays if d > 30)

        # By payment type
        by_type = defaultdict(list)
        for d in payment_delays:
            by_type[d["payment_type"]].append(d["days_delay"])

        type_stats = {}
        for ptype, delays in by_type.items():
            type_stats[ptype] = {
                "count": len(delays),
                "avg_delay": sum(delays) / len(delays),
                "median_delay": sorted(delays)[len(delays) // 2],
                "on_time_rate": sum(1 for d in delays if d <= 0) / len(delays),
            }

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_payments": len(payment_delays),
                "on_time": on_time,
                "late": late,
                "on_time_rate": on_time / len(payment_delays) if payment_delays else 0,
                "avg_delay_days": round(sum(delays) / len(delays), 1),
                "median_delay_days": median_delay,
                "max_delay_days": max_delay,
                "min_delay_days": min_delay,
                "late_1_7_days": late_1_7,
                "late_8_30_days": late_8_30,
                "late_31_plus_days": late_31_plus,
            },
            "by_payment_type": type_stats,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_collection_efficiency(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze collection efficiency for receivables."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.receivables.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access collection efficiency",
            )

        # Obligations due in period
        obligations = list(
            self._session.scalars(
                select(PaymentObligation).where(
                    PaymentObligation.organization_id == organization_id,
                    PaymentObligation.is_deleted.is_(False),
                    PaymentObligation.obligation_type == "receivable",
                    PaymentObligation.due_date >= period_start,
                    PaymentObligation.due_date <= period_end,
                )
            )
        )

        if currency:
            obligations = [o for o in obligations if o.currency == currency]

        total_obligations = len(obligations)
        total_due = sum(o.obligation_amount for o in obligations)
        total_collected = sum(o.allocated_amount for o in obligations)
        collection_rate = total_collected / total_due if total_due > 0 else 0

        # Days to collect (for collected)
        collected = [o for o in obligations if o.allocated_amount > 0]
        collection_days = []
        for o in collected:
            # Find latest allocation
            allocations = self._session.scalars(
                select(PaymentAllocation).where(
                    PaymentAllocation.obligation_id == o.id,
                    PaymentAllocation.is_deleted.is_(False),
                )
            ).all()
            if allocations:
                latest = max(a.allocated_at for a in allocations)
                days = (latest.date() - o.due_date).days
                collection_days.append(days)

        # Aging of uncollected
        uncollected = [o for o in obligations if o.allocated_amount == 0]
        aging = defaultdict(Decimal)
        for o in uncollected:
            days_overdue = (date.today() - o.due_date).days if o.due_date else 0
            outstanding = o.obligation_amount - o.allocated_amount
            if days_overdue <= 0:
                aging["current"] += outstanding
            elif days_overdue <= 30:
                aging["1_30"] += outstanding
            elif days_overdue <= 60:
                aging["31_60"] += outstanding
            elif days_overdue <= 90:
                aging["61_90"] += outstanding
            else:
                aging["90_plus"] += outstanding

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_obligations": total_obligations,
                "total_due": str(sum(o.obligation_amount for o in obligations)),
                "total_collected": str(total_collected),
                "collection_rate": round(collection_rate, 4),
                "avg_collection_days": round(sum(collection_days) / len(collection_days), 1)
                if collection_days
                else 0,
                "median_collection_days": sorted(collection_days)[len(collection_days) // 2]
                if collection_days
                else 0,
            },
            "aging": {k: str(v) for k, v in aging.items()},
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_supplier_payment_delays(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze payment delays by supplier."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access supplier payment delays",
            )

        payments = list(
            self._session.scalars(
                select(PaymentRecord).where(
                    PaymentRecord.organization_id == organization_id,
                    PaymentRecord.is_deleted.is_(False),
                    PaymentRecord.status.in_(["completed", "settled"]),
                    PaymentRecord.payment_date >= period_start,
                    PaymentRecord.payment_date <= period_end,
                    PaymentRecord.due_date is not None,
                )
            )
        )

        if currency:
            payments = [p for p in payments if p.currency == currency]

        if supplier_entity_id:
            payments = [p for p in payments if p.counterparty_entity_id == supplier_entity_id]

        supplier_delays = defaultdict(list)
        for p in payments:
            if p.due_date and p.counterparty_entity_id:
                days = (p.payment_date - p.due_date).days
                supplier_delays[p.counterparty_entity_id].append(days)

        results = []
        for sid, delays in supplier_delays.items():
            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "payment_count": len(delays),
                    "avg_delay_days": round(sum(delays) / len(delays), 1),
                    "median_delay": sorted(delays)[len(delays) // 2],
                    "on_time_rate": sum(1 for d in delays if d <= 0) / len(delays),
                    "max_delay": max(delays),
                }
            )

        results.sort(key=lambda x: x["avg_delay_days"], reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_customer_collection_delays(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        customer_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze collection delays from customers."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.receivables.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access customer collection delays",
            )

        # This would analyze customer payments (incoming)
        payments = list(
            self._session.scalars(
                select(PaymentRecord).where(
                    PaymentRecord.organization_id == organization_id,
                    PaymentRecord.is_deleted.is_(False),
                    PaymentRecord.payment_type.in_(["customer_receipt", "incoming_transfer"]),
                    PaymentRecord.status.in_(["completed", "settled"]),
                    PaymentRecord.payment_date >= period_start,
                    PaymentRecord.payment_date <= period_end,
                    PaymentRecord.due_date is not None,
                )
            )
        )

        if currency:
            payments = [p for p in payments if p.currency == currency]

        if customer_entity_id:
            payments = [p for p in payments if p.counterparty_entity_id == customer_entity_id]

        customer_delays = defaultdict(list)
        for p in payments:
            if p.due_date and p.counterparty_entity_id:
                days = (p.payment_date - p.due_date).days
                customer_delays[p.counterparty_entity_id].append(days)

        results = []
        for cid, delays in customer_delays.items():
            results.append(
                {
                    "customer_entity_id": str(cid),
                    "payment_count": len(delays),
                    "avg_delay_days": round(sum(delays) / len(delays), 1),
                    "on_time_rate": sum(1 for d in delays if d <= 0) / len(delays),
                }
            )

        results.sort(key=lambda x: x["avg_delay_days"], reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "customers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-024 — BANK RECONCILIATION PERFORMANCE ANALYTICS
    # =========================================================================

    def get_reconciliation_performance(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get bank reconciliation performance metrics."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.reconciliation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access reconciliation analytics",
            )

        sessions = list(
            self._session.scalars(
                select(ReconciliationSession).where(
                    ReconciliationSession.organization_id == organization_id,
                    ReconciliationSession.is_deleted.is_(False),
                    ReconciliationSession.started_at >= period_start,
                    ReconciliationSession.started_at <= period_end,
                )
            )
        )

        if currency:
            sessions = [s for s in sessions if s.currency == currency]

        total_sessions = len(sessions)
        completed = sum(1 for s in sessions if s.status == "completed")
        in_progress = sum(1 for s in sessions if s.status == "in_progress")
        failed = sum(1 for s in sessions if s.status == "failed")

        # Matches
        total_matches = sum(s.matched_count for s in sessions)
        auto_matches = sum(s.auto_matched_count for s in sessions)
        manual_matches = sum(s.manual_matched_count for s in sessions)

        # Exceptions
        total_exceptions = sum(s.exception_count for s in sessions)
        resolved_exceptions = sum(s.resolved_exception_count for s in sessions)

        # Time
        session_times = []
        for s in sessions:
            if s.started_at and s.completed_at:
                days = (s.completed_at - s.started_at).total_seconds() / 86400
                session_times.append(days)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_sessions": total_sessions,
                "completed": completed,
                "in_progress": in_progress,
                "failed": failed,
                "completion_rate": completed / total_sessions if total_sessions > 0 else 0,
                "total_matches": total_matches,
                "auto_match_rate": auto_matches / total_matches if total_matches > 0 else 0,
                "manual_match_rate": manual_matches / total_matches if total_matches > 0 else 0,
                "total_exceptions": total_exceptions,
                "exception_resolution_rate": resolved_exceptions / total_matches
                if total_matches > 0
                else 0,
                "avg_session_days": sum(
                    t for t in [s for s in sessions if s.started_at and s.completed_at]
                )
                / len([s for s in sessions if s.started_at and s.completed_at])
                if sessions
                else 0,
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_matching_performance(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get matching engine performance metrics."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.reconciliation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access matching performance",
            )

        matches = list(
            self._session.scalars(
                select(ReconciliationMatch)
                .join(ReconciliationSession)
                .where(
                    ReconciliationSession.organization_id == organization_id,
                    ReconciliationMatch.is_deleted.is_(False),
                    ReconciliationMatch.created_at >= period_start,
                    ReconciliationMatch.created_at <= period_end,
                )
            )
        )

        if currency:
            matches = [m for m in matches if m.currency == currency]

        total = len(matches)
        auto = sum(1 for m in matches if m.match_type == "auto")
        manual = sum(1 for m in matches if m.match_type == "manual")

        # Confidence distribution
        confidence_buckets = {"high": 0, "medium": 0, "low": 0}
        for m in matches:
            if m.confidence_score:
                if m.confidence_score >= 0.9:
                    confidence_buckets["high"] += 1
                elif m.confidence_score >= 0.7:
                    confidence_buckets["medium"] += 1
                else:
                    confidence_buckets["low"] += 1

        # Match accuracy (from decisions)
        confirmed = sum(1 for m in matches if m.status == "confirmed")
        rejected = sum(1 for m in matches if m.status == "rejected")
        pending = sum(1 for m in matches if m.status == "pending")

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_matches": total,
                "auto_matched": auto,
                "manual_matched": manual,
                "auto_match_rate": auto / total if total > 0 else 0,
                "confirmed": confirmed,
                "rejected": rejected,
                "pending": pending,
                "confirmation_rate": confirmed / (confirmed + manual)
                if (confirmed + manual) > 0
                else 0,
            },
            "confidence_distribution": confidence_buckets,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_reconciliation_exceptions(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze reconciliation exceptions and resolution."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.reconciliation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access reconciliation exceptions",
            )

        exceptions = list(
            self._session.scalars(
                select(ReconciliationException).where(
                    ReconciliationException.organization_id == organization_id,
                    ReconciliationException.is_deleted.is_(False),
                    ReconciliationException.created_at >= period_start,
                    ReconciliationException.created_at <= period_end,
                )
            )
        )

        if currency:
            exceptions = [e for e in exceptions if e.currency == currency]

        total = len(exceptions)
        by_type = defaultdict(int)
        by_severity = defaultdict(int)
        resolved = 0

        for e in exceptions:
            by_type[e.exception_type] += 1
            by_severity[e.severity] += 1
            if e.resolved:
                resolved += 1
                if e.resolved_at and e.created_at:
                    days = (e.resolved_at - e.created_at).days
                    if days >= 0:
                        # Only positive resolution times
                        pass

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_exceptions": total,
                "resolved": sum(1 for e in exceptions if e.resolved),
                "unresolved": sum(1 for e in exceptions if not e.resolved),
                "resolution_rate": sum(1 for e in exceptions if e.resolved) / total
                if total > 0
                else 0,
            },
            "by_type": dict(by_type),
            "by_severity": dict(by_severity),
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_reconciliation_completion_time(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze reconciliation completion times."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.reconciliation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access reconciliation completion times",
            )

        sessions = list(
            self._session.scalars(
                select(ReconciliationSession).where(
                    ReconciliationSession.organization_id == organization_id,
                    ReconciliationSession.is_deleted.is_(False),
                    ReconciliationSession.completed_at is not None,
                    ReconciliationSession.started_at >= period_start,
                    ReconciliationSession.started_at <= period_end,
                )
            )
        )

        if currency:
            sessions = [s for s in sessions if s.currency == currency]

        durations = []
        for s in sessions:
            if s.started_at and s.completed_at:
                days = (s.completed_at - s.started_at).total_seconds() / 86400
                durations.append(days)

        if not durations:
            return {"message": "No completed sessions in period"}

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_sessions": len(durations),
                "avg_days": round(sum(durations) / len(durations), 1),
                "median_days": sorted(durations)[len(durations) // 2],
                "min_days": min(durations),
                "max_days": max(durations),
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-025 — RECONCILIATION ACCURACY & DATA QUALITY ANALYTICS
    # =========================================================================

    def get_reconciliation_accuracy(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Measure reconciliation accuracy and data quality."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.reconciliation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access reconciliation accuracy",
            )

        matches = list(
            self._session.scalars(
                select(ReconciliationMatch)
                .join(ReconciliationSession)
                .where(
                    ReconciliationSession.organization_id == organization_id,
                    ReconciliationMatch.is_deleted.is_(False),
                    ReconciliationMatch.created_at >= period_start,
                    ReconciliationMatch.created_at <= period_end,
                )
            )
        )

        if currency:
            matches = [m for m in matches if m.currency == currency]

        len(matches)
        sum(1 for m in matches if m.status == "confirmed")
        sum(1 for m in matches if m.status == "rejected")

        # False positive rate (rejected auto-matches)
        auto_matches = [m for m in matches if m.match_type == "auto"]
        false_positives = sum(1 for m in auto_matches if m.status == "rejected")
        false_positive_rate = false_positives / len(auto_matches) if auto_matches else 0

        # Duplicate candidate rate
        # This would need more sophisticated logic

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_matches": len(matches),
                "confirmed": sum(1 for m in matches if m.status == "confirmed"),
                "rejected": sum(1 for m in matches if m.status == "rejected"),
                "pending": sum(1 for m in matches if m.status == "pending"),
                "confirmation_rate": sum(1 for m in matches if m.status == "confirmed")
                / len(matches)
                if matches
                else 0,
                "false_positive_rate": round(false_positive_rate, 4),
                "auto_match_precision": 1
                - false_positives / len([m for m in matches if m.match_type == "auto"])
                if [m for m in matches if m.match_type == "auto"]
                else 1,
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_data_quality_metrics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get data quality metrics for reconciliation sources."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.reconciliation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access data quality metrics",
            )

        # This would check various data quality aspects
        # For now, return a framework

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "metrics": {
                "completeness": {
                    "bank_transactions_with_all_fields": 0,
                    "payment_records_with_due_dates": 0,
                    "obligations_with_due_dates": 0,
                },
                "consistency": {
                    "amount_mismatches": 0,
                    "currency_mismatches": 0,
                    "date_inconsistencies": 0,
                },
                "validity": {
                    "invalid_amounts": 0,
                    "invalid_dates": 0,
                    "invalid_references": 0,
                },
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_duplicate_detection_rate(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Detect and measure duplicate transactions."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.reconciliation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access duplicate detection",
            )

        # Check for duplicate bank transactions
        transactions = list(
            self._session.scalars(
                select(BankTransaction).where(
                    BankTransaction.organization_id == organization_id,
                    BankTransaction.is_deleted.is_(False),
                    BankTransaction.transaction_date >= period_start,
                    BankTransaction.transaction_date <= period_end,
                )
            )
        )

        if currency:
            transactions = [t for t in transactions if t.currency == currency]

        # Simple duplicate detection by amount + date + reference
        seen = {}
        duplicates = 0
        for t in transactions:
            key = (t.amount, t.transaction_date, t.reference)
            if key in seen:
                duplicates += 1
            else:
                seen[key] = t.id

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_transactions": len(transactions),
            "duplicates_found": duplicates,
            "duplicate_rate": duplicates / len(transactions) if transactions else 0,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_unmatched_transaction_analysis(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze unmatched transactions."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.reconciliation.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access unmatched transactions",
            )

        sessions = list(
            self._session.scalars(
                select(ReconciliationSession).where(
                    ReconciliationSession.organization_id == organization_id,
                    ReconciliationSession.is_deleted.is_(False),
                    ReconciliationSession.started_at >= period_start,
                    ReconciliationSession.started_at <= period_end,
                )
            )
        )

        if currency:
            sessions = [s for s in sessions if s.currency == currency]

        total_unmatched = sum(s.unmatched_count for s in sessions)
        total_transactions = sum(s.total_transactions for s in sessions)

        # Categorize unmatched
        defaultdict(int)
        # This would need more detailed data from the sessions

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_sessions": len(sessions),
                "total_transactions": total_transactions,
                "total_matched": sum(s.matched_count for s in sessions),
                "total_unmatched": total_unmatched,
                "unmatched_rate": total_unmatched / total_transactions
                if total_transactions > 0
                else 0,
            },
            "as_of": datetime.now(UTC).isoformat(),
        }
