"""Adjustment Service.

P19-035 — Refund, Credit Note & Billing Adjustment Engine.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    BillingAccount,
    BillingAdjustment,
    CreditNote,
    CreditNoteApplication,
    Invoice,
    Subscription,
)
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.db.models import Organization


class AdjustmentService:
    """Billing adjustment management service."""

    def __init__(self, session) -> None:
        self._session = session

    # =========================================================================
    # BILLING ADJUSTMENTS
    # =========================================================================

    def create_adjustment(
        self,
        organization_id: UUID,
        billing_account_id: UUID,
        adjustment_type: str,
        amount: Decimal,
        currency: str,
        reason: str,
        description: str | None = None,
        subscription_id: UUID | None = None,
        invoice_id: UUID | None = None,
        created_by: UUID | None = None,
    ) -> BillingAdjustment:
        """Create a billing adjustment."""
        # Validate organization
        org = self._session.get(Organization, organization_id)
        if not org:
            raise AppError(
                status=404,
                code="organization_not_found",
                title="Organization not found",
                detail="Organization not found",
            )

        # Validate billing account
        account = self._session.get(BillingAccount, billing_account_id)
        if not account or account.organization_id != organization_id:
            raise AppError(
                status=404,
                code="billing_account_not_found",
                title="Billing account not found",
                detail="Billing account not found for this organization",
            )

        # Validate adjustment type
        if adjustment_type not in ("credit", "charge", "waiver", "write_off"):
            raise AppError(
                status=400,
                code="invalid_adjustment_type",
                title="Invalid adjustment type",
                detail="Adjustment type must be one of: credit, charge, waiver, write_off",
            )

        if amount == 0:
            raise AppError(
                status=400,
                code="zero_amount",
                title="Zero amount",
                detail="Adjustment amount cannot be zero",
            )

        if currency and not currency.isupper():
            raise AppError(
                status=400,
                code="invalid_currency",
                title="Invalid currency",
                detail="Currency must be 3-letter ISO 4217 code",
            )

        # Validate subscription if provided
        if subscription_id:
            subscription = self._session.get(Subscription, subscription_id)
            if not subscription or subscription.organization_id != organization_id:
                raise AppError(
                    status=404,
                    code="subscription_not_found",
                    title="Subscription not found",
                    detail="Subscription not found for this organization",
                )

        # Validate invoice if provided
        if invoice_id:
            invoice = self._session.get(Invoice, invoice_id)
            if not invoice or invoice.organization_id != organization_id:
                raise AppError(
                    status=404,
                    code="invoice_not_found",
                    title="Invoice not found",
                    detail="Invoice not found for this organization",
                )

        # Create adjustment
        adjustment = BillingAdjustment(
            id=new_id(),
            organization_id=organization_id,
            billing_account_id=billing_account_id,
            subscription_id=subscription_id,
            invoice_id=invoice_id,
            adjustment_type=adjustment_type,
            amount=amount,
            currency=currency,
            reason=reason,
            description=description,
            status="pending",
            created_by=created_by or UUID("00000000-0000-0000-0000-000000000000"),
        )

        self._session.add(adjustment)
        self._session.flush()
        return adjustment

    def get_adjustment(self, adjustment_id: UUID) -> BillingAdjustment | None:
        """Get adjustment by ID."""
        return self._session.get(BillingAdjustment, adjustment_id)

    def list_adjustments(
        self,
        organization_id: UUID | None = None,
        billing_account_id: UUID | None = None,
        subscription_id: UUID | None = None,
        invoice_id: UUID | None = None,
        status: str | None = None,
        adjustment_type: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list:
        """List adjustments with filters."""
        query = select(BillingAdjustment)

        if organization_id:
            query = query.where(BillingAdjustment.organization_id == organization_id)
        if billing_account_id:
            query = query.where(BillingAdjustment.billing_account_id == billing_account_id)
        if subscription_id:
            query = query.where(BillingAdjustment.subscription_id == subscription_id)
        if invoice_id:
            query = query.where(BillingAdjustment.invoice_id == invoice_id)
        if status:
            query = query.where(BillingAdjustment.status == status)
        if adjustment_type:
            query = query.where(BillingAdjustment.adjustment_type == adjustment_type)
        if start_date:
            query = query.where(BillingAdjustment.created_at >= start_date)
        if end_date:
            query = query.where(BillingAdjustment.created_at <= end_date)

        query = query.order_by(BillingAdjustment.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def approve_adjustment(
        self,
        adjustment_id: UUID,
        approved_by: UUID,
    ) -> BillingAdjustment:
        """Approve a pending adjustment."""
        adjustment = self._session.get(BillingAdjustment, adjustment_id)
        if not adjustment:
            raise AppError(
                status=404,
                code="adjustment_not_found",
                title="Adjustment not found",
                detail="Adjustment not found",
            )

        if adjustment.status != "pending":
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail="Only pending adjustments can be approved",
            )

        adjustment.status = "approved"
        adjustment.approved_by = approved_by
        adjustment.approved_at = datetime.now(UTC)
        self._session.flush()
        return adjustment

    def reject_adjustment(
        self,
        adjustment_id: UUID,
        rejected_by: UUID,
        reason: str,
    ) -> BillingAdjustment:
        """Reject a pending adjustment."""
        adjustment = self._session.get(BillingAdjustment, adjustment_id)
        if not adjustment:
            raise AppError(
                status=404,
                code="adjustment_not_found",
                title="Adjustment not found",
                detail="Adjustment not found",
            )

        if adjustment.status != "pending":
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail="Only pending adjustments can be rejected",
            )

        adjustment.status = "rejected"
        adjustment.description = (adjustment.description or "") + f"\nRejected: {reason}"
        adjustment.updated_at = datetime.now(UTC)
        self._session.flush()
        return adjustment

    def apply_adjustment(
        self,
        adjustment_id: UUID,
        applied_by: UUID,
    ) -> BillingAdjustment:
        """Apply an approved adjustment."""
        adjustment = self._session.get(BillingAdjustment, adjustment_id)
        if not adjustment:
            raise AppError(
                status=404,
                code="adjustment_not_found",
                title="Adjustment not found",
                detail="Adjustment not found",
            )

        if adjustment.status != "approved":
            raise AppError(
                status=400,
                code="not_approved",
                title="Not approved",
                detail="Adjustment must be approved before applying",
            )

        if adjustment.adjustment_type == "credit":
            # Create credit note
            if not adjustment.invoice_id:
                raise AppError(
                    status=400,
                    code="invoice_required",
                    title="Invoice required",
                    detail="Credit adjustments require an invoice reference",
                )

            credit_note = CreditNote(
                id=new_id(),
                invoice_id=adjustment.invoice_id,
                organization_id=adjustment.organization_id,
                billing_account_id=adjustment.billing_account_id,
                credit_number=f"CN-{datetime.now(UTC).year}-{new_id().hex[:6].upper()}",
                reason="adjustment",
                amount=abs(adjustment.amount),
                tax_amount=Decimal(0),
                total_amount=abs(adjustment.amount),
                status="issued",
                applied_amount=Decimal(0),
                remaining_amount=abs(adjustment.amount),
                issue_date=date.today(),
                created_by=adjustment.created_by,
            )
            self._session.add(credit_note)
            self._session.flush()

            # Apply to invoice
            self._apply_credit_to_invoice(adjustment.invoice_id, credit_note)

            adjustment.applied_to_invoice_id = credit_note.invoice_id

        elif adjustment.adjustment_type == "charge":
            # Create additional invoice line
            if not adjustment.invoice_id:
                raise AppError(
                    status=400,
                    code="invoice_required",
                    title="Invoice required",
                    detail="Charge adjustments require an invoice reference",
                )

            from invoicetruth.billing.domain.models import InvoiceLine

            line = InvoiceLine(
                id=new_id(),
                invoice_id=adjustment.invoice_id,
                description=adjustment.reason,
                quantity=Decimal(1),
                unit_price=abs(adjustment.amount),
                discount_amount=Decimal(0),
                tax_rate=Decimal(0),
                tax_amount=Decimal(0),
                taxable=True,
                line_subtotal=abs(adjustment.amount),
                line_total=abs(adjustment.amount),
                sort_order=999,
            )
            self._session.add(line)

            # Update invoice totals
            invoice = self._session.get(Invoice, adjustment.invoice_id)
            if invoice:
                invoice.subtotal += abs(adjustment.amount)
                invoice.total_amount += abs(adjustment.amount)
                invoice.amount_due += abs(adjustment.amount)
                invoice.updated_at = datetime.now(UTC)

        elif adjustment.adjustment_type == "waiver":
            # Waive amount due on invoice
            if not adjustment.invoice_id:
                raise AppError(
                    status=400,
                    code="invoice_required",
                    title="Invoice required",
                    detail="Waiver adjustments require an invoice reference",
                )

            invoice = self._session.get(Invoice, adjustment.invoice_id)
            if invoice:
                waiver_amount = min(abs(adjustment.amount), invoice.amount_due)
                invoice.amount_due -= waiver_amount
                invoice.amount_paid += waiver_amount

                if invoice.amount_due <= Decimal("0.01"):
                    invoice.status = "paid"
                    invoice.paid_at = datetime.now(UTC)
                    invoice.amount_due = Decimal(0)
                elif invoice.amount_paid > 0:
                    invoice.status = "partially_paid"

                invoice.updated_at = datetime.now(UTC)

        elif adjustment.adjustment_type == "write_off":
            # Write off uncollectible amount
            if not adjustment.invoice_id:
                raise AppError(
                    status=400,
                    code="invoice_required",
                    title="Invoice required",
                    detail="Write-off adjustments require an invoice reference",
                )

            invoice = self._session.get(Invoice, adjustment.invoice_id)
            if invoice:
                write_off_amount = min(abs(adjustment.amount), invoice.amount_due)
                invoice.amount_due -= write_off_amount

                if invoice.amount_due <= Decimal("0.01"):
                    invoice.status = "uncollectible"
                    invoice.amount_due = Decimal(0)

                invoice.updated_at = datetime.now(UTC)

        adjustment.status = "applied"
        adjustment.applied_at = datetime.now(UTC)
        adjustment.applied_by = UUID("00000000-0000-0000-0000-000000000000")  # Would be passed in
        self._session.flush()
        return adjustment

    def _apply_credit_to_invoice(self, invoice_id: UUID, credit_note: CreditNote) -> None:
        """Apply credit note to invoice."""
        invoice = self._session.get(Invoice, invoice_id)
        credit_note = self._session.get(CreditNote, credit_note.id)

        if not invoice or not credit_note:
            return

        applied = min(credit_note.remaining_amount, invoice.amount_due)

        CreditNoteApplication(
            id=new_id(),
            credit_note_id=credit_note.id,
            invoice_id=invoice_id,
            amount_applied=applied,
        )

        credit_note.applied_amount += applied
        credit_note.remaining_amount -= applied

        if credit_note.remaining_amount <= Decimal("0.01"):
            credit_note.status = "applied"
            credit_note.applied_at = datetime.now(UTC)

        invoice.amount_paid += applied
        invoice.amount_due -= applied

        if invoice.amount_due <= Decimal("0.01"):
            invoice.status = "paid"
            invoice.paid_at = datetime.now(UTC)
            invoice.amount_due = Decimal(0)
        elif invoice.amount_paid > 0:
            invoice.status = "partially_paid"

        invoice.updated_at = datetime.now(UTC)

    def cancel_adjustment(self, adjustment_id: UUID) -> BillingAdjustment:
        """Cancel a pending adjustment."""
        adjustment = self._session.get(BillingAdjustment, adjustment_id)
        if not adjustment:
            raise AppError(
                status=404,
                code="adjustment_not_found",
                title="Adjustment not found",
                detail="Adjustment not found",
            )

        if adjustment.status not in ("pending", "approved"):
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail="Only pending or approved adjustments can be cancelled",
            )

        adjustment.status = "cancelled"
        adjustment.updated_at = datetime.now(UTC)
        self._session.flush()
        return adjustment

    def get_adjustment_stats(
        self,
        organization_id: UUID,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[str, Any]:
        """Get adjustment statistics for an organization."""
        query = select(BillingAdjustment).where(
            BillingAdjustment.organization_id == organization_id,
        )

        if start_date:
            query = query.where(BillingAdjustment.created_at >= start_date)
        if end_date:
            query = query.where(BillingAdjustment.created_at <= end_date)

        adjustments = list(self._session.scalars(query).all())

        stats = {
            "total_count": len(adjustments),
            "total_amount": Decimal(0),
            "by_type": {},
            "by_status": {},
            "pending_count": 0,
            "approved_count": 0,
            "applied_count": 0,
            "rejected_count": 0,
            "cancelled_count": 0,
        }

        for adj in adjustments:
            stats["total_amount"] += adj.amount

            if adj.adjustment_type not in stats["by_type"]:
                stats["by_type"][adj.adjustment_type] = {"count": 0, "amount": Decimal(0)}
            stats["by_type"][adj.adjustment_type]["count"] += 1
            stats["by_type"][adj.adjustment_type]["amount"] += adj.amount

            if adj.status not in stats["by_status"]:
                stats["by_status"][adj.status] = {"count": 0, "amount": Decimal(0)}
            stats["by_status"][adj.status]["count"] += 1
            stats["by_status"][adj.status]["amount"] += adj.amount

            if adj.status == "pending":
                stats["pending_count"] += 1
            elif adj.status == "approved":
                stats["approved_count"] += 1
            elif adj.status == "applied":
                stats["applied_count"] += 1
            elif adj.status == "rejected":
                stats["rejected_count"] += 1
            elif adj.status == "cancelled":
                stats["cancelled_count"] += 1

        return stats


def get_adjustment_service(session: Session) -> AdjustmentService:
    """Dependency injection for AdjustmentService."""
    return AdjustmentService(session)
