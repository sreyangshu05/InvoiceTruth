"""PayMatch business logic services.

P11-004 through P11-012 — Service layer for Financial Accounts, Payment Obligations,
Payment Records, Bank Statements, Reconciliation, and Settlement.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.identity.tenant_context import TenantContext
from invoicetruth.notifications.service.event_client import NotificationEventClient
from invoicetruth.paymatch.config import get_paymatch_config
from invoicetruth.paymatch.domain.models import (
    BankStatement,
    BankStatementImport,
    BankTransaction,
    CategorizationRule,
    ChargebackRecord,
    EvidenceMapping,
    FinancialAccount,
    FinancialAccountBalanceHistory,
    PaymentAllocation,
    PaymentAllocationHistory,
    PaymentAuditEvent,
    PaymentEvidence,
    PaymentObligation,
    PaymentObligationAdjustment,
    PaymentRecord,
    PaymentStatusHistory,
    ReconciliationException,
    ReconciliationMatch,
    ReconciliationSession,
    RefundRecord,
    ReversalRecord,
    SettlementRecord,
    TransactionCategory,
)
from invoicetruth.paymatch.repository import (
    BankStatementRepository,
    BankTransactionRepository,
    CategorizationRuleRepository,
    FinancialAccountRepository,
    PaymentAuditRepository,
    PaymentEvidenceRepository,
    PaymentObligationRepository,
    PaymentRecordRepository,
    ReconciliationRepository,
    SettlementRepository,
    TransactionCategoryRepository,
)
from invoicetruth.paymatch.schemas import (
    BankStatementCreate,
    BankStatementImportCreate,
    BankStatementImportStatus,
    BankTransactionCreate,
    BankTransactionDirection,
    CategorizationRuleCreate,
    CategorizationRuleUpdate,
    ChargebackRecordCreate,
    ChargebackStatus,
    EvidenceMappingCreate,
    EvidenceMappingMethod,
    EvidenceMappingUpdate,
    EvidenceTargetType,
    FinancialAccountCreate,
    FinancialAccountUpdate,
    PaymentEvidenceCreate,
    PaymentObligationAdjustmentCreate,
    PaymentObligationAdjustmentType,
    PaymentObligationCreate,
    PaymentObligationSourceType,
    PaymentObligationStatus,
    PaymentObligationUpdate,
    PaymentRecordAllocate,
    PaymentRecordApprove,
    PaymentRecordCreate,
    PaymentRecordExecute,
    PaymentRecordStatus,
    PaymentRecordUpdate,
    ReconciliationSessionCreate,
    RefundRecordCreate,
    RefundStatus,
    ReversalRecordCreate,
    ReversalStatus,
    SettlementRecordCreate,
    SettlementStatus,
    TransactionCategoryCreate,
    TransactionCategoryType,
    TransactionCategoryUpdate,
)


class PayMatchServiceError(AppError):
    """PayMatch service error."""

    pass


class FinancialAccountService:
    """Service for financial account management."""

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._repo = FinancialAccountRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)
        self._config = get_paymatch_config()

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def create_account(self, data: FinancialAccountCreate) -> FinancialAccount:
        self._check_capability("financial.adjust")

        # Check for duplicate name
        existing = self._repo.get_by_name(self._tenant.organization_id, data.name)
        if existing:
            raise PayMatchServiceError(
                status=409,
                code="account_name_exists",
                title="Account name already exists",
                detail="A financial account with this name already exists.",
            )

        # If setting as default for currency, unset existing default
        if data.is_default_for_currency:
            stmt = select(FinancialAccount).where(
                FinancialAccount.organization_id == self._tenant.organization_id,
                FinancialAccount.currency == data.currency,
                FinancialAccount.is_default_for_currency.is_(True),
                FinancialAccount.is_deleted.is_(False),
            )
            existing_default = self._session.scalar(stmt)
            if existing_default:
                existing_default.is_default_for_currency = False

        account = FinancialAccount(
            organization_id=self._tenant.organization_id,
            name=data.name,
            account_type=data.account_type.value,
            currency=data.currency,
            institution_name=data.institution_name,
            account_number_masked=data.account_number_masked,
            account_owner_name=data.account_owner_name,
            account_owner_type=data.account_owner_type,
            status=data.status.value,
            purpose=data.purpose.value if data.purpose else None,
            is_default_for_currency=data.is_default_for_currency,
            auto_reconcile_enabled=data.auto_reconcile_enabled,
            opening_balance=data.opening_balance,
            opening_balance_date=data.opening_balance_date,
            notes=data.notes,
            created_by_user_id=self._tenant.user_id,
            current_balance=data.opening_balance,
            available_balance=data.opening_balance,
        )

        created = self._repo.create(account)

        # Record opening balance history
        if data.opening_balance > 0:
            history = FinancialAccountBalanceHistory(
                financial_account_id=created.id,
                balance_date=data.opening_balance_date or datetime.now(UTC),
                balance_amount=data.opening_balance,
                available_amount=data.opening_balance,
                source="manual",
                source_reference="opening_balance",
            )
            self._repo.add_balance_history(history)

        # Audit event
        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="financial_account_created",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="financial_account",
                entity_id=created.id,
                new_values={
                    "name": data.name,
                    "account_type": data.account_type.value,
                    "currency": data.currency,
                },
                reason_code="account_created",
            )
        )

        return created

    def get_account(self, account_id: UUID) -> FinancialAccount:
        account = self._repo.get_by_id(self._tenant.organization_id, account_id)
        if not account:
            raise PayMatchServiceError(
                status=404,
                code="account_not_found",
                title="Financial account not found",
                detail="The requested financial account does not exist.",
            )
        return account

    def update_account(self, account_id: UUID, data: FinancialAccountUpdate) -> FinancialAccount:
        self._check_capability("financial.adjust")

        account = self.get_account(account_id)

        # Handle default for currency change
        if data.is_default_for_currency is True and not account.is_default_for_currency:
            stmt = select(FinancialAccount).where(
                FinancialAccount.organization_id == self._tenant.organization_id,
                FinancialAccount.currency == account.currency,
                FinancialAccount.is_default_for_currency.is_(True),
                FinancialAccount.is_deleted.is_(False),
            )
            existing_default = self._session.scalar(stmt)
            if existing_default and existing_default.id != account_id:
                existing_default.is_default_for_currency = False

        # Track changes for audit
        previous_values = {
            "name": account.name,
            "status": account.status,
            "purpose": account.purpose,
            "is_default_for_currency": account.is_default_for_currency,
            "auto_reconcile_enabled": account.auto_reconcile_enabled,
        }

        if data.name is not None:
            account.name = data.name
        if data.institution_name is not None:
            account.institution_name = data.institution_name
        if data.account_number_masked is not None:
            account.account_number_masked = data.account_number_masked
        if data.account_owner_name is not None:
            account.account_owner_name = data.account_owner_name
        if data.account_owner_type is not None:
            account.account_owner_type = data.account_owner_type
        if data.status is not None:
            account.status = data.status.value
        if data.purpose is not None:
            account.purpose = data.purpose.value
        if data.is_default_for_currency is not None:
            account.is_default_for_currency = data.is_default_for_currency
        if data.auto_reconcile_enabled is not None:
            account.auto_reconcile_enabled = data.auto_reconcile_enabled
        if data.notes is not None:
            account.notes = data.notes

        updated = self._repo.update(account)

        # Audit event
        new_values = {k: v for k, v in previous_values.items() if getattr(account, k) != v}
        if new_values:
            self._audit.record_audit_event(
                PaymentAuditEvent(
                    event_type="financial_account_updated",
                    actor_user_id=self._tenant.user_id,
                    organization_id=self._tenant.organization_id,
                    entity_type="financial_account",
                    entity_id=account_id,
                    previous_values=previous_values,
                    new_values=new_values,
                    reason_code="account_updated",
                )
            )

        return updated

    def delete_account(self, account_id: UUID) -> None:
        self._check_capability("financial.adjust")

        account = self.get_account(account_id)

        # Check if account has transactions
        from invoicetruth.paymatch.domain.models import BankStatement

        stmt = (
            select(BankStatement.id)
            .where(
                BankStatement.financial_account_id == account_id,
                BankStatement.is_deleted.is_(False),
            )
            .limit(1)
        )
        if self._session.scalar(stmt):
            raise PayMatchServiceError(
                status=409,
                code="account_has_statements",
                title="Cannot delete account",
                detail="Account has associated bank statements. Close the account instead.",
            )

        self._repo.soft_delete(account)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="financial_account_deleted",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="financial_account",
                entity_id=account_id,
                reason_code="account_deleted",
            )
        )

    def list_accounts(
        self,
        account_type: str | None = None,
        currency: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[FinancialAccount], int]:
        self._check_capability("financial.read")
        return self._repo.list_accounts(
            self._tenant.organization_id,
            account_type=account_type,
            currency=currency,
            status=status,
            page=page,
            page_size=page_size,
        )

    def get_balance_history(
        self,
        account_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[FinancialAccountBalanceHistory]:
        self._check_capability("financial.read")
        self.get_account(account_id)  # Verify exists
        return self._repo.get_balance_history(account_id, start_date, end_date)


class PaymentObligationService:
    """Service for payment obligation management."""

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._repo = PaymentObligationRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)
        self._config = get_paymatch_config()

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def create_obligation(self, data: PaymentObligationCreate) -> PaymentObligation:
        self._check_capability("payment.manage")

        # Check for duplicate normalized number
        normalized = data.obligation_number.strip().upper().replace(" ", "")
        existing = self._repo.get_by_number(self._tenant.organization_id, normalized)
        if existing:
            raise PayMatchServiceError(
                status=409,
                code="obligation_number_exists",
                title="Obligation number already exists",
                detail="A payment obligation with this number already exists.",
            )

        # Validate source entity if provided
        if data.source_entity_id and data.source_entity_type:
            existing = self._repo.get_by_source(
                self._tenant.organization_id,
                data.source_entity_type,
                data.source_entity_id,
            )
            if existing:
                raise PayMatchServiceError(
                    status=409,
                    code="obligation_exists_for_source",
                    title="Obligation already exists for source",
                    detail=(
                        f"An obligation already exists for "
                        f"{data.source_entity_type} "
                        f"{data.source_entity_id}."
                    ),
                )

        obligation = PaymentObligation(
            organization_id=self._tenant.organization_id,
            source_type=data.source_type.value,
            source_entity_id=data.source_entity_id,
            source_entity_type=data.source_entity_type,
            obligation_number=data.obligation_number,
            obligation_number_normalized=normalized,
            counterparty_entity_id=data.counterparty_entity_id,
            counterparty_name=data.counterparty_name,
            currency=data.currency,
            original_amount=data.original_amount.quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            ),
            adjusted_amount=Decimal("0"),
            outstanding_amount=data.original_amount.quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            ),
            allocated_amount=Decimal("0"),
            obligation_date=data.obligation_date,
            due_date=data.due_date,
            payment_terms=data.payment_terms,
            payment_terms_days=data.payment_terms_days,
            status=PaymentObligationStatus.OPEN.value,
            description=data.description,
            notes=data.notes,
            created_by_user_id=self._tenant.user_id,
        )

        created = self._repo.create(obligation)

        # Auto-create from verified invoice if enabled
        if (
            self._config.auto_create_obligation_from_verified_invoice
            and data.source_type == PaymentObligationSourceType.PURCHASE_INVOICE
        ):
            # This would integrate with PurchaseVerify module
            pass

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_obligation_created",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_obligation",
                entity_id=created.id,
                new_values={
                    "obligation_number": data.obligation_number,
                    "original_amount": str(data.original_amount),
                    "currency": data.currency,
                    "counterparty_entity_id": str(data.counterparty_entity_id)
                    if data.counterparty_entity_id
                    else None,
                },
                reason_code="obligation_created",
                outcome="success",
            )
        )

        return created

    def get_obligation(self, obligation_id: UUID) -> PaymentObligation:
        obligation = self._repo.get_by_id(self._tenant.organization_id, obligation_id)
        if not obligation:
            raise PayMatchServiceError(
                status=404,
                code="obligation_not_found",
                title="Payment obligation not found",
                detail="The requested payment obligation does not exist.",
            )
        return obligation

    def update_obligation(
        self, obligation_id: UUID, data: PaymentObligationUpdate
    ) -> PaymentObligation:
        self._check_capability("payment.manage")

        obligation = self.get_obligation(obligation_id)

        previous_values = {
            "counterparty_entity_id": str(obligation.counterparty_entity_id)
            if obligation.counterparty_entity_id
            else None,
            "counterparty_name": obligation.counterparty_name,
            "due_date": obligation.due_date.isoformat() if obligation.due_date else None,
            "payment_terms": obligation.payment_terms,
            "payment_terms_days": obligation.payment_terms_days,
        }

        if data.source_entity_id is not None:
            obligation.source_entity_id = data.source_entity_id
        if data.source_entity_type is not None:
            obligation.source_entity_type = data.source_entity_type
        if data.counterparty_entity_id is not None:
            obligation.counterparty_entity_id = data.counterparty_entity_id
        if data.counterparty_name is not None:
            obligation.counterparty_name = data.counterparty_name
        if data.due_date is not None:
            obligation.due_date = data.due_date
        if data.payment_terms is not None:
            obligation.payment_terms = data.payment_terms
        if data.payment_terms_days is not None:
            obligation.payment_terms_days = data.payment_terms_days
        if data.description is not None:
            obligation.description = data.description
        if data.notes is not None:
            obligation.notes = data.notes

        # Recalculate outstanding if needed
        obligation.outstanding_amount = (
            obligation.original_amount + obligation.adjusted_amount - obligation.allocated_amount
        )

        updated = self._repo.update(obligation)

        new_values = {k: v for k, v in previous_values.items() if str(getattr(obligation, k)) != v}
        if new_values:
            self._audit.record_audit_event(
                PaymentAuditEvent(
                    event_type="payment_obligation_updated",
                    actor_user_id=self._tenant.user_id,
                    organization_id=self._tenant.organization_id,
                    entity_type="payment_obligation",
                    entity_id=obligation_id,
                    previous_values=previous_values,
                    new_values=new_values,
                    reason_code="obligation_updated",
                )
            )

        return updated

    def add_adjustment(
        self, obligation_id: UUID, data: PaymentObligationAdjustmentCreate
    ) -> PaymentObligationAdjustment:
        self._check_capability("financial.adjust")

        obligation = self.get_obligation(obligation_id)

        # Validate adjustment doesn't make outstanding negative (except write_off)
        if data.adjustment_type in (
            PaymentObligationAdjustmentType.DEBIT,
            PaymentObligationAdjustmentType.PENALTY,
            PaymentObligationAdjustmentType.INTEREST,
        ):
            new_outstanding = obligation.outstanding_amount + data.amount
        else:  # credit, write_off, discount
            new_outstanding = obligation.outstanding_amount - data.amount

        if (
            new_outstanding < 0
            and data.adjustment_type != PaymentObligationAdjustmentType.WRITE_OFF
        ):
            raise PayMatchServiceError(
                status=400,
                code="adjustment_exceeds_outstanding",
                title="Adjustment exceeds outstanding amount",
                detail="This adjustment would make the outstanding amount negative.",
            )

        adjustment = PaymentObligationAdjustment(
            organization_id=self._tenant.organization_id,
            payment_obligation_id=obligation_id,
            adjustment_type=data.adjustment_type.value,
            amount=data.amount,
            currency=data.currency,
            reason=data.reason,
            reference_document_id=data.reference_document_id,
            reference_number=data.reference_number,
            effective_date=data.effective_date,
            created_by_user_id=self._tenant.user_id,
        )

        created = self._repo.create_adjustment(adjustment)

        # Update obligation amounts
        if data.adjustment_type in (
            PaymentObligationAdjustmentType.CREDIT,
            PaymentObligationAdjustmentType.DISCOUNT,
            PaymentObligationAdjustmentType.WRITE_OFF,
        ):
            obligation.adjusted_amount -= data.amount
        else:
            obligation.adjusted_amount += data.amount

        obligation.outstanding_amount = (
            obligation.original_amount + obligation.adjusted_amount - obligation.allocated_amount
        )

        # Update status
        if obligation.outstanding_amount <= 0:
            obligation.status = PaymentObligationStatus.PAID.value
        elif obligation.allocated_amount > 0:
            obligation.status = PaymentObligationStatus.PARTIALLY_PAID.value

        self._repo.update(obligation)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_obligation_adjusted",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_obligation",
                entity_id=obligation_id,
                new_values={
                    "adjustment_type": data.adjustment_type.value,
                    "amount": str(data.amount),
                    "new_outstanding": str(obligation.outstanding_amount),
                },
                reason_code="obligation_adjusted",
            )
        )

        return created

    def delete_obligation(self, obligation_id: UUID) -> None:
        self._check_capability("payment.manage")

        obligation = self.get_obligation(obligation_id)

        if obligation.allocated_amount > 0:
            raise PayMatchServiceError(
                status=409,
                code="obligation_has_allocations",
                title="Cannot delete obligation",
                detail="Obligation has payment allocations. Cancel payments first.",
            )

        self._repo.soft_delete(obligation)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_obligation_deleted",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_obligation",
                entity_id=obligation_id,
                reason_code="obligation_deleted",
            )
        )

    def list_obligations(
        self,
        status: str | None = None,
        counterparty_entity_id: UUID | None = None,
        currency: str | None = None,
        overdue_only: bool = False,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[PaymentObligation], int]:
        self._check_capability("financial.read")
        return self._repo.list_obligations(
            self._tenant.organization_id,
            status=status,
            counterparty_entity_id=counterparty_entity_id,
            currency=currency,
            overdue_only=overdue_only,
            page=page,
            page_size=page_size,
        )

    def get_outstanding_obligations(
        self,
        counterparty_entity_id: UUID | None = None,
        currency: str | None = None,
    ) -> list[PaymentObligation]:
        self._check_capability("financial.read")
        return self._repo.get_outstanding_obligations(
            self._tenant.organization_id,
            counterparty_entity_id=counterparty_entity_id,
            currency=currency,
        )


class PaymentRecordService:
    """Service for payment record management."""

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._repo = PaymentRecordRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)
        self._config = get_paymatch_config()

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def _normalize_payment_number(self, number: str) -> str:
        return number.strip().upper().replace(" ", "")

    def _normalize_external_reference(self, reference: str | None) -> str | None:
        if reference is None:
            return None
        return reference.strip().upper().replace(" ", "")

    def create_payment(self, data: PaymentRecordCreate) -> PaymentRecord:
        self._check_capability("payment.manage")

        normalized_number = self._normalize_payment_number(data.payment_number)
        existing = self._repo.get_by_number(self._tenant.organization_id, normalized_number)
        if existing:
            raise PayMatchServiceError(
                status=409,
                code="payment_number_exists",
                title="Payment number already exists",
                detail="A payment record with this number already exists.",
            )

        normalized_ext_ref = self._normalize_external_reference(data.external_reference)
        if normalized_ext_ref:
            existing = self._repo.get_by_external_reference(
                self._tenant.organization_id, normalized_ext_ref
            )
            if existing:
                raise PayMatchServiceError(
                    status=409,
                    code="external_reference_exists",
                    title="External reference already exists",
                    detail="A payment record with this external reference already exists.",
                )

        # Determine initial status
        initial_status = PaymentRecordStatus.DRAFT.value
        if data.requires_approval:
            initial_status = PaymentRecordStatus.PENDING_APPROVAL.value

        payment = PaymentRecord(
            organization_id=self._tenant.organization_id,
            payment_number=data.payment_number,
            payment_number_normalized=normalized_number,
            external_reference=data.external_reference,
            external_reference_normalized=normalized_ext_ref,
            payer_entity_id=data.payer_entity_id,
            payee_entity_id=data.payee_entity_id,
            currency=data.currency,
            amount=data.amount.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
            payment_method=data.payment_method.value,
            payment_channel=data.payment_channel,
            financial_account_id=data.financial_account_id,
            destination_account_id=data.destination_account_id,
            primary_obligation_id=data.primary_obligation_id,
            payment_date=data.payment_date,
            value_date=data.value_date,
            expected_settlement_date=data.expected_settlement_date,
            status=initial_status,
            requires_approval=data.requires_approval,
            description=data.description,
            remittance_information=data.remittance_information,
            notes=data.notes,
            created_by_user_id=self._tenant.user_id,
            settled_amount=Decimal("0"),
            fees_amount=Decimal("0"),
        )

        created = self._repo.create(payment)

        # Record status history
        self._audit.record_status_history(
            PaymentStatusHistory(
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=created.id,
                from_status=None,
                to_status=initial_status,
                transitioned_by_user_id=self._tenant.user_id,
                transition_reason="payment_created",
            )
        )

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_record_created",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=created.id,
                new_values={
                    "payment_number": data.payment_number,
                    "amount": str(data.amount),
                    "currency": data.currency,
                    "payment_method": data.payment_method.value,
                    "requires_approval": data.requires_approval,
                },
                reason_code="payment_created",
                outcome="success",
            )
        )

        return created

    def get_payment(self, payment_id: UUID) -> PaymentRecord:
        payment = self._repo.get_by_id(self._tenant.organization_id, payment_id)
        if not payment:
            raise PayMatchServiceError(
                status=404,
                code="payment_not_found",
                title="Payment record not found",
                detail="The requested payment record does not exist.",
            )
        return payment

    def update_payment(self, payment_id: UUID, data: PaymentRecordUpdate) -> PaymentRecord:
        self._check_capability("payment.manage")

        payment = self.get_payment(payment_id)

        # Only allow updates in draft or pending_approval status
        if payment.status not in (
            PaymentRecordStatus.DRAFT.value,
            PaymentRecordStatus.PENDING_APPROVAL.value,
        ):
            raise PayMatchServiceError(
                status=409,
                code="payment_not_editable",
                title="Payment cannot be modified",
                detail=f"Payment in status '{payment.status}' cannot be modified.",
            )

        previous_values = {
            "external_reference": payment.external_reference,
            "payer_entity_id": str(payment.payer_entity_id) if payment.payer_entity_id else None,
            "payee_entity_id": str(payment.payee_entity_id) if payment.payee_entity_id else None,
            "payment_channel": payment.payment_channel,
            "financial_account_id": str(payment.financial_account_id)
            if payment.financial_account_id
            else None,
            "destination_account_id": str(payment.destination_account_id)
            if payment.destination_account_id
            else None,
            "primary_obligation_id": str(payment.primary_obligation_id)
            if payment.primary_obligation_id
            else None,
            "value_date": payment.value_date.isoformat() if payment.value_date else None,
            "expected_settlement_date": payment.expected_settlement_date.isoformat()
            if payment.expected_settlement_date
            else None,
            "requires_approval": payment.requires_approval,
        }

        if data.external_reference is not None:
            payment.external_reference = data.external_reference
            payment.external_reference_normalized = self._normalize_external_reference(
                data.external_reference
            )
        if data.payer_entity_id is not None:
            payment.payer_entity_id = data.payer_entity_id
        if data.payee_entity_id is not None:
            payment.payee_entity_id = data.payee_entity_id
        if data.payment_channel is not None:
            payment.payment_channel = data.payment_channel
        if data.financial_account_id is not None:
            payment.financial_account_id = data.financial_account_id
        if data.destination_account_id is not None:
            payment.destination_account_id = data.destination_account_id
        if data.primary_obligation_id is not None:
            payment.primary_obligation_id = data.primary_obligation_id
        if data.value_date is not None:
            payment.value_date = data.value_date
        if data.expected_settlement_date is not None:
            payment.expected_settlement_date = data.expected_settlement_date
        if data.requires_approval is not None:
            payment.requires_approval = data.requires_approval
        if data.description is not None:
            payment.description = data.description
        if data.remittance_information is not None:
            payment.remittance_information = data.remittance_information
        if data.notes is not None:
            payment.notes = data.notes

        updated = self._repo.update(payment)

        new_values = {
            k: v
            for k, v in previous_values.items()
            if str(getattr(payment, k.replace("_normalized", ""))) != v
        }
        if new_values:
            self._audit.record_audit_event(
                PaymentAuditEvent(
                    event_type="payment_record_updated",
                    actor_user_id=self._tenant.user_id,
                    organization_id=self._tenant.organization_id,
                    entity_type="payment_record",
                    entity_id=payment_id,
                    previous_values=previous_values,
                    new_values=new_values,
                    reason_code="payment_updated",
                )
            )

        return updated

    def approve_payment(self, payment_id: UUID, data: PaymentRecordApprove) -> PaymentRecord:
        self._check_capability("approval.decide")

        payment = self.get_payment(payment_id)

        if payment.status != PaymentRecordStatus.PENDING_APPROVAL.value:
            raise PayMatchServiceError(
                status=409,
                code="payment_not_pending_approval",
                title="Payment is not pending approval",
                detail=f"Payment is in status '{payment.status}', not pending_approval.",
            )

        # Check approval threshold
        required_approvers = self._config.get_required_approvers(payment.amount)
        if required_approvers > 1:
            # Would need to check if multiple approvers have approved
            pass

        approved_amount = (
            data.approved_amount if data.approved_amount is not None else payment.amount
        )

        if approved_amount > payment.amount:
            raise PayMatchServiceError(
                status=400,
                code="approved_amount_exceeds_requested",
                title="Approved amount exceeds requested",
                detail="Approved amount cannot exceed the payment amount.",
            )

        previous_status = payment.status
        payment.status = PaymentRecordStatus.APPROVED.value
        payment.approved_by_user_id = self._tenant.user_id
        payment.approved_at = datetime.now(UTC)
        payment.approved_amount = approved_amount

        self._repo.update(payment)

        self._audit.record_status_history(
            PaymentStatusHistory(
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=payment_id,
                from_status=previous_status,
                to_status=payment.status,
                transitioned_by_user_id=self._tenant.user_id,
                transition_reason="payment_approved",
            )
        )

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_record_approved",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=payment_id,
                previous_values={"status": previous_status},
                new_values={"status": payment.status, "approved_amount": str(approved_amount)},
                reason_code="payment_approved",
                outcome="success",
            )
        )

        return payment

    def execute_payment(self, payment_id: UUID, data: PaymentRecordExecute) -> PaymentRecord:
        self._check_capability("payment.manage")

        payment = self.get_payment(payment_id)

        if payment.status != PaymentRecordStatus.APPROVED.value:
            raise PayMatchServiceError(
                status=409,
                code="payment_not_approved",
                title="Payment must be approved before execution",
                detail=f"Payment is in status '{payment.status}', not approved.",
            )

        previous_status = payment.status
        payment.status = PaymentRecordStatus.INITIATED.value
        payment.processing_started_at = data.processing_started_at or datetime.now(UTC)

        self._repo.update(payment)

        self._audit.record_status_history(
            PaymentStatusHistory(
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=payment_id,
                from_status=previous_status,
                to_status=payment.status,
                transitioned_by_user_id=self._tenant.user_id,
                transition_reason="payment_executed",
            )
        )

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_record_executed",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=payment_id,
                previous_values={"status": previous_status},
                new_values={"status": payment.status},
                reason_code="payment_executed",
                outcome="success",
            )
        )

        return payment

    def allocate_payment(self, payment_id: UUID, data: PaymentRecordAllocate) -> PaymentAllocation:
        self._check_capability("allocation.manage")

        payment = self.get_payment(payment_id)

        # Get obligation first to check outstanding amount
        obligation_repo = PaymentObligationRepository(self._session)
        obligation = obligation_repo.get_by_id(self._tenant.organization_id, data.obligation_id)
        if not obligation:
            raise PayMatchServiceError(
                status=404,
                code="obligation_not_found",
                title="Payment obligation not found",
                detail="The referenced payment obligation does not exist.",
            )

        # Validate currency match
        if payment.currency != obligation.currency:
            raise PayMatchServiceError(
                status=400,
                code="currency_mismatch",
                title="Currency mismatch",
                detail="Payment and obligation currencies must match for allocation.",
            )

        # Check available amounts - check obligation first
        obligation_available = obligation.outstanding_amount
        if data.amount > obligation_available:
            raise PayMatchServiceError(
                status=400,
                code="allocation_exceeds_obligation",
                title="Allocation exceeds obligation outstanding",
                detail=f"Outstanding obligation amount: {obligation_available}",
            )

        payment_available = payment.amount - payment.settled_amount
        if data.amount > payment_available:
            raise PayMatchServiceError(
                status=400,
                code="allocation_exceeds_payment",
                title="Allocation exceeds payment amount",
                detail=f"Available payment amount: {payment_available}",
            )

        if payment.status not in (
            PaymentRecordStatus.APPROVED.value,
            PaymentRecordStatus.INITIATED.value,
            PaymentRecordStatus.PROCESSING.value,
            PaymentRecordStatus.AUTHORIZED.value,
            PaymentRecordStatus.PARTIALLY_SETTLED.value,
        ):
            raise PayMatchServiceError(
                status=409,
                code="payment_not_allocatable",
                title="Payment cannot be allocated",
                detail=f"Payment in status '{payment.status}' cannot be allocated.",
            )

        allocation = PaymentAllocation(
            organization_id=self._tenant.organization_id,
            payment_record_id=payment_id,
            payment_obligation_id=data.obligation_id,
            allocated_amount=data.amount,
            allocation_currency=payment.currency,
            notes=data.notes,
            created_by_user_id=self._tenant.user_id,
        )

        created = self._repo.create_allocation(allocation)

        # Update obligation
        obligation.allocated_amount += data.amount
        obligation.outstanding_amount = (
            obligation.original_amount + obligation.adjusted_amount - obligation.allocated_amount
        )

        if obligation.outstanding_amount <= 0:
            obligation.status = PaymentObligationStatus.PAID.value
        elif obligation.allocated_amount > 0:
            obligation.status = PaymentObligationStatus.PARTIALLY_PAID.value

        obligation_repo.update(obligation)

        # Update payment
        payment.settled_amount += data.amount
        if payment.settled_amount >= payment.amount:
            payment.status = PaymentRecordStatus.SETTLED.value
            payment.settlement_date = datetime.now(UTC)
        elif payment.settled_amount > 0:
            payment.status = PaymentRecordStatus.PARTIALLY_SETTLED.value

        self._repo.update(payment)

        # Record allocation history
        self._repo.create_allocation_history(
            PaymentAllocationHistory(
                organization_id=self._tenant.organization_id,
                payment_allocation_id=created.id,
                action="created",
                previous_values={},
                new_values={"amount": str(data.amount)},
                changed_by_user_id=self._tenant.user_id,
            )
        )

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_allocated",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_allocation",
                entity_id=created.id,
                new_values={
                    "payment_record_id": str(payment_id),
                    "payment_obligation_id": str(data.obligation_id),
                    "amount": str(data.amount),
                },
                reason_code="payment_allocated",
                outcome="success",
            )
        )

        return created

    def delete_payment(self, payment_id: UUID) -> None:
        self._check_capability("payment.manage")

        payment = self.get_payment(payment_id)

        if payment.status not in (
            PaymentRecordStatus.DRAFT.value,
            PaymentRecordStatus.PENDING_APPROVAL.value,
        ):
            raise PayMatchServiceError(
                status=409,
                code="payment_not_deletable",
                title="Payment cannot be deleted",
                detail=f"Payment in status '{payment.status}' cannot be deleted. Cancel instead.",
            )

        self._repo.soft_delete(payment)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_record_deleted",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=payment_id,
                reason_code="payment_deleted",
            )
        )

    def list_payments(
        self,
        status: str | None = None,
        payment_method: str | None = None,
        currency: str | None = None,
        payer_entity_id: UUID | None = None,
        payee_entity_id: UUID | None = None,
        financial_account_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[PaymentRecord], int]:
        self._check_capability("financial.read")
        return self._repo.list_records(
            self._tenant.organization_id,
            status=status,
            payment_method=payment_method,
            currency=currency,
            payer_entity_id=payer_entity_id,
            payee_entity_id=payee_entity_id,
            financial_account_id=financial_account_id,
            start_date=start_date,
            end_date=end_date,
            page=page,
            page_size=page_size,
        )


class BankStatementService:
    """Service for bank statement management and import."""

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._repo = BankStatementRepository(session)
        self._txn_repo = BankTransactionRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)
        self._config = get_paymatch_config()

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def create_statement(self, data: BankStatementCreate) -> BankStatement:
        self._check_capability("financial.adjust")

        # Verify financial account exists and belongs to tenant
        account_repo = FinancialAccountRepository(self._session)
        account = account_repo.get_by_id(self._tenant.organization_id, data.financial_account_id)
        if not account:
            raise PayMatchServiceError(
                status=404,
                code="account_not_found",
                title="Financial account not found",
                detail="The referenced financial account does not exist.",
            )

        statement = BankStatement(
            organization_id=self._tenant.organization_id,
            financial_account_id=data.financial_account_id,
            statement_number=data.statement_number,
            statement_period_start=data.statement_period_start,
            statement_period_end=data.statement_period_end,
            opening_balance=data.opening_balance,
            closing_balance=data.closing_balance,
            currency=data.currency,
            import_source=data.import_source.value,
            source_file_id=data.source_file_id,
            source_file_checksum=data.source_file_checksum,
            import_status=BankStatementImportStatus.PENDING.value,
            transaction_count=0,
            created_by_user_id=self._tenant.user_id,
        )

        created = self._repo.create_statement(statement)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="bank_statement_created",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="bank_statement",
                entity_id=created.id,
                new_values={
                    "financial_account_id": str(data.financial_account_id),
                    "period_start": data.statement_period_start.isoformat(),
                    "period_end": data.statement_period_end.isoformat(),
                    "opening_balance": str(data.opening_balance),
                    "closing_balance": str(data.closing_balance),
                },
                reason_code="statement_created",
            )
        )

        return created

    def get_statement(self, statement_id: UUID) -> BankStatement:
        statement = self._repo.get_by_id(self._tenant.organization_id, statement_id)
        if not statement:
            raise PayMatchServiceError(
                status=404,
                code="statement_not_found",
                title="Bank statement not found",
                detail="The requested bank statement does not exist.",
            )
        return statement

    def import_transactions(self, import_data: BankStatementImportCreate) -> BankStatementImport:
        self._check_capability("financial.adjust")

        statement = self.get_statement(import_data.bank_statement_id)

        if statement.import_status not in (
            BankStatementImportStatus.PENDING.value,
            BankStatementImportStatus.FAILED.value,
        ):
            raise PayMatchServiceError(
                status=409,
                code="statement_already_imported",
                title="Statement already imported",
                detail=f"Statement is in status '{statement.import_status}'.",
            )

        import_record = BankStatementImport(
            bank_statement_id=import_data.bank_statement_id,
            import_attempt=self._repo.next_import_attempt(
                self._tenant.organization_id, import_data.bank_statement_id
            ),
            status="persisting",
            parser_used=import_data.import_source.value,
            rows_processed=0,
            rows_succeeded=0,
            rows_failed=0,
        )

        created = self._repo.create_import(import_record)

        # Update statement status
        statement.import_status = BankStatementImportStatus.PROCESSING.value
        statement.import_started_at = import_record.started_at
        self._repo.update(statement)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="bank_statement_import_started",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="bank_statement_import",
                entity_id=created.id,
                new_values={"bank_statement_id": str(import_data.bank_statement_id)},
                reason_code="import_started",
            )
        )

        return created

    def complete_import(
        self,
        import_id: UUID,
        rows_processed: int,
        rows_succeeded: int,
        rows_failed: int,
        error: str | None = None,
        statement_id: UUID | None = None,
    ) -> BankStatementImport:
        self._check_capability("financial.adjust")
        if rows_succeeded + rows_failed != rows_processed:
            raise PayMatchServiceError(
                status=422,
                code="invalid_import_row_counts",
                title="Invalid import row counts",
                detail="Successful and failed rows must add up to the processed row count.",
            )
        import_record = self._repo.get_import(self._tenant.organization_id, import_id)
        if not import_record:
            raise PayMatchServiceError(
                status=404,
                code="import_not_found",
                title="Import record not found",
                detail="The import record does not exist.",
            )

        statement = self.get_statement(import_record.bank_statement_id)
        if statement_id is not None and statement.id != statement_id:
            raise PayMatchServiceError(
                status=404,
                code="import_not_found",
                title="Import record not found",
                detail="The import record does not belong to this bank statement.",
            )
        if statement.import_status != BankStatementImportStatus.PROCESSING.value:
            raise PayMatchServiceError(
                status=409,
                code="statement_not_processing",
                title="Statement import is not active",
                detail="Only an active statement import can be completed.",
            )

        import_record.status = (
            BankStatementImportStatus.COMPLETED.value
            if rows_failed == 0
            else BankStatementImportStatus.PARTIAL.value
            if rows_succeeded > 0
            else BankStatementImportStatus.FAILED.value
        )
        import_record.completed_at = datetime.now(UTC)
        import_record.rows_processed = rows_processed
        import_record.rows_succeeded = rows_succeeded
        import_record.rows_failed = rows_failed
        import_record.error_details = [{"message": error}] if error else None

        statement.import_status = import_record.status
        statement.import_completed_at = import_record.completed_at
        statement.import_error = error
        statement.transaction_count = rows_succeeded

        self._repo.update(statement)
        self._repo._session.flush()

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="bank_statement_import_completed",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="bank_statement_import",
                entity_id=import_id,
                new_values={
                    "rows_processed": rows_processed,
                    "rows_succeeded": rows_succeeded,
                    "rows_failed": rows_failed,
                },
                reason_code="import_completed",
            )
        )

        return import_record

    def add_transactions(
        self, statement_id: UUID, transactions: list[BankTransactionCreate]
    ) -> list[BankTransaction]:
        self._check_capability("financial.adjust")

        statement = self.get_statement(statement_id)

        if statement.import_status != BankStatementImportStatus.PROCESSING.value:
            raise PayMatchServiceError(
                status=409,
                code="statement_not_processing",
                title="Statement is not being imported",
                detail="Transactions can only be added during import.",
            )

        # Convert to BankTransaction models
        txn_models = []
        for txn_data in transactions:
            normalized_id = (
                f"{txn_data.transaction_date.isoformat()}_"
                f"{txn_data.description[:50]}_{txn_data.amount}"
            )
            normalized_id = normalized_id.replace(" ", "_").replace(":", "-").upper()

            txn = BankTransaction(
                organization_id=self._tenant.organization_id,
                bank_statement_id=statement_id,
                financial_account_id=statement.financial_account_id,
                transaction_date=txn_data.transaction_date,
                value_date=txn_data.value_date,
                description=txn_data.description,
                reference=txn_data.reference,
                counterparty_name=txn_data.counterparty_name,
                counterparty_account=txn_data.counterparty_account,
                direction=txn_data.direction.value,
                amount=txn_data.amount,
                currency=txn_data.currency,
                running_balance=txn_data.running_balance,
                transaction_id_normalized=normalized_id[:128],
                is_reconciled=False,
            )
            txn_models.append(txn)

        created = self._txn_repo.bulk_create(txn_models)
        return created

    def list_statements(
        self,
        financial_account_id: UUID | None = None,
        import_status: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[BankStatement], int]:
        self._check_capability("financial.read")
        return self._repo.list_statements(
            self._tenant.organization_id,
            financial_account_id=financial_account_id,
            import_status=import_status,
            page=page,
            page_size=page_size,
        )

    def list_transactions(
        self,
        bank_statement_id: UUID | None = None,
        is_reconciled: bool | None = None,
        category_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[BankTransaction], int]:
        self._check_capability("financial.read")
        return self._txn_repo.list_transactions(
            self._tenant.organization_id,
            bank_statement_id=bank_statement_id,
            is_reconciled=is_reconciled,
            category_id=category_id,
            start_date=start_date,
            end_date=end_date,
            page=page,
            page_size=page_size,
        )


class TransactionCategoryService:
    """Service for transaction categorization."""

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._repo = TransactionCategoryRepository(session)
        self._rule_repo = CategorizationRuleRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)
        self._config = get_paymatch_config()

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def _normalize_name(self, name: str) -> str:
        return name.strip().lower().replace(" ", "_")

    def create_category(self, data: TransactionCategoryCreate) -> TransactionCategory:
        self._check_capability("financial.adjust")

        normalized = self._normalize_name(data.name)
        existing = self._repo.get_by_name(self._tenant.organization_id, normalized)
        if existing:
            raise PayMatchServiceError(
                status=409,
                code="category_name_exists",
                title="Category name already exists",
                detail="A transaction category with this name already exists.",
            )

        category = TransactionCategory(
            organization_id=self._tenant.organization_id,
            name=data.name,
            name_normalized=normalized,
            description=data.description,
            parent_category_id=data.parent_category_id,
            category_type=data.category_type.value,
            default_direction=data.default_direction.value if data.default_direction else None,
            keywords=data.keywords,
            counterparty_patterns=data.counterparty_patterns,
            reference_patterns=data.reference_patterns,
            amount_range_min=data.amount_range_min,
            amount_range_max=data.amount_range_max,
            priority=data.priority,
            is_active=data.is_active,
            is_system=False,
            created_by_user_id=self._tenant.user_id,
        )

        created = self._repo.create(category)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="transaction_category_created",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="transaction_category",
                entity_id=created.id,
                new_values={"name": data.name, "category_type": data.category_type.value},
                reason_code="category_created",
            )
        )

        return created

    def get_category(self, category_id: UUID) -> TransactionCategory:
        category = self._repo.get_by_id(self._tenant.organization_id, category_id)
        if not category:
            raise PayMatchServiceError(
                status=404,
                code="category_not_found",
                title="Transaction category not found",
                detail="The requested transaction category does not exist.",
            )
        return category

    def update_category(
        self, category_id: UUID, data: TransactionCategoryUpdate
    ) -> TransactionCategory:
        self._check_capability("financial.adjust")

        category = self.get_category(category_id)

        if category.is_system:
            raise PayMatchServiceError(
                status=403,
                code="cannot_modify_system_category",
                title="Cannot modify system category",
                detail="System categories cannot be modified.",
            )

        previous_values = {
            "name": category.name,
            "description": category.description,
            "parent_category_id": str(category.parent_category_id)
            if category.parent_category_id
            else None,
            "category_type": category.category_type,
            "default_direction": category.default_direction,
            "keywords": category.keywords,
            "counterparty_patterns": category.counterparty_patterns,
            "reference_patterns": category.reference_patterns,
            "amount_range_min": str(category.amount_range_min)
            if category.amount_range_min
            else None,
            "amount_range_max": str(category.amount_range_max)
            if category.amount_range_max
            else None,
            "priority": category.priority,
            "is_active": category.is_active,
        }

        if data.name is not None:
            category.name = data.name
            category.name_normalized = self._normalize_name(data.name)
        if data.description is not None:
            category.description = data.description
        if data.parent_category_id is not None:
            if data.parent_category_id == category_id:
                raise PayMatchServiceError(
                    status=400,
                    code="circular_category_reference",
                    title="Circular category reference",
                    detail="A category cannot be its own parent.",
                )
            category.parent_category_id = data.parent_category_id
        if data.category_type is not None:
            category.category_type = data.category_type.value
        if data.default_direction is not None:
            category.default_direction = data.default_direction.value
        if data.keywords is not None:
            category.keywords = data.keywords
        if data.counterparty_patterns is not None:
            category.counterparty_patterns = data.counterparty_patterns
        if data.reference_patterns is not None:
            category.reference_patterns = data.reference_patterns
        if data.amount_range_min is not None:
            category.amount_range_min = data.amount_range_min
        if data.amount_range_max is not None:
            category.amount_range_max = data.amount_range_max
        if data.priority is not None:
            category.priority = data.priority
        if data.is_active is not None:
            category.is_active = data.is_active

        updated = self._repo.update(category)

        new_values = {k: v for k, v in previous_values.items() if str(getattr(category, k)) != v}
        if new_values:
            self._audit.record_audit_event(
                PaymentAuditEvent(
                    event_type="transaction_category_updated",
                    actor_user_id=self._tenant.user_id,
                    organization_id=self._tenant.organization_id,
                    entity_type="transaction_category",
                    entity_id=category_id,
                    previous_values=previous_values,
                    new_values=new_values,
                    reason_code="category_updated",
                )
            )

        return updated

    def delete_category(self, category_id: UUID) -> None:
        self._check_capability("financial.adjust")

        category = self.get_category(category_id)
        self._repo.soft_delete(category)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="transaction_category_deleted",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="transaction_category",
                entity_id=category_id,
                reason_code="category_deleted",
            )
        )

    def list_categories(
        self,
        category_type: str | None = None,
        is_active: bool | None = True,
        parent_category_id: UUID | None = None,
        include_system: bool = True,
    ) -> list[TransactionCategory]:
        self._check_capability("financial.read")
        return self._repo.list_categories(
            self._tenant.organization_id,
            category_type=category_type,
            is_active=is_active,
            parent_category_id=parent_category_id,
            include_system=include_system,
        )

    def create_rule(self, data: CategorizationRuleCreate) -> CategorizationRule:
        self._check_capability("financial.adjust")

        # Verify category exists
        category = self._repo.get_by_id(self._tenant.organization_id, data.category_id)
        if not category:
            raise PayMatchServiceError(
                status=404,
                code="category_not_found",
                title="Category not found",
                detail="The referenced category does not exist.",
            )

        rule = CategorizationRule(
            organization_id=self._tenant.organization_id,
            category_id=data.category_id,
            rule_name=data.rule_name,
            description_contains=data.description_contains,
            description_regex=data.description_regex,
            counterparty_name_contains=data.counterparty_name_contains,
            counterparty_name_regex=data.counterparty_name_regex,
            reference_contains=data.reference_contains,
            reference_regex=data.reference_regex,
            amount_min=data.amount_min,
            amount_max=data.amount_max,
            is_debit=data.is_debit,
            currency=data.currency,
            priority=data.priority,
            is_active=data.is_active,
            created_by_user_id=self._tenant.user_id,
        )

        created = self._rule_repo.create(rule)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="categorization_rule_created",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="categorization_rule",
                entity_id=created.id,
                new_values={"rule_name": data.rule_name, "category_id": str(data.category_id)},
                reason_code="rule_created",
            )
        )

        return created

    def get_rule(self, rule_id: UUID) -> CategorizationRule:
        rule = self._rule_repo.get_by_id(self._tenant.organization_id, rule_id)
        if not rule:
            raise PayMatchServiceError(
                status=404,
                code="rule_not_found",
                title="Categorization rule not found",
                detail="The requested categorization rule does not exist.",
            )
        return rule

    def update_rule(self, rule_id: UUID, data: CategorizationRuleUpdate) -> CategorizationRule:
        self._check_capability("financial.adjust")

        rule = self.get_rule(rule_id)

        if data.category_id is not None:
            category = self._repo.get_by_id(self._tenant.organization_id, data.category_id)
            if not category:
                raise PayMatchServiceError(
                    status=404,
                    code="category_not_found",
                    title="Category not found",
                    detail="The referenced category does not exist.",
                )
            rule.category_id = data.category_id

        if data.rule_name is not None:
            rule.rule_name = data.rule_name
        if data.description_contains is not None:
            rule.description_contains = data.description_contains
        if data.description_regex is not None:
            rule.description_regex = data.description_regex
        if data.counterparty_name_contains is not None:
            rule.counterparty_name_contains = data.counterparty_name_contains
        if data.counterparty_name_regex is not None:
            rule.counterparty_name_regex = data.counterparty_name_regex
        if data.reference_contains is not None:
            rule.reference_contains = data.reference_contains
        if data.reference_regex is not None:
            rule.reference_regex = data.reference_regex
        if data.amount_min is not None:
            rule.amount_min = data.amount_min
        if data.amount_max is not None:
            rule.amount_max = data.amount_max
        if data.is_debit is not None:
            rule.is_debit = data.is_debit
        if data.currency is not None:
            rule.currency = data.currency
        if data.priority is not None:
            rule.priority = data.priority
        if data.is_active is not None:
            rule.is_active = data.is_active

        updated = self._rule_repo.update(rule)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="categorization_rule_updated",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="categorization_rule",
                entity_id=rule_id,
                reason_code="rule_updated",
            )
        )

        return updated

    def delete_rule(self, rule_id: UUID) -> None:
        self._check_capability("financial.adjust")

        rule = self.get_rule(rule_id)
        self._rule_repo.delete(rule)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="categorization_rule_deleted",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="categorization_rule",
                entity_id=rule_id,
                reason_code="rule_deleted",
            )
        )

    def list_rules(
        self,
        category_id: UUID | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[CategorizationRule], int]:
        self._check_capability("financial.read")
        return self._rule_repo.list_rules(
            self._tenant.organization_id,
            category_id=category_id,
            is_active=is_active,
            page=page,
            page_size=page_size,
        )

    def categorize_transaction(self, transaction: BankTransaction) -> TransactionCategory | None:
        """Auto-categorize a transaction based on rules."""
        rules = self._rule_repo.get_active_rules(self._tenant.organization_id)

        for rule in rules:
            if self._rule_matches(rule, transaction):
                # Update transaction
                transaction.category_id = rule.category_id
                transaction.categorized_at = datetime.now(UTC)
                transaction.categorized_by = "automatic"
                return self._repo.get_by_id(self._tenant.organization_id, rule.category_id)

        return None

    def _rule_matches(self, rule: CategorizationRule, transaction: BankTransaction) -> bool:
        """Check if a categorization rule matches a transaction."""
        # Description contains
        if (
            rule.description_contains
            and rule.description_contains.lower() not in transaction.description.lower()
        ):
            return False

        # Description regex
        if rule.description_regex:
            import re

            if not re.search(rule.description_regex, transaction.description, re.IGNORECASE):
                return False

        # Counterparty name contains
        if rule.counterparty_name_contains and transaction.counterparty_name:
            if rule.counterparty_name_contains.lower() not in transaction.counterparty_name.lower():
                return False

        # Counterparty name regex
        if rule.counterparty_name_regex and transaction.counterparty_name:
            import re

            if not re.search(
                rule.counterparty_name_regex, transaction.counterparty_name, re.IGNORECASE
            ):
                return False

        # Reference contains
        if rule.reference_contains and transaction.transaction_reference:
            if rule.reference_contains.lower() not in transaction.transaction_reference.lower():
                return False

        # Reference regex
        if rule.reference_regex and transaction.transaction_reference:
            import re

            if not re.search(
                rule.reference_regex, transaction.transaction_reference, re.IGNORECASE
            ):
                return False

        # Amount range
        if rule.amount_min and transaction.amount < rule.amount_min:
            return False
        if rule.amount_max and transaction.amount > rule.amount_max:
            return False

        # Direction
        if rule.is_debit is not None:
            is_debit = transaction.is_debit
            if rule.is_debit != is_debit:
                return False

        # Currency
        if rule.currency and rule.currency != transaction.currency:
            return False

        return True


class ReconciliationService:
    """Service for payment reconciliation."""

    def __init__(
        self,
        session: Session,
        tenant_context: TenantContext,
        notification_client: NotificationEventClient | None = None,
    ) -> None:
        self._session = session
        self._tenant = tenant_context
        self._repo = ReconciliationRepository(session)
        self._txn_repo = BankTransactionRepository(session)
        self._payment_repo = PaymentRecordRepository(session)
        self._obligation_repo = PaymentObligationRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)
        self._config = get_paymatch_config()
        self._notification_client = notification_client

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def create_session(self, data: ReconciliationSessionCreate) -> ReconciliationSession:
        self._check_capability("reconciliation.run")

        # Verify financial account
        account_repo = FinancialAccountRepository(self._session)
        account = account_repo.get_by_id(self._tenant.organization_id, data.financial_account_id)
        if not account:
            raise PayMatchServiceError(
                status=404,
                code="account_not_found",
                title="Financial account not found",
                detail="The referenced financial account does not exist.",
            )

        session = ReconciliationSession(
            organization_id=self._tenant.organization_id,
            financial_account_id=data.financial_account_id,
            statement_period_start=data.statement_period_start,
            statement_period_end=data.statement_period_end,
            status="pending",
            total_transactions=0,
            matched_count=0,
            partial_count=0,
            unmatched_count=0,
            exception_count=0,
            matching_config=data.matching_config,
            created_by_user_id=self._tenant.user_id,
        )

        created = self._repo.create_session(session)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="reconciliation_session_created",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="reconciliation_session",
                entity_id=created.id,
                new_values={
                    "financial_account_id": str(data.financial_account_id),
                    "period_start": data.statement_period_start.isoformat(),
                    "period_end": data.statement_period_end.isoformat(),
                },
                reason_code="session_created",
            )
        )

        return created

    def get_session(self, session_id: UUID) -> ReconciliationSession:
        session = self._repo.get_session(self._tenant.organization_id, session_id)
        if not session:
            raise PayMatchServiceError(
                status=404,
                code="session_not_found",
                title="Reconciliation session not found",
                detail="The requested reconciliation session does not exist.",
            )
        return session

    def run_reconciliation(self, session_id: UUID) -> ReconciliationSession:
        self._check_capability("reconciliation.run")

        session = self.get_session(session_id)

        if session.status not in ("pending", "failed"):
            raise PayMatchServiceError(
                status=409,
                code="session_not_runnable",
                title="Session cannot be run",
                detail=f"Session is in status '{session.status}'.",
            )

        session.status = "running"
        session.started_at = datetime.now(UTC)
        self._repo.update_session(session)

        # Get unreconciled transactions for the account
        transactions = self._txn_repo.get_unreconciled(
            self._tenant.organization_id,
            financial_account_id=session.financial_account_id,
        )

        session.total_transactions = len(transactions)

        # Get outstanding obligations and payments for matching
        obligations = self._obligation_repo.get_outstanding_obligations(
            self._tenant.organization_id,
            currency=None,  # Match all currencies, handle FX in matching
        )

        payments = self._payment_repo.list_records(
            self._tenant.organization_id,
            status=None,  # All statuses that could match
        )[0]

        # Run matching for each transaction
        matched = 0
        partial = 0
        unmatched = 0
        exceptions = 0

        for txn in transactions:
            matches = self._find_matches(txn, obligations, payments)

            if not matches:
                # Create exception
                exception = ReconciliationException(
                    organization_id=self._tenant.organization_id,
                    reconciliation_session_id=session_id,
                    bank_transaction_id=txn.id,
                    exception_type="no_match",
                    exception_reason="No matching payment or obligation found",
                    suggested_resolution="manual_review",
                )
                self._repo.create_exception(exception)
                exceptions += 1
                unmatched += 1
            elif (
                len(matches) == 1 and matches[0]["confidence"] >= self._config.auto_match_threshold
            ):
                # Auto-match
                match = matches[0]
                self._create_match(session_id, txn, match, "auto_matched")
                matched += 1
            elif (
                len(matches) == 1
                and matches[0]["confidence"] >= self._config.suggest_match_threshold
            ):
                # Suggested match
                match = matches[0]
                self._create_match(session_id, txn, match, "suggested")
                partial += 1
            else:
                # Multiple candidates or low confidence - manual review
                for match in matches:
                    self._create_match(session_id, txn, match, "manual_review")
                partial += 1
                exceptions += 1

        session.matched_count = matched
        session.partial_count = partial
        session.unmatched_count = unmatched
        session.exception_count = exceptions
        session.status = "completed"
        session.completed_at = datetime.now(UTC)

        self._repo.update_session(session)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="reconciliation_completed",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="reconciliation_session",
                entity_id=session_id,
                new_values={
                    "total_transactions": session.total_transactions,
                    "matched": matched,
                    "partial": partial,
                    "unmatched": unmatched,
                    "exceptions": exceptions,
                },
                reason_code="reconciliation_completed",
            )
        )

        # Publish notification event
        if self._notification_client:
            # Determine priority based on exceptions

            self._notification_client.publish(
                event_type="payment.reconciled",
                organization_id=self._tenant.organization_id,
                payload={
                    "reconciliation_session_id": str(session_id),
                    "total_transactions": session.total_transactions,
                    "matched": matched,
                    "partial": partial,
                    "unmatched": unmatched,
                    "exceptions": exceptions,
                    "financial_account_id": str(session.financial_account_id),
                    "initiated_by_user_id": str(self._tenant.user_id),
                },
                correlation_id=self._tenant.correlation_id
                or f"paymatch-reconciliation-{session_id}",
                source_module="paymatch",
                idempotency_key=f"paymatch:payment.reconciled:{session_id}",
            )

            # If there are exceptions, also publish mismatch event
            if exceptions > 0:
                self._notification_client.publish(
                    event_type="payment.mismatch",
                    organization_id=self._tenant.organization_id,
                    payload={
                        "reconciliation_session_id": str(session_id),
                        "exception_count": exceptions,
                        "financial_account_id": str(session.financial_account_id),
                        "initiated_by_user_id": str(self._tenant.user_id),
                    },
                    correlation_id=self._tenant.correlation_id
                    or f"paymatch-reconciliation-{session_id}",
                    source_module="paymatch",
                    idempotency_key=f"paymatch:payment.mismatch:{session_id}",
                )

        return session

    def _find_matches(
        self,
        transaction: BankTransaction,
        obligations: list[PaymentObligation],
        payments: list[PaymentRecord],
    ) -> list[dict[str, Any]]:
        """Find matching obligations and payments for a bank transaction."""
        matches = []

        # Match against obligations
        for obligation in obligations:
            confidence = self._calculate_match_confidence(transaction, obligation)
            if confidence >= self._config.manual_review_threshold:
                matches.append(
                    {
                        "type": "obligation",
                        "entity_id": obligation.id,
                        "confidence": confidence,
                        "details": self._get_match_details(transaction, obligation),
                    }
                )

        # Match against payments
        for payment in payments:
            confidence = self._calculate_payment_match_confidence(transaction, payment)
            if confidence >= self._config.manual_review_threshold:
                matches.append(
                    {
                        "type": "payment",
                        "entity_id": payment.id,
                        "confidence": confidence,
                        "details": self._get_payment_match_details(transaction, payment),
                    }
                )

        # Sort by confidence descending
        matches.sort(key=lambda x: x["confidence"], reverse=True)
        return matches

    def _calculate_match_confidence(
        self, transaction: BankTransaction, obligation: PaymentObligation
    ) -> Decimal:
        """Calculate match confidence between transaction and obligation."""
        # Simplified - would use full matching engine in production
        score = Decimal("0")

        # Amount match (40% weight)
        if self._config.is_within_amount_tolerance(
            obligation.outstanding_amount, transaction.amount
        ):
            score += Decimal("0.4")
        elif self._config.is_within_amount_tolerance(
            obligation.original_amount, transaction.amount
        ):
            score += Decimal("0.3")

        # Date match (10% weight)
        if obligation.due_date:
            days_diff = abs((transaction.transaction_date.date() - obligation.due_date.date()).days)
            if days_diff <= self._config.payment_date_window_days:
                score += Decimal("0.1")

        # Counterparty match (20% weight)
        if transaction.counterparty_name and obligation.counterparty_name:
            # Simplified - would use fuzzy matching
            if transaction.counterparty_name.lower() in obligation.counterparty_name.lower():
                score += Decimal("0.2")

        return score

    def _calculate_payment_match_confidence(
        self, transaction: BankTransaction, payment: PaymentRecord
    ) -> Decimal:
        """Calculate match confidence between transaction and payment record."""
        score = Decimal("0")

        # Amount match
        if self._config.is_within_amount_tolerance(payment.amount, transaction.amount):
            score += Decimal("0.4")

        # Reference match
        if transaction.transaction_reference and payment.external_reference_normalized:
            if transaction.transaction_reference.upper() == payment.external_reference_normalized:
                score += Decimal("0.3")

        # Date match
        if payment.payment_date:
            days_diff = abs(
                (transaction.transaction_date.date() - payment.payment_date.date()).days
            )
            if days_diff <= self._config.payment_date_window_days:
                score += Decimal("0.1")

        return score

    def _get_match_details(
        self, transaction: BankTransaction, obligation: PaymentObligation
    ) -> dict:
        return {
            "amount_match": self._config.is_within_amount_tolerance(
                obligation.outstanding_amount, transaction.amount
            ),
            "date_match": obligation.due_date
            and abs((transaction.transaction_date.date() - obligation.due_date.date()).days)
            <= self._config.payment_date_window_days,
        }

    def _get_payment_match_details(
        self, transaction: BankTransaction, payment: PaymentRecord
    ) -> dict:
        return {
            "amount_match": self._config.is_within_amount_tolerance(
                payment.amount, transaction.amount
            ),
            "reference_match": transaction.transaction_reference
            and payment.external_reference_normalized
            and transaction.transaction_reference.upper() == payment.external_reference_normalized,
        }

    def _create_match(
        self,
        session_id: UUID,
        transaction: BankTransaction,
        match: dict,
        status: str,
    ) -> ReconciliationMatch:
        match_record = ReconciliationMatch(
            organization_id=self._tenant.organization_id,
            reconciliation_session_id=session_id,
            bank_transaction_id=transaction.id,
            payment_obligation_id=match["entity_id"] if match["type"] == "obligation" else None,
            payment_record_id=match["entity_id"] if match["type"] == "payment" else None,
            match_type="composite",  # Would determine actual type
            confidence=match["confidence"],
            match_details=match["details"],
            status=status,
        )

        created = self._repo.create_match(match_record)

        # Update transaction
        transaction.is_reconciled = status in ("auto_matched", "confirmed")
        if status in ("auto_matched", "confirmed"):
            if match["type"] == "payment":
                transaction.matched_payment_record_id = match["entity_id"]
            elif match["type"] == "obligation":
                transaction.matched_obligation_id = match["entity_id"]
        transaction.match_confidence = match["confidence"]
        transaction.match_method = "automatic" if status == "auto_matched" else "suggested"

        return created

    def confirm_match(self, match_id: UUID) -> ReconciliationMatch:
        self._check_capability("reconciliation.decide")

        match = self._repo.get_match(self._tenant.organization_id, match_id)
        if not match:
            raise PayMatchServiceError(
                status=404,
                code="match_not_found",
                title="Reconciliation match not found",
                detail="The requested match does not exist.",
            )

        if match.status == "confirmed":
            return match

        previous_status = match.status
        match.status = "confirmed"
        match.decided_by_user_id = self._tenant.user_id
        match.decided_at = datetime.now(UTC)

        self._repo.update_match(match)

        # Update transaction
        txn = self._txn_repo.get_by_id(self._tenant.organization_id, match.bank_transaction_id)
        if txn:
            txn.is_reconciled = True
            txn.matched_payment_record_id = match.payment_record_id
            txn.matched_obligation_id = match.payment_obligation_id

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="reconciliation_match_confirmed",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="reconciliation_match",
                entity_id=match_id,
                previous_values={"status": previous_status},
                new_values={"status": "confirmed"},
                reason_code="match_confirmed",
            )
        )

        return match

    def reject_match(self, match_id: UUID) -> ReconciliationMatch:
        self._check_capability("reconciliation.decide")

        match = self._repo.get_match(self._tenant.organization_id, match_id)
        if not match:
            raise PayMatchServiceError(
                status=404,
                code="match_not_found",
                title="Reconciliation match not found",
                detail="The requested match does not exist.",
            )

        previous_status = match.status
        match.status = "rejected"
        match.decided_by_user_id = self._tenant.user_id
        match.decided_at = datetime.now(UTC)

        self._repo.update_match(match)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="reconciliation_match_rejected",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="reconciliation_match",
                entity_id=match_id,
                previous_values={"status": previous_status},
                new_values={"status": "rejected"},
                reason_code="match_rejected",
            )
        )

        return match

    def list_sessions(
        self,
        financial_account_id: UUID | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[ReconciliationSession], int]:
        self._check_capability("reconciliation.run")
        return self._repo.list_sessions(
            self._tenant.organization_id,
            financial_account_id=financial_account_id,
            status=status,
            page=page,
            page_size=page_size,
        )

    def list_matches(
        self,
        session_id: UUID | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[ReconciliationMatch], int]:
        self._check_capability("reconciliation.run")
        return self._repo.list_matches(
            self._tenant.organization_id,
            session_id=session_id,
            status=status,
            page=page,
            page_size=page_size,
        )


class SettlementService:
    """Service for settlement verification and exceptions."""

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._repo = SettlementRepository(session)
        self._payment_repo = PaymentRecordRepository(session)
        self._txn_repo = BankTransactionRepository(session)
        self._evidence_repo = PaymentEvidenceRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)
        self._config = get_paymatch_config()

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def verify_settlement(self, data: SettlementRecordCreate) -> SettlementRecord:
        self._check_capability("reconciliation.decide")

        payment = self._payment_repo.get_by_id(self._tenant.organization_id, data.payment_record_id)
        if not payment:
            raise PayMatchServiceError(
                status=404,
                code="payment_not_found",
                title="Payment record not found",
                detail="The referenced payment record does not exist.",
            )

        # Validate settlement amount
        if data.settled_amount > payment.amount:
            raise PayMatchServiceError(
                status=400,
                code="settlement_exceeds_payment",
                title="Settlement amount exceeds payment",
                detail="Settlement amount cannot exceed payment amount.",
            )

        # Check if evidence is required
        if (
            self._config.require_settlement_evidence
            and not data.evidence_id
            and not data.bank_transaction_id
        ):
            raise PayMatchServiceError(
                status=400,
                code="evidence_required",
                title="Evidence required for settlement",
                detail=(
                    "Settlement verification requires evidence or "
                    "bank transaction when "
                    "require_settlement_evidence is enabled."
                ),
            )

        # If evidence provided, validate it
        if data.evidence_id:
            evidence = self._evidence_repo.get_evidence(
                self._tenant.organization_id, data.evidence_id
            )
            if not evidence:
                raise PayMatchServiceError(
                    status=404,
                    code="evidence_not_found",
                    title="Evidence not found",
                    detail="The referenced evidence does not exist.",
                )

        settlement = SettlementRecord(
            organization_id=self._tenant.organization_id,
            payment_record_id=data.payment_record_id,
            bank_transaction_id=data.bank_transaction_id,
            evidence_id=data.evidence_id,
            settled_amount=data.settled_amount,
            settled_currency=payment.currency,
            settlement_date=data.settlement_date,
            settlement_status=SettlementStatus.VERIFIED.value,
            verified_by_user_id=self._tenant.user_id,
            verified_at=datetime.now(UTC),
            verification_notes=data.notes,
            net_settlement_amount=data.settled_amount,  # Assuming no fees for now
        )

        created = self._repo.create_settlement(settlement)

        # Update payment
        payment.settled_amount += data.settled_amount
        payment.settlement_date = data.settlement_date
        payment.settlement_evidence_id = data.evidence_id

        if payment.settled_amount >= payment.amount:
            payment.status = PaymentRecordStatus.SETTLED.value
        elif payment.settled_amount > 0:
            payment.status = PaymentRecordStatus.PARTIALLY_SETTLED.value

        self._payment_repo.update(payment)

        # If bank transaction provided, mark as reconciled
        if data.bank_transaction_id:
            txn = self._txn_repo.get_by_id(self._tenant.organization_id, data.bank_transaction_id)
            if txn:
                txn.is_reconciled = True
                txn.matched_payment_record_id = payment.id
                self._txn_repo.update(txn)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_settled",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=payment.id,
                new_values={
                    "settled_amount": str(data.settled_amount),
                    "total_settled": str(payment.settled_amount),
                },
                reason_code="payment_settled",
                outcome="success",
            )
        )

        return created

    def create_refund(self, data: RefundRecordCreate) -> RefundRecord:
        self._check_capability("payment.manage")

        payment = self._payment_repo.get_by_id(
            self._tenant.organization_id, data.original_payment_record_id
        )
        if not payment:
            raise PayMatchServiceError(
                status=404,
                code="payment_not_found",
                title="Original payment not found",
                detail="The referenced payment record does not exist.",
            )

        if payment.status not in (
            PaymentRecordStatus.SETTLED.value,
            PaymentRecordStatus.PARTIALLY_SETTLED.value,
        ):
            raise PayMatchServiceError(
                status=409,
                code="payment_not_settled",
                title="Payment not settled",
                detail="Can only refund settled payments.",
            )

        if data.amount > payment.settled_amount:
            raise PayMatchServiceError(
                status=400,
                code="refund_exceeds_settled",
                title="Refund exceeds settled amount",
                detail=f"Settled amount: {payment.settled_amount}",
            )

        # Check approval requirement
        if data.amount >= self._config.refund_approval_required_above:
            # Would require approval workflow
            pass

        # Generate refund number
        refund_count = len(self._repo.list_refunds(self._tenant.organization_id)) + 1
        refund_number = f"REF-{datetime.now().strftime('%Y%m%d')}-{refund_count:04d}"
        normalized = refund_number.replace("-", "").upper()

        refund = RefundRecord(
            organization_id=self._tenant.organization_id,
            original_payment_record_id=data.original_payment_record_id,
            refund_number=refund_number,
            refund_number_normalized=normalized,
            refund_type=data.refund_type.value,
            refund_direction=data.refund_direction.value,
            amount=data.amount,
            currency=data.currency,
            reason=data.reason,
            reason_code=data.reason_code,
            status=RefundStatus.REQUESTED.value,
            requested_by_user_id=self._tenant.user_id,
        )

        created = self._repo.create_refund(refund)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="refund_created",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="refund_record",
                entity_id=created.id,
                new_values={
                    "original_payment_id": str(data.original_payment_record_id),
                    "amount": str(data.amount),
                    "refund_type": data.refund_type.value,
                },
                reason_code="refund_created",
            )
        )

        return created

    def create_reversal(self, data: ReversalRecordCreate) -> ReversalRecord:
        self._check_capability("payment.manage")

        payment = self._payment_repo.get_by_id(
            self._tenant.organization_id, data.original_payment_record_id
        )
        if not payment:
            raise PayMatchServiceError(
                status=404,
                code="payment_not_found",
                title="Original payment not found",
                detail="The referenced payment record does not exist.",
            )

        if data.amount > payment.amount:
            raise PayMatchServiceError(
                status=400,
                code="reversal_exceeds_payment",
                title="Reversal exceeds payment amount",
                detail="Reversal amount cannot exceed original payment amount.",
            )

        # Generate reversal number
        reversal_count = len(self._repo.list_reversals(self._tenant.organization_id)) + 1
        reversal_number = f"REV-{datetime.now().strftime('%Y%m%d')}-{reversal_count:04d}"
        normalized = reversal_number.replace("-", "").upper()

        reversal = ReversalRecord(
            organization_id=self._tenant.organization_id,
            original_payment_record_id=data.original_payment_record_id,
            reversal_number=reversal_number,
            reversal_number_normalized=normalized,
            reversal_type=data.reversal_type.value,
            amount=data.amount,
            currency=data.currency,
            reason=data.reason,
            reason_code=data.reason_code,
            status=ReversalStatus.INITIATED.value,
            initiated_by_user_id=self._tenant.user_id,
        )

        created = self._repo.create_reversal(reversal)

        # Update payment status
        payment.status = PaymentRecordStatus.REVERSED.value
        self._payment_repo.update(payment)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_reversed",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=payment.id,
                new_values={
                    "reversal_id": str(created.id),
                    "reversal_amount": str(data.amount),
                    "reversal_type": data.reversal_type.value,
                },
                reason_code="payment_reversed",
            )
        )

        return created

    def create_chargeback(self, data: ChargebackRecordCreate) -> ChargebackRecord:
        self._check_capability("payment.manage")

        payment = self._payment_repo.get_by_id(
            self._tenant.organization_id, data.original_payment_record_id
        )
        if not payment:
            raise PayMatchServiceError(
                status=404,
                code="payment_not_found",
                title="Original payment not found",
                detail="The referenced payment record does not exist.",
            )

        normalized = data.chargeback_number.replace("-", "").replace(" ", "").upper()

        chargeback = ChargebackRecord(
            organization_id=self._tenant.organization_id,
            original_payment_record_id=data.original_payment_record_id,
            chargeback_number=data.chargeback_number,
            chargeback_number_normalized=normalized,
            card_network=data.card_network.value if data.card_network else None,
            reason_code=data.reason_code,
            reason_description=data.reason_description,
            chargeback_amount=data.chargeback_amount,
            chargeback_currency=data.chargeback_currency,
            chargeback_date=data.chargeback_date,
            response_due_date=data.response_due_date,
            status=ChargebackStatus.RECEIVED.value,
        )

        created = self._repo.create_chargeback(chargeback)

        # Update payment status
        payment.status = PaymentRecordStatus.DISPUTED.value
        self._payment_repo.update(payment)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="chargeback_received",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=payment.id,
                new_values={
                    "chargeback_id": str(created.id),
                    "chargeback_amount": str(data.chargeback_amount),
                    "reason_code": data.reason_code,
                },
                reason_code="chargeback_received",
            )
        )

        return created


class PaymentEvidenceService:
    """Service for payment evidence management."""

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._repo = PaymentEvidenceRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def create_evidence(self, data: PaymentEvidenceCreate) -> PaymentEvidence:
        self._check_capability("discrepancy.resolve")

        evidence = PaymentEvidence(
            organization_id=self._tenant.organization_id,
            source_type=data.source_type,
            source_document_id=data.source_document_id,
            source_bank_transaction_id=data.source_bank_transaction_id,
            evidence_type=data.evidence_type,
            file_checksum=data.file_checksum,
            file_size_bytes=data.file_size_bytes,
            mime_type=data.mime_type,
            extracted_data=data.extracted_data,
        )

        created = self._repo.create_evidence(evidence)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_evidence_created",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_evidence",
                entity_id=created.id,
                new_values={
                    "source_type": data.source_type,
                    "evidence_type": data.evidence_type,
                },
                reason_code="evidence_created",
            )
        )

        return created

    def create_mapping(self, data: EvidenceMappingCreate) -> EvidenceMapping:
        self._check_capability("discrepancy.resolve")

        mapping = EvidenceMapping(
            organization_id=self._tenant.organization_id,
            payment_evidence_id=data.payment_evidence_id,
            target_entity_type=data.target_entity_type.value,
            target_entity_id=data.target_entity_id,
            mapped_fields=data.mapped_fields,
            mapping_method=data.mapping_method.value,
            confidence=data.confidence,
        )

        created = self._repo.create_mapping(mapping)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="evidence_mapping_created",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="evidence_mapping",
                entity_id=created.id,
                new_values={
                    "payment_evidence_id": str(data.payment_evidence_id),
                    "target_entity_type": data.target_entity_type.value,
                    "target_entity_id": str(data.target_entity_id),
                },
                reason_code="mapping_created",
            )
        )

        return created

    def update_mapping(self, mapping_id: UUID, data: EvidenceMappingUpdate) -> EvidenceMapping:
        self._check_capability("discrepancy.resolve")

        mapping = self._repo.get_mapping(self._tenant.organization_id, mapping_id)
        if not mapping:
            raise PayMatchServiceError(
                status=404,
                code="mapping_not_found",
                title="Evidence mapping not found",
                detail="The requested evidence mapping does not exist.",
            )

        if data.mapped_fields is not None:
            mapping.mapped_fields = data.mapped_fields
        if data.mapping_method is not None:
            mapping.mapping_method = data.mapping_method.value
        if data.confidence is not None:
            mapping.confidence = data.confidence
        if data.reviewer_confirmed is not None:
            mapping.reviewer_user_id = self._tenant.user_id
            mapping.reviewer_confirmed = data.reviewer_confirmed
            mapping.reviewed_at = datetime.now(UTC)
        if data.reviewer_notes is not None:
            mapping.reviewer_notes = data.reviewer_notes

        updated = self._repo.update_mapping(mapping)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="evidence_mapping_updated",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="evidence_mapping",
                entity_id=mapping_id,
                reason_code="mapping_updated",
            )
        )

        return updated


class PayMatchDashboardService:
    """Service for PayMatch dashboard and KPIs."""

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._obligation_repo = PaymentObligationRepository(session)
        self._payment_repo = PaymentRecordRepository(session)
        self._statement_repo = BankStatementRepository(session)
        self._reconciliation_repo = ReconciliationRepository(session)
        self._txn_repo = BankTransactionRepository(session)
        self._auth = AuthorizationService(session)

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def get_kpis(self, period_days: int = 30) -> dict[str, Any]:
        self._check_capability("payments.dashboard.view")

        end_date = datetime.now(UTC)
        start_date = end_date.replace(day=1)  # Start of month

        # Total obligations
        total_obligations = (
            self._session.scalar(
                select(func.count(PaymentObligation.id)).where(
                    PaymentObligation.organization_id == self._tenant.organization_id,
                    PaymentObligation.is_deleted.is_(False),
                )
            )
            or 0
        )

        # Open obligations
        open_obligations = (
            self._session.scalar(
                select(func.count(PaymentObligation.id)).where(
                    PaymentObligation.organization_id == self._tenant.organization_id,
                    PaymentObligation.is_deleted.is_(False),
                    PaymentObligation.status.in_(["open", "partially_paid"]),
                )
            )
            or 0
        )

        # Overdue obligations
        overdue_obligations = (
            self._session.scalar(
                select(func.count(PaymentObligation.id)).where(
                    PaymentObligation.organization_id == self._tenant.organization_id,
                    PaymentObligation.is_deleted.is_(False),
                    PaymentObligation.status.in_(["open", "partially_paid"]),
                    PaymentObligation.due_date < end_date,
                )
            )
            or 0
        )

        # Total outstanding
        total_outstanding = self._session.scalar(
            select(func.sum(PaymentObligation.outstanding_amount)).where(
                PaymentObligation.organization_id == self._tenant.organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partially_paid"]),
            )
        ) or Decimal("0")

        # Payments this month
        payments_this_month = (
            self._session.scalar(
                select(func.count(PaymentRecord.id)).where(
                    PaymentRecord.organization_id == self._tenant.organization_id,
                    PaymentRecord.is_deleted.is_(False),
                    PaymentRecord.payment_date >= start_date,
                )
            )
            or 0
        )

        # Payment amount this month
        payment_amount_this_month = self._session.scalar(
            select(func.sum(PaymentRecord.amount)).where(
                PaymentRecord.organization_id == self._tenant.organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.payment_date >= start_date,
            )
        ) or Decimal("0")

        # Pending reconciliation
        pending_reconciliation = (
            self._session.scalar(
                select(func.count(BankTransaction.id)).where(
                    BankTransaction.organization_id == self._tenant.organization_id,
                    BankTransaction.is_deleted.is_(False),
                    BankTransaction.is_reconciled.is_(False),
                )
            )
            or 0
        )

        # Unidentified transactions (no category)
        unidentified = (
            self._session.scalar(
                select(func.count(BankTransaction.id)).where(
                    BankTransaction.organization_id == self._tenant.organization_id,
                    BankTransaction.is_deleted.is_(False),
                    BankTransaction.category_id.is_(None),
                )
            )
            or 0
        )

        # Settlement pending
        settlement_pending = (
            self._session.scalar(
                select(func.count(PaymentRecord.id)).where(
                    PaymentRecord.organization_id == self._tenant.organization_id,
                    PaymentRecord.is_deleted.is_(False),
                    PaymentRecord.status.in_(["initiated", "processing", "authorized"]),
                )
            )
            or 0
        )

        # Exceptions
        exceptions = (
            self._session.scalar(
                select(func.count(ReconciliationException.id)).where(
                    ReconciliationException.organization_id == self._tenant.organization_id,
                    ReconciliationException.status.not_in(
                        ["resolved", "waived", "false_positive"]
                    ),
                )
            )
            or 0
        )

        return {
            "total_obligations": total_obligations,
            "open_obligations": open_obligations,
            "overdue_obligations": overdue_obligations,
            "total_outstanding_amount": total_outstanding,
            "total_payments_this_month": payments_this_month,
            "total_payment_amount_this_month": payment_amount_this_month,
            "pending_reconciliation_count": pending_reconciliation,
            "unidentified_transactions_count": unidentified,
            "settlement_pending_count": settlement_pending,
            "exceptions_count": exceptions,
            "period_start": start_date,
            "period_end": end_date,
        }

    def get_dashboard_data(self) -> dict[str, Any]:
        self._check_capability("payments.dashboard.view")

        kpis = self.get_kpis()

        # Recent obligations (last 10)
        recent_obligations = self._session.scalars(
            select(PaymentObligation)
            .where(
                PaymentObligation.organization_id == self._tenant.organization_id,
                PaymentObligation.is_deleted.is_(False),
            )
            .order_by(desc(PaymentObligation.created_at))
            .limit(10)
        ).all()

        # Recent payments (last 10)
        recent_payments = self._session.scalars(
            select(PaymentRecord)
            .where(
                PaymentRecord.organization_id == self._tenant.organization_id,
                PaymentRecord.is_deleted.is_(False),
            )
            .order_by(desc(PaymentRecord.created_at))
            .limit(10)
        ).all()

        # Recent bank statements (last 5)
        recent_statements = self._session.scalars(
            select(BankStatement)
            .where(
                BankStatement.organization_id == self._tenant.organization_id,
                BankStatement.is_deleted.is_(False),
            )
            .order_by(desc(BankStatement.created_at))
            .limit(5)
        ).all()

        # Upcoming due obligations (next 30 days)
        end_date = datetime.now(UTC) + timedelta(days=30)
        upcoming_due = self._session.scalars(
            select(PaymentObligation)
            .where(
                PaymentObligation.organization_id == self._tenant.organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partially_paid"]),
                PaymentObligation.due_date.is_not(None),
                PaymentObligation.due_date <= end_date,
            )
            .order_by(asc(PaymentObligation.due_date))
            .limit(10)
        ).all()

        # Recent reconciliation sessions (last 5)
        recent_sessions = self._session.scalars(
            select(ReconciliationSession)
            .where(
                ReconciliationSession.organization_id == self._tenant.organization_id,
            )
            .order_by(desc(ReconciliationSession.created_at))
            .limit(5)
        ).all()

        return {
            "kpis": kpis,
            "recent_obligations": recent_obligations,
            "recent_payments": recent_payments,
            "recent_bank_statements": recent_statements,
            "upcoming_due_obligations": upcoming_due,
            "reconciliation_sessions": recent_sessions,
        }


class FeeReconciliationService:
    """Service for bank charges, fees, and net settlement reconciliation.

    P11-030 — Bank Charges, Fees & Net Settlement Reconciliation

    Handles:
    - Fee detection from bank transactions
    - Net settlement calculation (gross - fees)
    - Fee categorization and reporting
    - Fee allocation to payments/obligations
    """

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._txn_repo = BankTransactionRepository(session)
        self._payment_repo = PaymentRecordRepository(session)
        self._category_repo = TransactionCategoryRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)
        self._config = get_paymatch_config()

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def detect_fees_in_transactions(
        self,
        bank_statement_id: UUID,
        fee_category_name: str = "Bank Fees",
    ) -> list[BankTransaction]:
        """Detect and categorize fee transactions in a bank statement."""
        self._check_capability("financial.adjust")

        # Get or create fee category
        fee_category = self._get_or_create_fee_category(fee_category_name)

        # Get uncategorized transactions for this statement
        transactions = self._session.scalars(
            select(BankTransaction).where(
                BankTransaction.organization_id == self._tenant.organization_id,
                BankTransaction.bank_statement_id == bank_statement_id,
                BankTransaction.is_deleted.is_(False),
                BankTransaction.category_id.is_(None),
                BankTransaction.direction == BankTransactionDirection.DEBIT.value,
            )
        ).all()

        # Heuristic: small debit transactions with fee-like descriptions
        fee_keywords = [
            "fee",
            "charge",
            "commission",
            "service charge",
            "maintenance",
            "wire fee",
            "transfer fee",
            "processing fee",
            "handling fee",
            "bank charge",
            "monthly fee",
            "annual fee",
            "overdraft",
        ]

        detected_fees = []
        for txn in transactions:
            desc_lower = txn.description.lower()
            if any(keyword in desc_lower for keyword in fee_keywords):
                # Check if amount is within typical fee range
                if txn.amount <= self._config.max_fee_pct * Decimal("10000"):  # Max 5% of 10000
                    txn.category_id = fee_category.id
                    txn.categorized_at = datetime.now(UTC)
                    txn.categorized_by = "auto_fee_detection"
                    detected_fees.append(txn)

        if detected_fees:
            self._session.flush()
            self._audit.record_audit_event(
                PaymentAuditEvent(
                    event_type="fees_detected",
                    actor_user_id=self._tenant.user_id,
                    organization_id=self._tenant.organization_id,
                    entity_type="bank_statement",
                    entity_id=bank_statement_id,
                    new_values={
                        "fee_count": len(detected_fees),
                        "total_fee_amount": str(sum(t.amount for t in detected_fees)),
                    },
                    reason_code="fees_detected",
                )
            )

        return detected_fees

    def _get_or_create_fee_category(self, name: str) -> TransactionCategory:
        """Get or create a fee category."""
        normalized = name.strip().lower().replace(" ", "_")
        category = self._category_repo.get_by_name(self._tenant.organization_id, normalized)
        if not category:
            category = TransactionCategory(
                organization_id=self._tenant.organization_id,
                name=name,
                name_normalized=normalized,
                description="Automatically detected bank fees and charges",
                category_type=TransactionCategoryType.FEE.value,
                default_direction=BankTransactionDirection.DEBIT.value,
                is_active=True,
                is_system=False,
                priority=100,
                created_by_user_id=self._tenant.user_id,
            )
            self._category_repo.create(category)
        return category

    def calculate_net_settlement(
        self,
        payment_id: UUID,
        bank_transaction_id: UUID,
    ) -> dict[str, Any]:
        """Calculate net settlement amount (gross - fees)."""
        self._check_capability("reconciliation.decide")

        payment = self._payment_repo.get_by_id(self._tenant.organization_id, payment_id)
        if not payment:
            raise PayMatchServiceError(
                status=404,
                code="payment_not_found",
                title="Payment record not found",
                detail="The referenced payment record does not exist.",
            )

        txn = self._txn_repo.get_by_id(self._tenant.organization_id, bank_transaction_id)
        if not txn:
            raise PayMatchServiceError(
                status=404,
                code="transaction_not_found",
                title="Bank transaction not found",
                detail="The referenced bank transaction does not exist.",
            )

        # Find related fee transactions (same statement, categorized as fee, close in time)
        fee_transactions = self._session.scalars(
            select(BankTransaction).where(
                BankTransaction.organization_id == self._tenant.organization_id,
                BankTransaction.bank_statement_id == txn.bank_statement_id,
                BankTransaction.is_deleted.is_(False),
                BankTransaction.category_id.is_not(None),
                BankTransaction.direction == BankTransactionDirection.DEBIT.value,
            )
        ).all()

        # Filter to fee category
        fee_category = self._category_repo.get_by_name(self._tenant.organization_id, "bank_fees")
        if fee_category:
            fee_transactions = [t for t in fee_transactions if t.category_id == fee_category.id]

        total_fees = sum(t.amount for t in fee_transactions)

        # Net amount received/paid
        if txn.direction == BankTransactionDirection.CREDIT:
            # Incoming payment - fees reduce the net
            net_amount = txn.amount - total_fees
        else:
            # Outgoing payment - fees increase the cost
            net_amount = txn.amount + total_fees

        return {
            "gross_amount": txn.amount,
            "total_fees": total_fees,
            "net_amount": net_amount,
            "fee_transactions": [
                {
                    "id": str(t.id),
                    "description": t.description,
                    "amount": str(t.amount),
                    "date": t.transaction_date.isoformat(),
                }
                for t in fee_transactions
            ],
            "payment_amount": str(payment.amount),
            "payment_currency": payment.currency,
            "settlement_currency": txn.currency,
            "difference": str(net_amount - payment.amount),
            "within_tolerance": self._config.is_within_fee_tolerance(payment.amount, net_amount),
        }

    def reconcile_fees_for_payment(
        self,
        payment_id: UUID,
        fee_allocations: list[
            dict[str, Any]
        ],  # [{"fee_transaction_id": UUID, "allocated_amount": Decimal}]
    ) -> dict[str, Any]:
        """Allocate detected fees to a payment record."""
        self._check_capability("allocation.manage")

        payment = self._payment_repo.get_by_id(self._tenant.organization_id, payment_id)
        if not payment:
            raise PayMatchServiceError(
                status=404,
                code="payment_not_found",
                title="Payment record not found",
                detail="The referenced payment record does not exist.",
            )

        total_allocated = Decimal("0")
        for alloc in fee_allocations:
            fee_txn_id = alloc["fee_transaction_id"]
            amount = Decimal(str(alloc["allocated_amount"]))

            fee_txn = self._txn_repo.get_by_id(self._tenant.organization_id, fee_txn_id)
            if not fee_txn:
                raise PayMatchServiceError(
                    status=404,
                    code="fee_transaction_not_found",
                    title="Fee transaction not found",
                    detail=f"Fee transaction {fee_txn_id} does not exist.",
                )

            if amount > fee_txn.amount:
                raise PayMatchServiceError(
                    status=400,
                    code="allocation_exceeds_fee",
                    title="Allocation exceeds fee amount",
                    detail=f"Fee transaction amount: {fee_txn.amount}",
                )

            # Update payment fees
            payment.fees_amount += amount
            if payment.fees_currency is None:
                payment.fees_currency = fee_txn.currency
            total_allocated += amount

        self._payment_repo.update(payment)

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_fees_allocated",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=payment_id,
                new_values={
                    "total_fees_allocated": str(total_allocated),
                    "payment_fees_amount": str(payment.fees_amount),
                },
                reason_code="fees_allocated",
            )
        )

        return {
            "payment_id": str(payment_id),
            "total_fees_allocated": str(total_allocated),
            "payment_fees_amount": str(payment.fees_amount),
        }

    def get_fee_report(
        self,
        start_date: datetime,
        end_date: datetime,
        financial_account_id: UUID | None = None,
    ) -> dict[str, Any]:
        """Generate fee reconciliation report for a period."""
        self._check_capability("report.read")

        fee_category = self._category_repo.get_by_name(self._tenant.organization_id, "bank_fees")
        if not fee_category:
            return {
                "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
                "total_fees": "0",
                "fee_count": 0,
                "by_category": {},
                "by_account": {},
            }

        stmt = select(BankTransaction).where(
            BankTransaction.organization_id == self._tenant.organization_id,
            BankTransaction.is_deleted.is_(False),
            BankTransaction.category_id == fee_category.id,
            BankTransaction.transaction_date >= start_date,
            BankTransaction.transaction_date <= end_date,
        )

        if financial_account_id:
            stmt = stmt.join(BankStatement).where(
                BankStatement.financial_account_id == financial_account_id
            )

        fee_transactions = self._session.scalars(stmt).all()

        by_category = {}
        by_account = {}

        for txn in fee_transactions:
            # By category (all same for now)
            cat_key = "bank_fees"
            by_category[cat_key] = by_category.get(cat_key, Decimal("0")) + txn.amount

            # By account
            stmt_obj = self._session.get(BankStatement, txn.bank_statement_id)
            if stmt_obj:
                acc = self._session.get(FinancialAccount, stmt_obj.financial_account_id)
                if acc:
                    acc_key = str(acc.id)
                    by_account[acc_key] = by_account.get(acc_key, Decimal("0")) + txn.amount

        return {
            "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "total_fees": str(sum(t.amount for t in fee_transactions)),
            "fee_count": len(fee_transactions),
            "by_category": {k: str(v) for k, v in by_category.items()},
            "by_account": {k: str(v) for k, v in by_account.items()},
        }


class TransactionInvestigationService:
    """Service for unidentified and unallocated transaction investigation.

    P11-031 — Unidentified & Unallocated Transaction Investigation

    Handles:
    - Unidentified transaction workspace
    - Transaction search and filtering
    - Manual matching and allocation
    - Exception case management
    """

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._txn_repo = BankTransactionRepository(session)
        self._payment_repo = PaymentRecordRepository(session)
        self._obligation_repo = PaymentObligationRepository(session)
        self._recon_repo = ReconciliationRepository(session)
        self._category_repo = TransactionCategoryRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)
        self._config = get_paymatch_config()

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def get_unidentified_transactions(
        self,
        financial_account_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[BankTransaction], int]:
        """Get transactions that are not categorized or reconciled."""
        self._check_capability("discrepancy.investigate")

        stmt = select(BankTransaction).where(
            BankTransaction.organization_id == self._tenant.organization_id,
            BankTransaction.is_deleted.is_(False),
            BankTransaction.category_id.is_(None),
            BankTransaction.is_reconciled.is_(False),
        )

        if financial_account_id:
            stmt = stmt.join(BankStatement).where(
                BankStatement.financial_account_id == financial_account_id
            )

        if start_date:
            stmt = stmt.where(BankTransaction.transaction_date >= start_date)
        if end_date:
            stmt = stmt.where(BankTransaction.transaction_date <= end_date)
        if min_amount:
            stmt = stmt.where(BankTransaction.amount >= min_amount)
        if max_amount:
            stmt = stmt.where(BankTransaction.amount <= max_amount)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(BankTransaction.transaction_date))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def search_transactions(
        self,
        query: str,
        financial_account_id: UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        amount_min: Decimal | None = None,
        amount_max: Decimal | None = None,
        direction: BankTransactionDirection | None = None,
        is_reconciled: bool | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[BankTransaction], int]:
        """Full-text search across transaction fields."""
        self._check_capability("discrepancy.investigate")

        # Use PostgreSQL full-text search or ILIKE fallback
        search_term = f"%{query.lower()}%"

        stmt = select(BankTransaction).where(
            BankTransaction.organization_id == self._tenant.organization_id,
            BankTransaction.is_deleted.is_(False),
            or_(
                BankTransaction.description.ilike(search_term),
                BankTransaction.reference.ilike(search_term),
                BankTransaction.counterparty_name.ilike(search_term),
                BankTransaction.counterparty_account.ilike(search_term),
            ),
        )

        if financial_account_id:
            stmt = stmt.join(BankStatement).where(
                BankStatement.financial_account_id == financial_account_id
            )

        if date_from:
            stmt = stmt.where(BankTransaction.transaction_date >= date_from)
        if date_to:
            stmt = stmt.where(BankTransaction.transaction_date <= date_to)
        if amount_min:
            stmt = stmt.where(BankTransaction.amount >= amount_min)
        if amount_max:
            stmt = stmt.where(BankTransaction.amount <= amount_max)
        if direction:
            stmt = stmt.where(BankTransaction.direction == direction.value)
        if is_reconciled is not None:
            stmt = stmt.where(BankTransaction.is_reconciled == is_reconciled)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(BankTransaction.transaction_date))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def get_transaction_details(self, transaction_id: UUID) -> BankTransaction | None:
        """Get full transaction details with related entities."""
        self._check_capability("discrepancy.investigate")

        txn = self._txn_repo.get_by_id(self._tenant.organization_id, transaction_id)
        if not txn:
            return None

        return txn

    def suggest_matches(
        self,
        transaction_id: UUID,
        max_suggestions: int = 10,
    ) -> list[dict[str, Any]]:
        """Get suggested payment/obligation matches for an unidentified transaction."""
        self._check_capability("discrepancy.investigate")

        txn = self._txn_repo.get_by_id(self._tenant.organization_id, transaction_id)
        if not txn:
            raise PayMatchServiceError(
                status=404,
                code="transaction_not_found",
                title="Transaction not found",
                detail="The referenced transaction does not exist.",
            )

        from invoicetruth.paymatch.matching import MatchingEngine

        engine = MatchingEngine(self._session, self._tenant.organization_id, self._config)
        result = engine.match_transaction(txn)

        suggestions = []
        for candidate in result.candidates[:max_suggestions]:
            if candidate.entity_type == "payment_record":
                payment = self._payment_repo.get_by_id(
                    self._tenant.organization_id, candidate.entity_id
                )
                if payment:
                    suggestions.append(
                        {
                            "type": "payment",
                            "id": str(candidate.entity_id),
                            "reference": payment.payment_number,
                            "amount": str(payment.amount),
                            "currency": payment.currency,
                            "date": payment.payment_date.isoformat()
                            if payment.payment_date
                            else None,
                            "counterparty": payment.payee_entity_id,  # Would resolve to name
                            "confidence": str(candidate.confidence),
                            "match_type": candidate.match_type.value,
                            "explanation": candidate.explanation,
                        }
                    )
            elif candidate.entity_type == "payment_obligation":
                obligation = self._obligation_repo.get_by_id(
                    self._tenant.organization_id, candidate.entity_id
                )
                if obligation:
                    suggestions.append(
                        {
                            "type": "obligation",
                            "id": str(candidate.entity_id),
                            "reference": obligation.obligation_number,
                            "amount": str(obligation.outstanding_amount),
                            "currency": obligation.currency,
                            "due_date": obligation.due_date.isoformat()
                            if obligation.due_date
                            else None,
                            "counterparty": obligation.counterparty_entity_id,
                            "confidence": str(candidate.confidence),
                            "match_type": candidate.match_type.value,
                            "explanation": candidate.explanation,
                        }
                    )

        return suggestions

    def manual_match_transaction(
        self,
        transaction_id: UUID,
        target_type: str,  # "payment_record" or "payment_obligation"
        target_id: UUID,
        user_id: UUID,
        notes: str | None = None,
    ) -> EvidenceMapping:
        """Manually match a transaction to a payment or obligation."""
        self._check_capability("discrepancy.resolve")

        txn = self._txn_repo.get_by_id(self._tenant.organization_id, transaction_id)
        if not txn:
            raise PayMatchServiceError(
                status=404,
                code="transaction_not_found",
                title="Transaction not found",
                detail="The referenced transaction does not exist.",
            )

        # Validate target exists
        if target_type == "payment_record":
            target = self._payment_repo.get_by_id(self._tenant.organization_id, target_id)
            if not target:
                raise PayMatchServiceError(
                    status=404,
                    code="payment_not_found",
                    title="Payment not found",
                    detail="The referenced payment record does not exist.",
                )
            target_entity_type = EvidenceTargetType.PAYMENT_RECORD
        elif target_type == "payment_obligation":
            target = self._obligation_repo.get_by_id(self._tenant.organization_id, target_id)
            if not target:
                raise PayMatchServiceError(
                    status=404,
                    code="obligation_not_found",
                    title="Obligation not found",
                    detail="The referenced obligation does not exist.",
                )
            target_entity_type = EvidenceTargetType.PAYMENT_OBLIGATION
        else:
            raise PayMatchServiceError(
                status=400,
                code="invalid_target_type",
                title="Invalid target type",
                detail="Target type must be 'payment_record' or 'payment_obligation'.",
            )

        # Create evidence mapping
        from invoicetruth.paymatch.domain.models import EvidenceMapping
        from invoicetruth.paymatch.schemas import EvidenceMappingMethod

        mapping = EvidenceMapping(
            organization_id=self._tenant.organization_id,
            payment_evidence_id=None,  # No specific evidence for manual match
            target_entity_type=target_entity_type.value,
            target_entity_id=target_id,
            mapped_fields={"manual_match": True},
            mapping_method=EvidenceMappingMethod.MANUAL.value,
            confidence=Decimal("1.0"),
            reviewer_user_id=user_id,
            reviewer_confirmed=True,
            reviewer_notes=notes,
            reviewed_at=datetime.now(UTC),
        )

        created = self._evidence_repo.create_mapping(mapping)

        # Update transaction
        txn.is_reconciled = True
        txn.matched_payment_record_id = target_id if target_type == "payment_record" else None
        txn.matched_obligation_id = target_id if target_type == "payment_obligation" else None
        txn.match_confidence = Decimal("1.0")
        txn.match_method = "manual"

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="manual_transaction_match",
                actor_user_id=user_id,
                organization_id=self._tenant.organization_id,
                entity_type="bank_transaction",
                entity_id=transaction_id,
                new_values={
                    "target_type": target_type,
                    "target_id": str(target_id),
                    "notes": notes,
                },
                reason_code="manual_match",
            )
        )

        return created

    def get_investigation_summary(
        self,
        financial_account_id: UUID | None = None,
        days: int = 30,
    ) -> dict[str, Any]:
        """Get summary of investigation workload."""
        self._check_capability("discrepancy.investigate")

        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days)

        # Total unidentified
        total_unidentified = (
            self._session.scalar(
                select(func.count(BankTransaction.id)).where(
                    BankTransaction.organization_id == self._tenant.organization_id,
                    BankTransaction.is_deleted.is_(False),
                    BankTransaction.category_id.is_(None),
                    BankTransaction.is_reconciled.is_(False),
                    BankTransaction.transaction_date >= start_date,
                )
            )
            or 0
        )

        # High value unidentified
        high_value = (
            self._session.scalar(
                select(func.count(BankTransaction.id)).where(
                    BankTransaction.organization_id == self._tenant.organization_id,
                    BankTransaction.is_deleted.is_(False),
                    BankTransaction.category_id.is_(None),
                    BankTransaction.is_reconciled.is_(False),
                    BankTransaction.amount >= Decimal("10000"),
                    BankTransaction.transaction_date >= start_date,
                )
            )
            or 0
        )

        # Old unidentified (older than retention)
        retention_cutoff = end_date - timedelta(days=self._config.unidentified_retention_days)
        old_unidentified = (
            self._session.scalar(
                select(func.count(BankTransaction.id)).where(
                    BankTransaction.organization_id == self._tenant.organization_id,
                    BankTransaction.is_deleted.is_(False),
                    BankTransaction.category_id.is_(None),
                    BankTransaction.is_reconciled.is_(False),
                    BankTransaction.transaction_date < retention_cutoff,
                )
            )
            or 0
        )

        # Exceptions
        open_exceptions = (
            self._session.scalar(
                select(func.count(ReconciliationException.id)).where(
                    ReconciliationException.organization_id == self._tenant.organization_id,
                    ReconciliationException.status.not_in(
                        ["resolved", "waived", "false_positive"]
                    ),
                )
            )
            or 0
        )

        return {
            "period_days": days,
            "total_unidentified": total_unidentified,
            "high_value_unidentified": high_value,
            "old_unidentified": old_unidentified,
            "open_exceptions": open_exceptions,
            "retention_cutoff": retention_cutoff.isoformat(),
        }

    def bulk_categorize(
        self,
        transaction_ids: list[UUID],
        category_id: UUID,
        user_id: UUID,
    ) -> dict[str, Any]:
        """Bulk categorize multiple transactions."""
        self._check_capability("financial.adjust")

        category = self._category_repo.get_by_id(self._tenant.organization_id, category_id)
        if not category:
            raise PayMatchServiceError(
                status=404,
                code="category_not_found",
                title="Category not found",
                detail="The referenced category does not exist.",
            )

        updated = 0
        for txn_id in transaction_ids:
            txn = self._txn_repo.get_by_id(self._tenant.organization_id, txn_id)
            if txn and txn.category_id is None:
                txn.category_id = category_id
                txn.categorized_at = datetime.now(UTC)
                txn.categorized_by = "manual_bulk"
                updated += 1

        self._session.flush()

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="bulk_categorization",
                actor_user_id=user_id,
                organization_id=self._tenant.organization_id,
                entity_type="bank_transaction",
                entity_id=None,
                new_values={
                    "category_id": str(category_id),
                    "category_name": category.name,
                    "count": updated,
                },
                reason_code="bulk_categorize",
            )
        )

        return {"updated": updated, "category_id": str(category_id)}


# Enhanced SettlementService methods (P11-028 additions)
class SettlementVerificationService:
    """Extended settlement verification service.

    P11-028 — Settlement Verification & Payment Completion

    Additional methods for:
    - Multi-step settlement verification
    - Settlement evidence requirements
    - Settlement dispute handling
    """

    def __init__(self, session: Session, tenant_context: TenantContext) -> None:
        self._session = session
        self._tenant = tenant_context
        self._repo = SettlementRepository(session)
        self._payment_repo = PaymentRecordRepository(session)
        self._txn_repo = BankTransactionRepository(session)
        self._evidence_repo = PaymentEvidenceRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = PaymentAuditRepository(session)
        self._config = get_paymatch_config()

    def _check_capability(self, capability: str) -> None:
        if not self._auth.has_capability(
            user_id=self._tenant.user_id,
            organization_id=self._tenant.organization_id,
            capability=capability,
        ):
            raise PayMatchServiceError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail=f"Required capability: {capability}",
            )

    def verify_settlement_with_evidence(
        self,
        payment_id: UUID,
        bank_transaction_id: UUID,
        evidence_ids: list[UUID],
        notes: str | None = None,
    ) -> SettlementRecord:
        """Verify settlement with multiple evidence documents."""
        self._check_capability("reconciliation.decide")

        payment = self._payment_repo.get_by_id(self._tenant.organization_id, payment_id)
        if not payment:
            raise PayMatchServiceError(
                status=404,
                code="payment_not_found",
                title="Payment record not found",
                detail="The referenced payment record does not exist.",
            )

        txn = self._txn_repo.get_by_id(self._tenant.organization_id, bank_transaction_id)
        if not txn:
            raise PayMatchServiceError(
                status=404,
                code="transaction_not_found",
                title="Bank transaction not found",
                detail="The referenced bank transaction does not exist.",
            )

        # Validate all evidence
        for evidence_id in evidence_ids:
            evidence = self._evidence_repo.get_evidence(self._tenant.organization_id, evidence_id)
            if not evidence:
                raise PayMatchServiceError(
                    status=404,
                    code="evidence_not_found",
                    title="Evidence not found",
                    detail=f"Evidence {evidence_id} does not exist.",
                )

        # Check if settlement evidence is required
        if self._config.require_settlement_evidence and not evidence_ids:
            raise PayMatchServiceError(
                status=400,
                code="evidence_required",
                title="Settlement evidence required",
                detail="At least one evidence document is required for settlement verification.",
            )

        # Calculate settled amount (use transaction amount or payment amount, whichever is smaller)
        settled_amount = min(txn.amount, payment.amount - payment.settled_amount)

        settlement = SettlementRecord(
            organization_id=self._tenant.organization_id,
            payment_record_id=payment_id,
            bank_transaction_id=bank_transaction_id,
            evidence_id=evidence_ids[0] if evidence_ids else None,  # Primary evidence
            settled_amount=settled_amount,
            settlement_date=datetime.now(UTC),
            settlement_status=SettlementStatus.VERIFIED.value,
            verified_by_user_id=self._tenant.user_id,
            verified_at=datetime.now(UTC),
            verification_notes=notes,
        )

        created = self._repo.create_settlement(settlement)

        # Link additional evidence via mappings
        for evidence_id in evidence_ids[1:]:
            mapping = EvidenceMapping(
                organization_id=self._tenant.organization_id,
                payment_evidence_id=evidence_id,
                target_entity_type=EvidenceTargetType.PAYMENT_RECORD.value,
                target_entity_id=payment_id,
                mapped_fields={"settlement_verification": True, "settlement_id": str(created.id)},
                mapping_method=EvidenceMappingMethod.MANUAL.value,
                confidence=Decimal("1.0"),
                reviewer_user_id=self._tenant.user_id,
                reviewer_confirmed=True,
                reviewed_at=datetime.now(UTC),
            )
            self._evidence_repo.create_mapping(mapping)

        # Update payment
        payment.settled_amount += settled_amount
        payment.settlement_date = settlement.settlement_date
        payment.settlement_evidence_id = settlement.evidence_id

        if payment.settled_amount >= payment.amount:
            payment.status = PaymentRecordStatus.SETTLED.value
        elif payment.settled_amount > 0:
            payment.status = PaymentRecordStatus.PARTIALLY_SETTLED.value

        self._payment_repo.update(payment)

        # Update transaction
        txn.is_reconciled = True
        txn.matched_payment_record_id = payment_id
        txn.match_confidence = Decimal("1.0")
        txn.match_method = "verified"

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="payment_settled_verified",
                actor_user_id=self._tenant.user_id,
                organization_id=self._tenant.organization_id,
                entity_type="payment_record",
                entity_id=payment_id,
                new_values={
                    "settled_amount": str(settled_amount),
                    "total_settled": str(payment.settled_amount),
                    "evidence_count": len(evidence_ids),
                },
                reason_code="payment_settled_verified",
            )
        )

        return created

    def get_settlement_status(self, payment_id: UUID) -> dict[str, Any]:
        """Get detailed settlement status for a payment."""
        self._check_capability("financial.read")

        payment = self._payment_repo.get_by_id(self._tenant.organization_id, payment_id)
        if not payment:
            raise PayMatchServiceError(
                status=404,
                code="payment_not_found",
                title="Payment record not found",
                detail="The referenced payment record does not exist.",
            )

        settlements = self._repo.list_settlements(
            self._tenant.organization_id, payment_record_id=payment_id
        )

        return {
            "payment_id": str(payment_id),
            "payment_amount": str(payment.amount),
            "settled_amount": str(payment.settled_amount),
            "remaining_amount": str(payment.amount - payment.settled_amount),
            "settlement_percentage": float(payment.settled_amount / payment.amount * 100)
            if payment.amount > 0
            else 0,
            "status": payment.status,
            "settlements": [
                {
                    "id": str(s.id),
                    "amount": str(s.settled_amount),
                    "date": s.settlement_date.isoformat() if s.settlement_date else None,
                    "status": s.settlement_status,
                    "evidence_id": str(s.evidence_id) if s.evidence_id else None,
                    "verified_by": str(s.verified_by_user_id) if s.verified_by_user_id else None,
                }
                for s in settlements
            ],
        }

    def dispute_settlement(
        self,
        settlement_id: UUID,
        reason: str,
        user_id: UUID,
    ) -> SettlementRecord:
        """Dispute a previously verified settlement."""
        self._check_capability("discrepancy.investigate")

        settlement = self._repo.get_settlement(self._tenant.organization_id, settlement_id)
        if not settlement:
            raise PayMatchServiceError(
                status=404,
                code="settlement_not_found",
                title="Settlement not found",
                detail="The referenced settlement does not exist.",
            )

        if settlement.settlement_status == SettlementStatus.DISPUTED.value:
            raise PayMatchServiceError(
                status=409,
                code="already_disputed",
                title="Settlement already disputed",
                detail="This settlement is already in dispute.",
            )

        previous_status = settlement.settlement_status
        settlement.settlement_status = SettlementStatus.DISPUTED.value
        settlement.verification_notes = (
            settlement.verification_notes or ""
        ) + f"\n[DISPUTED] {reason}"

        self._repo._session.flush()

        self._audit.record_audit_event(
            PaymentAuditEvent(
                event_type="settlement_disputed",
                actor_user_id=user_id,
                organization_id=self._tenant.organization_id,
                entity_type="settlement_record",
                entity_id=settlement_id,
                previous_values={"settlement_status": previous_status},
                new_values={
                    "settlement_status": SettlementStatus.DISPUTED.value,
                    "dispute_reason": reason,
                },
                reason_code="settlement_disputed",
            )
        )

        return settlement
