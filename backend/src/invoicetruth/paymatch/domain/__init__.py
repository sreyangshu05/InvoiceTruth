"""PayMatch domain models package.

P11-002 through P11-003 — Payment Domain Model & Database Schema

Exports all PayMatch domain models.
"""

from invoicetruth.paymatch.domain.models import (
    # Bank Statements & Transactions
    BankStatement,
    BankStatementImport,
    BankTransaction,
    CategorizationRule,
    ChargebackRecord,
    EvidenceMapping,
    EvidenceProvenance,
    # Financial Accounts
    FinancialAccount,
    FinancialAccountBalanceHistory,
    # Payment Allocations
    PaymentAllocation,
    PaymentAllocationHistory,
    # Audit & Lifecycle
    PaymentAuditEvent,
    # Payment Evidence
    PaymentEvidence,
    # Payment Obligations
    PaymentObligation,
    PaymentObligationAdjustment,
    # Payment Records
    PaymentRecord,
    PaymentRecordEvidence,
    PaymentStatusHistory,
    ReconciliationDecision,
    ReconciliationException,
    ReconciliationMatch,
    # Reconciliation Engine
    ReconciliationSession,
    RefundRecord,
    ReversalRecord,
    # Settlement & Exceptions
    SettlementRecord,
    # Transaction Categorization
    TransactionCategory,
)

__all__ = [
    # Financial Accounts
    "FinancialAccount",
    "FinancialAccountBalanceHistory",
    # Payment Obligations
    "PaymentObligation",
    "PaymentObligationAdjustment",
    # Payment Records
    "PaymentRecord",
    "PaymentRecordEvidence",
    # Payment Allocations
    "PaymentAllocation",
    "PaymentAllocationHistory",
    # Bank Statements & Transactions
    "BankStatement",
    "BankStatementImport",
    "BankTransaction",
    # Transaction Categorization
    "TransactionCategory",
    "CategorizationRule",
    # Payment Evidence
    "PaymentEvidence",
    "EvidenceMapping",
    "EvidenceProvenance",
    # Reconciliation Engine
    "ReconciliationSession",
    "ReconciliationMatch",
    "ReconciliationException",
    "ReconciliationDecision",
    # Settlement & Exceptions
    "SettlementRecord",
    "RefundRecord",
    "ReversalRecord",
    "ChargebackRecord",
    # Audit & Lifecycle
    "PaymentAuditEvent",
    "PaymentStatusHistory",
]
