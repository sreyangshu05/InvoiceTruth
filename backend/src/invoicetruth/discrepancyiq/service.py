"""DiscrepancyIQ business logic services.

P12-013 through P12-031 — Core detection and investigation services.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.discrepancyiq.domain.models import (
    CorrectiveAction,
    DetectionResult,
    DetectionRule,
    DetectionRuleVersionHistory,
    DetectionRun,
    DiscrepancyAuditEvent,
    DiscrepancyCategory,
    DiscrepancyFinding,
    DiscrepancyType,
    EvidenceReference,
    FalsePositiveRecord,
    InvestigationCase,
    InvestigationDecision,
    InvestigationNote,
    InvestigationTask,
    ResolutionRecord,
    RiskAssessment,
)
from invoicetruth.discrepancyiq.repository import (
    CorrectiveActionRepository,
    DetectionResultRepository,
    DetectionRuleRepository,
    DetectionRunRepository,
    DiscrepancyAuditEventRepository,
    DiscrepancyCategoryRepository,
    DiscrepancyFindingRepository,
    DiscrepancyTypeRepository,
    EvidenceReferenceRepository,
    FalsePositiveRecordRepository,
    InvestigationCaseRepository,
    InvestigationDecisionRepository,
    InvestigationNoteRepository,
    InvestigationTaskRepository,
    ResolutionRecordRepository,
    RiskAssessmentRepository,
)
from invoicetruth.entitylink.domain.models import Entity
from invoicetruth.paymatch.repository import (
    BankTransactionRepository,
    PaymentObligationRepository,
    PaymentRecordRepository,
    ReconciliationRepository,
)
from invoicetruth.purchaseverify.domain.models import (
    PurchaseInvoice,
    PurchaseOrderItem,
)

# Lazy imports to avoid table name conflicts
# from invoicetruth.deliveryproof.domain.models import (
#     Shipment,
#     GoodsReceipt,
#     ServiceAgreement,
# )
# from invoicetruth.entitylink.domain.models import Entity


class DiscrepancyIQError(Exception):
    """Base exception for DiscrepancyIQ service errors."""

    def __init__(self, code: str, title: str, detail: str, status: int = 400):
        self.code = code
        self.title = title
        self.detail = detail
        self.status = status
        super().__init__(detail)


class TaxonomyService:
    """Service for managing discrepancy taxonomy."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self.categories = DiscrepancyCategoryRepository(session)
        self.types = DiscrepancyTypeRepository(session)

    def create_category(self, data: dict, actor_id: UUID) -> DiscrepancyCategory:
        category = DiscrepancyCategory(
            organization_id=data["organization_id"],
            code=data["code"],
            name=data["name"],
            description=data.get("description"),
            parent_category_id=data.get("parent_category_id"),
            default_severity=data.get("default_severity", "medium"),
            requires_investigation=data.get("requires_investigation", True),
            auto_resolve_allowed=data.get("auto_resolve_allowed", False),
            financial_impact_type=data.get("financial_impact_type"),
            sort_order=data.get("sort_order", 0),
            created_by_user_id=actor_id,
        )
        return self.categories.create(category)

    def create_type(self, data: dict, actor_id: UUID) -> DiscrepancyType:
        dtype = DiscrepancyType(
            organization_id=data["organization_id"],
            category_id=data["category_id"],
            code=data["code"],
            name=data["name"],
            description=data.get("description"),
            default_severity=data.get("default_severity", "medium"),
            requires_investigation=data.get("requires_investigation", True),
            typical_detection_method=data.get("typical_detection_method"),
            financial_impact_type=data.get("financial_impact_type"),
            impact_calculation_method=data.get("impact_calculation_method"),
            is_active=data.get("is_active", True),
            sort_order=data.get("sort_order", 0),
            created_by_user_id=actor_id,
        )
        return self.types.create(dtype)

    def get_category_tree(self, organization_id: UUID) -> list[dict]:
        """Get hierarchical category tree."""
        categories = self.categories.list_categories(organization_id, is_active=True)
        # Build tree
        cat_map = {c.id: {"category": c, "children": []} for c in categories}
        roots = []
        for cat in categories:
            if cat.parent_category_id and cat.parent_category_id in cat_map:
                cat_map[cat.parent_category_id]["children"].append(cat_map[cat.id])
            else:
                roots.append(cat_map[cat.id])
        return roots


class DetectionRuleService:
    """Service for managing detection rules."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self.rules = DetectionRuleRepository(session)
        self.history = DetectionRuleRepository(session)

    def create_rule(self, data: dict, actor_id: UUID) -> DetectionRule:
        rule = DetectionRule(
            organization_id=data["organization_id"],
            code=data["code"],
            version=1,
            name=data["name"],
            description=data.get("description"),
            discrepancy_type_id=data["discrepancy_type_id"],
            rule_definition=data["rule_definition"],
            severity=data.get("severity", "medium"),
            confidence_weight=data.get("confidence_weight", Decimal("1.0")),
            scope_entity_types=data.get("scope_entity_types"),
            scope_financial_account_ids=data.get("scope_financial_account_ids"),
            scope_counterparty_entity_ids=data.get("scope_counterparty_entity_ids"),
            amount_tolerance=data.get("amount_tolerance"),
            amount_tolerance_percentage=data.get("amount_tolerance_percentage"),
            date_tolerance_days=data.get("date_tolerance_days"),
            is_active=data.get("is_active", True),
            effective_from=data.get("effective_from"),
            effective_to=data.get("effective_to"),
            run_frequency=data.get("run_frequency"),
            created_by_user_id=actor_id,
        )
        rule = self.rules.create(rule)
        return rule

    def update_rule(self, rule_id: UUID, data: dict, actor_id: UUID) -> DetectionRule:
        rule = self.rules.get_by_id(data["organization_id"], rule_id)
        if not rule:
            raise DiscrepancyIQError(
                code="rule_not_found",
                title="Detection rule not found",
                detail=f"Rule {rule_id} not found",
                status=404,
            )

        # Record version history
        history = DetectionRuleVersionHistory(
            detection_rule_id=rule_id,
            version=rule.version,
            action="updated",
            previous_definition=rule.rule_definition,
            new_definition=data.get("rule_definition", rule.rule_definition),
            changed_by_user_id=actor_id,
            change_reason=data.get("change_reason"),
        )
        self._session.add(history)

        # Update rule
        if "rule_definition" in data:
            rule.rule_definition = data["rule_definition"]
            rule.version += 1
        if "name" in data:
            rule.name = data["name"]
        if "description" in data:
            rule.description = data["description"]
        if "severity" in data:
            rule.severity = data["severity"]
        if "confidence_weight" in data:
            rule.confidence_weight = data["confidence_weight"]
        if "is_active" in data:
            rule.is_active = data["is_active"]
        if "effective_from" in data:
            rule.effective_from = data["effective_from"]
        if "effective_to" in data:
            rule.effective_to = data["effective_to"]

        return self.rules.update(rule)

    def get_active_rules(self, organization_id: UUID) -> list[DetectionRule]:
        stmt = select(DetectionRule).where(
            DetectionRule.organization_id == organization_id,
            DetectionRule.is_active.is_(True),
        )
        return list(self._session.scalars(stmt))


class DetectionEngine:
    """Core detection engine for running rules and generating findings."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self.runs = DetectionRunRepository(session)
        self.results = DetectionResultRepository(session)
        self.findings = DiscrepancyFindingRepository(session)
        self.rules_repo = DetectionRuleRepository(session)
        self.audit = DiscrepancyAuditEventRepository(session)

    def run_detection(
        self,
        organization_id: UUID,
        triggered_by: str,
        actor_id: UUID | None,
        rule_ids: list[UUID] | None = None,
        scope_start_date: datetime | None = None,
        scope_end_date: datetime | None = None,
        scope_entity_types: list[str] | None = None,
        scope_counterparty_entity_ids: list[UUID] | None = None,
    ) -> DetectionRun:
        """Execute a detection run."""
        # Get rules to execute
        if rule_ids:
            rules = []
            for rid in rule_ids:
                rule = self.rules_repo.get_by_id(organization_id, rid)
                if rule and rule.is_active:
                    rules.append(rule)
        else:
            rules = self.rules_repo.get_active_rules(organization_id)

        if not rules:
            raise DiscrepancyIQError(
                code="no_rules",
                title="No active rules",
                detail="No active detection rules found for this organization",
                status=400,
            )

        # Create run record
        run_number = f"RUN-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        run = DetectionRun(
            organization_id=organization_id,
            run_number=run_number,
            triggered_by=triggered_by,
            triggered_by_user_id=actor_id,
            rule_ids=[str(r.id) for r in rules],
            rule_versions={str(r.id): r.version for r in rules},
            scope_start_date=scope_start_date,
            scope_end_date=scope_end_date,
            scope_entity_types=scope_entity_types,
            scope_counterparty_entity_ids=[str(c) for c in scope_counterparty_entity_ids]
            if scope_counterparty_entity_ids
            else None,
            status="running",
            started_at=datetime.now(),
        )
        run = self.runs.create(run)

        try:
            total_records = 0
            total_findings = 0

            for rule in rules:
                # Execute rule
                findings_count = self._execute_rule(
                    run,
                    rule,
                    organization_id,
                    scope_start_date,
                    scope_end_date,
                    scope_entity_types,
                    scope_counterparty_entity_ids,
                )
                total_findings += findings_count
                total_records += 1  # Simplified

                # Update rule last run
                self.rules_repo.update_last_run(rule.id, datetime.now())

            run.status = "completed"
            run.completed_at = datetime.now()
            run.rules_executed = len(rules)
            run.records_evaluated = total_records
            run.findings_generated = total_findings
            self.runs.update(run)

            return run

        except Exception as e:
            run.status = "failed"
            run.completed_at = datetime.now()
            run.errors = [{"error": str(e)}]
            self.runs.update(run)
            raise

    def _execute_rule(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        scope_start_date: datetime | None,
        scope_end_date: datetime | None,
        scope_entity_types: list[str] | None,
        scope_counterparty_entity_ids: list[UUID] | None,
    ) -> int:
        """Execute a single detection rule."""
        findings_count = 0

        rule_def = rule.rule_definition
        detection_method = rule_def.get("method", "rule_based")

        if detection_method == "rule_based":
            findings_count = self._execute_rule_based(
                run,
                rule,
                organization_id,
                scope_start_date,
                scope_end_date,
                scope_entity_types,
                scope_counterparty_entity_ids,
            )
        elif detection_method == "statistical":
            findings_count = self._execute_statistical(
                run,
                rule,
                organization_id,
                scope_start_date,
                scope_end_date,
                scope_entity_types,
                scope_counterparty_entity_ids,
            )
        else:
            # Default to rule-based
            findings_count = self._execute_rule_based(
                run,
                rule,
                organization_id,
                scope_start_date,
                scope_end_date,
                scope_entity_types,
                scope_counterparty_entity_ids,
            )

        return findings_count

    def _execute_rule_based(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        scope_start_date: datetime | None,
        scope_end_date: datetime | None,
        scope_entity_types: list[str] | None,
        scope_counterparty_entity_ids: list[UUID] | None,
    ) -> int:
        """Execute a deterministic rule-based detection."""
        findings_count = 0

        rule_def = rule.rule_definition
        rule_type = rule_def.get("rule_type")

        # Get the appropriate source records based on entity types
        if rule_type == "invoice_po_amount":
            findings_count = self._detect_invoice_po_amount_mismatch(
                run, rule, organization_id, scope_start_date, scope_end_date
            )
        elif rule_type == "invoice_po_quantity":
            findings_count = self._detect_invoice_po_quantity_mismatch(
                run, rule, organization_id, scope_start_date, scope_end_date
            )
        elif rule_type == "invoice_delivery":
            findings_count = self._detect_invoice_delivery_mismatch(
                run, rule, organization_id, scope_start_date, scope_end_date
            )
        elif rule_type == "payment_invoice":
            findings_count = self._detect_payment_invoice_mismatch(
                run, rule, organization_id, scope_start_date, scope_end_date
            )
        elif rule_type == "bank_settlement":
            findings_count = self._detect_bank_settlement_mismatch(
                run, rule, organization_id, scope_start_date, scope_end_date
            )
        elif rule_type == "duplicate_invoice":
            findings_count = self._detect_duplicate_invoice(
                run, rule, organization_id, scope_start_date, scope_end_date
            )
        elif rule_type == "duplicate_payment":
            findings_count = self._detect_duplicate_payment(
                run, rule, organization_id, scope_start_date, scope_end_date
            )
        elif rule_type == "tax_calculation":
            findings_count = self._detect_tax_calculation_error(
                run, rule, organization_id, scope_start_date, scope_end_date
            )
        elif rule_type == "supplier_identity":
            findings_count = self._detect_supplier_identity_mismatch(
                run, rule, organization_id, scope_start_date, scope_end_date
            )
        elif rule_type == "outstanding_balance":
            findings_count = self._detect_outstanding_balance_inconsistency(
                run, rule, organization_id, scope_start_date, scope_end_date
            )
        else:
            # Generic rule execution
            findings_count = self._execute_generic_rule(
                run, rule, organization_id, scope_start_date, scope_end_date
            )

        return findings_count

    def _detect_invoice_po_amount_mismatch(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Detect invoice amount exceeding PO amount."""
        findings_count = 0

        # Get purchase invoices and their matched POs
        from invoicetruth.purchaseverify.repository import (
            PurchaseInvoiceRepository,
            PurchaseOrderRepository,
        )

        pi_repo = PurchaseInvoiceRepository(self._session)
        po_repo = PurchaseOrderRepository(self._session)

        # Get invoices in scope
        invoices, _ = pi_repo.list_invoices(
            organization_id=organization_id,
            start_date=start_date,
            end_date=end_date,
            page=1,
            page_size=1000,
        )

        rule_def = rule.rule_definition
        tolerance = Decimal(str(rule_def.get("amount_tolerance", "0")))
        tolerance_pct = Decimal(str(rule_def.get("amount_tolerance_percentage", "0")))

        for invoice in invoices:
            if not invoice.purchase_order_id:
                continue

            po = po_repo.get_by_id(organization_id, invoice.purchase_order_id)
            if not po:
                continue

            # Compare totals
            invoice_total = invoice.total_amount or Decimal("0")
            po_total = po.total_amount or Decimal("0")

            if invoice_total > po_total:
                diff = invoice_total - po_total
                tolerance_amount = tolerance
                if tolerance_pct > 0:
                    tolerance_amount = max(
                        tolerance_amount, po_total * tolerance_pct / Decimal("100")
                    )

                if diff > tolerance_amount:
                    # Create detection result
                    result = self._create_detection_result(
                        run,
                        rule,
                        organization_id,
                        "purchase_invoice",
                        invoice.id,
                        "purchase_order",
                        po.id,
                        is_discrepancy=True,
                        confidence=Decimal("0.9"),
                        severity=rule.severity,
                        financial_impact_amount=diff,
                        financial_impact_currency=invoice.currency,
                        financial_impact_type="overbilling",
                        evaluation={
                            "invoice_total": str(invoice_total),
                            "po_total": str(po_total),
                            "difference": str(diff),
                            "tolerance": str(tolerance_amount),
                        },
                        evidence_refs=[
                            {"type": "purchase_invoice", "id": str(invoice.id), "role": "primary"},
                            {"type": "purchase_order", "id": str(po.id), "role": "supporting"},
                        ],
                    )
                    self._promote_to_finding(result, organization_id)
                    findings_count += 1

        return findings_count

    def _detect_invoice_po_quantity_mismatch(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Detect invoice quantity exceeding PO quantity."""
        findings_count = 0

        from invoicetruth.purchaseverify.repository import PurchaseInvoiceRepository

        pi_repo = PurchaseInvoiceRepository(self._session)

        invoices, _ = pi_repo.list_invoices(
            organization_id=organization_id,
            start_date=start_date,
            end_date=end_date,
            page=1,
            page_size=1000,
        )

        for invoice in invoices:
            if not invoice.purchase_order_id:
                continue

            # Compare line items
            for inv_item in invoice.items:
                po_item = self._session.get(PurchaseOrderItem, inv_item.purchase_order_item_id)
                if not po_item:
                    continue

                if inv_item.quantity > po_item.quantity:
                    diff = inv_item.quantity - po_item.quantity
                    # Create detection result
                    result = self._create_detection_result(
                        run,
                        rule,
                        organization_id,
                        "purchase_invoice_item",
                        inv_item.id,
                        "purchase_order_item",
                        po_item.id,
                        is_discrepancy=True,
                        confidence=Decimal("0.85"),
                        severity=rule.severity,
                        financial_impact_amount=inv_item.line_total or Decimal("0"),
                        financial_impact_currency=inv_item.currency,
                        financial_impact_type="overbilling",
                        evaluation={
                            "invoiced_quantity": str(inv_item.quantity),
                            "ordered_quantity": str(po_item.quantity),
                            "difference": str(diff),
                        },
                        evidence_refs=[
                            {
                                "type": "purchase_invoice_item",
                                "id": str(inv_item.id),
                                "role": "primary",
                            },
                            {
                                "type": "purchase_order_item",
                                "id": str(po_item.id),
                                "role": "supporting",
                            },
                        ],
                    )
                    self._promote_to_finding(result, organization_id)
                    findings_count += 1

        return findings_count

    def _detect_invoice_delivery_mismatch(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Detect invoice without delivery evidence."""
        findings_count = 0

        from invoicetruth.purchaseverify.repository import PurchaseInvoiceRepository

        pi_repo = PurchaseInvoiceRepository(self._session)

        invoices, _ = pi_repo.list_invoices(
            organization_id=organization_id,
            start_date=start_date,
            end_date=end_date,
            page=1,
            page_size=1000,
        )

        # Check for goods receipts using direct query to avoid import conflicts
        from invoicetruth.deliveryproof.domain.models import GoodsReceipt

        for invoice in invoices:
            if not invoice.purchase_order_id:
                continue

            # Check if goods receipt exists
            grs = self._session.scalars(
                select(GoodsReceipt).where(
                    GoodsReceipt.organization_id == organization_id,
                    GoodsReceipt.purchase_order_id == invoice.purchase_order_id,
                )
            ).all()

            if not grs:
                # No goods receipt found
                result = self._create_detection_result(
                    run,
                    rule,
                    organization_id,
                    "purchase_invoice",
                    invoice.id,
                    "purchase_order",
                    invoice.purchase_order_id,
                    is_discrepancy=True,
                    confidence=Decimal("0.7"),
                    severity=rule.severity,
                    financial_impact_amount=invoice.total_amount or Decimal("0"),
                    financial_impact_currency=invoice.currency,
                    financial_impact_type="unreceived_goods",
                    evaluation={
                        "invoice_id": str(invoice.id),
                        "po_id": str(invoice.purchase_order_id),
                        "reason": "No goods receipt found for this invoice",
                    },
                    evidence_refs=[
                        {"type": "purchase_invoice", "id": str(invoice.id), "role": "primary"},
                        {
                            "type": "purchase_order",
                            "id": str(invoice.purchase_order_id),
                            "role": "supporting",
                        },
                    ],
                )
                self._promote_to_finding(result, organization_id)
                findings_count += 1

        return findings_count

    def _detect_payment_invoice_mismatch(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Detect payment-invoice mismatches."""
        findings_count = 0

        from invoicetruth.purchaseverify.repository import PurchaseInvoiceRepository

        from invoicetruth.paymatch.repository import (
            PaymentAllocationRepository,
        )

        pr_repo = PaymentRecordRepository(self._session)
        pi_repo = PurchaseInvoiceRepository(self._session)
        alloc_repo = PaymentAllocationRepository(self._session)

        payments, _ = pr_repo.list_payments(
            organization_id=organization_id,
            start_date=start_date,
            end_date=end_date,
            page=1,
            page_size=1000,
        )

        for payment in payments:
            if not payment.primary_obligation_id:
                continue

            # Check if obligation links to invoice
            obligation = self._session.get(
                "invoicetruth.paymatch.domain.models.PaymentObligation",
                payment.primary_obligation_id,
            )

            if not obligation or obligation.source_entity_type != "purchase_invoice":
                continue

            invoice = pi_repo.get_by_id(organization_id, obligation.source_entity_id)
            if not invoice:
                continue

            # Check allocation
            allocations = alloc_repo.get_allocations_for_payment(organization_id, payment.id)
            total_allocated = sum(a.allocated_amount for a in allocations)

            if total_allocated != payment.amount:
                diff = abs(total_allocated - payment.amount)
                result = self._create_detection_result(
                    run,
                    rule,
                    organization_id,
                    "payment_record",
                    payment.id,
                    "payment_obligation",
                    obligation.id,
                    is_discrepancy=True,
                    confidence=Decimal("0.8"),
                    severity=rule.severity,
                    financial_impact_amount=diff,
                    financial_impact_currency=payment.currency,
                    financial_impact_type="unallocated",
                    evaluation={
                        "payment_amount": str(payment.amount),
                        "total_allocated": str(total_allocated),
                        "difference": str(diff),
                    },
                    evidence_refs=[
                        {"type": "payment_record", "id": str(payment.id), "role": "primary"},
                        {
                            "type": "payment_obligation",
                            "id": str(obligation.id),
                            "role": "supporting",
                        },
                    ],
                )
                self._promote_to_finding(result, organization_id)
                findings_count += 1

        return findings_count

    def _detect_bank_settlement_mismatch(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Detect bank settlement mismatches."""
        findings_count = 0

        bt_repo = BankTransactionRepository(self._session)
        ReconciliationRepository(self._session)

        # Get unreconciled bank transactions
        transactions, _ = bt_repo.list_transactions(
            organization_id=organization_id,
            is_reconciled=False,
            start_date=start_date,
            end_date=end_date,
            page=1,
            page_size=1000,
        )

        for txn in transactions:
            if txn.amount == Decimal("0"):
                continue

            # Check if there's a payment record that should match
            # This is a simplified check
            result = self._create_detection_result(
                run,
                rule,
                organization_id,
                "bank_transaction",
                txn.id,
                None,
                None,
                is_discrepancy=True,
                confidence=Decimal("0.6"),
                severity=rule.severity,
                financial_impact_amount=txn.amount,
                financial_impact_currency=txn.currency,
                financial_impact_type="unmatched_transaction",
                evaluation={
                    "transaction_id": str(txn.id),
                    "amount": str(txn.amount),
                    "description": txn.description,
                    "reason": "Unreconciled bank transaction",
                },
                evidence_refs=[
                    {"type": "bank_transaction", "id": str(txn.id), "role": "primary"},
                ],
            )
            self._promote_to_finding(result, organization_id)
            findings_count += 1

        return findings_count

    def _detect_duplicate_invoice(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Detect duplicate invoice candidates."""
        findings_count = 0

        from invoicetruth.purchaseverify.repository import PurchaseInvoiceRepository

        pi_repo = PurchaseInvoiceRepository(self._session)

        invoices, _ = pi_repo.list_invoices(
            organization_id=organization_id,
            start_date=start_date,
            end_date=end_date,
            page=1,
            page_size=1000,
        )

        # Group by supplier, date, amount
        groups = {}
        for inv in invoices:
            key = (inv.supplier_entity_id, inv.invoice_date, inv.total_amount, inv.currency)
            if key not in groups:
                groups[key] = []
            groups[key].append(inv)

        for _, invs in groups.items():
            if len(invs) > 1:
                # Found potential duplicates
                for i, inv in enumerate(invs):
                    if i == 0:
                        continue  # Skip first one
                    result = self._create_detection_result(
                        run,
                        rule,
                        organization_id,
                        "purchase_invoice",
                        inv.id,
                        "purchase_invoice",
                        invs[0].id,
                        is_discrepancy=True,
                        confidence=Decimal("0.75"),
                        severity=rule.severity,
                        financial_impact_amount=inv.total_amount or Decimal("0"),
                        financial_impact_currency=inv.currency,
                        financial_impact_type="duplicate_invoice",
                        evaluation={
                            "invoice_id": str(inv.id),
                            "duplicate_of": str(invs[0].id),
                            "supplier": str(inv.supplier_entity_id),
                            "amount": str(inv.total_amount),
                            "date": str(inv.invoice_date),
                        },
                        evidence_refs=[
                            {"type": "purchase_invoice", "id": str(inv.id), "role": "primary"},
                            {
                                "type": "purchase_invoice",
                                "id": str(invs[0].id),
                                "role": "supporting",
                            },
                        ],
                    )
                    self._promote_to_finding(result, organization_id)
                    findings_count += 1

        return findings_count

    def _detect_duplicate_payment(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Detect duplicate payment candidates."""
        findings_count = 0

        pr_repo = PaymentRecordRepository(self._session)

        payments, _ = pr_repo.list_payments(
            organization_id=organization_id,
            start_date=start_date,
            end_date=end_date,
            page=1,
            page_size=1000,
        )

        # Group by external reference
        groups = {}
        for pmt in payments:
            if pmt.external_reference:
                if pmt.external_reference not in groups:
                    groups[pmt.external_reference] = []
                groups[pmt.external_reference].append(pmt)

        for ref, pmts in groups.items():
            if len(pmts) > 1:
                for i, pmt in enumerate(pmts):
                    if i == 0:
                        continue
                    result = self._create_detection_result(
                        run,
                        rule,
                        organization_id,
                        "payment_record",
                        pmt.id,
                        "payment_record",
                        pmts[0].id,
                        is_discrepancy=True,
                        confidence=Decimal("0.8"),
                        severity=rule.severity,
                        financial_impact_amount=pmt.amount,
                        financial_impact_currency=pmt.currency,
                        financial_impact_type="duplicate_payment",
                        evaluation={
                            "payment_id": str(pmt.id),
                            "duplicate_of": str(pmts[0].id),
                            "external_reference": ref,
                            "amount": str(pmt.amount),
                        },
                        evidence_refs=[
                            {"type": "payment_record", "id": str(pmt.id), "role": "primary"},
                            {"type": "payment_record", "id": str(pmts[0].id), "role": "supporting"},
                        ],
                    )
                    self._promote_to_finding(result, organization_id)
                    findings_count += 1

        return findings_count

    def _detect_tax_calculation_error(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Detect tax calculation errors."""
        findings_count = 0

        from invoicetruth.purchaseverify.repository import PurchaseInvoiceRepository

        pi_repo = PurchaseInvoiceRepository(self._session)

        invoices, _ = pi_repo.list_invoices(
            organization_id=organization_id,
            start_date=start_date,
            end_date=end_date,
            page=1,
            page_size=1000,
        )

        for invoice in invoices:
            # Calculate expected tax
            subtotal = invoice.subtotal or Decimal("0")
            tax_rate = invoice.tax_rate or Decimal("0")
            expected_tax = (subtotal * tax_rate / Decimal("100")).quantize(Decimal("0.01"))
            actual_tax = invoice.tax_amount or Decimal("0")

            diff = abs(expected_tax - actual_tax)
            tolerance = Decimal("0.01")  # 1 cent tolerance

            if diff > tolerance:
                result = self._create_detection_result(
                    run,
                    rule,
                    organization_id,
                    "purchase_invoice",
                    invoice.id,
                    None,
                    None,
                    is_discrepancy=True,
                    confidence=Decimal("0.9"),
                    severity=rule.severity,
                    financial_impact_amount=diff,
                    financial_impact_currency=invoice.currency,
                    financial_impact_type="tax_calculation_error",
                    evaluation={
                        "subtotal": str(subtotal),
                        "tax_rate": str(tax_rate),
                        "expected_tax": str(expected_tax),
                        "actual_tax": str(actual_tax),
                        "difference": str(diff),
                    },
                    evidence_refs=[
                        {"type": "purchase_invoice", "id": str(invoice.id), "role": "primary"},
                    ],
                )
                self._promote_to_finding(result, organization_id)
                findings_count += 1

        return findings_count

    def _detect_supplier_identity_mismatch(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Detect supplier identity mismatches."""
        findings_count = 0

        invoices = self._session.scalars(
            select(PurchaseInvoice).where(
                PurchaseInvoice.organization_id == organization_id,
                PurchaseInvoice.is_deleted.is_(False),
                PurchaseInvoice.supplier_entity_id.isnot(None),
            )
        ).all()

        for invoice in invoices:
            if not invoice.supplier_entity_id:
                continue

            entity = self._session.get(Entity, invoice.supplier_entity_id)
            if not entity or entity.organization_id != organization_id:
                continue

            # Check if invoice supplier name matches entity
            if invoice.supplier_name and entity.legal_name:
                # Simple fuzzy match
                if invoice.supplier_name.lower() != entity.legal_name.lower():
                    # Check aliases
                    match = False
                    for alias in entity.aliases:
                        if alias.normalized_name == invoice.supplier_name.upper().replace(" ", ""):
                            match = True
                            break

                    if not match:
                        result = self._create_detection_result(
                            run,
                            rule,
                            organization_id,
                            "purchase_invoice",
                            invoice.id,
                            "entity",
                            entity.id,
                            is_discrepancy=True,
                            confidence=Decimal("0.6"),
                            severity=rule.severity,
                            financial_impact_amount=invoice.total_amount or Decimal("0"),
                            financial_impact_currency=invoice.currency,
                            financial_impact_type="supplier_identity_mismatch",
                            evaluation={
                                "invoice_supplier_name": invoice.supplier_name,
                                "entity_legal_name": entity.legal_name,
                                "entity_id": str(entity.id),
                            },
                            evidence_refs=[
                                {
                                    "type": "purchase_invoice",
                                    "id": str(invoice.id),
                                    "role": "primary",
                                },
                                {"type": "entity", "id": str(entity.id), "role": "supporting"},
                            ],
                        )
                        self._promote_to_finding(result, organization_id)
                        findings_count += 1

        return findings_count

    def _detect_outstanding_balance_inconsistency(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Detect outstanding balance inconsistencies."""
        findings_count = 0

        from invoicetruth.paymatch.repository import (
            PaymentAllocationRepository,
        )

        obl_repo = PaymentObligationRepository(self._session)
        alloc_repo = PaymentAllocationRepository(self._session)

        obligations, _ = obl_repo.list_obligations(
            organization_id=organization_id,
            start_date=start_date,
            end_date=end_date,
            page=1,
            page_size=1000,
        )

        for obligation in obligations:
            # Calculate expected outstanding
            allocated = alloc_repo.get_total_allocated(organization_id, obligation.id)
            expected_outstanding = (
                obligation.original_amount + obligation.adjusted_amount
            ) - allocated

            if abs(obligation.outstanding_amount - expected_outstanding) > Decimal("0.01"):
                result = self._create_detection_result(
                    run,
                    rule,
                    organization_id,
                    "payment_obligation",
                    obligation.id,
                    None,
                    None,
                    is_discrepancy=True,
                    confidence=Decimal("0.95"),
                    severity=rule.severity,
                    financial_impact_amount=abs(
                        obligation.outstanding_amount - expected_outstanding
                    ),
                    financial_impact_currency=obligation.currency,
                    financial_impact_type="balance_inconsistency",
                    evaluation={
                        "obligation_id": str(obligation.id),
                        "recorded_outstanding": str(obligation.outstanding_amount),
                        "calculated_outstanding": str(expected_outstanding),
                        "original_amount": str(obligation.original_amount),
                        "adjusted_amount": str(obligation.adjusted_amount),
                        "allocated_amount": str(allocated),
                    },
                    evidence_refs=[
                        {"type": "payment_obligation", "id": str(obligation.id), "role": "primary"},
                    ],
                )
                self._promote_to_finding(result, organization_id)
                findings_count += 1

        return findings_count

    def _execute_generic_rule(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> int:
        """Execute a generic rule (placeholder for custom rules)."""
        return 0

    def _execute_statistical(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        start_date: datetime | None,
        end_date: datetime | None,
        scope_entity_types: list[str] | None,
        scope_counterparty_entity_ids: list[UUID] | None,
    ) -> int:
        """Execute statistical anomaly detection."""
        findings_count = 0

        # This would implement statistical anomaly detection
        # For now, return 0
        return findings_count

    def _create_detection_result(
        self,
        run: DetectionRun,
        rule: DetectionRule,
        organization_id: UUID,
        source_entity_type: str,
        source_entity_id: UUID,
        source_entity_type_secondary: str | None,
        source_entity_id_secondary: UUID | None,
        is_discrepancy: bool,
        confidence: Decimal,
        severity: str,
        financial_impact_amount: Decimal | None,
        financial_impact_currency: str | None,
        financial_impact_type: str | None,
        evaluation: dict,
        evidence_refs: list[dict],
    ) -> DetectionResult:
        """Create a detection result record."""
        result = DetectionResult(
            detection_run_id=run.id,
            organization_id=organization_id,
            detection_rule_id=rule.id,
            detection_rule_version=rule.version,
            discrepancy_type_id=rule.discrepancy_type_id,
            source_entity_type=source_entity_type,
            source_entity_id=source_entity_id,
            source_entity_type_secondary=source_entity_type_secondary,
            source_entity_id_secondary=source_entity_id_secondary,
            is_discrepancy=is_discrepancy,
            confidence=confidence,
            severity=severity,
            financial_impact_amount=financial_impact_amount,
            financial_impact_currency=financial_impact_currency,
            financial_impact_type=financial_impact_type,
            rule_evaluation=evaluation,
            evidence_references=evidence_refs,
            status="detected" if is_discrepancy else "dismissed",
        )
        return self.results.create(result)

    def _promote_to_finding(
        self,
        result: DetectionResult,
        organization_id: UUID,
    ) -> DiscrepancyFinding:
        """Promote a detection result to a finding."""
        # Get category from type
        dtype = self._session.get(
            "invoicetruth.discrepancyiq.domain.models.DiscrepancyType", result.detection_type_id
        )
        category_id = dtype.category_id if dtype else None

        finding = DiscrepancyFinding(
            organization_id=organization_id,
            finding_number=f"DSC-{datetime.now().strftime('%Y%m%d')}-{result.id.hex[:6].upper()}",
            finding_number_normalized=f"DSC{datetime.now().strftime('%Y%m%d')}{result.id.hex[:6].upper()}",
            discrepancy_type_id=result.detection_type_id,
            discrepancy_category_id=category_id,
            primary_entity_type=result.source_entity_type,
            primary_entity_id=result.source_entity_id,
            related_entity_type=result.source_entity_type_secondary,
            related_entity_id=result.source_entity_id_secondary,
            detection_run_id=result.detection_run_id,
            detection_result_id=result.id,
            detection_rule_id=result.detection_rule_id,
            currency=result.financial_impact_currency or "USD",
            impact_amount=result.financial_impact_amount,
            impact_currency=result.financial_impact_currency,
            impact_type=result.financial_impact_type,
            potential_exposure_amount=result.financial_impact_amount,
            exposure_confidence=result.confidence,
            exposure_calculation_method="absolute_difference",
            severity=result.severity,
            confidence=result.confidence,
            anomaly_score=result.anomaly_score,
            anomaly_score_method=result.anomaly_score_method,
            status="detected",
            detected_at=datetime.now(),
            evidence_summary=f"Detected by rule {result.detection_rule_id}",
        )
        finding = self.findings.create(finding)

        # Update result with finding link
        result.finding_id = finding.id
        result.status = "confirmed"
        self.results.update(result)

        return finding


class FindingService:
    """Service for managing discrepancy findings."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self.findings = DiscrepancyFindingRepository(session)
        self.evidence = EvidenceReferenceRepository(session)
        self.audit = DiscrepancyAuditEventRepository(session)

    def update_finding(
        self,
        organization_id: UUID,
        finding_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> DiscrepancyFinding:
        finding = self.findings.get_by_id(organization_id, finding_id)
        if not finding:
            raise DiscrepancyIQError(
                code="finding_not_found",
                title="Finding not found",
                detail=f"Finding {finding_id} not found",
                status=404,
            )

        previous_values = {
            "status": finding.status,
            "severity": finding.severity,
            "confidence": str(finding.confidence),
            "assigned_to_user_id": str(finding.assigned_to_user_id)
            if finding.assigned_to_user_id
            else None,
        }

        if "status" in data:
            finding.status = data["status"]
            if data["status"] == "confirmed" and not finding.confirmed_at:
                finding.confirmed_at = datetime.now()
            elif data["status"] == "resolved" and not finding.resolved_at:
                finding.resolved_at = datetime.now()
                finding.resolved_by_user_id = actor_id

        if "severity" in data:
            finding.severity = data["severity"]
        if "confidence" in data:
            finding.confidence = data["confidence"]
        if "assigned_to_user_id" in data:
            finding.assigned_to_user_id = data["assigned_to_user_id"]
            finding.assigned_at = datetime.now()
        if "resolution_type" in data:
            finding.resolution_type = data["resolution_type"]
        if "resolution_summary" in data:
            finding.resolution_summary = data["resolution_summary"]
        if "evidence_summary" in data:
            finding.evidence_summary = data["evidence_summary"]
        if "explanation" in data:
            finding.explanation = data["explanation"]
        if "ai_explanation" in data:
            finding.ai_explanation = data["ai_explanation"]
        if "impact_amount" in data:
            finding.impact_amount = data["impact_amount"]
        if "impact_currency" in data:
            finding.impact_currency = data["impact_currency"]
        if "impact_type" in data:
            finding.impact_type = data["impact_type"]
        if "potential_exposure_amount" in data:
            finding.potential_exposure_amount = data["potential_exposure_amount"]
        if "exposure_confidence" in data:
            finding.exposure_confidence = data["exposure_confidence"]
        if "exposure_calculation_method" in data:
            finding.exposure_calculation_method = data["exposure_calculation_method"]

        finding = self.findings.update(finding)

        # Audit
        new_values = {
            "status": finding.status,
            "severity": finding.severity,
            "confidence": str(finding.confidence),
            "assigned_to_user_id": str(finding.assigned_to_user_id)
            if finding.assigned_to_user_id
            else None,
        }
        self._log_audit(
            organization_id=finding.organization_id,
            entity_type="finding",
            entity_id=finding.id,
            actor_user_id=actor_id,
            event_type="updated",
            previous_values=previous_values,
            new_values=new_values,
        )

        return finding

    def add_evidence(
        self,
        organization_id: UUID,
        finding_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> EvidenceReference:
        finding = self.findings.get_by_id(organization_id, finding_id)
        if not finding:
            raise DiscrepancyIQError(
                code="finding_not_found",
                title="Finding not found",
                detail=f"Finding {finding_id} not found",
                status=404,
            )

        evidence = EvidenceReference(
            organization_id=organization_id,
            finding_id=finding_id,
            source_type=data["source_type"],
            source_entity_id=data["source_entity_id"],
            source_entity_type=data["source_entity_type"],
            document_id=data.get("document_id"),
            ocr_job_id=data.get("ocr_job_id"),
            evidence_role=data.get("evidence_role", "supporting"),
            evidence_description=data.get("evidence_description"),
            extracted_amount=data.get("extracted_amount"),
            extracted_currency=data.get("extracted_currency"),
            extracted_reference=data.get("extracted_reference"),
            extraction_confidence=data.get("extraction_confidence"),
            added_by_user_id=actor_id,
        )
        evidence = self.evidence.create(evidence)

        # Audit
        self._log_audit(
            organization_id=organization_id,
            entity_type="evidence",
            entity_id=evidence.id,
            actor_user_id=actor_id,
            event_type="evidence_added",
            new_values={
                "source_type": evidence.source_type,
                "source_entity_id": str(evidence.source_entity_id),
            },
        )

        return evidence

    def get_finding_with_evidence(
        self,
        organization_id: UUID,
        finding_id: UUID,
    ) -> tuple[DiscrepancyFinding, list[EvidenceReference]]:
        finding = self.findings.get_by_id(organization_id, finding_id)
        if not finding:
            raise DiscrepancyIQError(
                code="finding_not_found",
                title="Finding not found",
                detail=f"Finding {finding_id} not found",
                status=404,
            )

        evidence = self.evidence.get_by_finding(organization_id, finding_id)
        return finding, evidence

    def get_dashboard_stats(
        self,
        organization_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> dict:
        return self.findings.get_stats(organization_id, start_date, end_date)

    def _log_audit(
        self,
        organization_id: UUID,
        entity_type: str,
        entity_id: UUID,
        actor_user_id: UUID | None,
        event_type: str,
        previous_values: dict | None = None,
        new_values: dict | None = None,
        reason: str | None = None,
    ) -> None:
        event = DiscrepancyAuditEvent(
            organization_id=organization_id,
            entity_type=entity_type,
            entity_id=entity_id,
            actor_user_id=actor_user_id,
            event_type=event_type,
            previous_values=previous_values,
            new_values=new_values,
            reason=reason,
        )
        self.audit.create(event)


class InvestigationService:
    """Service for investigation case management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self.cases = InvestigationCaseRepository(session)
        self.tasks = InvestigationTaskRepository(session)
        self.notes = InvestigationNoteRepository(session)
        self.decisions = InvestigationDecisionRepository(session)
        self.corrective = CorrectiveActionRepository(session)
        self.resolutions = ResolutionRecordRepository(session)
        self.findings = DiscrepancyFindingRepository(session)
        self.audit = DiscrepancyAuditEventRepository(session)

    def create_case(
        self,
        organization_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> InvestigationCase:
        case = InvestigationCase(
            organization_id=organization_id,
            case_number=f"INV-{datetime.now().strftime('%Y%m%d')}-{datetime.now().strftime('%H%M%S')}",
            case_number_normalized=f"INV{datetime.now().strftime('%Y%m%d%H%M%S')}",
            title=data["title"],
            description=data.get("description"),
            priority=data.get("priority", "normal"),
            case_type=data.get("case_type", "discrepancy"),
            finding_ids=[str(fid) for fid in data.get("finding_ids", [])],
            due_date=data.get("due_date"),
            assigned_to_user_id=data.get("assigned_to_user_id"),
            assigned_team=data.get("assigned_team"),
            created_by_user_id=actor_id,
        )
        return self.cases.create(case)

    def update_case(
        self,
        organization_id: UUID,
        case_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> InvestigationCase:
        case = self.cases.get_by_id(organization_id, case_id)
        if not case:
            raise DiscrepancyIQError(
                code="case_not_found",
                title="Case not found",
                detail=f"Case {case_id} not found",
                status=404,
            )

        previous_status = case.status

        if "status" in data:
            case.status = data["status"]
            if data["status"] == "assigned" and not case.assigned_at:
                case.assigned_at = datetime.now()
            elif data["status"] == "under_investigation" and not case.investigation_started_at:
                case.investigation_started_at = datetime.now()
            elif data["status"] == "resolved" and not case.resolved_at:
                case.resolved_at = datetime.now()
                case.resolved_by_user_id = actor_id
            elif data["status"] == "closed" and not case.closed_at:
                case.closed_at = datetime.now()

        if "title" in data:
            case.title = data["title"]
        if "description" in data:
            case.description = data["description"]
        if "priority" in data:
            case.priority = data["priority"]
        if "assigned_to_user_id" in data:
            case.assigned_to_user_id = data["assigned_to_user_id"]
            case.assigned_at = datetime.now()
        if "assigned_team" in data:
            case.assigned_team = data["assigned_team"]
        if "due_date" in data:
            case.due_date = data["due_date"]
        if "finding_ids" in data:
            case.finding_ids = [str(fid) for fid in data["finding_ids"]]
        if "resolution" in data:
            case.resolution = data["resolution"]
            case.resolved_by_user_id = actor_id
            case.resolved_at = datetime.now()

        case = self.cases.update(case)

        # Audit
        self._log_audit(
            organization_id=organization_id,
            entity_type="case",
            entity_id=case.id,
            actor_user_id=actor_id,
            event_type="updated",
            previous_values={"status": previous_status},
            new_values={"status": case.status},
        )

        return case

    def create_task(
        self,
        organization_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> InvestigationTask:
        case = self.cases.get_by_id(organization_id, data["case_id"])
        if not case:
            raise DiscrepancyIQError(
                code="case_not_found",
                title="Case not found",
                detail=f"Case {data['case_id']} not found",
                status=404,
            )

        task = InvestigationTask(
            organization_id=organization_id,
            case_id=data["case_id"],
            task_number=f"TASK-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            title=data["title"],
            description=data.get("description"),
            task_type=data.get("task_type", "review_evidence"),
            priority=data.get("priority", 0),
            due_date=data.get("due_date"),
            assigned_to_user_id=data.get("assigned_to_user_id"),
            evidence_references=data.get("evidence_references"),
            created_by_user_id=actor_id,
        )
        return self.tasks.create(task)

    def add_note(
        self,
        organization_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> InvestigationNote:
        case = self.cases.get_by_id(organization_id, data["case_id"])
        if not case:
            raise DiscrepancyIQError(
                code="case_not_found",
                title="Case not found",
                detail=f"Case {data['case_id']} not found",
                status=404,
            )

        note = InvestigationNote(
            organization_id=organization_id,
            case_id=data["case_id"],
            task_id=data.get("task_id"),
            finding_id=data.get("finding_id"),
            note_type=data.get("note_type", "observation"),
            content=data["content"],
            is_ai_generated=data.get("is_ai_generated", False),
            ai_model=data.get("ai_model"),
            ai_prompt=data.get("ai_prompt"),
            is_confidential=data.get("is_confidential", False),
            attachment_ids=data.get("attachment_ids"),
            created_by_user_id=actor_id,
        )
        return self.notes.create(note)

    def make_decision(
        self,
        organization_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> InvestigationDecision:
        case = self.cases.get_by_id(organization_id, data["case_id"])
        if not case:
            raise DiscrepancyIQError(
                code="case_not_found",
                title="Case not found",
                detail=f"Case {data['case_id']} not found",
                status=404,
            )

        decision = InvestigationDecision(
            organization_id=organization_id,
            case_id=data["case_id"],
            finding_id=data.get("finding_id"),
            decision_type=data["decision_type"],
            decision=data["decision"],
            rationale=data.get("rationale"),
            decided_by_user_id=actor_id,
            requires_action=data.get("requires_action", False),
            action_description=data.get("action_description"),
            action_due_date=data.get("action_due_date"),
            action_assigned_to_user_id=data.get("action_assigned_to_user_id"),
        )
        return self.decisions.create(decision)

    def create_corrective_action(
        self,
        organization_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> CorrectiveAction:
        case = self.cases.get_by_id(organization_id, data["case_id"])
        if not case:
            raise DiscrepancyIQError(
                code="case_not_found",
                title="Case not found",
                detail=f"Case {data['case_id']} not found",
                status=404,
            )

        action = CorrectiveAction(
            organization_id=organization_id,
            case_id=data["case_id"],
            finding_id=data.get("finding_id"),
            action_id=f"ACT-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            action_number_normalized=f"ACT{datetime.now().strftime('%Y%m%d%H%M%S')}",
            action_type=data["action_type"],
            description=data["description"],
            target_entity_type=data.get("target_entity_type"),
            target_entity_id=data.get("target_entity_id"),
            assigned_to_user_id=data.get("assigned_to_user_id"),
            due_date=data.get("due_date"),
            created_by_user_id=actor_id,
        )
        return self.corrective.create(action)

    def resolve_finding(
        self,
        organization_id: UUID,
        finding_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> tuple[ResolutionRecord, DiscrepancyFinding]:
        finding = self.findings_repo.get_by_id(organization_id, finding_id)
        if not finding:
            raise DiscrepancyIQError(
                code="finding_not_found",
                title="Finding not found",
                detail=f"Finding {finding_id} not found",
                status=404,
            )

        resolution = ResolutionRecord(
            organization_id=organization_id,
            finding_id=finding_id,
            case_id=finding.case_id if hasattr(finding, "case_id") else None,
            resolution_type=data["resolution_type"],
            resolution_summary=data["resolution_summary"],
            resolved_amount=data.get("resolved_amount"),
            resolved_currency=data.get("resolved_currency"),
            resolved_by_user_id=actor_id,
            requires_approval=data.get("requires_approval", False),
        )
        resolution = self.resolutions.create(resolution)

        # Update finding
        finding.status = "resolved"
        finding.resolution_type = data["resolution_type"]
        finding.resolution_summary = data["resolution_summary"]
        finding.resolved_at = datetime.now()
        finding.resolved_by_user_id = actor_id
        self.findings.update(finding)

        return resolution, finding

    @property
    def findings_repo(self):
        return self.findings


class RiskAssessmentService:
    """Service for risk assessments."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self.assessments = RiskAssessmentRepository(session)

    def assess_finding(
        self,
        organization_id: UUID,
        finding_id: UUID,
        actor_id: UUID,
    ) -> RiskAssessment:
        from invoicetruth.discrepancyiq.repository import DiscrepancyFindingRepository

        findings_repo = DiscrepancyFindingRepository(self._session)
        finding = findings_repo.get_by_id(organization_id, finding_id)
        if not finding:
            raise DiscrepancyIQError(
                code="finding_not_found",
                title="Finding not found",
                detail=f"Finding {finding_id} not found",
                status=404,
            )

        # Calculate risk based on finding attributes
        financial_risk = self._calculate_financial_risk(finding)
        operational_risk = self._calculate_operational_risk(finding)
        compliance_risk = self._calculate_compliance_risk(finding)
        reputational_risk = self._calculate_reputational_risk(finding)
        overall_risk = self._calculate_overall_risk(
            financial_risk, operational_risk, compliance_risk, reputational_risk
        )

        exposure = self._calculate_exposure(finding)

        assessment = RiskAssessment(
            organization_id=organization_id,
            finding_id=finding_id,
            financial_risk=financial_risk,
            operational_risk=operational_risk,
            compliance_risk=compliance_risk,
            reputational_risk=reputational_risk,
            overall_risk=overall_risk,
            potential_exposure_amount=exposure["amount"],
            exposure_currency=exposure["currency"],
            exposure_confidence=exposure["confidence"],
            exposure_calculation_method=exposure["method"],
            exposure_breakdown=exposure["breakdown"],
            risk_factors=exposure["factors"],
            assessed_by_user_id=actor_id,
        )
        return self.assessments.create(assessment)

    def _calculate_financial_risk(self, finding: Any) -> str:
        if finding.impact_amount and finding.impact_amount > Decimal("100000"):
            return "critical"
        elif finding.impact_amount and finding.impact_amount > Decimal("10000"):
            return "high"
        elif finding.impact_amount and finding.impact_amount > Decimal("1000"):
            return "medium"
        elif finding.impact_amount and finding.impact_amount > Decimal("100"):
            return "low"
        return "informational"

    def _calculate_operational_risk(self, finding: Any) -> str:
        if finding.status in ["confirmed", "action_required"]:
            return "high"
        elif finding.status == "under_investigation":
            return "medium"
        return "low"

    def _calculate_compliance_risk(self, finding: Any) -> str:
        if finding.impact_type in ["tax_calculation_error", "regulatory_violation"]:
            return "high"
        elif finding.impact_type in ["supplier_identity_mismatch", "duplicate_invoice"]:
            return "medium"
        return "low"

    def _calculate_reputational_risk(self, finding: Any) -> str:
        if finding.impact_type in ["fraud_suspected", "duplicate_payment"]:
            return "high"
        return "low"

    def _calculate_overall_risk(self, *risks: str) -> str:
        risk_order = {"informational": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}
        max_risk = max(risks, key=lambda r: risk_order.get(r, 0))
        return max_risk

    def _calculate_exposure(self, finding: Any) -> dict:
        amount = finding.impact_amount or Decimal("0")
        potential = finding.potential_exposure_amount or Decimal("0")
        confidence = finding.confidence or Decimal("0")

        return {
            "amount": potential if potential > amount else amount,
            "currency": finding.impact_currency or finding.currency,
            "confidence": confidence,
            "method": finding.exposure_calculation_method or "absolute_difference",
            "breakdown": {
                "confirmed_amount": str(amount),
                "potential_amount": str(potential),
                "confidence": str(confidence),
            },
            "factors": [
                {"factor": "impact_amount", "weight": 0.4, "evidence": str(finding.impact_amount)},
                {
                    "factor": "potential_exposure",
                    "weight": 0.3,
                    "evidence": str(finding.potential_exposure_amount),
                },
                {"factor": "confidence", "weight": 0.3, "evidence": str(finding.confidence)},
            ],
        }


class CalibrationService:
    """Service for false positive management and rule calibration."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self.false_positives = FalsePositiveRecordRepository(session)
        self.rules = DetectionRuleRepository(session)
        self.results = DetectionResultRepository(session)

    def mark_false_positive(
        self,
        organization_id: UUID,
        detection_result_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> FalsePositiveRecord:
        result = self.results.get_by_id(organization_id, detection_result_id)
        if not result:
            raise DiscrepancyIQError(
                code="result_not_found",
                title="Detection result not found",
                detail=f"Result {detection_result_id} not found",
                status=404,
            )

        fp = FalsePositiveRecord(
            organization_id=organization_id,
            detection_result_id=detection_result_id,
            finding_id=result.finding_id,
            detection_rule_id=result.detection_rule_id,
            reason=data["reason"],
            reason_category=data["reason_category"],
            decided_by_user_id=actor_id,
            suggested_threshold_adjustment=data.get("suggested_threshold_adjustment"),
            suggested_rule_change=data.get("suggested_rule_change"),
        )
        fp = self.false_positives.create(fp)

        # Update result status
        result.status = "false_positive"
        self.results.update(result)

        return fp

    def get_false_positive_rate(
        self,
        organization_id: UUID,
        rule_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> Decimal:
        return self.false_positives.get_false_positive_rate(
            organization_id, rule_id, start_date, end_date
        )

    def calibrate_rule(
        self,
        organization_id: UUID,
        rule_id: UUID,
        data: dict,
        actor_id: UUID,
    ) -> DetectionRule:
        rule = self.rules.get_by_id(organization_id, rule_id)
        if not rule:
            raise DiscrepancyIQError(
                code="rule_not_found",
                title="Rule not found",
                detail=f"Rule {rule_id} not found",
                status=404,
            )

        # Apply calibration based on false positive feedback
        if "amount_tolerance" in data:
            rule.amount_tolerance = data["amount_tolerance"]
        if "amount_tolerance_percentage" in data:
            rule.amount_tolerance_percentage = data["amount_tolerance_percentage"]
        if "date_tolerance_days" in data:
            rule.date_tolerance_days = data["date_tolerance_days"]
        if "confidence_weight" in data:
            rule.confidence_weight = data["confidence_weight"]

        return self.rules.update(rule)
