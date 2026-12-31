"""PayMatch database repositories.

P11-004 through P11-012 — Repository layer for Financial Accounts, Payment Obligations,
Payment Records, Bank Statements, and Reconciliation.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, asc, desc, func, select
from sqlalchemy.orm import Session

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
    ReconciliationDecision,
    ReconciliationException,
    ReconciliationMatch,
    ReconciliationSession,
    RefundRecord,
    ReversalRecord,
    SettlementRecord,
    TransactionCategory,
)


class FinancialAccountRepository:
    """Repository for financial accounts."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, account: FinancialAccount) -> FinancialAccount:
        self._session.add(account)
        self._session.flush()
        return account

    def get_by_id(self, organization_id: UUID, account_id: UUID) -> FinancialAccount | None:
        record = self._session.get(FinancialAccount, account_id)
        if record and record.organization_id == organization_id and not record.is_deleted:
            return record
        return None

    def get_by_name(self, organization_id: UUID, name: str) -> FinancialAccount | None:
        return self._session.scalar(
            select(FinancialAccount).where(
                FinancialAccount.organization_id == organization_id,
                FinancialAccount.name == name,
                FinancialAccount.is_deleted.is_(False),
            )
        )

    def get_default_for_currency(
        self, organization_id: UUID, currency: str
    ) -> FinancialAccount | None:
        return self._session.scalar(
            select(FinancialAccount).where(
                FinancialAccount.organization_id == organization_id,
                FinancialAccount.currency == currency,
                FinancialAccount.is_default_for_currency.is_(True),
                FinancialAccount.is_deleted.is_(False),
            )
        )

    def list_accounts(
        self,
        organization_id: UUID,
        account_type: str | None = None,
        currency: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[FinancialAccount], int]:
        stmt = select(FinancialAccount).where(
            FinancialAccount.organization_id == organization_id,
            FinancialAccount.is_deleted.is_(False),
        )
        if account_type:
            stmt = stmt.where(FinancialAccount.account_type == account_type)
        if currency:
            stmt = stmt.where(FinancialAccount.currency == currency)
        if status:
            stmt = stmt.where(FinancialAccount.status == status)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(FinancialAccount.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def update(self, account: FinancialAccount) -> FinancialAccount:
        self._session.flush()
        return account

    def soft_delete(self, account: FinancialAccount) -> None:
        account.is_deleted = True
        account.deleted_at = datetime.now(account.created_at.tzinfo)
        self._session.flush()

    def add_balance_history(
        self, history: FinancialAccountBalanceHistory
    ) -> FinancialAccountBalanceHistory:
        self._session.add(history)
        self._session.flush()
        return history

    def get_balance_history(
        self,
        account_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[FinancialAccountBalanceHistory]:
        stmt = select(FinancialAccountBalanceHistory).where(
            FinancialAccountBalanceHistory.financial_account_id == account_id,
        )
        if start_date:
            stmt = stmt.where(FinancialAccountBalanceHistory.balance_date >= start_date)
        if end_date:
            stmt = stmt.where(FinancialAccountBalanceHistory.balance_date <= end_date)
        stmt = stmt.order_by(desc(FinancialAccountBalanceHistory.balance_date))
        return list(self._session.scalars(stmt))


class PaymentObligationRepository:
    """Repository for payment obligations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, obligation: PaymentObligation) -> PaymentObligation:
        self._session.add(obligation)
        self._session.flush()
        return obligation

    def get_by_id(self, organization_id: UUID, obligation_id: UUID) -> PaymentObligation | None:
        record = self._session.get(PaymentObligation, obligation_id)
        if record and record.organization_id == organization_id and not record.is_deleted:
            return record
        return None

    def get_by_number(
        self, organization_id: UUID, obligation_number_normalized: str
    ) -> PaymentObligation | None:
        return self._session.scalar(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.obligation_number_normalized == obligation_number_normalized,
                PaymentObligation.is_deleted.is_(False),
            )
        )

    def get_by_source(
        self, organization_id: UUID, source_entity_type: str, source_entity_id: UUID
    ) -> PaymentObligation | None:
        return self._session.scalar(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.source_entity_type == source_entity_type,
                PaymentObligation.source_entity_id == source_entity_id,
                PaymentObligation.is_deleted.is_(False),
            )
        )

    def list_obligations(
        self,
        organization_id: UUID,
        status: str | None = None,
        counterparty_entity_id: UUID | None = None,
        currency: str | None = None,
        overdue_only: bool = False,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[PaymentObligation], int]:
        stmt = select(PaymentObligation).where(
            PaymentObligation.organization_id == organization_id,
            PaymentObligation.is_deleted.is_(False),
        )
        if status:
            stmt = stmt.where(PaymentObligation.status == status)
        if counterparty_entity_id:
            stmt = stmt.where(PaymentObligation.counterparty_entity_id == counterparty_entity_id)
        if currency:
            stmt = stmt.where(PaymentObligation.currency == currency)
        if overdue_only:
            stmt = stmt.where(
                and_(
                    PaymentObligation.due_date.is_not(None),
                    PaymentObligation.due_date < datetime.now(),
                    PaymentObligation.status.in_(["open", "partially_paid"]),
                )
            )

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(PaymentObligation.due_date).nullslast())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def get_outstanding_obligations(
        self,
        organization_id: UUID,
        counterparty_entity_id: UUID | None = None,
        currency: str | None = None,
    ) -> list[PaymentObligation]:
        stmt = select(PaymentObligation).where(
            PaymentObligation.organization_id == organization_id,
            PaymentObligation.is_deleted.is_(False),
            PaymentObligation.status.in_(["open", "partially_paid"]),
            PaymentObligation.outstanding_amount > 0,
        )
        if counterparty_entity_id:
            stmt = stmt.where(PaymentObligation.counterparty_entity_id == counterparty_entity_id)
        if currency:
            stmt = stmt.where(PaymentObligation.currency == currency)
        stmt = stmt.order_by(asc(PaymentObligation.due_date).nullslast())
        return list(self._session.scalars(stmt))

    def update(self, obligation: PaymentObligation) -> PaymentObligation:
        self._session.flush()
        return obligation

    def soft_delete(self, obligation: PaymentObligation) -> None:
        obligation.is_deleted = True
        obligation.deleted_at = datetime.now(obligation.created_at.tzinfo)
        self._session.flush()

    def create_adjustment(
        self, adjustment: PaymentObligationAdjustment
    ) -> PaymentObligationAdjustment:
        self._session.add(adjustment)
        self._session.flush()
        return adjustment

    def get_adjustments(
        self,
        organization_id: UUID,
        obligation_id: UUID | None = None,
    ) -> list[PaymentObligationAdjustment]:
        stmt = select(PaymentObligationAdjustment).where(
            PaymentObligationAdjustment.organization_id == organization_id,
        )
        if obligation_id:
            stmt = stmt.where(PaymentObligationAdjustment.payment_obligation_id == obligation_id)
        stmt = stmt.order_by(desc(PaymentObligationAdjustment.effective_date))
        return list(self._session.scalars(stmt))


class PaymentRecordRepository:
    """Repository for payment records."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, record: PaymentRecord) -> PaymentRecord:
        self._session.add(record)
        self._session.flush()
        return record

    def get_by_id(self, organization_id: UUID, record_id: UUID) -> PaymentRecord | None:
        # Use session.get() which properly handles primary key lookups and identity map
        # This avoids UUID type processor issues by using the ORM's built-in PK lookup
        record = self._session.get(PaymentRecord, record_id)
        if record and record.organization_id == organization_id and not record.is_deleted:
            return record
        return None

    def get_by_number(
        self, organization_id: UUID, payment_number_normalized: str
    ) -> PaymentRecord | None:
        return self._session.scalar(
            select(PaymentRecord).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.payment_number_normalized == payment_number_normalized,
                PaymentRecord.is_deleted.is_(False),
            )
        )

    def get_by_external_reference(
        self,
        organization_id: UUID,
        external_reference_normalized: str,
    ) -> PaymentRecord | None:
        return self._session.scalar(
            select(PaymentRecord).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.external_reference_normalized == external_reference_normalized,
                PaymentRecord.is_deleted.is_(False),
            )
        )

    def list_records(
        self,
        organization_id: UUID,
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
        stmt = select(PaymentRecord).where(
            PaymentRecord.organization_id == organization_id,
            PaymentRecord.is_deleted.is_(False),
        )
        if status:
            stmt = stmt.where(PaymentRecord.status == status)
        if payment_method:
            stmt = stmt.where(PaymentRecord.payment_method == payment_method)
        if currency:
            stmt = stmt.where(PaymentRecord.currency == currency)
        if payer_entity_id:
            stmt = stmt.where(PaymentRecord.payer_entity_id == payer_entity_id)
        if payee_entity_id:
            stmt = stmt.where(PaymentRecord.payee_entity_id == payee_entity_id)
        if financial_account_id:
            stmt = stmt.where(PaymentRecord.financial_account_id == financial_account_id)
        if start_date:
            stmt = stmt.where(PaymentRecord.payment_date >= start_date)
        if end_date:
            stmt = stmt.where(PaymentRecord.payment_date <= end_date)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(PaymentRecord.payment_date))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def update(self, record: PaymentRecord) -> PaymentRecord:
        self._session.flush()
        return record

    def soft_delete(self, record: PaymentRecord) -> None:
        record.is_deleted = True
        record.deleted_at = datetime.now(record.created_at.tzinfo)
        self._session.flush()

    def create_allocation(self, allocation: PaymentAllocation) -> PaymentAllocation:
        self._session.add(allocation)
        self._session.flush()
        return allocation

    def get_allocations_for_payment(
        self, organization_id: UUID, payment_record_id: UUID
    ) -> list[PaymentAllocation]:
        return list(
            self._session.scalars(
                select(PaymentAllocation)
                .where(
                    PaymentAllocation.organization_id == organization_id,
                    PaymentAllocation.payment_record_id == payment_record_id,
                )
                .order_by(desc(PaymentAllocation.created_at))
            )
        )

    def get_allocations_for_obligation(
        self, organization_id: UUID, payment_obligation_id: UUID
    ) -> list[PaymentAllocation]:
        return list(
            self._session.scalars(
                select(PaymentAllocation)
                .where(
                    PaymentAllocation.organization_id == organization_id,
                    PaymentAllocation.payment_obligation_id == payment_obligation_id,
                )
                .order_by(desc(PaymentAllocation.created_at))
            )
        )

    def get_allocation(
        self, organization_id: UUID, allocation_id: UUID
    ) -> PaymentAllocation | None:
        return self._session.scalar(
            select(PaymentAllocation).where(
                PaymentAllocation.id == allocation_id,
                PaymentAllocation.organization_id == organization_id,
                PaymentAllocation.is_deleted.is_(False),
            )
        )

    def create_allocation_history(
        self, history: PaymentAllocationHistory
    ) -> PaymentAllocationHistory:
        self._session.add(history)
        self._session.flush()
        return history


class BankStatementRepository:
    """Repository for bank statements."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, statement: BankStatement) -> BankStatement:
        self._session.add(statement)
        self._session.flush()
        return statement

    def get_by_id(self, organization_id: UUID, statement_id: UUID) -> BankStatement | None:
        record = self._session.get(BankStatement, statement_id)
        if record and record.organization_id == organization_id and not record.is_deleted:
            return record
        return None

    def list_statements(
        self,
        organization_id: UUID,
        financial_account_id: UUID | None = None,
        import_status: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[BankStatement], int]:
        stmt = select(BankStatement).where(
            BankStatement.organization_id == organization_id,
            BankStatement.is_deleted.is_(False),
        )
        if financial_account_id:
            stmt = stmt.where(BankStatement.financial_account_id == financial_account_id)
        if import_status:
            stmt = stmt.where(BankStatement.import_status == import_status)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(BankStatement.statement_period_end))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def update(self, statement: BankStatement) -> BankStatement:
        self._session.flush()
        return statement

    def soft_delete(self, statement: BankStatement) -> None:
        statement.is_deleted = True
        statement.deleted_at = datetime.now(statement.created_at.tzinfo)
        self._session.flush()

    def create_import(self, import_record: BankStatementImport) -> BankStatementImport:
        self._session.add(import_record)
        self._session.flush()
        return import_record

    def get_import(self, organization_id: UUID, import_id: UUID) -> BankStatementImport | None:
        return self._session.scalar(
            select(BankStatementImport)
            .join(BankStatement, BankStatement.id == BankStatementImport.bank_statement_id)
            .where(
                BankStatementImport.id == import_id,
                BankStatement.organization_id == organization_id,
            )
        )

    def next_import_attempt(self, organization_id: UUID, bank_statement_id: UUID) -> int:
        latest = self._session.scalar(
            select(func.max(BankStatementImport.import_attempt))
            .join(BankStatement, BankStatement.id == BankStatementImport.bank_statement_id)
            .where(
                BankStatement.organization_id == organization_id,
                BankStatementImport.bank_statement_id == bank_statement_id,
            )
        )
        return (latest or 0) + 1

    def list_imports(
        self,
        organization_id: UUID,
        bank_statement_id: UUID | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[BankStatementImport], int]:
        stmt = (
            select(BankStatementImport)
            .join(BankStatement, BankStatement.id == BankStatementImport.bank_statement_id)
            .where(BankStatement.organization_id == organization_id)
        )
        if bank_statement_id:
            stmt = stmt.where(BankStatementImport.bank_statement_id == bank_statement_id)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(BankStatementImport.started_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total


class BankTransactionRepository:
    """Repository for bank transactions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, transaction: BankTransaction) -> BankTransaction:
        self._session.add(transaction)
        self._session.flush()
        return transaction

    def bulk_create(self, transactions: list[BankTransaction]) -> list[BankTransaction]:
        self._session.add_all(transactions)
        self._session.flush()
        return transactions

    def get_by_id(self, organization_id: UUID, transaction_id: UUID) -> BankTransaction | None:
        record = self._session.get(BankTransaction, transaction_id)
        if record and record.organization_id == organization_id and not record.is_deleted:
            return record
        return None

    def get_by_normalized_id(
        self, organization_id: UUID, transaction_id_normalized: str
    ) -> BankTransaction | None:
        return self._session.scalar(
            select(BankTransaction).where(
                BankTransaction.organization_id == organization_id,
                BankTransaction.transaction_id_normalized == transaction_id_normalized,
                BankTransaction.is_deleted.is_(False),
            )
        )

    def list_transactions(
        self,
        organization_id: UUID,
        bank_statement_id: UUID | None = None,
        is_reconciled: bool | None = None,
        category_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[BankTransaction], int]:
        stmt = select(BankTransaction).where(
            BankTransaction.organization_id == organization_id,
            BankTransaction.is_deleted.is_(False),
        )
        if bank_statement_id:
            stmt = stmt.where(BankTransaction.bank_statement_id == bank_statement_id)
        if is_reconciled is not None:
            stmt = stmt.where(BankTransaction.is_reconciled == is_reconciled)
        if category_id:
            stmt = stmt.where(BankTransaction.category_id == category_id)
        if start_date:
            stmt = stmt.where(BankTransaction.transaction_date >= start_date)
        if end_date:
            stmt = stmt.where(BankTransaction.transaction_date <= end_date)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(BankTransaction.transaction_date))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def get_unreconciled(
        self,
        organization_id: UUID,
        financial_account_id: UUID | None = None,
        limit: int = 1000,
    ) -> list[BankTransaction]:
        stmt = select(BankTransaction).where(
            BankTransaction.organization_id == organization_id,
            BankTransaction.is_deleted.is_(False),
            BankTransaction.is_reconciled.is_(False),
        )
        if financial_account_id:
            stmt = stmt.join(BankStatement).where(
                BankStatement.financial_account_id == financial_account_id
            )
        stmt = stmt.order_by(asc(BankTransaction.transaction_date)).limit(limit)
        return list(self._session.scalars(stmt))

    def update(self, transaction: BankTransaction) -> BankTransaction:
        self._session.flush()
        return transaction

    def soft_delete(self, transaction: BankTransaction) -> None:
        transaction.is_deleted = True
        transaction.deleted_at = datetime.now(transaction.created_at.tzinfo)
        self._session.flush()


class TransactionCategoryRepository:
    """Repository for transaction categories."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, category: TransactionCategory) -> TransactionCategory:
        self._session.add(category)
        self._session.flush()
        return category

    def get_by_id(self, organization_id: UUID, category_id: UUID) -> TransactionCategory | None:
        record = self._session.get(TransactionCategory, category_id)
        if record and record.organization_id == organization_id and record.is_active:
            return record
        return None

    def get_by_name(
        self, organization_id: UUID, name_normalized: str
    ) -> TransactionCategory | None:
        return self._session.scalar(
            select(TransactionCategory).where(
                TransactionCategory.organization_id == organization_id,
                TransactionCategory.name_normalized == name_normalized,
            )
        )

    def list_categories(
        self,
        organization_id: UUID,
        category_type: str | None = None,
        is_active: bool | None = True,
        parent_category_id: UUID | None = None,
        include_system: bool = True,
    ) -> list[TransactionCategory]:
        stmt = select(TransactionCategory).where(
            TransactionCategory.organization_id == organization_id,
        )
        if not include_system:
            stmt = stmt.where(TransactionCategory.is_system.is_(False))
        if category_type:
            stmt = stmt.where(TransactionCategory.category_type == category_type)
        if is_active is not None:
            stmt = stmt.where(TransactionCategory.is_active == is_active)
        if parent_category_id is not None:
            stmt = stmt.where(TransactionCategory.parent_category_id == parent_category_id)

        stmt = stmt.order_by(TransactionCategory.priority.desc(), TransactionCategory.name)
        return list(self._session.scalars(stmt))

    def get_default_categories(self, organization_id: UUID) -> list[TransactionCategory]:
        """Get built-in system categories."""
        return list(
            self._session.scalars(
                select(TransactionCategory)
                .where(
                    TransactionCategory.organization_id == organization_id,
                    TransactionCategory.is_system.is_(True),
                    TransactionCategory.is_active.is_(True),
                )
                .order_by(TransactionCategory.priority.desc())
            )
        )

    def update(self, category: TransactionCategory) -> TransactionCategory:
        self._session.flush()
        return category

    def soft_delete(self, category: TransactionCategory) -> None:
        if category.is_system:
            raise ValueError("Cannot delete system category")
        category.is_active = False
        self._session.flush()


class CategorizationRuleRepository:
    """Repository for categorization rules."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, rule: CategorizationRule) -> CategorizationRule:
        self._session.add(rule)
        self._session.flush()
        return rule

    def get_by_id(self, organization_id: UUID, rule_id: UUID) -> CategorizationRule | None:
        record = self._session.get(CategorizationRule, rule_id)
        if record and record.organization_id == organization_id:
            return record
        return None

    def list_rules(
        self,
        organization_id: UUID,
        category_id: UUID | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[CategorizationRule], int]:
        stmt = select(CategorizationRule).where(
            CategorizationRule.organization_id == organization_id,
        )
        if category_id:
            stmt = stmt.where(CategorizationRule.category_id == category_id)
        if is_active is not None:
            stmt = stmt.where(CategorizationRule.is_active == is_active)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(CategorizationRule.priority), asc(CategorizationRule.rule_name))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def get_active_rules(
        self, organization_id: UUID, category_id: UUID | None = None
    ) -> list[CategorizationRule]:
        stmt = select(CategorizationRule).where(
            CategorizationRule.organization_id == organization_id,
            CategorizationRule.is_active.is_(True),
        )
        if category_id:
            stmt = stmt.where(CategorizationRule.category_id == category_id)
        stmt = stmt.order_by(desc(CategorizationRule.priority), asc(CategorizationRule.rule_name))
        return list(self._session.scalars(stmt))

    def update(self, rule: CategorizationRule) -> CategorizationRule:
        self._session.flush()
        return rule

    def delete(self, rule: CategorizationRule) -> None:
        self._session.delete(rule)
        self._session.flush()


class ReconciliationRepository:
    """Repository for reconciliation sessions, matches, and exceptions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create_session(self, session: ReconciliationSession) -> ReconciliationSession:
        self._session.add(session)
        self._session.flush()
        return session

    def get_session(self, organization_id: UUID, session_id: UUID) -> ReconciliationSession | None:
        return self._session.scalar(
            select(ReconciliationSession).where(
                ReconciliationSession.id == session_id,
                ReconciliationSession.organization_id == organization_id,
            )
        )

    def list_sessions(
        self,
        organization_id: UUID,
        financial_account_id: UUID | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[ReconciliationSession], int]:
        stmt = select(ReconciliationSession).where(
            ReconciliationSession.organization_id == organization_id,
        )
        if financial_account_id:
            stmt = stmt.where(ReconciliationSession.financial_account_id == financial_account_id)
        if status:
            stmt = stmt.where(ReconciliationSession.status == status)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(ReconciliationSession.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def update_session(self, session: ReconciliationSession) -> ReconciliationSession:
        self._session.flush()
        return session

    def create_match(self, match: ReconciliationMatch) -> ReconciliationMatch:
        self._session.add(match)
        self._session.flush()
        return match

    def get_match(self, organization_id: UUID, match_id: UUID) -> ReconciliationMatch | None:
        return self._session.scalar(
            select(ReconciliationMatch).where(
                ReconciliationMatch.id == match_id,
                ReconciliationMatch.organization_id == organization_id,
            )
        )

    def list_matches(
        self,
        organization_id: UUID,
        session_id: UUID | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[ReconciliationMatch], int]:
        stmt = select(ReconciliationMatch).where(
            ReconciliationMatch.organization_id == organization_id,
        )
        if session_id:
            stmt = stmt.where(ReconciliationMatch.reconciliation_session_id == session_id)
        if status:
            stmt = stmt.where(ReconciliationMatch.status == status)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(ReconciliationMatch.confidence))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def update_match(self, match: ReconciliationMatch) -> ReconciliationMatch:
        self._session.flush()
        return match

    def create_exception(self, exception: ReconciliationException) -> ReconciliationException:
        self._session.add(exception)
        self._session.flush()
        return exception

    def list_exceptions(
        self,
        organization_id: UUID,
        session_id: UUID | None = None,
        resolved: bool | None = None,
    ) -> list[ReconciliationException]:
        stmt = select(ReconciliationException).where(
            ReconciliationException.organization_id == organization_id,
        )
        if session_id:
            stmt = stmt.where(ReconciliationException.reconciliation_session_id == session_id)
        if resolved is not None:
            stmt = stmt.where(ReconciliationException.resolved == resolved)
        stmt = stmt.order_by(desc(ReconciliationException.created_at))
        return list(self._session.scalars(stmt))

    def create_decision(self, decision: ReconciliationDecision) -> ReconciliationDecision:
        self._session.add(decision)
        self._session.flush()
        return decision


class SettlementRepository:
    """Repository for settlement, refund, reversal, and chargeback records."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create_settlement(self, settlement: SettlementRecord) -> SettlementRecord:
        self._session.add(settlement)
        self._session.flush()
        return settlement

    def get_settlement(self, organization_id: UUID, settlement_id: UUID) -> SettlementRecord | None:
        return self._session.scalar(
            select(SettlementRecord).where(
                SettlementRecord.id == settlement_id,
                SettlementRecord.organization_id == organization_id,
            )
        )

    def list_settlements(
        self,
        organization_id: UUID,
        payment_record_id: UUID | None = None,
        status: str | None = None,
    ) -> list[SettlementRecord]:
        stmt = select(SettlementRecord).where(
            SettlementRecord.organization_id == organization_id,
        )
        if payment_record_id:
            stmt = stmt.where(SettlementRecord.payment_record_id == payment_record_id)
        if status:
            stmt = stmt.where(SettlementRecord.settlement_status == status)
        stmt = stmt.order_by(desc(SettlementRecord.settlement_date))
        return list(self._session.scalars(stmt))

    def create_refund(self, refund: RefundRecord) -> RefundRecord:
        self._session.add(refund)
        self._session.flush()
        return refund

    def get_refund(self, organization_id: UUID, refund_id: UUID) -> RefundRecord | None:
        return self._session.scalar(
            select(RefundRecord).where(
                RefundRecord.id == refund_id,
                RefundRecord.organization_id == organization_id,
                RefundRecord.is_deleted.is_(False),
            )
        )

    def list_refunds(
        self,
        organization_id: UUID,
        original_payment_record_id: UUID | None = None,
        status: str | None = None,
    ) -> list[RefundRecord]:
        stmt = select(RefundRecord).where(
            RefundRecord.organization_id == organization_id,
            RefundRecord.is_deleted.is_(False),
        )
        if original_payment_record_id:
            stmt = stmt.where(RefundRecord.original_payment_record_id == original_payment_record_id)
        if status:
            stmt = stmt.where(RefundRecord.status == status)
        stmt = stmt.order_by(desc(RefundRecord.created_at))
        return list(self._session.scalars(stmt))

    def create_reversal(self, reversal: ReversalRecord) -> ReversalRecord:
        self._session.add(reversal)
        self._session.flush()
        return reversal

    def get_reversal(self, organization_id: UUID, reversal_id: UUID) -> ReversalRecord | None:
        return self._session.scalar(
            select(ReversalRecord).where(
                ReversalRecord.id == reversal_id,
                ReversalRecord.organization_id == organization_id,
                ReversalRecord.is_deleted.is_(False),
            )
        )

    def list_reversals(
        self,
        organization_id: UUID,
        original_payment_record_id: UUID | None = None,
        status: str | None = None,
    ) -> list[ReversalRecord]:
        stmt = select(ReversalRecord).where(
            ReversalRecord.organization_id == organization_id,
            ReversalRecord.is_deleted.is_(False),
        )
        if original_payment_record_id:
            stmt = stmt.where(
                ReversalRecord.original_payment_record_id == original_payment_record_id
            )
        if status:
            stmt = stmt.where(ReversalRecord.status == status)
        stmt = stmt.order_by(desc(ReversalRecord.created_at))
        return list(self._session.scalars(stmt))

    def create_chargeback(self, chargeback: ChargebackRecord) -> ChargebackRecord:
        self._session.add(chargeback)
        self._session.flush()
        return chargeback

    def get_chargeback(self, organization_id: UUID, chargeback_id: UUID) -> ChargebackRecord | None:
        return self._session.scalar(
            select(ChargebackRecord).where(
                ChargebackRecord.id == chargeback_id,
                ChargebackRecord.organization_id == organization_id,
                ChargebackRecord.is_deleted.is_(False),
            )
        )

    def list_chargebacks(
        self,
        organization_id: UUID,
        original_payment_record_id: UUID | None = None,
        status: str | None = None,
    ) -> list[ChargebackRecord]:
        stmt = select(ChargebackRecord).where(
            ChargebackRecord.organization_id == organization_id,
            ChargebackRecord.is_deleted.is_(False),
        )
        if original_payment_record_id:
            stmt = stmt.where(
                ChargebackRecord.original_payment_record_id == original_payment_record_id
            )
        if status:
            stmt = stmt.where(ChargebackRecord.status == status)
        stmt = stmt.order_by(desc(ChargebackRecord.chargeback_date))
        return list(self._session.scalars(stmt))


class PaymentEvidenceRepository:
    """Repository for payment evidence and mappings."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create_evidence(self, evidence: PaymentEvidence) -> PaymentEvidence:
        self._session.add(evidence)
        self._session.flush()
        return evidence

    def get_evidence(self, organization_id: UUID, evidence_id: UUID) -> PaymentEvidence | None:
        return self._session.scalar(
            select(PaymentEvidence).where(
                PaymentEvidence.id == evidence_id,
                PaymentEvidence.organization_id == organization_id,
            )
        )

    def list_evidence(
        self,
        organization_id: UUID,
        source_type: str | None = None,
        source_document_id: UUID | None = None,
        source_bank_transaction_id: UUID | None = None,
    ) -> list[PaymentEvidence]:
        stmt = select(PaymentEvidence).where(
            PaymentEvidence.organization_id == organization_id,
        )
        if source_type:
            stmt = stmt.where(PaymentEvidence.source_type == source_type)
        if source_document_id:
            stmt = stmt.where(PaymentEvidence.source_document_id == source_document_id)
        if source_bank_transaction_id:
            stmt = stmt.where(
                PaymentEvidence.source_bank_transaction_id == source_bank_transaction_id
            )
        stmt = stmt.order_by(desc(PaymentEvidence.created_at))
        return list(self._session.scalars(stmt))

    def create_mapping(self, mapping: EvidenceMapping) -> EvidenceMapping:
        self._session.add(mapping)
        self._session.flush()
        return mapping

    def get_mapping(self, organization_id: UUID, mapping_id: UUID) -> EvidenceMapping | None:
        return self._session.scalar(
            select(EvidenceMapping).where(
                EvidenceMapping.id == mapping_id,
                EvidenceMapping.organization_id == organization_id,
            )
        )

    def list_mappings(
        self,
        organization_id: UUID,
        payment_evidence_id: UUID | None = None,
        target_entity_type: str | None = None,
        target_entity_id: UUID | None = None,
    ) -> list[EvidenceMapping]:
        stmt = select(EvidenceMapping).where(
            EvidenceMapping.organization_id == organization_id,
        )
        if payment_evidence_id:
            stmt = stmt.where(EvidenceMapping.payment_evidence_id == payment_evidence_id)
        if target_entity_type:
            stmt = stmt.where(EvidenceMapping.target_entity_type == target_entity_type)
        if target_entity_id:
            stmt = stmt.where(EvidenceMapping.target_entity_id == target_entity_id)
        stmt = stmt.order_by(desc(EvidenceMapping.created_at))
        return list(self._session.scalars(stmt))

    def update_mapping(self, mapping: EvidenceMapping) -> EvidenceMapping:
        self._session.flush()
        return mapping


class PaymentAuditRepository:
    """Repository for payment audit events and status history."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def record_audit_event(self, event: PaymentAuditEvent) -> PaymentAuditEvent:
        self._session.add(event)
        self._session.flush()
        return event

    def get_audit_events(
        self,
        organization_id: UUID,
        entity_type: str | None = None,
        entity_id: UUID | None = None,
        actor_user_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[PaymentAuditEvent], int]:
        stmt = select(PaymentAuditEvent).where(
            PaymentAuditEvent.organization_id == organization_id,
        )
        if entity_type:
            stmt = stmt.where(PaymentAuditEvent.entity_type == entity_type)
        if entity_id:
            stmt = stmt.where(PaymentAuditEvent.entity_id == entity_id)
        if actor_user_id:
            stmt = stmt.where(PaymentAuditEvent.actor_user_id == actor_user_id)
        if start_date:
            stmt = stmt.where(PaymentAuditEvent.occurred_at >= start_date)
        if end_date:
            stmt = stmt.where(PaymentAuditEvent.occurred_at <= end_date)

        total = self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = (
            stmt.order_by(desc(PaymentAuditEvent.occurred_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return list(self._session.scalars(stmt)), total

    def record_status_history(self, history: PaymentStatusHistory) -> PaymentStatusHistory:
        self._session.add(history)
        self._session.flush()
        return history

    def get_status_history(
        self,
        organization_id: UUID,
        entity_type: str,
        entity_id: UUID,
    ) -> list[PaymentStatusHistory]:
        return list(
            self._session.scalars(
                select(PaymentStatusHistory)
                .where(
                    PaymentStatusHistory.organization_id == organization_id,
                    PaymentStatusHistory.entity_type == entity_type,
                    PaymentStatusHistory.entity_id == entity_id,
                )
                .order_by(desc(PaymentStatusHistory.changed_at))
            )
        )
