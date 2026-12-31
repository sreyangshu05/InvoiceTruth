"""Invoice Service.

P19-026 — SaaS Invoice Generation Engine.
P19-027 — Invoice Line Item & Financial Calculation Engine.
P19-028 — Tax Calculation & Jurisdiction Configuration.
P19-029 — Invoice PDF Generation & Customer Download.
P19-030 — Invoice Delivery, Reminders & Customer History.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from typing import Any
from uuid import UUID

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    BillingAccount,
    CreditNote,
    CreditNoteApplication,
    Invoice,
    InvoiceLine,
    InvoiceTax,
    Plan,
    Price,
    Subscription,
)
from invoicetruth.billing.service.tax_service import TaxService
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id


class InvoiceService:
    """Invoice generation and management service."""

    def __init__(self, session) -> None:
        self._session = session
        self._tax = TaxService(session)

    # =========================================================================
    # INVOICE GENERATION
    # =========================================================================

    def generate_subscription_invoice(
        self,
        subscription_id: UUID,
        period_start: date | None = None,
        period_end: date | None = None,
        issue_date: date | None = None,
        due_date: date | None = None,
    ) -> Invoice:
        """Generate an invoice for a subscription period."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        if subscription.status not in ("active", "trialing", "past_due"):
            raise AppError(
                status=400,
                code="invalid_subscription_status",
                title="Invalid subscription status",
                detail=f"Cannot generate invoice for subscription in status: {subscription.status}",
            )

        # Get plan and price
        self._session.get(Plan, subscription.plan_id)
        price = self._session.get(Price, subscription.price_id)

        if not price:
            raise AppError(
                status=404,
                code="price_not_found",
                title="Price not found",
                detail="Subscription price not found",
            )

        # Determine billing period
        if period_start is None:
            period_start = subscription.current_period_start.date()
        if period_end is None:
            period_end = subscription.current_period_end.date()

        if issue_date is None:
            issue_date = date.today()

        if due_date is None:
            due_date = issue_date + timedelta(days=7)  # Net 7 days

        # Get billing account
        billing_account = self._session.get(BillingAccount, subscription.billing_account_id)
        if not billing_account:
            raise AppError(
                status=404,
                code="billing_account_not_found",
                title="Billing account not found",
                detail="Billing account not found for subscription",
            )

        # Generate invoice number
        invoice_number = self._generate_invoice_number(subscription.organization_id)
        sequence_number = self._get_next_sequence_number(subscription.organization_id)

        # Calculate amounts
        line_items = self._build_line_items(subscription, price)

        # Calculate totals
        subtotal = sum(item.line_subtotal for item in line_items)
        discount_amount = sum(item.discount_amount for item in line_items)
        tax_amount = sum(item.tax_amount for item in line_items)
        total_amount = subtotal - discount_amount + tax_amount

        # Get tax configuration
        self._tax.get_tax_configuration(subscription.organization_id)

        # Create invoice
        invoice = Invoice(
            id=new_id(),
            billing_account_id=subscription.billing_account_id,
            organization_id=subscription.organization_id,
            subscription_id=subscription_id,
            invoice_number=invoice_number,
            sequence_number=sequence_number,
            status="open",
            issue_date=issue_date,
            due_date=due_date,
            period_start=period_start,
            period_end=period_end,
            currency=price.currency,
            subtotal=subtotal,
            discount_amount=discount_amount,
            tax_amount=tax_amount,
            total_amount=total_amount,
            amount_paid=Decimal(0),
            amount_due=total_amount,
            tax_inclusive=price.tax_behavior == "inclusive",
            tax_rates=self._get_tax_rates_summary(line_items),
            billing_address_snapshot=self._get_billing_address_snapshot(billing_account),
            created_by=UUID("00000000-0000-0000-0000-000000000000"),
        )

        self._session.add(invoice)
        self._session.flush()

        # Add line items
        for item in line_items:
            item.invoice_id = invoice.id
            self._session.add(item)

        self._session.flush()
        return invoice

    def _build_line_items(
        self,
        subscription: Subscription,
        price: Price,
    ) -> list[InvoiceLine]:
        """Build invoice line items for a subscription."""
        line_items = []

        # Main subscription line
        if price.billing_scheme == "per_seat":
            description = f"{price.plan.name} ({subscription.quantity} seats)"
            quantity = Decimal(subscription.quantity)
        else:
            description = price.plan.name if hasattr(price, "plan") else "Subscription"
            quantity = Decimal(1)

        line = InvoiceLine(
            id=new_id(),
            invoice_id=None,  # Will be set after invoice creation
            price_id=price.id,
            price_version=price.version,
            plan_id=subscription.plan_id,
            description=description,
            detail={
                "period_start": subscription.current_period_start.isoformat(),
                "period_end": subscription.current_period_end.isoformat(),
            },
            quantity=quantity,
            unit_price=price.amount,
            discount_amount=Decimal(0),
            tax_rate=Decimal("0.18"),  # Default 18% GST
            tax_amount=Decimal(0),
            taxable=True,
            line_subtotal=price.amount,
            line_total=price.amount,
            sort_order=0,
        )

        # Calculate tax
        line.tax_rate = Decimal("0.18")
        line.tax_amount = (line.line_subtotal * Decimal("0.18")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        line.line_total = line.line_subtotal + line.tax_amount

        line_items.append(line)

        # Add usage overage lines if applicable
        # (Would be implemented with usage aggregates)

        return [line]

    def _get_tax_rates_summary(self, line_items: list) -> list[dict[str, Any]]:
        """Generate tax rates summary for invoice."""
        tax_rates = {}
        for item in line_items:
            if item.tax_amount > 0:
                rate_key = f"{item.tax_type or 'GST'}_{item.tax_rate}"
                if rate_key not in tax_rates:
                    tax_rates[rate_key] = {
                        "rate": float(item.tax_rate),
                        "amount": Decimal("0"),
                        "tax_type": item.tax_type or "GST",
                    }
                tax_rates[rate_key]["amount"] += item.tax_amount

        return list(tax_rates.values())

    def _get_billing_address_snapshot(self, billing_account: BillingAccount) -> dict[str, Any]:
        """Create billing address snapshot for invoice."""
        return {
            "legal_name": billing_account.legal_name,
            "billing_address": billing_account.billing_address,
            "tax_id": billing_account.tax_id,
        }

    def _get_next_sequence_number(self, organization_id: UUID) -> int:
        """Get next invoice sequence number for organization."""
        last = self._session.scalar(
            select(func.max(Invoice.sequence_number)).where(Invoice.organization_id == UUID)
        )
        return (last or 0) + 1

    def _generate_invoice_number(self, organization_id: UUID) -> str:
        """Generate unique invoice number."""
        sequence = self._get_next_sequence_number(organization_id)
        return f"INV-{datetime.now(UTC).year}-{sequence:06d}"

    # =========================================================================
    # INVOICE MANAGEMENT
    # =========================================================================

    def get_invoice(self, invoice_id: UUID) -> Invoice | None:
        """Get invoice by ID."""
        return self._session.get(Invoice, invoice_id)

    def get_invoice_by_number(self, invoice_number: str, organization_id: UUID) -> Invoice | None:
        """Get invoice by number and organization."""
        return self._session.scalar(
            select(Invoice).where(
                Invoice.invoice_number == invoice_number,
                Invoice.organization_id == organization_id,
            )
        )

    def list_invoices(
        self,
        organization_id: UUID | None = None,
        billing_account_id: UUID | None = None,
        status: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Invoice]:
        """List invoices with filters."""
        query = select(Invoice)

        if billing_account_id:
            query = query.where(Invoice.billing_account_id == billing_account_id)
        elif organization_id:
            query = query.where(Invoice.organization_id == organization_id)

        if status:
            query = query.where(Invoice.status == status)
        if start_date:
            query = query.where(Invoice.issue_date >= start_date)
        if end_date:
            query = query.where(Invoice.issue_date <= end_date)

        query = query.order_by(Invoice.issue_date.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def get_invoice_detail(self, invoice_id: UUID) -> dict[str, Any] | None:
        """Get invoice with all line items and taxes."""
        invoice = self._session.get(Invoice, invoice_id)
        if not invoice:
            return None

        lines = list(
            self._session.scalars(
                select(InvoiceLine)
                .where(InvoiceLine.invoice_id == invoice_id)
                .order_by(InvoiceLine.sort_order)
            ).all()
        )

        taxes = list(
            self._session.scalars(
                select(InvoiceTax).where(InvoiceTax.invoice_id == invoice_id)
            ).all()
        )

        credit_notes = list(
            self._session.scalars(
                select(CreditNoteApplication).where(CreditNoteApplication.invoice_id == invoice_id)
            ).all()
        )

        return {
            "invoice": invoice,
            "lines": lines,
            "taxes": taxes,
            "credit_notes": credit_notes,
        }

    def mark_invoice_paid(
        self,
        invoice_id: UUID,
        payment_amount: Decimal,
        payment_date: datetime | None = None,
    ) -> Invoice:
        """Mark invoice as paid."""
        invoice = self._session.get(Invoice, invoice_id)
        if not invoice:
            raise AppError(
                status=404,
                code="invoice_not_found",
                title="Invoice not found",
                detail="Invoice not found",
            )

        if invoice.status == "paid":
            raise AppError(
                status=400,
                code="already_paid",
                title="Already paid",
                detail="Invoice is already paid",
            )

        min(payment_amount, invoice.amount_due)
        invoice.amount_paid += payment_amount
        invoice.amount_due = invoice.total_amount - invoice.amount_paid

        if invoice.amount_due <= Decimal("0.01"):
            invoice.status = "paid"
            invoice.paid_at = datetime.now(UTC)
            invoice.amount_due = Decimal(0)
        elif invoice.amount_paid > 0:
            invoice.status = "partially_paid"

        invoice.updated_at = datetime.now(UTC)
        self._session.flush()
        return invoice

    def void_invoice(self, invoice_id: UUID, reason: str) -> Invoice:
        """Void an invoice."""
        invoice = self._session.get(Invoice, invoice_id)
        if not invoice:
            raise AppError(
                status=404,
                code="invoice_not_found",
                title="Invoice not found",
                detail="Invoice not found",
            )

        if invoice.status in ("paid", "partially_paid"):
            raise AppError(
                status=400,
                code="cannot_void_paid_invoice",
                title="Cannot void paid invoice",
                detail="Cannot void an invoice that has been paid",
            )

        invoice.status = "void"
        invoice.updated_at = datetime.now(UTC)
        self._session.flush()
        return invoice

    # =========================================================================
    # INVOICE PDF GENERATION
    # =========================================================================

    def generate_invoice_pdf(self, invoice_id: UUID) -> bytes:
        """Generate PDF for invoice."""
        invoice = self._session.get(Invoice, invoice_id)
        if not invoice:
            raise AppError(
                status=404,
                code="invoice_not_found",
                title="Invoice not found",
                detail="Invoice not found",
            )

        # Fetch line items and taxes
        lines = list(
            self._session.scalars(
                select(InvoiceLine)
                .where(InvoiceLine.invoice_id == invoice_id)
                .order_by(InvoiceLine.sort_order)
            ).all()
        )
        taxes = list(
            self._session.scalars(
                select(InvoiceTax).where(InvoiceTax.invoice_id == invoice_id)
            ).all()
        )

        # Get billing account
        billing_account = self._session.get(BillingAccount, invoice.billing_account_id)

        # Render PDF
        pdf_content = self._render_invoice_pdf(invoice, lines, taxes, billing_account)

        # Update invoice with PDF info
        invoice.pdf_generated_at = datetime.now(UTC)
        invoice.pdf_version += 1
        invoice.pdf_url = f"/api/v1/billing/invoices/{invoice_id}/pdf"

        self._session.flush()
        return pdf_content

    def _render_invoice_pdf(
        self,
        invoice: Invoice,
        lines: list[InvoiceLine],
        taxes: list[InvoiceTax],
        billing_account: BillingAccount | None,
    ) -> bytes:
        """Render invoice as a professional PDF using reportlab."""
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=20 * mm,
            rightMargin=20 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
            title=f"Invoice {invoice.invoice_number}",
            author="InvoiceTruth",
        )

        # Styles
        styles = getSampleStyleSheet()
        brand_color = colors.HexColor("#1a3a5e")
        accent_color = colors.HexColor("#2a6f97")
        light_gray = colors.HexColor("#f4f6f8")
        border_color = colors.HexColor("#d0d5dd")

        title_style = ParagraphStyle(
            "BrandTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=24,
            textColor=brand_color,
            alignment=TA_LEFT,
            spaceAfter=2,
        )
        subtitle_style = ParagraphStyle(
            "BrandSubtitle",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=10,
            textColor=colors.HexColor("#666666"),
            alignment=TA_LEFT,
        )
        heading_style = ParagraphStyle(
            "SectionHeading",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            textColor=brand_color,
            alignment=TA_LEFT,
            spaceBefore=10,
            spaceAfter=4,
        )
        normal_style = ParagraphStyle(
            "Normal",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=9,
            textColor=colors.black,
            alignment=TA_LEFT,
        )
        right_style = ParagraphStyle(
            "Right",
            parent=normal_style,
            alignment=TA_RIGHT,
        )
        bold_right_style = ParagraphStyle(
            "BoldRight",
            parent=right_style,
            fontName="Helvetica-Bold",
        )

        story = []

        # ---- Header: InvoiceTruth branding ----
        story.append(Paragraph("INVOICETRUTH", title_style))
        story.append(Paragraph("Clarity in Every Transaction.", subtitle_style))
        story.append(Spacer(1, 6))
        story.append(HRFlowable(width="100%", thickness=2, color=brand_color))
        story.append(Spacer(1, 8))

        # Invoice title and number row
        header_table = Table(
            [
                [
                    Paragraph(
                        "INVOICE", ParagraphStyle("InvTitle", parent=title_style, fontSize=16)
                    ),
                    "",
                ]
            ],
            colWidths=[120 * mm, 60 * mm],
        )
        header_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (0, 0), TA_LEFT),
                    ("ALIGN", (1, 0), (1, 0), TA_RIGHT),
                ]
            )
        )
        story.append(header_table)

        # Invoice metadata
        meta_data = [
            ["Invoice Number:", invoice.invoice_number, "Issue Date:", str(invoice.issue_date)],
            ["Status:", invoice.status.title(), "Due Date:", str(invoice.due_date)],
            [
                "Currency:",
                invoice.currency,
                "Billing Period:",
                f"{invoice.period_start} to {invoice.period_end}"
                if invoice.period_start and invoice.period_end
                else "—",
            ],
        ]
        meta_table = Table(meta_data, colWidths=[35 * mm, 55 * mm, 30 * mm, 50 * mm])
        meta_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(meta_table)
        story.append(Spacer(1, 8))

        # ---- Seller and Customer details ----
        seller_info = [
            ["InvoiceTruth", "Bill To:"],
            [
                "SaaS Billing Department",
                billing_account.legal_name if billing_account else "Customer",
            ],
            [
                "support@invoicetruth.example",
                billing_account.billing_address.get("line1", "")
                if billing_account and billing_account.billing_address
                else "",
            ],
            [
                "",
                billing_account.billing_address.get("city", "")
                if billing_account and billing_account.billing_address
                else "",
            ],
            [
                "",
                billing_account.billing_address.get("country", "")
                if billing_account and billing_account.billing_address
                else "",
            ],
        ]
        if billing_account and billing_account.tax_id:
            seller_info.append(["GSTIN / Tax ID:", billing_account.tax_id])

        details_table = Table(seller_info, colWidths=[70 * mm, 70 * mm])
        details_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica"),
                    ("FONTNAME", (0, 5), (0, 5), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(details_table)
        story.append(Spacer(1, 10))

        # ---- Line items table ----
        story.append(Paragraph("Line Items", heading_style))

        line_data = [
            [
                Paragraph(
                    "Description",
                    ParagraphStyle(
                        "h",
                        parent=normal_style,
                        fontName="Helvetica-Bold",
                        fontSize=8.5,
                        textColor=colors.white,
                    ),
                ),
                Paragraph(
                    "Qty",
                    ParagraphStyle(
                        "h2",
                        parent=normal_style,
                        fontName="Helvetica-Bold",
                        fontSize=8.5,
                        textColor=colors.white,
                        alignment=TA_RIGHT,
                    ),
                ),
                Paragraph(
                    "Unit Price",
                    ParagraphStyle(
                        "h3",
                        parent=normal_style,
                        fontName="Helvetica-Bold",
                        fontSize=8.5,
                        textColor=colors.white,
                        alignment=TA_RIGHT,
                    ),
                ),
                Paragraph(
                    "Amount",
                    ParagraphStyle(
                        "h4",
                        parent=normal_style,
                        fontName="Helvetica-Bold",
                        fontSize=8.5,
                        textColor=colors.white,
                        alignment=TA_RIGHT,
                    ),
                ),
            ]
        ]

        for line in lines:
            line_data.append(
                [
                    Paragraph(line.description, normal_style),
                    Paragraph(f"{line.quantity}", right_style),
                    Paragraph(f"{line.unit_price} {invoice.currency}", right_style),
                    Paragraph(f"{line.line_total} {invoice.currency}", right_style),
                ]
            )

        # Totals
        line_data.append(
            [
                Paragraph("", normal_style),
                Paragraph("", right_style),
                Paragraph("Subtotal:", bold_right_style),
                Paragraph(f"{invoice.subtotal} {invoice.currency}", bold_right_style),
            ]
        )
        if invoice.discount_amount and invoice.discount_amount > 0:
            line_data.append(
                [
                    Paragraph("", normal_style),
                    Paragraph("", right_style),
                    Paragraph("Discount:", bold_right_style),
                    Paragraph(f"-{invoice.discount_amount} {invoice.currency}", bold_right_style),
                ]
            )
        if invoice.tax_amount and invoice.tax_amount > 0:
            line_data.append(
                [
                    Paragraph("", normal_style),
                    Paragraph("", right_style),
                    Paragraph("Tax:", bold_right_style),
                    Paragraph(f"{invoice.tax_amount} {invoice.currency}", bold_right_style),
                ]
            )
        line_data.append(
            [
                Paragraph("", normal_style),
                Paragraph("", right_style),
                Paragraph(
                    "Total Due:",
                    ParagraphStyle(
                        "total", parent=bold_right_style, fontSize=10, textColor=brand_color
                    ),
                ),
                Paragraph(
                    f"{invoice.total_amount} {invoice.currency}",
                    ParagraphStyle(
                        "total2", parent=bold_right_style, fontSize=10, textColor=brand_color
                    ),
                ),
            ]
        )
        line_data.append(
            [
                Paragraph("", normal_style),
                Paragraph("", right_style),
                Paragraph("Amount Paid:", bold_right_style),
                Paragraph(f"{invoice.amount_paid} {invoice.currency}", bold_right_style),
            ]
        )
        line_data.append(
            [
                Paragraph("", normal_style),
                Paragraph("", right_style),
                Paragraph(
                    "Balance Due:",
                    ParagraphStyle(
                        "balance",
                        parent=bold_right_style,
                        fontSize=10,
                        textColor=colors.HexColor("#b00020"),
                    ),
                ),
                Paragraph(
                    f"{invoice.amount_due} {invoice.currency}",
                    ParagraphStyle(
                        "balance2",
                        parent=bold_right_style,
                        fontSize=10,
                        textColor=colors.HexColor("#b00020"),
                    ),
                ),
            ]
        )

        lines_table = Table(line_data, colWidths=[70 * mm, 20 * mm, 35 * mm, 35 * mm])
        lines_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), brand_color),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ALIGN", (1, 0), (-1, -1), TA_RIGHT),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.5, border_color),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_gray]),
                    ("BACKGROUND", (2, -4), (-1, -4), light_gray),
                    ("BACKGROUND", (2, -2), (-1, -2), light_gray),
                    ("BACKGROUND", (2, -1), (-1, -1), light_gray),
                    ("SPAN", (2, -4), (2, -4)),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(lines_table)
        story.append(Spacer(1, 8))

        # ---- Tax breakdown ----
        if taxes:
            story.append(Paragraph("Tax Breakdown", heading_style))
            tax_data = [
                [
                    Paragraph(
                        "Type",
                        ParagraphStyle(
                            "th",
                            parent=normal_style,
                            fontName="Helvetica-Bold",
                            fontSize=8.5,
                            textColor=colors.white,
                        ),
                    ),
                    Paragraph(
                        "Rate",
                        ParagraphStyle(
                            "th2",
                            parent=normal_style,
                            fontName="Helvetica-Bold",
                            fontSize=8.5,
                            textColor=colors.white,
                            alignment=TA_RIGHT,
                        ),
                    ),
                    Paragraph(
                        "Taxable Amount",
                        ParagraphStyle(
                            "th3",
                            parent=normal_style,
                            fontName="Helvetica-Bold",
                            fontSize=8.5,
                            textColor=colors.white,
                            alignment=TA_RIGHT,
                        ),
                    ),
                    Paragraph(
                        "Tax Amount",
                        ParagraphStyle(
                            "th4",
                            parent=normal_style,
                            fontName="Helvetica-Bold",
                            fontSize=8.5,
                            textColor=colors.white,
                            alignment=TA_RIGHT,
                        ),
                    ),
                ]
            ]
            for t in taxes:
                tax_data.append(
                    [
                        Paragraph(t.tax_type.upper() if t.tax_type else "GST", normal_style),
                        Paragraph(f"{t.tax_rate * 100:.2f}%", right_style),
                        Paragraph(f"{t.taxable_amount} {invoice.currency}", right_style),
                        Paragraph(f"{t.tax_amount} {invoice.currency}", right_style),
                    ]
                )
            tax_table = Table(tax_data, colWidths=[40 * mm, 30 * mm, 50 * mm, 40 * mm])
            tax_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), accent_color),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                        ("ALIGN", (1, 0), (-1, -1), TA_RIGHT),
                        ("GRID", (0, 0), (-1, -1), 0.5, border_color),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_gray]),
                        ("TOPPADDING", (0, 0), (-1, -1), 3),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )
            story.append(tax_table)
            story.append(Spacer(1, 8))

        # ---- Footer ----
        story.append(Spacer(1, 15))
        story.append(HRFlowable(width="100%", thickness=1, color=border_color))
        story.append(Spacer(1, 6))
        story.append(
            Paragraph(
                (
                    "InvoiceTruth — SaaS Billing. This invoice is "
                    "generated electronically and is valid "
                )(
                    "without a physical signature. For billing "
                    "inquiries, contact "
                    "support@invoicetruth.example."
                ),
                ParagraphStyle(
                    "footer",
                    parent=normal_style,
                    fontSize=7.5,
                    textColor=colors.HexColor("#666666"),
                ),
            )
        )

        doc.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes

    def get_invoice_pdf_url(self, invoice_id: UUID) -> str:
        """Get URL for invoice PDF download."""
        invoice = self._session.get(Invoice, invoice_id)
        if not invoice:
            raise AppError(
                status=404,
                code="invoice_not_found",
                title="Invoice not found",
                detail="Invoice not found",
            )

        if not invoice.pdf_url:
            # Generate on demand
            self.generate_invoice_pdf(invoice.id)
            invoice = self._session.get(Invoice, invoice_id)

        return invoice.pdf_url or f"/api/v1/billing/invoices/{invoice_id}/pdf"

    # =========================================================================
    # CREDIT NOTES
    # =========================================================================

    def create_credit_note(
        self,
        invoice_id: UUID,
        reason: str,
        amount: Decimal,
        tax_amount: Decimal = Decimal(0),
        reason_detail: str | None = None,
    ) -> CreditNote:
        """Create a credit note for an invoice."""
        invoice = self._session.get(Invoice, invoice_id)
        if not invoice:
            raise AppError(
                status=404,
                code="invoice_not_found",
                title="Invoice not found",
                detail="Invoice not found",
            )

        if invoice.status in ("void", "credit_note"):
            raise AppError(
                status=400,
                code="invalid_invoice_state",
                title="Invalid invoice state",
                detail="Cannot create credit note for voided or credited invoice",
            )

        if amount > invoice.amount_due:
            raise AppError(
                status=400,
                code="credit_exceeds_due",
                title="Credit exceeds amount due",
                detail="Credit note amount cannot exceed amount due",
            )

        credit_number = f"CN-{datetime.now(UTC).year}-{new_id().hex[:6].upper()}"

        credit_note = CreditNote(
            id=new_id(),
            invoice_id=invoice_id,
            organization_id=invoice.organization_id,
            billing_account_id=invoice.billing_account_id,
            credit_number=credit_number,
            reason=reason,
            amount=amount,
            tax_amount=tax_amount,
            total_amount=amount + tax_amount,
            status="issued",
            applied_amount=Decimal(0),
            remaining_amount=amount + tax_amount,
            issue_date=date.today(),
            created_by=UUID("00000000-0000-0000-0000-000000000000"),
        )

        self._session.add(credit_note)
        self._session.flush()

        # Apply to invoice
        self._apply_credit_to_invoice(invoice, credit_note)

        return credit_note

    def _apply_credit_to_invoice(self, invoice: Invoice, credit_note: CreditNote) -> None:
        """Apply credit note to invoice."""
        applied = min(credit_note.remaining_amount, invoice.amount_due)

        # Create application record
        CreditNoteApplication(
            id=new_id(),
            credit_note_id=credit_note.id,
            invoice_id=invoice.id,
            amount_applied=applied,
        )

        # Update credit note
        credit_note.applied_amount += applied
        credit_note.remaining_amount -= applied

        if credit_note.remaining_amount <= Decimal("0.01"):
            credit_note.status = "applied"
            credit_note.applied_at = datetime.now(UTC)

        # Update invoice
        invoice.amount_paid += applied
        invoice.amount_due -= applied

        if invoice.amount_due <= Decimal("0.01"):
            invoice.status = "paid"
            invoice.paid_at = datetime.now(UTC)
            invoice.amount_due = Decimal(0)

        self._session.flush()

    def get_credit_note(self, credit_note_id: UUID) -> CreditNote | None:
        """Get credit note by ID."""
        return self._session.get(CreditNote, credit_note_id)

    def list_credit_notes(
        self,
        organization_id: UUID | None = None,
        invoice_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[CreditNote]:
        """List credit notes."""
        query = select(CreditNote)

        if organization_id:
            query = query.where(CreditNote.organization_id == organization_id)
        if invoice_id:
            query = query.where(CreditNote.invoice_id == invoice_id)
        if status:
            query = query.where(CreditNote.status == status)

        query = query.order_by(CreditNote.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def void_credit_note(self, credit_note_id: UUID, reason: str) -> CreditNote:
        """Void a credit note."""
        credit_note = self._session.get(CreditNote, credit_note_id)
        if not credit_note:
            raise AppError(
                status=404,
                code="credit_note_not_found",
                title="Credit note not found",
                detail="Credit note not found",
            )

        if credit_note.status == "voided":
            raise AppError(
                status=400,
                code="already_voided",
                title="Already voided",
                detail="Credit note is already voided",
            )

        if credit_note.applied_amount > 0:
            raise AppError(
                status=400,
                code="cannot_void_applied_credit",
                title="Cannot void applied credit",
                detail="Cannot void a credit note that has been applied",
            )

        credit_note.status = "voided"
        credit_note.voided_at = datetime.now(UTC)
        credit_note.void_reason = reason
        credit_note.updated_at = datetime.now(UTC)

        self._session.flush()
        return credit_note

    # =========================================================================
    # INVOICE DELIVERY & REMINDERS
    # =========================================================================

    def send_invoice(self, invoice_id: UUID) -> bool:
        """Send invoice to customer via email."""
        # This would integrate with the notification service
        # For now, just mark as sent
        invoice = self._session.get(Invoice, invoice_id)
        if not invoice:
            raise AppError(
                status=404,
                code="invoice_not_found",
                title="Invoice not found",
                detail="Invoice not found",
            )

        # TODO: Integrate with notification service
        # await notification_service.send_invoice(invoice)

        return True

    def send_payment_reminder(self, invoice_id: UUID) -> bool:
        """Send payment reminder for overdue invoice."""
        invoice = self._session.get(Invoice, invoice_id)
        if not invoice:
            raise AppError(
                status=404,
                code="invoice_not_found",
                title="Invoice not found",
                detail="Invoice not found",
            )

        if invoice.status not in ("open", "partially_paid"):
            raise AppError(
                status=400,
                code="invalid_invoice_status",
                title="Invalid invoice status",
                detail="Can only send reminders for open or partially paid invoices",
            )

        if invoice.due_date >= date.today():
            raise AppError(
                status=400,
                code="not_overdue",
                title="Invoice not overdue",
                detail="Invoice is not yet overdue",
            )

        # TODO: Integrate with notification service
        return True

    def send_upcoming_renewal_notice(self, subscription_id: UUID, days_before: int = 7) -> bool:
        """Send upcoming renewal notice."""
        subscription = self._session.get(Subscription, subscription_id)
        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Subscription not found",
                detail="Subscription not found",
            )

        if subscription.status != "active":
            raise AppError(
                status=400,
                code="invalid_subscription_status",
                title="Invalid subscription status",
                detail="Can only send renewal notices for active subscriptions",
            )

        renewal_date = subscription.current_period_end.date()
        notice_date = renewal_date - timedelta(days=days_before)

        if date.today() != notice_date:
            return False  # Not time to send yet

        # TODO: Integrate with notification service
        return True


def get_invoice_service(session: Session) -> InvoiceService:
    """Dependency injection for InvoiceService."""
    return InvoiceService(session)
