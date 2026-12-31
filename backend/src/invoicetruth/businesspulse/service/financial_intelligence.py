"""BusinessPulse Financial Intelligence Service.

P15-007 — Revenue & Incoming Payment Analytics
P15-008 — Expense & Outgoing Payment Analytics
P15-009 — Cash Position & Liquidity Visibility
P15-010 — Outstanding Receivables & Payables Analytics
P15-011 — Cash Flow Analysis & Historical Movement
P15-012 — Financial Period Comparison & Trend Analysis

Core financial analytics using verified InvoiceTruth data.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.businesspulse.domain.models import (
    AggregationRecord,
    MetricDefinition,
)
from invoicetruth.businesspulse.engine.calculation import MetricCalculationEngine
from invoicetruth.core.errors import AppError
from invoicetruth.paymatch.domain.models import (
    BankTransaction,
    FinancialAccount,
    PaymentAllocation,
    PaymentObligation,
    PaymentRecord,
)
from invoicetruth.purchaseverify.domain.models import (
    PurchaseInvoice,
)


class FinancialIntelligenceService:
    """Core financial analytics service using verified InvoiceTruth data."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)
        self._calc_engine = MetricCalculationEngine(session)

    # =========================================================================
    # REVENUE & INCOMING PAYMENT ANALYTICS (P15-007)
    # =========================================================================

    def get_revenue_analytics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
        customer_entity_id: UUID | None = None,
        department: str | None = None,
    ) -> dict[str, Any]:
        """Get revenue analytics for incoming payments.

        Uses:
        - PaymentRecord (incoming payments)
        - PaymentAllocation (payment -> obligation mapping)
        - PaymentObligation (source: customer invoices)
        - PurchaseInvoice (for AR invoices if available)
        """
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.revenue.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access revenue analytics",
            )

        # Build base query for incoming payment records
        payment_query = select(PaymentRecord).where(
            PaymentRecord.organization_id == organization_id,
            PaymentRecord.is_deleted.is_(False),
            PaymentRecord.payment_type.in_(
                ["customer_receipt", "incoming_transfer", "refund_received"]
            ),
            PaymentRecord.status.in_(["completed", "settled"]),
            PaymentRecord.payment_date >= period_start,
            PaymentRecord.payment_date <= period_end,
        )

        if currency:
            payment_query = payment_query.where(PaymentRecord.currency == currency)

        payments = list(self._session.scalars(payment_query).all())

        # Calculate metrics
        total_received = sum(p.payment_amount for p in payments)
        payment_count = len(payments)

        # Get allocations to understand what invoices were paid
        payment_ids = [p.id for p in payments]
        allocations = []
        if payment_ids:
            alloc_query = select(PaymentAllocation).where(
                PaymentAllocation.payment_record_id.in_(payment_ids),
                PaymentAllocation.is_deleted.is_(False),
            )
            allocations = list(self._session.scalars(alloc_query).all())

        # Get obligation details for paid invoices
        obligation_ids = list({a.obligation_id for a in allocations})
        obligations = {}
        if obligation_ids:
            obl_query = select(PaymentObligation).where(
                PaymentObligation.id.in_(obligation_ids),
                PaymentObligation.is_deleted.is_(False),
            )
            for obl in self._session.scalars(obl_query).all():
                obligations[obl.id] = obl

        # Group by customer/supplier entity
        by_customer: dict[UUID, dict[str, Any]] = {}
        for payment in payments:
            entity_id = payment.counterparty_entity_id
            if entity_id not in by_customer:
                by_customer[entity_id] = {
                    "entity_id": entity_id,
                    "total_received": Decimal("0"),
                    "payment_count": 0,
                    "payments": [],
                }
            by_customer[entity_id]["total_received"] += payment.payment_amount
            by_customer[entity_id]["payment_count"] += 1
            by_customer[entity_id]["payments"].append(
                {
                    "payment_id": str(payment.id),
                    "amount": str(payment.payment_amount),
                    "currency": payment.currency,
                    "date": payment.payment_date.isoformat(),
                    "reference": payment.reference,
                }
            )

        # Calculate outstanding receivables (unpaid obligations)
        open_obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "receivable",
            )
        ).all()

        outstanding_receivables = sum(
            obl.obligation_amount - obl.allocated_amount for obl in open_obligations
        )

        # Aging buckets for outstanding receivables
        aging_buckets = self._calculate_aging(open_obligations, period_end)

        # Collection trends (last 12 months)
        collection_trends = self._get_collection_trends(organization_id, period_end, currency)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_received": str(total_received),
                "payment_count": payment_count,
                "avg_payment": str(total_received / payment_count) if payment_count > 0 else "0",
                "outstanding_receivables": str(outstanding_receivables),
                "open_obligation_count": len(open_obligations),
            },
            "by_customer": [
                {
                    "entity_id": str(k),
                    **v,
                    "total_received": str(v["total_received"]),
                }
                for k, v in by_customer.items()
            ],
            "aging": aging_buckets,
            "collection_trends": collection_trends,
        }

    def get_invoiced_revenue(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get invoiced revenue from PurchaseVerify invoices.

        Note: This is INVOICED revenue, not recognized accounting revenue.
        """
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.revenue.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access invoiced revenue",
            )

        query = select(PurchaseInvoice).where(
            PurchaseInvoice.organization_id == organization_id,
            PurchaseInvoice.is_deleted.is_(False),
            PurchaseInvoice.invoice_date >= period_start,
            PurchaseInvoice.invoice_date <= period_end,
        )

        if currency:
            query = query.where(PurchaseInvoice.currency == currency)

        invoices = list(self._session.scalars(query).all())

        total_invoiced = sum(inv.total_amount for inv in invoices)
        invoice_count = len(invoices)

        # Group by status
        by_status: dict[str, dict[str, Any]] = {}
        for inv in invoices:
            if inv.status not in by_status:
                by_status[inv.status] = {"count": 0, "total": Decimal("0")}
            by_status[inv.status]["count"] += 1
            by_status[inv.status]["total"] += inv.total_amount

        # By supplier
        by_supplier: dict[UUID, dict[str, Any]] = {}
        for inv in invoices:
            if inv.supplier_entity_id not in by_supplier:
                by_supplier[inv.supplier_entity_id] = {"count": 0, "total": Decimal("0")}
            by_supplier[inv.supplier_entity_id]["count"] += 1
            by_supplier[inv.supplier_entity_id]["total"] += inv.total_amount

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_invoiced": str(total_invoiced),
                "invoice_count": invoice_count,
                "avg_invoice": str(total_invoiced / invoice_count) if invoice_count > 0 else "0",
            },
            "by_status": {
                k: {"count": v["count"], "total": str(v["total"])} for k, v in by_status.items()
            },
            "by_supplier": {
                str(k): {"count": v["count"], "total": str(v["total"])}
                for k, v in by_supplier.items()
            },
        }

    def get_customer_payment_receipts(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        customer_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get detailed customer payment receipts."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.revenue.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access payment receipts",
            )

        query = select(PaymentRecord).where(
            PaymentRecord.organization_id == organization_id,
            PaymentRecord.is_deleted.is_(False),
            PaymentRecord.payment_type.in_(["customer_receipt", "incoming_transfer"]),
            PaymentRecord.status.in_(["completed", "settled"]),
            PaymentRecord.payment_date >= period_start,
            PaymentRecord.payment_date <= period_end,
        )

        if currency:
            query = query.where(PaymentRecord.currency == currency)
        if customer_entity_id:
            query = query.where(PaymentRecord.counterparty_entity_id == customer_entity_id)

        payments = list(self._session.scalars(query.order_by(PaymentRecord.payment_date)).all())

        receipts = []
        for p in payments:
            receipts.append(
                {
                    "payment_id": str(p.id),
                    "date": p.payment_date.isoformat(),
                    "amount": str(p.payment_amount),
                    "currency": p.currency,
                    "customer_entity_id": str(p.counterparty_entity_id)
                    if p.counterparty_entity_id
                    else None,
                    "reference": p.reference,
                    "financial_account_id": str(p.financial_account_id),
                    "status": p.status,
                }
            )

        total = sum(p.payment_amount for p in payments)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_receipts": str(total),
            "count": len(receipts),
            "receipts": receipts,
        }

    def get_outstanding_customer_balances(
        self,
        organization_id: UUID,
        user_id: UUID,
        as_of_date: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get outstanding customer balances (AR aging)."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.receivables.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access receivables",
            )

        open_obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "receivable",
            )
        ).all()

        aging = self._calculate_aging(open_obligations, as_of_date)

        by_customer: dict[UUID, dict[str, Any]] = {}
        for obl in open_obligations:
            entity_id = obl.counterparty_entity_id
            if entity_id not in by_customer:
                by_customer[entity_id] = {
                    "entity_id": str(entity_id),
                    "total_outstanding": Decimal("0"),
                    "obligation_count": 0,
                    "oldest_due_date": None,
                }
            outstanding = obl.obligation_amount - obl.allocated_amount
            by_customer[entity_id]["total_outstanding"] += outstanding
            by_customer[entity_id]["obligation_count"] += 1
            if obl.due_date:
                if (
                    by_customer[entity_id]["oldest_due_date"] is None
                    or obl.due_date < by_customer[entity_id]["oldest_due_date"]
                ):
                    by_customer[entity_id]["oldest_due_date"] = obl.due_date.isoformat()

        total_outstanding = sum(
            obl.obligation_amount - obl.allocated_amount for obl in open_obligations
        )

        return {
            "as_of": as_of_date.isoformat(),
            "currency": currency,
            "total_outstanding": str(total_outstanding),
            "obligation_count": len(open_obligations),
            "aging": aging,
            "by_customer": [
                {**v, "total_outstanding": str(v["total_outstanding"])}
                for v in by_customer.values()
            ],
        }

    def get_collection_trends(
        self,
        organization_id: UUID,
        user_id: UUID,
        months: int = 12,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get collection trends over time."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.revenue.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access collection trends",
            )

        trends = self._get_collection_trends(organization_id, date.today(), currency, months)
        return {"months": months, "currency": currency, "trends": trends}

    # =========================================================================
    # EXPENSE & OUTGOING PAYMENT ANALYTICS (P15-008)
    # =========================================================================

    def get_expense_analytics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
        supplier_entity_id: UUID | None = None,
        department: str | None = None,
    ) -> dict[str, Any]:
        """Get expense and outgoing payment analytics.

        Uses:
        - PaymentRecord (outgoing payments)
        - PaymentObligation (source: supplier invoices)
        - PurchaseInvoice (supplier invoices)
        """
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.expenses.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access expense analytics",
            )

        # Outgoing payments
        payment_query = select(PaymentRecord).where(
            PaymentRecord.organization_id == organization_id,
            PaymentRecord.is_deleted.is_(False),
            PaymentRecord.payment_type.in_(
                ["supplier_payment", "outgoing_transfer", "expense_payment", "refund_sent"]
            ),
            PaymentRecord.status.in_(["completed", "settled"]),
            PaymentRecord.payment_date >= period_start,
            PaymentRecord.payment_date <= period_end,
        )

        if currency:
            payment_query = payment_query.where(PaymentRecord.currency == currency)

        payments = list(self._session.scalars(payment_query).all())
        total_paid = sum(p.payment_amount for p in payments)
        payment_count = len(payments)

        # Supplier invoices (recorded expenses)
        invoice_query = select(PurchaseInvoice).where(
            PurchaseInvoice.organization_id == organization_id,
            PurchaseInvoice.is_deleted.is_(False),
            PurchaseInvoice.invoice_date >= period_start,
            PurchaseInvoice.invoice_date <= period_end,
        )
        if currency:
            invoice_query = invoice_query.where(PurchaseInvoice.currency == currency)
        invoices = list(self._session.scalars(invoice_query).all())
        total_invoiced = sum(inv.total_amount for inv in invoices)

        # By supplier
        by_supplier: dict[UUID, dict[str, Any]] = {}
        for payment in payments:
            entity_id = payment.counterparty_entity_id
            if entity_id not in by_supplier:
                by_supplier[entity_id] = {"total_paid": Decimal("0"), "payment_count": 0}
            by_supplier[entity_id]["total_paid"] += payment.payment_amount
            by_supplier[entity_id]["payment_count"] += 1

        for inv in invoices:
            if inv.supplier_entity_id not in by_supplier:
                by_supplier[inv.supplier_entity_id] = {
                    "total_paid": Decimal("0"),
                    "payment_count": 0,
                    "invoiced": Decimal("0"),
                }
            by_supplier[inv.supplier_entity_id]["invoiced"] = (
                by_supplier[inv.supplier_entity_id].get("invoiced", Decimal("0")) + inv.total_amount
            )

        # Outstanding payables
        open_payables = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "payable",
            )
        ).all()

        outstanding_payables = sum(
            obl.obligation_amount - obl.allocated_amount for obl in open_payables
        )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_paid": str(total_paid),
                "payment_count": payment_count,
                "total_invoiced": str(total_invoiced),
                "invoice_count": len(invoices),
                "outstanding_payables": str(outstanding_payables),
                "open_payable_count": len(open_payables),
            },
            "by_supplier": [
                {
                    "entity_id": str(k),
                    "total_paid": str(v.get("total_paid", Decimal("0"))),
                    "invoiced": str(v.get("invoiced", Decimal("0"))),
                    "payment_count": v.get("payment_count", 0),
                }
                for k, v in by_supplier.items()
            ],
        }

    def get_supplier_obligations(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get supplier obligations (approved payables)."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.payables.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access supplier obligations",
            )

        query = select(PaymentObligation).where(
            PaymentObligation.organization_id == organization_id,
            PaymentObligation.is_deleted.is_(False),
            PaymentObligation.obligation_type == "payable",
            PaymentObligation.due_date >= period_start,
            PaymentObligation.due_date <= period_end,
        )
        if currency:
            query = query.where(PaymentObligation.currency == currency)

        obligations = list(self._session.scalars(query).all())

        by_supplier: dict[UUID, dict[str, Any]] = {}
        for obl in obligations:
            entity_id = obl.counterparty_entity_id
            if entity_id not in by_supplier:
                by_supplier[entity_id] = {
                    "entity_id": str(entity_id),
                    "total_obligations": Decimal("0"),
                    "total_allocated": Decimal("0"),
                    "count": 0,
                }
            by_supplier[entity_id]["total_obligations"] += obl.obligation_amount
            by_supplier[entity_id]["total_allocated"] += obl.allocated_amount
            by_supplier[entity_id]["count"] += 1

        total_obligations = sum(o.obligation_amount for o in obligations)
        total_allocated = sum(o.allocated_amount for o in obligations)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_obligations": str(total_obligations),
                "total_allocated": str(total_allocated),
                "total_outstanding": str(total_obligations - total_allocated),
                "count": len(obligations),
            },
            "by_supplier": [
                {
                    **v,
                    "total_obligations": str(v["total_obligations"]),
                    "total_allocated": str(v["total_allocated"]),
                    "outstanding": str(v["total_obligations"] - v["total_allocated"]),
                }
                for v in by_supplier.values()
            ],
        }

    def get_payment_fees_analytics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze payment fees and bank charges."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.expenses.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access payment fees",
            )

        query = select(BankTransaction).where(
            BankTransaction.organization_id == organization_id,
            BankTransaction.is_deleted.is_(False),
            BankTransaction.transaction_type.in_(["fee", "charge", "commission"]),
            BankTransaction.transaction_date >= period_start,
            BankTransaction.transaction_date <= period_end,
        )
        if currency:
            query = query.where(BankTransaction.currency == currency)

        fees = list(self._session.scalars(query).all())

        by_category: dict[str, dict[str, Any]] = {}
        for fee in fees:
            cat = fee.category or "uncategorized"
            if cat not in by_category:
                by_category[cat] = {"total": Decimal("0"), "count": 0}
            by_category[cat]["total"] += fee.amount
            by_category[cat]["count"] += 1

        total_fees = sum(f.amount for f in fees)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_fees": str(total_fees),
            "fee_count": len(fees),
            "by_category": {
                k: {"total": str(v["total"]), "count": v["count"]} for k, v in by_category.items()
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # CASH POSITION & LIQUIDITY VISIBILITY (P15-009)
    # =========================================================================

    def get_cash_position(
        self,
        organization_id: UUID,
        user_id: UUID,
        as_of_date: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get cash position and liquidity visibility.

        Uses:
        - FinancialAccount (current balances)
        - BankTransaction (recent movements)
        - PaymentObligation (pending obligations)
        """
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.cash.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access cash position",
            )

        # Account balances
        accounts = self._session.scalars(
            select(FinancialAccount).where(
                FinancialAccount.organization_id == organization_id,
                FinancialAccount.is_deleted.is_(False),
                FinancialAccount.status == "active",
            )
        ).all()

        # Filter by currency if specified
        if currency:
            accounts = [a for a in accounts if a.currency == currency]

        total_current = sum(a.current_balance for a in accounts)
        total_available = sum(a.available_balance for a in accounts)

        by_account = []
        for acc in accounts:
            by_account.append(
                {
                    "account_id": str(acc.id),
                    "name": acc.name,
                    "type": acc.account_type,
                    "currency": acc.currency,
                    "current_balance": str(acc.current_balance),
                    "available_balance": str(acc.available_balance),
                    "last_reconciled": acc.last_reconciled_at.isoformat()
                    if acc.last_reconciled_at
                    else None,
                }
            )

        # Recent bank transactions (last 30 days)
        recent_start = as_of_date - timedelta(days=30)
        recent_txns = self._session.scalars(
            select(BankTransaction).where(
                BankTransaction.organization_id == organization_id,
                BankTransaction.is_deleted.is_(False),
                BankTransaction.transaction_date >= recent_start,
                BankTransaction.transaction_date <= as_of_date,
            )
        ).all()

        # Pending obligations
        pending_obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.due_date <= as_of_date + timedelta(days=30),
            )
        ).all()

        total_pending = sum(
            obl.obligation_amount - obl.allocated_amount for obl in pending_obligations
        )

        # Liquidity ratio (available / pending)
        liquidity_ratio = None
        if total_pending > 0 and total_available > 0:
            liquidity_ratio = float(total_available / total_pending)

        return {
            "as_of": as_of_date.isoformat(),
            "currency": currency,
            "summary": {
                "total_current_balance": str(total_current),
                "total_available_balance": str(total_available),
                "total_pending_obligations": str(total_pending),
                "liquidity_ratio": liquidity_ratio,
                "account_count": len(accounts),
            },
            "by_account": by_account,
            "recent_transactions_30d": len(recent_txns),
            "pending_obligations_30d": len(pending_obligations),
        }

    def get_account_balances(
        self,
        organization_id: UUID,
        user_id: UUID,
        currency: str | None = None,
    ) -> dict[str, Any]:
        """Get all financial account balances."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.cash.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access account balances",
            )

        query = select(FinancialAccount).where(
            FinancialAccount.organization_id == organization_id,
            FinancialAccount.is_deleted.is_(False),
            FinancialAccount.status == "active",
        )
        if currency:
            query = query.where(FinancialAccount.currency == currency)

        accounts = list(self._session.scalars(query).all())

        by_currency: dict[str, list[dict[str, Any]]] = {}
        for acc in accounts:
            if acc.currency not in by_currency:
                by_currency[acc.currency] = []
            by_currency[acc.currency].append(
                {
                    "account_id": str(acc.id),
                    "name": acc.name,
                    "type": acc.account_type,
                    "institution": acc.institution_name,
                    "current_balance": str(acc.current_balance),
                    "available_balance": str(acc.available_balance),
                    "opening_balance": str(acc.opening_balance),
                    "opening_balance_date": acc.opening_balance_date.isoformat()
                    if acc.opening_balance_date
                    else None,
                    "is_default": acc.is_default_for_currency,
                    "auto_reconcile": acc.auto_reconcile_enabled,
                }
            )

        return {
            "currency": currency,
            "accounts_by_currency": by_currency,
            "total_accounts": len(accounts),
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_pending_payments(
        self,
        organization_id: UUID,
        user_id: UUID,
        days_ahead: int = 30,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get pending payments and obligations."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.cash.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access pending payments",
            )

        due_date_limit = date.today() + timedelta(days=days_ahead)

        obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.due_date <= due_date_limit,
            )
        ).all()

        if currency:
            obligations = [o for o in obligations if o.currency == currency]

        by_due_date: dict[str, list[dict[str, Any]]] = {}
        for obl in obligations:
            due_str = obl.due_date.isoformat() if obl.due_date else "no_due_date"
            if due_str not in by_due_date:
                by_due_date[due_str] = []
            outstanding = obl.obligation_amount - obl.allocated_amount
            by_due_date[due_str].append(
                {
                    "obligation_id": str(obl.id),
                    "entity_id": str(obl.counterparty_entity_id)
                    if obl.counterparty_entity_id
                    else None,
                    "amount": str(obl.obligation_amount),
                    "allocated": str(obl.allocated_amount),
                    "outstanding": str(outstanding),
                    "currency": obl.currency,
                    "source_invoice_id": str(obl.source_invoice_id)
                    if obl.source_invoice_id
                    else None,
                    "description": obl.description,
                }
            )

        total_outstanding = sum(obl.obligation_amount - obl.allocated_amount for obl in obligations)

        return {
            "days_ahead": days_ahead,
            "currency": currency,
            "total_pending": str(total_outstanding),
            "obligation_count": len(obligations),
            "by_due_date": by_due_date,
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # OUTSTANDING RECEIVABLES & PAYABLES ANALYTICS (P15-010)
    # =========================================================================

    def get_outstanding_receivables(
        self,
        organization_id: UUID,
        user_id: UUID,
        as_of_date: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get outstanding receivables with aging buckets."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.receivables.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access receivables",
            )

        open_obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "receivable",
            )
        ).all()

        if currency:
            open_obligations = [o for o in open_obligations if o.currency == currency]

        aging = self._calculate_aging(open_obligations, as_of_date)

        by_customer: dict[UUID, dict[str, Any]] = {}
        for obl in open_obligations:
            entity_id = obl.counterparty_entity_id
            if entity_id not in by_customer:
                by_customer[entity_id] = {
                    "entity_id": str(entity_id),
                    "total_outstanding": Decimal("0"),
                    "obligation_count": 0,
                    "oldest_due_date": None,
                    "aging_breakdown": {
                        "current": Decimal("0"),
                        "1_30": Decimal("0"),
                        "31_60": Decimal("0"),
                        "61_90": Decimal("0"),
                        "90_plus": Decimal("0"),
                    },
                }
            outstanding = obl.obligation_amount - obl.allocated_amount
            by_customer[entity_id]["total_outstanding"] += outstanding
            by_customer[entity_id]["obligation_count"] += 1

            # Assign to aging bucket
            if obl.due_date:
                days_overdue = (as_of_date - obl.due_date).days
                if days_overdue <= 0:
                    bucket = "current"
                elif days_overdue <= 30:
                    bucket = "1_30"
                elif days_overdue <= 60:
                    bucket = "31_60"
                elif days_overdue <= 90:
                    bucket = "61_90"
                else:
                    bucket = "90_plus"
                by_customer[entity_id]["aging_breakdown"][bucket] += outstanding

                if (
                    by_customer[entity_id]["oldest_due_date"] is None
                    or obl.due_date < by_customer[entity_id]["oldest_due_date"]
                ):
                    by_customer[entity_id]["oldest_due_date"] = obl.due_date.isoformat()

        total_outstanding = sum(
            obl.obligation_amount - obl.allocated_amount for obl in open_obligations
        )

        return {
            "as_of": as_of_date.isoformat(),
            "currency": currency,
            "total_outstanding": str(total_outstanding),
            "obligation_count": len(open_obligations),
            "aging": aging,
            "by_customer": [
                {
                    **v,
                    "total_outstanding": str(v["total_outstanding"]),
                    "aging_breakdown": {k: str(v) for k, v in v["aging_breakdown"].items()},
                }
                for v in by_customer.values()
            ],
        }

    def get_outstanding_payables(
        self,
        organization_id: UUID,
        user_id: UUID,
        as_of_date: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get outstanding payables with aging buckets."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.payables.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access payables",
            )

        open_obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "payable",
            )
        ).all()

        if currency:
            open_obligations = [o for o in open_obligations if o.currency == currency]

        aging = self._calculate_aging(open_obligations, as_of_date)

        by_supplier: dict[UUID, dict[str, Any]] = {}
        for obl in open_obligations:
            entity_id = obl.counterparty_entity_id
            if entity_id not in by_supplier:
                by_supplier[entity_id] = {
                    "entity_id": str(entity_id),
                    "total_outstanding": Decimal("0"),
                    "obligation_count": 0,
                    "oldest_due_date": None,
                    "aging_breakdown": {
                        "current": Decimal("0"),
                        "1_30": Decimal("0"),
                        "31_60": Decimal("0"),
                        "61_90": Decimal("0"),
                        "90_plus": Decimal("0"),
                    },
                }
            outstanding = obl.obligation_amount - obl.allocated_amount
            by_supplier[entity_id]["total_outstanding"] += outstanding
            by_supplier[entity_id]["obligation_count"] += 1

            if obl.due_date:
                days_overdue = (as_of_date - obl.due_date).days
                if days_overdue <= 0:
                    bucket = "current"
                elif days_overdue <= 30:
                    bucket = "1_30"
                elif days_overdue <= 60:
                    bucket = "31_60"
                elif days_overdue <= 90:
                    bucket = "61_90"
                else:
                    bucket = "90_plus"
                by_supplier[entity_id]["aging_breakdown"][bucket] += outstanding

                if (
                    by_supplier[entity_id]["oldest_due_date"] is None
                    or obl.due_date < by_supplier[entity_id]["oldest_due_date"]
                ):
                    by_supplier[entity_id]["oldest_due_date"] = obl.due_date.isoformat()

        total_outstanding = sum(
            obl.obligation_amount - obl.allocated_amount for obl in open_obligations
        )

        return {
            "as_of": as_of_date.isoformat(),
            "currency": currency,
            "total_outstanding": str(total_outstanding),
            "obligation_count": len(open_obligations),
            "aging": aging,
            "by_supplier": [
                {
                    **v,
                    "total_outstanding": str(v["total_outstanding"]),
                    "aging_breakdown": {k: str(v) for k, v in v["aging_breakdown"].items()},
                }
                for v in by_supplier.values()
            ],
        }

    def get_aging_buckets(
        self,
        organization_id: UUID,
        user_id: UUID,
        as_of_date: date,
        obligation_type: str = "receivable",
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get detailed aging bucket analysis."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.receivables.read"
            if obligation_type == "receivable"
            else "analytics.payables.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access aging analysis",
            )

        obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == obligation_type,
            )
        ).all()

        if currency:
            obligations = [o for o in obligations if o.currency == currency]

        aging = self._calculate_aging(obligations, as_of_date)

        return {
            "as_of": as_of_date.isoformat(),
            "currency": currency,
            "obligation_type": obligation_type,
            "aging": aging,
        }

    def get_overdue_analysis(
        self,
        organization_id: UUID,
        user_id: UUID,
        as_of_date: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze overdue receivables and payables."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.receivables.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access overdue analysis",
            )

        receivables = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "receivable",
            )
        ).all()

        payables = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "payable",
            )
        ).all()

        if currency:
            receivables = [r for r in receivables if r.currency == currency]
            payables = [p for p in payables if p.currency == currency]

        # Overdue receivables
        overdue_receivables = [r for r in receivables if r.due_date and r.due_date < as_of_date]
        overdue_payables = [p for p in payables if p.due_date and p.due_date < as_of_date]

        total_overdue_receivables = sum(
            r.obligation_amount - r.allocated_amount for r in overdue_receivables
        )
        total_overdue_payables = sum(
            p.obligation_amount - p.allocated_amount for p in overdue_payables
        )

        # By days overdue
        receivable_buckets = {
            "1_30": Decimal("0"),
            "31_60": Decimal("0"),
            "61_90": Decimal("0"),
            "90_plus": Decimal("0"),
        }
        for r in overdue_receivables:
            days = (as_of_date - r.due_date).days
            outstanding = r.obligation_amount - r.allocated_amount
            if days <= 30:
                receivable_buckets["1_30"] += outstanding
            elif days <= 60:
                receivable_buckets["31_60"] += outstanding
            elif days <= 90:
                receivable_buckets["61_90"] += outstanding
            else:
                receivable_buckets["90_plus"] += outstanding

        payable_buckets = {
            "1_30": Decimal("0"),
            "31_60": Decimal("0"),
            "61_90": Decimal("0"),
            "90_plus": Decimal("0"),
        }
        for p in overdue_payables:
            days = (as_of_date - p.due_date).days
            outstanding = p.obligation_amount - p.allocated_amount
            if days <= 30:
                payable_buckets["1_30"] += outstanding
            elif days <= 60:
                payable_buckets["31_60"] += outstanding
            elif days <= 90:
                payable_buckets["61_90"] += outstanding
            else:
                payable_buckets["90_plus"] += outstanding

        return {
            "as_of": as_of_date.isoformat(),
            "currency": currency,
            "overdue_receivables": {
                "total": str(total_overdue_receivables),
                "count": len(overdue_receivables),
                "buckets": {k: str(v) for k, v in receivable_buckets.items()},
            },
            "overdue_payables": {
                "total": str(total_overdue_payables),
                "count": len(overdue_payables),
                "buckets": {k: str(v) for k, v in payable_buckets.items()},
            },
        }

    # =========================================================================
    # CASH FLOW ANALYSIS & HISTORICAL MOVEMENT (P15-011)
    # =========================================================================

    def get_cash_flow_analysis(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Build historical cash flow analysis from bank transactions and payments.

        Distinguishes:
        - Actual bank movements vs planned/scheduled payments
        - Internal transfers excluded
        """
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.cash.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access cash flow analysis",
            )

        # Bank credits (inflows)
        credits_query = select(BankTransaction).where(
            BankTransaction.organization_id == organization_id,
            BankTransaction.is_deleted.is_(False),
            BankTransaction.transaction_type.in_(
                ["credit", "deposit", "incoming_transfer", "customer_payment"]
            ),
            BankTransaction.transaction_date >= period_start,
            BankTransaction.transaction_date <= period_end,
        )
        if currency:
            credits_query = credits_query.where(BankTransaction.currency == currency)
        credits = list(self._session.scalars(credits_query).all())

        # Bank debits (outflows)
        debits_query = select(BankTransaction).where(
            BankTransaction.organization_id == organization_id,
            BankTransaction.is_deleted.is_(False),
            BankTransaction.transaction_type.in_(
                ["debit", "withdrawal", "outgoing_transfer", "supplier_payment", "fee", "charge"]
            ),
            BankTransaction.transaction_date >= period_start,
            BankTransaction.transaction_date <= period_end,
        )
        if currency:
            debits_query = debits_query.where(BankTransaction.currency == currency)
        debits = list(self._session.scalars(debits_query).all())

        # Exclude internal transfers (same organization accounts)
        internal_transfer_types = ["internal_transfer", "transfer_between_own_accounts"]
        credits = [c for c in credits if c.transaction_type not in internal_transfer_types]
        debits = [d for d in debits if d.transaction_type not in internal_transfer_types]

        # Also get payment records for reconciliation
        self._session.scalars(
            select(PaymentRecord).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.payment_date >= period_start,
                PaymentRecord.payment_date <= period_end,
            )
        ).all()

        total_credits = sum(c.amount for c in credits)
        total_debits = sum(d.amount for d in debits)
        net_cash_flow = total_credits - total_debits

        # Categorize by type
        credit_by_type: dict[str, Decimal] = {}
        for c in credits:
            t = c.transaction_type or "uncategorized"
            credit_by_type[t] = credit_by_type.get(t, Decimal("0")) + c.amount

        debit_by_type: dict[str, Decimal] = {}
        for d in debits:
            t = d.transaction_type or "uncategorized"
            debit_by_type[t] = debit_by_type.get(t, Decimal("0")) + d.amount

        # Daily cash flow
        daily_flow: dict[str, dict[str, Decimal]] = {}
        for c in credits:
            day = c.transaction_date.isoformat()
            if day not in daily_flow:
                daily_flow[day] = {"credits": Decimal("0"), "debits": Decimal("0")}
            daily_flow[day]["credits"] += c.amount
        for d in debits:
            day = d.transaction_date.isoformat()
            if day not in daily_flow:
                daily_flow[day] = {"credits": Decimal("0"), "debits": Decimal("0")}
            daily_flow[day]["debits"] += d.amount

        daily_series = [
            {
                "date": day,
                "credits": str(v["credits"]),
                "debits": str(v["debits"]),
                "net": str(v["credits"] - v["debits"]),
            }
            for day, v in sorted(daily_flow.items())
        ]

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_credits": str(total_credits),
                "total_debits": str(total_debits),
                "net_cash_flow": str(net_cash_flow),
                "credit_count": len(credits),
                "debit_count": len(debits),
            },
            "credits_by_type": {k: str(v) for k, v in credit_by_type.items()},
            "debits_by_type": {k: str(v) for k, v in debit_by_type.items()},
            "daily_cash_flow": daily_series,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_historical_cash_movements(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get historical cash movements with categorization."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.cash.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access cash movements",
            )

        # This would typically use pre-aggregated data for performance
        # For now, delegate to cash_flow_analysis
        return self.get_cash_flow_analysis(
            organization_id, user_id, period_start, period_end, currency
        )

    # =========================================================================
    # FINANCIAL PERIOD COMPARISON & TREND ANALYSIS (P15-012)
    # =========================================================================

    def get_period_comparison(
        self,
        organization_id: UUID,
        user_id: UUID,
        current_start: date,
        current_end: date,
        comparison_type: str = "previous_period",  # previous_period | mom | qoq | yoy | custom
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Compare financial metrics across periods."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.financial.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access period comparison",
            )

        # Calculate comparison period
        if comparison_type == "previous_period":
            days = (current_end - current_start).days
            prev_end = current_start - timedelta(days=1)
            prev_start = prev_end - timedelta(days=days)
        elif comparison_type == "mom":
            # Month over month
            if current_start.month == 1:
                prev_start = current_start.replace(year=current_start.year - 1, month=12)
            else:
                prev_start = current_start.replace(month=current_start.month - 1)
            prev_end = current_start - timedelta(days=1)
        elif comparison_type == "qoq":
            # Quarter over quarter
            quarter = (current_start.month - 1) // 3
            prev_quarter = quarter - 1
            if prev_quarter < 0:
                prev_start = current_start.replace(year=current_start.year - 1, month=10)
            else:
                prev_start = current_start.replace(month=prev_quarter * 3 + 1)
            prev_end = current_start - timedelta(days=1)
        elif comparison_type == "yoy":
            # Year over year
            prev_start = current_start.replace(year=current_start.year - 1)
            prev_end = current_end.replace(year=current_end.year - 1)
        else:
            raise AppError(
                status=400,
                code="invalid_comparison_type",
                title="Invalid comparison type",
                detail="Must be one of: previous_period, mom, qoq, yoy",
            )

        # Get metrics for both periods
        current_metrics = self._get_period_financial_metrics(
            organization_id, current_start, current_end, currency
        )
        previous_metrics = self._get_period_financial_metrics(
            organization_id, prev_start, prev_end, currency
        )

        # Calculate changes
        changes = {}
        for key in current_metrics:
            curr = current_metrics[key]
            prev = previous_metrics.get(key, Decimal("0"))
            if prev != 0:
                change_pct = float((curr - prev) / prev * 100)
            else:
                change_pct = 100.0 if curr > 0 else 0.0
            changes[key] = {
                "current": str(curr),
                "previous": str(prev),
                "change": str(curr - prev),
                "change_pct": round(change_pct, 2),
            }

        return {
            "current_period": {"start": current_start.isoformat(), "end": current_end.isoformat()},
            "comparison_period": {"start": prev_start.isoformat(), "end": prev_end.isoformat()},
            "comparison_type": comparison_type,
            "currency": currency,
            "metrics": changes,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_trend_analysis(
        self,
        organization_id: UUID,
        user_id: UUID,
        metric_codes: list[str],
        periods: int = 12,
        granularity: str = "monthly",
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get trend analysis for specified metrics over multiple periods."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.financial.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access trend analysis",
            )

        # Use AggregationRecord for performance
        end_date = date.today()
        if granularity == "monthly":
            start_date = end_date.replace(day=1) - timedelta(days=periods * 30)
        elif granularity == "quarterly":
            start_date = end_date - timedelta(days=periods * 90)
        else:
            start_date = end_date - timedelta(days=periods * 365)

        # Get aggregation types
        agg_type_map = {"monthly": "monthly", "quarterly": "quarterly", "annually": "annually"}
        agg_type = agg_type_map.get(granularity, "monthly")

        results = {}
        for metric_code in metric_codes:
            # Get metric definition
            metric_def = (
                self._session.query(MetricDefinition)
                .filter(
                    MetricDefinition.organization_id == organization_id,
                    MetricDefinition.code == metric_code,
                )
                .first()
            )

            if not metric_def:
                results[metric_code] = {"error": "Metric not found"}
                continue

            # Query aggregation records
            query = select(AggregationRecord).where(
                AggregationRecord.organization_id == organization_id,
                AggregationRecord.aggregation_type == agg_type,
                AggregationRecord.period_start >= start_date,
                AggregationRecord.period_end <= end_date,
                AggregationRecord.currency == currency,
            )
            records = list(self._session.scalars(query).all())

            series = []
            for record in records:
                val = record.metric_values.get(metric_code) if record.metric_values else None
                if val:
                    series.append(
                        {
                            "period_start": record.period_start.isoformat(),
                            "period_end": record.period_end.isoformat(),
                            "value": float(val.get("value", 0)),
                            "sample_size": val.get("sample_size"),
                        }
                    )

            series.sort(key=lambda x: x["period_start"])

            # Calculate trend
            values = [p["value"] for p in series]
            trend = self._calculate_trend(values)

            results[metric_code] = {
                "granularity": granularity,
                "currency": currency,
                "series": series,
                "trend": trend,
                "latest_value": str(values[-1]) if values else "0",
            }

        return {
            "metric_codes": metric_codes,
            "periods": periods,
            "granularity": granularity,
            "currency": currency,
            "results": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_custom_period_comparison(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_a_start: date,
        period_a_end: date,
        period_b_start: date,
        period_b_end: date,
        metric_codes: list[str],
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Compare two arbitrary periods."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.financial.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access period comparison",
            )

        metrics_a = self._get_period_financial_metrics(
            organization_id, period_a_start, period_a_end, currency
        )
        metrics_b = self._get_period_financial_metrics(
            organization_id, period_b_start, period_b_end, currency
        )

        changes = {}
        for key in metric_codes:
            if key in metrics_a and key in metrics_b:
                curr = metrics_a[key]
                prev = metrics_b[key]
                if prev != 0:
                    change_pct = float((curr - prev) / prev * 100)
                else:
                    change_pct = 100.0 if curr > 0 else 0.0
                changes[key] = {
                    "period_a": str(curr),
                    "period_b": str(prev),
                    "change": str(curr - prev),
                    "change_pct": round(change_pct, 2),
                }

        return {
            "period_a": {"start": period_a_start.isoformat(), "end": period_a_end.isoformat()},
            "period_b": {"start": period_b_start.isoformat(), "end": period_b_end.isoformat()},
            "currency": currency,
            "metrics": changes,
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _calculate_aging(
        self,
        obligations: list[PaymentObligation],
        as_of_date: date,
    ) -> dict[str, str]:
        """Calculate aging buckets for obligations."""
        buckets = {
            "current": Decimal("0"),
            "1_30": Decimal("0"),
            "31_60": Decimal("0"),
            "61_90": Decimal("0"),
            "90_plus": Decimal("0"),
        }

        for obl in obligations:
            outstanding = obl.obligation_amount - obl.allocated_amount
            if obl.due_date:
                days_overdue = (as_of_date - obl.due_date).days
                if days_overdue <= 0:
                    buckets["current"] += outstanding
                elif days_overdue <= 30:
                    buckets["1_30"] += outstanding
                elif days_overdue <= 60:
                    buckets["31_60"] += outstanding
                elif days_overdue <= 90:
                    buckets["61_90"] += outstanding
                else:
                    buckets["90_plus"] += outstanding
            else:
                buckets["current"] += outstanding

        return {k: str(v) for k, v in buckets.items()}

    def _get_collection_trends(
        self,
        organization_id: UUID,
        end_date: date,
        currency: str = "USD",
        months: int = 12,
    ) -> list[dict[str, Any]]:
        """Get monthly collection trends."""
        trends = []
        for i in range(months):
            period_end = end_date.replace(day=1) - timedelta(days=i * 30)
            period_start = period_end - timedelta(days=30)

            payments = self._session.scalars(
                select(PaymentRecord).where(
                    PaymentRecord.organization_id == organization_id,
                    PaymentRecord.is_deleted.is_(False),
                    PaymentRecord.payment_type.in_(["customer_receipt", "incoming_transfer"]),
                    PaymentRecord.status.in_(["completed", "settled"]),
                    PaymentRecord.payment_date >= period_start,
                    PaymentRecord.payment_date <= period_end,
                )
            ).all()

            total = sum(p.payment_amount for p in payments)
            trends.append(
                {
                    "period": period_start.strftime("%Y-%m"),
                    "total_collected": str(total),
                    "payment_count": len(payments),
                }
            )

        trends.reverse()  # Chronological order
        return trends

    def _get_period_financial_metrics(
        self,
        organization_id: UUID,
        period_start: date,
        period_end: date,
        currency: str,
    ) -> dict[str, Decimal]:
        """Get key financial metrics for a period."""
        metrics = {}

        # Revenue (incoming payments)
        revenue = self._session.scalar(
            select(func.coalesce(func.sum(PaymentRecord.payment_amount), Decimal("0"))).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.payment_type.in_(["customer_receipt", "incoming_transfer"]),
                PaymentRecord.status.in_(["completed", "settled"]),
                PaymentRecord.payment_date >= period_start,
                PaymentRecord.payment_date <= period_end,
            )
        ) or Decimal("0")
        metrics["revenue"] = revenue

        # Expenses (outgoing payments)
        expenses = self._session.scalar(
            select(func.coalesce(func.sum(PaymentRecord.payment_amount), Decimal("0"))).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.payment_type.in_(
                    ["supplier_payment", "outgoing_transfer", "expense_payment"]
                ),
                PaymentRecord.status.in_(["completed", "settled"]),
                PaymentRecord.payment_date >= period_start,
                PaymentRecord.payment_date <= period_end,
            )
        ) or Decimal("0")
        metrics["expenses"] = expenses

        # Net cash flow
        metrics["net_cash_flow"] = revenue - expenses

        # Outstanding receivables
        receivables = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "receivable",
            )
        ).all()
        if currency:
            receivables = [r for r in receivables if r.currency == currency]
        metrics["outstanding_receivables"] = sum(
            r.obligation_amount - r.allocated_amount for r in receivables
        )

        # Outstanding payables
        payables = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partial"]),
                PaymentObligation.obligation_type == "payable",
            )
        ).all()
        if currency:
            payables = [p for p in payables if p.currency == currency]
        metrics["outstanding_payables"] = sum(
            p.obligation_amount - p.allocated_amount for p in payables
        )

        # Net position
        metrics["net_position"] = (
            metrics["outstanding_receivables"] - metrics["outstanding_payables"]
        )

        return metrics

    def _calculate_trend(self, values: list[float]) -> dict[str, Any]:
        """Calculate simple trend from values."""
        if len(values) < 2:
            return {"direction": "insufficient_data", "slope": 0, "r_squared": 0}

        n = len(values)
        x = list(range(n))
        y = values

        # Simple linear regression
        sum_x = sum(x)
        sum_y = sum(y)
        sum_xy = sum(x[i] * y[i] for i in range(n))
        sum_x2 = sum(x[i] ** 2 for i in range(n))

        slope = (
            (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x**2)
            if (n * sum_x2 - sum_x**2) != 0
            else 0
        )
        intercept = (sum_y - slope * sum_x) / n

        # R-squared
        y_pred = [slope * xi + intercept for xi in x]
        ss_res = sum((y[i] - y_pred[i]) ** 2 for i in range(n))
        ss_tot = sum((yi - sum_y / n) ** 2 for yi in y)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0

        direction = "increasing" if slope > 0.01 else "decreasing" if slope < -0.01 else "stable"

        return {
            "direction": direction,
            "slope": round(slope, 4),
            "intercept": round(intercept, 4),
            "r_squared": round(r_squared, 4),
        }
