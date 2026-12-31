"""PayMatch Pydantic schemas for API requests and responses.

P11-004 through P11-012 — API Schemas for Financial Accounts, Payment Obligations,
Payment Records, Bank Statements, and Reconciliation.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# =============================================================================
# ENUMS
# =============================================================================


class FinancialAccountType(str, Enum):
    BANK = "bank"
    PAYMENT_GATEWAY = "payment_gateway"
    CASH = "cash"
    DIGITAL_WALLET = "digital_wallet"
    CREDIT_CARD = "credit_card"
    OTHER = "other"


class FinancialAccountStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    CLOSED = "closed"
    FROZEN = "frozen"


class FinancialAccountPurpose(str, Enum):
    OPERATING = "operating"
    PAYROLL = "payroll"
    TAX = "tax"
    SAVINGS = "savings"
    INVESTMENT = "investment"
    ESCROW = "escrow"
    OTHER = "other"


class PaymentObligationSourceType(str, Enum):
    PURCHASE_INVOICE = "purchase_invoice"
    PURCHASE_ORDER = "purchase_order"
    EXPENSE = "expense"
    CONTRACT = "contract"
    MANUAL = "manual"
    RECURRING = "recurring"


class PaymentObligationStatus(str, Enum):
    OPEN = "open"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    OVERDUE = "overdue"
    DISPUTED = "disputed"
    CANCELLED = "cancelled"
    WRITTEN_OFF = "written_off"


class PaymentObligationAdjustmentType(str, Enum):
    CREDIT = "credit"
    DEBIT = "debit"
    WRITE_OFF = "write_off"
    DISCOUNT = "discount"
    PENALTY = "penalty"
    INTEREST = "interest"


class PaymentMethod(str, Enum):
    BANK_TRANSFER = "bank_transfer"
    NEFT = "neft"
    RTGS = "rtgs"
    IMPS = "imps"
    UPI = "upi"
    CARD = "card"
    CHEQUE = "cheque"
    CASH = "cash"
    GATEWAY = "gateway"
    WIRE = "wire"
    OTHER = "other"


class PaymentRecordStatus(str, Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    INITIATED = "initiated"
    PROCESSING = "processing"
    AUTHORIZED = "authorized"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SETTLED = "settled"
    PARTIALLY_SETTLED = "partially_settled"
    REVERSED = "reversed"
    REFUNDED = "refunded"
    DISPUTED = "disputed"
    UNRESOLVED = "unresolved"


class BankStatementImportSource(str, Enum):
    CSV = "csv"
    XLSX = "xlsx"
    OFX = "ofx"
    QIF = "qif"
    CAMT = "camt"
    PDF = "pdf"
    API = "api"
    MANUAL = "manual"


class BankStatementImportStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"
    ROLLED_BACK = "rolled_back"


class BankTransactionDirection(str, Enum):
    DEBIT = "debit"
    CREDIT = "credit"


class TransactionCategoryType(str, Enum):
    PAYMENT = "payment"
    RECEIPT = "receipt"
    FEE = "fee"
    TAX = "tax"
    PAYROLL = "payroll"
    TRANSFER = "transfer"
    INTEREST = "interest"
    REFUND = "refund"
    OTHER = "other"
    GENERAL = "general"


class CategorizationRuleMatchField(str, Enum):
    DESCRIPTION = "description"
    COUNTERPARTY = "counterparty"
    REFERENCE = "reference"
    AMOUNT = "amount"
    CURRENCY = "currency"
    DIRECTION = "direction"


class EvidenceMappingMethod(str, Enum):
    AUTOMATIC = "automatic"
    MANUAL = "manual"
    CONFIRMED = "confirmed"


class EvidenceTargetType(str, Enum):
    PAYMENT_OBLIGATION = "payment_obligation"
    PAYMENT_RECORD = "payment_record"
    BANK_TRANSACTION = "bank_transaction"
    BANK_STATEMENT = "bank_statement"
    FINANCIAL_ACCOUNT = "financial_account"


class ReconciliationMatchType(str, Enum):
    EXACT_REFERENCE = "exact_reference"
    AMOUNT_CURRENCY = "amount_currency"
    DATE_WINDOW = "date_window"
    COUNTERPARTY = "counterparty"
    COMPOSITE = "composite"


class ReconciliationStatus(str, Enum):
    PENDING = "pending"
    AUTO_MATCHED = "auto_matched"
    SUGGESTED = "suggested"
    MANUAL_REVIEW = "manual_review"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    EXCEPTION = "exception"


class ReconciliationDecisionType(str, Enum):
    MATCHED = "matched"
    PARTIAL = "partial"
    UNMATCHED = "unmatched"
    DISPUTED = "disputed"
    WRITE_OFF = "write_off"


class SettlementStatus(str, Enum):
    PENDING_VERIFICATION = "pending_verification"
    VERIFIED = "verified"
    FAILED = "failed"
    DISPUTED = "disputed"
    REQUIRES_EVIDENCE = "requires_evidence"


class RefundType(str, Enum):
    FULL = "full"
    PARTIAL = "partial"
    GOODWILL = "goodwill"
    WARRANTY = "warranty"
    OVERPAYMENT = "overpayment"
    DUPLICATE_PAYMENT = "duplicate_payment"


class RefundDirection(str, Enum):
    CUSTOMER_REFUND = "customer_refund"
    SUPPLIER_REFUND = "supplier_refund"


class RefundStatus(str, Enum):
    REQUESTED = "requested"
    APPROVED = "approved"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class ReversalType(str, Enum):
    BANK_INITIATED = "bank_initiated"
    CUSTOMER_REQUESTED = "customer_requested"
    ERROR_CORRECTION = "error_correction"
    FRAUD = "fraud"
    DUPLICATE = "duplicate"
    COMPLIANCE = "compliance"


class ReversalStatus(str, Enum):
    INITIATED = "initiated"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ChargebackStatus(str, Enum):
    RECEIVED = "received"
    RESPONDED = "responded"
    WON = "won"
    LOST = "lost"
    ARBITRATION = "arbitration"
    EXPIRED = "expired"


class CardNetwork(str, Enum):
    VISA = "visa"
    MASTERCARD = "mastercard"
    AMEX = "amex"
    DISCOVER = "discover"
    OTHER = "other"


# =============================================================================
# FINANCIAL ACCOUNT SCHEMAS
# =============================================================================


class FinancialAccountBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    account_type: FinancialAccountType
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    institution_name: str | None = Field(None, max_length=255)
    account_number_masked: str | None = Field(None, max_length=32)
    account_owner_name: str | None = Field(None, max_length=255)
    account_owner_type: str | None = Field(None, max_length=32)
    status: FinancialAccountStatus = FinancialAccountStatus.ACTIVE
    purpose: FinancialAccountPurpose | None = None
    is_default_for_currency: bool = False
    auto_reconcile_enabled: bool = True
    opening_balance: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    opening_balance_date: datetime | None = None
    notes: str | None = None


class FinancialAccountCreate(FinancialAccountBase):
    pass


class FinancialAccountUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    institution_name: str | None = Field(None, max_length=255)
    account_number_masked: str | None = Field(None, max_length=32)
    account_owner_name: str | None = Field(None, max_length=255)
    account_owner_type: str | None = Field(None, max_length=32)
    status: FinancialAccountStatus | None = None
    purpose: FinancialAccountPurpose | None = None
    is_default_for_currency: bool | None = None
    auto_reconcile_enabled: bool | None = None
    notes: str | None = None


class FinancialAccountResponse(FinancialAccountBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    current_balance: Decimal
    available_balance: Decimal
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    deleted_at: datetime | None = None


class FinancialAccountBalanceHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    financial_account_id: UUID
    balance_date: datetime
    balance_amount: Decimal
    available_amount: Decimal
    source: str
    source_reference: str | None = None
    created_at: datetime


class FinancialAccountListResponse(BaseModel):
    accounts: list[FinancialAccountResponse]
    total: int
    page: int
    page_size: int


# =============================================================================
# PAYMENT OBLIGATION SCHEMAS
# =============================================================================


class PaymentObligationBase(BaseModel):
    source_type: PaymentObligationSourceType
    source_entity_id: UUID | None = None
    source_entity_type: str | None = Field(None, max_length=64)
    obligation_number: str = Field(..., min_length=1, max_length=64)
    counterparty_entity_id: UUID | None = None
    counterparty_name: str | None = Field(None, max_length=255)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    original_amount: Decimal = Field(..., ge=Decimal("0"))
    obligation_date: datetime
    due_date: datetime | None = None
    payment_terms: str | None = Field(None, max_length=128)
    payment_terms_days: int | None = Field(None, ge=0)
    description: str | None = None
    notes: str | None = None


class PaymentObligationCreate(PaymentObligationBase):
    pass


class PaymentObligationUpdate(BaseModel):
    source_entity_id: UUID | None = None
    source_entity_type: str | None = Field(None, max_length=64)
    counterparty_entity_id: UUID | None = None
    counterparty_name: str | None = Field(None, max_length=255)
    due_date: datetime | None = None
    payment_terms: str | None = Field(None, max_length=128)
    payment_terms_days: int | None = Field(None, ge=0)
    description: str | None = None
    notes: str | None = None


class PaymentObligationAdjustmentCreate(BaseModel):
    adjustment_type: PaymentObligationAdjustmentType
    amount: Decimal = Field(..., gt=Decimal("0"))
    currency: str = Field(..., pattern=r"^[A-Z]{3}$")
    reason: str = Field(..., min_length=1)
    reference_document_id: UUID | None = None
    reference_number: str | None = Field(None, max_length=128)
    effective_date: datetime


class PaymentObligationAdjustmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    payment_obligation_id: UUID
    adjustment_type: PaymentObligationAdjustmentType
    amount: Decimal
    currency: str
    reason: str
    reference_document_id: UUID | None = None
    reference_number: str | None = None
    approved_by_user_id: UUID | None = None
    approved_at: datetime | None = None
    effective_date: datetime
    created_by_user_id: UUID
    created_at: datetime


class PaymentObligationResponse(PaymentObligationBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    obligation_number_normalized: str
    adjusted_amount: Decimal
    outstanding_amount: Decimal
    allocated_amount: Decimal
    status: PaymentObligationStatus
    is_disputed: bool
    dispute_reason: str | None = None
    dispute_initiated_at: datetime | None = None
    created_by_user_id: UUID | None = None
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    deleted_at: datetime | None = None


class PaymentObligationListResponse(BaseModel):
    obligations: list[PaymentObligationResponse]
    total: int
    page: int
    page_size: int


# =============================================================================
# PAYMENT RECORD SCHEMAS
# =============================================================================


class PaymentRecordBase(BaseModel):
    payment_number: str = Field(..., min_length=1, max_length=64)
    external_reference: str | None = Field(None, max_length=128)
    payer_entity_id: UUID | None = None
    payee_entity_id: UUID | None = None
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    amount: Decimal = Field(..., gt=Decimal("0"))
    payment_method: PaymentMethod
    payment_channel: str | None = Field(None, max_length=64)
    financial_account_id: UUID | None = None
    destination_account_id: UUID | None = None
    primary_obligation_id: UUID | None = None
    payment_date: datetime
    value_date: datetime | None = None
    expected_settlement_date: datetime | None = None
    requires_approval: bool = False
    description: str | None = None
    remittance_information: str | None = None
    notes: str | None = None


class PaymentRecordCreate(PaymentRecordBase):
    pass


class PaymentRecordUpdate(BaseModel):
    external_reference: str | None = Field(None, max_length=128)
    payer_entity_id: UUID | None = None
    payee_entity_id: UUID | None = None
    payment_channel: str | None = Field(None, max_length=64)
    financial_account_id: UUID | None = None
    destination_account_id: UUID | None = None
    primary_obligation_id: UUID | None = None
    value_date: datetime | None = None
    expected_settlement_date: datetime | None = None
    requires_approval: bool | None = None
    description: str | None = None
    remittance_information: str | None = None
    notes: str | None = None


class PaymentRecordApprove(BaseModel):
    approved_amount: Decimal | None = Field(None, gt=Decimal("0"))


class PaymentRecordExecute(BaseModel):
    processing_started_at: datetime | None = None


class PaymentRecordAllocate(BaseModel):
    obligation_id: UUID
    amount: Decimal = Field(..., gt=Decimal("0"))
    allocation_date: datetime | None = None
    notes: str | None = None


class PaymentRecordResponse(PaymentRecordBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    payment_number_normalized: str
    external_reference_normalized: str | None = None
    status: PaymentRecordStatus
    approved_by_user_id: UUID | None = None
    approved_at: datetime | None = None
    approved_amount: Decimal | None = None
    processing_started_at: datetime | None = None
    processing_completed_at: datetime | None = None
    processing_error: str | None = None
    settled_amount: Decimal
    settlement_date: datetime | None = None
    settlement_evidence_id: UUID | None = None
    fees_amount: Decimal
    fees_currency: str | None = None
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    deleted_at: datetime | None = None


class PaymentRecordListResponse(BaseModel):
    records: list[PaymentRecordResponse]
    total: int
    page: int
    page_size: int


# =============================================================================
# PAYMENT ALLOCATION SCHEMAS
# =============================================================================


class PaymentAllocationCreate(BaseModel):
    payment_record_id: UUID
    payment_obligation_id: UUID
    amount: Decimal = Field(..., gt=Decimal("0"))
    allocation_date: datetime | None = None
    notes: str | None = None


class PaymentAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    payment_record_id: UUID
    payment_obligation_id: UUID
    amount: Decimal
    allocation_date: datetime
    notes: str | None = None
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    deleted_at: datetime | None = None


class PaymentAllocationHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    payment_allocation_id: UUID
    action: str
    previous_amount: Decimal | None = None
    new_amount: Decimal | None = None
    performed_by_user_id: UUID
    performed_at: datetime
    reason: str | None = None


# =============================================================================
# BANK STATEMENT SCHEMAS
# =============================================================================


class BankStatementBase(BaseModel):
    financial_account_id: UUID
    statement_number: str | None = Field(None, max_length=128)
    statement_period_start: datetime
    statement_period_end: datetime
    opening_balance: Decimal
    closing_balance: Decimal
    currency: str = Field(..., pattern=r"^[A-Z]{3}$")


class BankStatementCreate(BaseModel):
    financial_account_id: UUID
    statement_number: str | None = Field(None, max_length=128)
    statement_period_start: datetime
    statement_period_end: datetime
    opening_balance: Decimal
    closing_balance: Decimal
    currency: str = Field(..., pattern=r"^[A-Z]{3}$")
    import_source: BankStatementImportSource
    source_file_id: UUID | None = None
    source_file_checksum: str | None = Field(None, max_length=64)


class BankStatementImportCreate(BaseModel):
    bank_statement_id: UUID
    import_source: BankStatementImportSource
    source_file_id: UUID | None = None
    source_file_checksum: str | None = Field(None, max_length=64)


class BankStatementImportComplete(BaseModel):
    import_id: UUID
    rows_processed: int = Field(..., ge=0)
    rows_succeeded: int = Field(..., ge=0)
    rows_failed: int = Field(..., ge=0)
    error: str | None = Field(None, max_length=2000)


class BankStatementResponse(BankStatementBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    import_status: BankStatementImportStatus
    import_started_at: datetime | None = None
    import_completed_at: datetime | None = None
    import_error: str | None = None
    transaction_count: int
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    deleted_at: datetime | None = None


class BankStatementImportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    bank_statement_id: UUID
    import_attempt: int
    status: str
    parser_used: str | None = None
    rows_processed: int
    rows_succeeded: int
    rows_failed: int
    error_details: list[dict] | None = None
    started_at: datetime
    completed_at: datetime | None = None


class BankStatementListResponse(BaseModel):
    statements: list[BankStatementResponse]
    total: int
    page: int
    page_size: int


# =============================================================================
# BANK TRANSACTION SCHEMAS
# =============================================================================


class BankTransactionBase(BaseModel):
    bank_statement_id: UUID
    transaction_date: datetime
    value_date: datetime | None = None
    description: str
    reference: str | None = None
    counterparty_name: str | None = None
    counterparty_account: str | None = None
    direction: BankTransactionDirection
    amount: Decimal = Field(..., gt=Decimal("0"))
    currency: str = Field(..., pattern=r"^[A-Z]{3}$")
    running_balance: Decimal | None = None


class BankTransactionCreate(BankTransactionBase):
    pass


class BankTransactionUpdate(BaseModel):
    description: str | None = None
    reference: str | None = None
    counterparty_name: str | None = None
    counterparty_account: str | None = None
    direction: BankTransactionDirection | None = None
    running_balance: Decimal | None = None


class BankTransactionResponse(BankTransactionBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    transaction_id_normalized: str
    raw_data: dict[str, Any] | None = None
    category_id: UUID | None = None
    categorized_at: datetime | None = None
    categorized_by: str | None = None
    is_reconciled: bool
    matched_payment_record_id: UUID | None = None
    matched_obligation_id: UUID | None = None
    match_confidence: Decimal | None = None
    match_method: str | None = None
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    deleted_at: datetime | None = None


class BankTransactionListResponse(BaseModel):
    transactions: list[BankTransactionResponse]
    total: int
    page: int
    page_size: int


# =============================================================================
# TRANSACTION CATEGORY SCHEMAS
# =============================================================================


class TransactionCategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    description: str | None = None
    parent_category_id: UUID | None = None
    category_type: TransactionCategoryType = TransactionCategoryType.GENERAL
    default_direction: BankTransactionDirection | None = None
    keywords: list[str] | None = None
    counterparty_patterns: list[str] | None = None
    reference_patterns: list[str] | None = None
    amount_range_min: Decimal | None = Field(None, ge=Decimal("0"))
    amount_range_max: Decimal | None = Field(None, ge=Decimal("0"))
    priority: int = Field(default=0, ge=0)


class TransactionCategoryCreate(TransactionCategoryBase):
    pass


class TransactionCategoryUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=128)
    description: str | None = None
    parent_category_id: UUID | None = None
    category_type: TransactionCategoryType | None = None
    default_direction: BankTransactionDirection | None = None
    keywords: list[str] | None = None
    counterparty_patterns: list[str] | None = None
    reference_patterns: list[str] | None = None
    amount_range_min: Decimal | None = Field(None, ge=Decimal("0"))
    amount_range_max: Decimal | None = Field(None, ge=Decimal("0"))
    priority: int | None = Field(None, ge=0)
    is_active: bool | None = None


class TransactionCategoryResponse(TransactionCategoryBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name_normalized: str
    is_active: bool
    is_system: bool
    created_by_user_id: UUID | None = None
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    deleted_at: datetime | None = None


# =============================================================================
# CATEGORIZATION RULE SCHEMAS
# =============================================================================


class CategorizationRuleBase(BaseModel):
    category_id: UUID
    rule_name: str = Field(..., min_length=1, max_length=255)
    description_contains: str | None = None
    description_regex: str | None = None
    counterparty_name_contains: str | None = None
    counterparty_name_regex: str | None = None
    reference_contains: str | None = None
    reference_regex: str | None = None
    amount_min: Decimal | None = Field(None, ge=Decimal("0"))
    amount_max: Decimal | None = Field(None, ge=Decimal("0"))
    is_debit: bool | None = None
    currency: str | None = Field(None, pattern=r"^[A-Z]{3}$")
    priority: int = Field(default=0, ge=0)
    is_active: bool = True


class CategorizationRuleCreate(CategorizationRuleBase):
    pass


class CategorizationRuleUpdate(BaseModel):
    category_id: UUID | None = None
    rule_name: str | None = Field(None, min_length=1, max_length=255)
    description_contains: str | None = None
    description_regex: str | None = None
    counterparty_name_contains: str | None = None
    counterparty_name_regex: str | None = None
    reference_contains: str | None = None
    reference_regex: str | None = None
    amount_min: Decimal | None = Field(None, ge=Decimal("0"))
    amount_max: Decimal | None = Field(None, ge=Decimal("0"))
    is_debit: bool | None = None
    currency: str | None = Field(None, pattern=r"^[A-Z]{3}$")
    priority: int | None = Field(None, ge=0)
    is_active: bool | None = None


class CategorizationRuleResponse(CategorizationRuleBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    created_by_user_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


# =============================================================================
# PAYMENT EVIDENCE SCHEMAS
# =============================================================================


class PaymentEvidenceBase(BaseModel):
    source_type: str = Field(..., max_length=32)
    source_document_id: UUID | None = None
    source_bank_transaction_id: UUID | None = None
    evidence_type: str = Field(..., max_length=64)
    file_checksum: str = Field(..., max_length=64)
    file_size_bytes: int = Field(..., ge=0)
    mime_type: str | None = Field(None, max_length=128)
    extracted_data: dict[str, Any] | None = None


class PaymentEvidenceCreate(PaymentEvidenceBase):
    pass


class PaymentEvidenceResponse(PaymentEvidenceBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    created_at: datetime


class EvidenceMappingCreate(BaseModel):
    payment_evidence_id: UUID
    target_entity_type: EvidenceTargetType
    target_entity_id: UUID
    mapped_fields: dict[str, Any] | None = None
    mapping_method: EvidenceMappingMethod = EvidenceMappingMethod.AUTOMATIC
    confidence: Decimal = Field(default=Decimal("0"), ge=Decimal("0"), le=Decimal("1"))


class EvidenceMappingUpdate(BaseModel):
    mapped_fields: dict[str, Any] | None = None
    mapping_method: EvidenceMappingMethod | None = None
    confidence: Decimal | None = Field(None, ge=Decimal("0"), le=Decimal("1"))
    reviewer_confirmed: bool | None = None
    reviewer_notes: str | None = None


class EvidenceMappingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    payment_evidence_id: UUID
    target_entity_type: EvidenceTargetType
    target_entity_id: UUID
    mapped_fields: dict[str, Any] | None = None
    mapping_method: EvidenceMappingMethod
    confidence: Decimal
    reviewer_user_id: UUID | None = None
    reviewer_confirmed: bool | None = None
    reviewer_notes: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime


# =============================================================================
# RECONCILIATION SCHEMAS
# =============================================================================


class ReconciliationSessionCreate(BaseModel):
    financial_account_id: UUID
    statement_period_start: datetime
    statement_period_end: datetime
    matching_config: dict[str, Any] | None = None


class ReconciliationSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    financial_account_id: UUID
    statement_period_start: datetime
    statement_period_end: datetime
    status: str
    total_transactions: int
    matched_count: int
    partial_count: int
    unmatched_count: int
    exception_count: int
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime


class ReconciliationMatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    reconciliation_session_id: UUID
    bank_transaction_id: UUID
    payment_record_id: UUID | None = None
    payment_obligation_id: UUID | None = None
    match_type: ReconciliationMatchType
    confidence: Decimal
    match_details: dict[str, Any]
    status: ReconciliationStatus
    decided_by_user_id: UUID | None = None
    decided_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ReconciliationExceptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    reconciliation_session_id: UUID
    bank_transaction_id: UUID
    exception_type: str
    exception_reason: str
    suggested_resolution: str | None = None
    resolved: bool
    resolved_by_user_id: UUID | None = None
    resolved_at: datetime | None = None
    resolution_notes: str | None = None
    created_at: datetime


class ReconciliationDecisionCreate(BaseModel):
    reconciliation_match_id: UUID
    decision: ReconciliationDecisionType
    notes: str | None = None


class ReconciliationDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    reconciliation_match_id: UUID
    decision: ReconciliationDecisionType
    notes: str | None = None
    decided_by_user_id: UUID
    decided_at: datetime


# =============================================================================
# SETTLEMENT & EXCEPTION SCHEMAS
# =============================================================================


class SettlementRecordCreate(BaseModel):
    payment_record_id: UUID
    bank_transaction_id: UUID | None = None
    evidence_id: UUID | None = None
    settled_amount: Decimal = Field(..., ge=Decimal("0"))
    settlement_date: datetime
    notes: str | None = None


class SettlementRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    payment_record_id: UUID
    bank_transaction_id: UUID | None = None
    evidence_id: UUID | None = None
    settled_amount: Decimal
    settlement_date: datetime
    settlement_status: SettlementStatus
    verified_by_user_id: UUID | None = None
    verified_at: datetime | None = None
    verification_notes: str | None = None
    created_at: datetime
    updated_at: datetime


class RefundRecordCreate(BaseModel):
    original_payment_record_id: UUID
    refund_type: RefundType
    refund_direction: RefundDirection
    amount: Decimal = Field(..., gt=Decimal("0"))
    currency: str = Field(..., pattern=r"^[A-Z]{3}$")
    reason: str = Field(..., min_length=1)
    reason_code: str | None = Field(None, max_length=64)


class RefundRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    original_payment_record_id: UUID
    refund_number: str
    refund_number_normalized: str
    refund_type: RefundType
    refund_direction: RefundDirection
    amount: Decimal
    currency: str
    reason: str
    reason_code: str | None = None
    status: RefundStatus
    requested_by_user_id: UUID
    approved_by_user_id: UUID | None = None
    approved_at: datetime | None = None
    processing_started_at: datetime | None = None
    completed_at: datetime | None = None
    failed_at: datetime | None = None
    failure_reason: str | None = None
    refund_payment_record_id: UUID | None = None
    settlement_date: datetime | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    deleted_at: datetime | None = None


class ReversalRecordCreate(BaseModel):
    original_payment_record_id: UUID
    reversal_type: ReversalType
    amount: Decimal = Field(..., gt=Decimal("0"))
    currency: str = Field(..., pattern=r"^[A-Z]{3}$")
    reason: str = Field(..., min_length=1)
    reason_code: str | None = Field(None, max_length=64)


class ReversalRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    original_payment_record_id: UUID
    reversal_number: str
    reversal_number_normalized: str
    reversal_type: ReversalType
    amount: Decimal
    currency: str
    reason: str
    reason_code: str | None = None
    status: ReversalStatus
    initiated_by_user_id: UUID
    approved_by_user_id: UUID | None = None
    approved_at: datetime | None = None
    processing_started_at: datetime | None = None
    completed_at: datetime | None = None
    failed_at: datetime | None = None
    failure_reason: str | None = None
    reversal_payment_record_id: UUID | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    deleted_at: datetime | None = None


class ChargebackRecordCreate(BaseModel):
    original_payment_record_id: UUID
    chargeback_number: str = Field(..., min_length=1, max_length=64)
    card_network: CardNetwork | None = None
    reason_code: str = Field(..., min_length=1, max_length=32)
    reason_description: str | None = None
    chargeback_amount: Decimal = Field(..., gt=Decimal("0"))
    chargeback_currency: str = Field(..., pattern=r"^[A-Z]{3}$")
    chargeback_date: datetime
    response_due_date: datetime


class ChargebackRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    original_payment_record_id: UUID
    chargeback_number: str
    chargeback_number_normalized: str
    card_network: CardNetwork | None = None
    reason_code: str
    reason_description: str | None = None
    chargeback_amount: Decimal
    chargeback_currency: str
    chargeback_date: datetime
    response_due_date: datetime
    status: ChargebackStatus
    response_submitted_at: datetime | None = None
    response_document_id: UUID | None = None
    resolved_at: datetime | None = None
    resolution_amount: Decimal | None = None
    resolution_currency: str | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    deleted_at: datetime | None = None


# =============================================================================
# AUDIT & DASHBOARD SCHEMAS
# =============================================================================


class PaymentAuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: str
    actor_user_id: UUID | None = None
    organization_id: UUID
    entity_type: str
    entity_id: UUID
    correlation_id: str | None = None
    reason_code: str | None = None
    previous_values: dict[str, Any] | None = None
    new_values: dict[str, Any] | None = None
    created_at: datetime = Field(validation_alias="occurred_at")


class PaymentStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    entity_type: str
    entity_id: UUID
    from_status: str | None = None
    to_status: str
    transitioned_by_user_id: UUID | None = None
    transitioned_at: datetime
    transition_reason: str | None = None
    transition_metadata: dict[str, Any] | None = None


class PayMatchDashboardKPIs(BaseModel):
    """Dashboard KPIs for PayMatch overview."""

    total_obligations: int
    open_obligations: int
    overdue_obligations: int
    total_outstanding_amount: Decimal
    total_payments_this_month: int
    total_payment_amount_this_month: Decimal
    pending_reconciliation_count: int
    unidentified_transactions_count: int
    settlement_pending_count: int
    exceptions_count: int
    period_start: datetime
    period_end: datetime


class PayMatchDashboardResponse(BaseModel):
    kpis: PayMatchDashboardKPIs
    recent_obligations: list[PaymentObligationResponse]
    recent_payments: list[PaymentRecordResponse]
    recent_bank_statements: list[BankStatementResponse]
    upcoming_due_obligations: list[PaymentObligationResponse]
    reconciliation_sessions: list[ReconciliationSessionResponse]
