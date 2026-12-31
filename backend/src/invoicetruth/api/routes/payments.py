"""PayMatch APIs for financial accounts, payment obligations, payment records,
bank statements, reconciliation, and settlement.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import BrowserSession
from invoicetruth.db.session import get_session
from invoicetruth.identity.tenant_context import TenantContextError
from invoicetruth.paymatch.config import get_paymatch_config
from invoicetruth.paymatch.domain.models import PaymentAuditEvent
from invoicetruth.paymatch.repository import (
    PaymentAuditRepository,
)
from invoicetruth.paymatch.schemas import (
    BankStatementCreate,
    BankStatementImportComplete,
    BankStatementImportCreate,
    BankStatementImportResponse,
    BankStatementListResponse,
    BankStatementResponse,
    BankTransactionCreate,
    BankTransactionDirection,
    BankTransactionListResponse,
    BankTransactionResponse,
    CategorizationRuleCreate,
    CategorizationRuleResponse,
    CategorizationRuleUpdate,
    ChargebackRecordCreate,
    ChargebackRecordResponse,
    EvidenceMappingCreate,
    EvidenceMappingResponse,
    EvidenceMappingUpdate,
    FinancialAccountBalanceHistoryResponse,
    FinancialAccountCreate,
    FinancialAccountListResponse,
    FinancialAccountResponse,
    FinancialAccountUpdate,
    PayMatchDashboardResponse,
    PaymentAllocationResponse,
    PaymentAuditEventResponse,
    PaymentObligationAdjustmentCreate,
    PaymentObligationAdjustmentResponse,
    PaymentObligationCreate,
    PaymentObligationListResponse,
    PaymentObligationResponse,
    PaymentObligationUpdate,
    PaymentRecordAllocate,
    PaymentRecordApprove,
    PaymentRecordCreate,
    PaymentRecordExecute,
    PaymentRecordListResponse,
    PaymentRecordResponse,
    PaymentRecordUpdate,
    PaymentStatusHistoryResponse,
    ReconciliationExceptionResponse,
    ReconciliationMatchResponse,
    ReconciliationSessionCreate,
    ReconciliationSessionResponse,
    RefundRecordCreate,
    RefundRecordResponse,
    ReversalRecordCreate,
    ReversalRecordResponse,
    SettlementRecordCreate,
    SettlementRecordResponse,
    TransactionCategoryCreate,
    TransactionCategoryResponse,
    TransactionCategoryUpdate,
)
from invoicetruth.paymatch.service import (
    BankStatementService,
    FeeReconciliationService,
    FinancialAccountService,
    PayMatchDashboardService,
    PayMatchServiceError,
    PaymentEvidenceService,
    PaymentObligationService,
    PaymentRecordService,
    ReconciliationService,
    SettlementService,
    SettlementVerificationService,
    TransactionCategoryService,
    TransactionInvestigationService,
)

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


# =============================================================================
# DEPENDENCIES
# =============================================================================


def _get_paymatch_config():
    return get_paymatch_config()


def _authorized_context(request: Request, db: Session, capability: str):
    """Get authenticated tenant context with capability check."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    if not context.user_id or not context.organization_id:
        raise AppError(
            status=403,
            code="organization_context_required",
            title="Organization context required",
            detail="An active organization membership is required.",
        )
    organization_id = UUID(context.organization_id)
    try:
        tenant = _tenant_context(request, db, organization_id)
    except TenantContextError as exc:
        raise AppError(
            status=404,
            code="resource_unavailable",
            title="Resource unavailable",
            detail="The requested resource is unavailable.",
        ) from exc
    if not AuthorizationService(db).has_capability(
        user_id=UUID(context.user_id), organization_id=organization_id, capability=capability
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="The current principal cannot perform this action.",
        )
    return context, tenant, settings


def _verify_csrf(request: Request, db: Session, context, settings) -> None:
    """Verify CSRF token for mutating operations."""
    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)


def _record_audit_event(
    db: Session,
    *,
    entity_type: str,
    entity_id: UUID,
    actor_id: UUID,
    organization_id: UUID,
    request: Request,
    event_type: str,
    reason_code: str,
    outcome: str = "success",
    previous_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
) -> None:
    correlation_id = str(getattr(request.state, "correlation_id", ""))[:64]
    if not correlation_id:
        raise RuntimeError("Request correlation ID is required for payment audit")
    db.add(
        PaymentAuditEvent(
            organization_id=organization_id,
            actor_user_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            event_type=event_type,
            outcome=outcome,
            correlation_id=correlation_id,
            reason_code=reason_code,
            previous_values=previous_values,
            new_values=new_values,
        )
    )


# =============================================================================
# FINANCIAL ACCOUNTS
# =============================================================================


@router.post(
    "/accounts", response_model=FinancialAccountResponse, status_code=status.HTTP_201_CREATED
)
def create_financial_account(
    request: Request,
    data: FinancialAccountCreate,
    db: Session = Depends(get_session),
) -> FinancialAccountResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = FinancialAccountService(db, tenant)
    try:
        account = service.create_account(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return FinancialAccountResponse.model_validate(account)


@router.get("/accounts", response_model=FinancialAccountListResponse)
def list_financial_accounts(
    request: Request,
    account_type: str | None = Query(None),
    currency: str | None = Query(None),
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> FinancialAccountListResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = FinancialAccountService(db, tenant)
    accounts, total = service.list_accounts(
        account_type=account_type,
        currency=currency,
        status=status,
        page=page,
        page_size=page_size,
    )

    return FinancialAccountListResponse(
        accounts=[FinancialAccountResponse.model_validate(a) for a in accounts],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/accounts/{account_id}", response_model=FinancialAccountResponse)
def get_financial_account(
    request: Request,
    account_id: UUID,
    db: Session = Depends(get_session),
) -> FinancialAccountResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = FinancialAccountService(db, tenant)
    try:
        account = service.get_account(account_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return FinancialAccountResponse.model_validate(account)


@router.patch("/accounts/{account_id}", response_model=FinancialAccountResponse)
def update_financial_account(
    request: Request,
    account_id: UUID,
    data: FinancialAccountUpdate,
    db: Session = Depends(get_session),
) -> FinancialAccountResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = FinancialAccountService(db, tenant)
    try:
        account = service.update_account(account_id, data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return FinancialAccountResponse.model_validate(account)


@router.delete("/accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_financial_account(
    request: Request,
    account_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = FinancialAccountService(db, tenant)
    try:
        service.delete_account(account_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e


@router.get(
    "/accounts/{account_id}/balance-history",
    response_model=list[FinancialAccountBalanceHistoryResponse],
)
def get_account_balance_history(
    request: Request,
    account_id: UUID,
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    db: Session = Depends(get_session),
) -> list[FinancialAccountBalanceHistoryResponse]:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = FinancialAccountService(db, tenant)
    try:
        history = service.get_balance_history(account_id, start_date, end_date)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return [FinancialAccountBalanceHistoryResponse.model_validate(h) for h in history]


# =============================================================================
# PAYMENT OBLIGATIONS
# =============================================================================


@router.post(
    "/obligations", response_model=PaymentObligationResponse, status_code=status.HTTP_201_CREATED
)
def create_payment_obligation(
    request: Request,
    data: PaymentObligationCreate,
    db: Session = Depends(get_session),
) -> PaymentObligationResponse:
    context, tenant, settings = _authorized_context(request, db, "payment.manage")
    _verify_csrf(request, db, context, settings)

    service = PaymentObligationService(db, tenant)
    try:
        obligation = service.create_obligation(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return PaymentObligationResponse.model_validate(obligation)


@router.get("/obligations", response_model=PaymentObligationListResponse)
def list_payment_obligations(
    request: Request,
    status: str | None = Query(None),
    counterparty_entity_id: UUID | None = Query(None),
    currency: str | None = Query(None),
    overdue_only: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> PaymentObligationListResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = PaymentObligationService(db, tenant)
    obligations, total = service.list_obligations(
        status=status,
        counterparty_entity_id=counterparty_entity_id,
        currency=currency,
        overdue_only=overdue_only,
        page=page,
        page_size=page_size,
    )

    return PaymentObligationListResponse(
        obligations=[PaymentObligationResponse.model_validate(o) for o in obligations],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/obligations/outstanding", response_model=list[PaymentObligationResponse])
def get_outstanding_obligations(
    request: Request,
    counterparty_entity_id: UUID | None = Query(None),
    currency: str | None = Query(None),
    db: Session = Depends(get_session),
) -> list[PaymentObligationResponse]:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = PaymentObligationService(db, tenant)
    obligations = service.get_outstanding_obligations(
        counterparty_entity_id=counterparty_entity_id,
        currency=currency,
    )

    return [PaymentObligationResponse.model_validate(o) for o in obligations]


@router.get("/obligations/{obligation_id}", response_model=PaymentObligationResponse)
def get_payment_obligation(
    request: Request,
    obligation_id: UUID,
    db: Session = Depends(get_session),
) -> PaymentObligationResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = PaymentObligationService(db, tenant)
    try:
        obligation = service.get_obligation(obligation_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return PaymentObligationResponse.model_validate(obligation)


@router.patch("/obligations/{obligation_id}", response_model=PaymentObligationResponse)
def update_payment_obligation(
    request: Request,
    obligation_id: UUID,
    data: PaymentObligationUpdate,
    db: Session = Depends(get_session),
) -> PaymentObligationResponse:
    context, tenant, settings = _authorized_context(request, db, "payment.manage")
    _verify_csrf(request, db, context, settings)

    service = PaymentObligationService(db, tenant)
    try:
        obligation = service.update_obligation(obligation_id, data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return PaymentObligationResponse.model_validate(obligation)


@router.post(
    "/obligations/{obligation_id}/adjustments",
    response_model=PaymentObligationAdjustmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_obligation_adjustment(
    request: Request,
    obligation_id: UUID,
    data: PaymentObligationAdjustmentCreate,
    db: Session = Depends(get_session),
) -> PaymentObligationAdjustmentResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = PaymentObligationService(db, tenant)
    try:
        adjustment = service.add_adjustment(obligation_id, data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return PaymentObligationAdjustmentResponse.model_validate(adjustment)


@router.delete("/obligations/{obligation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_payment_obligation(
    request: Request,
    obligation_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, settings = _authorized_context(request, db, "payment.manage")
    _verify_csrf(request, db, context, settings)

    service = PaymentObligationService(db, tenant)
    try:
        service.delete_obligation(obligation_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e


# =============================================================================
# PAYMENT RECORDS
# =============================================================================


@router.post("/records", response_model=PaymentRecordResponse, status_code=status.HTTP_201_CREATED)
def create_payment_record(
    request: Request,
    data: PaymentRecordCreate,
    db: Session = Depends(get_session),
) -> PaymentRecordResponse:
    context, tenant, settings = _authorized_context(request, db, "payment.manage")
    _verify_csrf(request, db, context, settings)

    service = PaymentRecordService(db, tenant)
    try:
        payment = service.create_payment(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return PaymentRecordResponse.model_validate(payment)


@router.get("/records", response_model=PaymentRecordListResponse)
def list_payment_records(
    request: Request,
    status: str | None = Query(None),
    payment_method: str | None = Query(None),
    currency: str | None = Query(None),
    payer_entity_id: UUID | None = Query(None),
    payee_entity_id: UUID | None = Query(None),
    financial_account_id: UUID | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> PaymentRecordListResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = PaymentRecordService(db, tenant)
    records, total = service.list_payments(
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

    return PaymentRecordListResponse(
        records=[PaymentRecordResponse.model_validate(r) for r in records],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/records/{payment_id}", response_model=PaymentRecordResponse)
def get_payment_record(
    request: Request,
    payment_id: UUID,
    db: Session = Depends(get_session),
) -> PaymentRecordResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = PaymentRecordService(db, tenant)
    try:
        payment = service.get_payment(payment_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return PaymentRecordResponse.model_validate(payment)


@router.patch("/records/{payment_id}", response_model=PaymentRecordResponse)
def update_payment_record(
    request: Request,
    payment_id: UUID,
    data: PaymentRecordUpdate,
    db: Session = Depends(get_session),
) -> PaymentRecordResponse:
    context, tenant, settings = _authorized_context(request, db, "payment.manage")
    _verify_csrf(request, db, context, settings)

    service = PaymentRecordService(db, tenant)
    try:
        payment = service.update_payment(payment_id, data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return PaymentRecordResponse.model_validate(payment)


@router.post("/records/{payment_id}/approve", response_model=PaymentRecordResponse)
def approve_payment_record(
    request: Request,
    payment_id: UUID,
    data: PaymentRecordApprove,
    db: Session = Depends(get_session),
) -> PaymentRecordResponse:
    context, tenant, settings = _authorized_context(request, db, "approval.decide")
    _verify_csrf(request, db, context, settings)

    service = PaymentRecordService(db, tenant)
    try:
        payment = service.approve_payment(payment_id, data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return PaymentRecordResponse.model_validate(payment)


@router.post("/records/{payment_id}/execute", response_model=PaymentRecordResponse)
def execute_payment_record(
    request: Request,
    payment_id: UUID,
    data: PaymentRecordExecute,
    db: Session = Depends(get_session),
) -> PaymentRecordResponse:
    context, tenant, settings = _authorized_context(request, db, "payment.manage")
    _verify_csrf(request, db, context, settings)

    service = PaymentRecordService(db, tenant)
    try:
        payment = service.execute_payment(payment_id, data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return PaymentRecordResponse.model_validate(payment)


@router.post(
    "/records/{payment_id}/allocate",
    response_model=PaymentAllocationResponse,
    status_code=status.HTTP_201_CREATED,
)
def allocate_payment(
    request: Request,
    payment_id: UUID,
    data: PaymentRecordAllocate,
    db: Session = Depends(get_session),
) -> PaymentAllocationResponse:
    context, tenant, settings = _authorized_context(request, db, "allocation.manage")
    _verify_csrf(request, db, context, settings)

    service = PaymentRecordService(db, tenant)
    try:
        allocation = service.allocate_payment(payment_id, data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return PaymentAllocationResponse.model_validate(allocation)


@router.delete("/records/{payment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_payment_record(
    request: Request,
    payment_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, settings = _authorized_context(request, db, "payment.manage")
    _verify_csrf(request, db, context, settings)

    service = PaymentRecordService(db, tenant)
    try:
        service.delete_payment(payment_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e


# =============================================================================
# BANK STATEMENTS
# =============================================================================


@router.post(
    "/bank-statements", response_model=BankStatementResponse, status_code=status.HTTP_201_CREATED
)
def create_bank_statement(
    request: Request,
    data: BankStatementCreate,
    db: Session = Depends(get_session),
) -> BankStatementResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = BankStatementService(db, tenant)
    try:
        statement = service.create_statement(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return BankStatementResponse.model_validate(statement)


@router.get("/bank-statements", response_model=BankStatementListResponse)
def list_bank_statements(
    request: Request,
    financial_account_id: UUID | None = Query(None),
    import_status: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> BankStatementListResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = BankStatementService(db, tenant)
    statements, total = service.list_statements(
        financial_account_id=financial_account_id,
        import_status=import_status,
        page=page,
        page_size=page_size,
    )

    return BankStatementListResponse(
        statements=[BankStatementResponse.model_validate(s) for s in statements],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/bank-statements/{statement_id}", response_model=BankStatementResponse)
def get_bank_statement(
    request: Request,
    statement_id: UUID,
    db: Session = Depends(get_session),
) -> BankStatementResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = BankStatementService(db, tenant)
    try:
        statement = service.get_statement(statement_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return BankStatementResponse.model_validate(statement)


@router.post(
    "/bank-statements/{statement_id}/import",
    response_model=BankStatementImportResponse,
    status_code=status.HTTP_201_CREATED,
)
def import_bank_statement(
    request: Request,
    statement_id: UUID,
    data: BankStatementImportCreate,
    db: Session = Depends(get_session),
) -> BankStatementImportResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    # Ensure statement_id matches
    data.bank_statement_id = statement_id

    service = BankStatementService(db, tenant)
    try:
        import_record = service.import_transactions(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return BankStatementImportResponse.model_validate(import_record)


@router.post(
    "/bank-statements/{statement_id}/transactions",
    response_model=list[BankTransactionResponse],
    status_code=status.HTTP_201_CREATED,
)
def add_bank_transactions(
    request: Request,
    statement_id: UUID,
    transactions: list[BankTransactionCreate],
    db: Session = Depends(get_session),
) -> list[BankTransactionResponse]:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = BankStatementService(db, tenant)
    try:
        created = service.add_transactions(statement_id, transactions)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return [BankTransactionResponse.model_validate(t) for t in created]


@router.patch(
    "/bank-statements/{statement_id}/import/complete",
    response_model=BankStatementImportResponse,
)
def complete_bank_statement_import(
    request: Request,
    statement_id: UUID,
    data: BankStatementImportComplete,
    db: Session = Depends(get_session),
) -> BankStatementImportResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = BankStatementService(db, tenant)
    try:
        import_record = service.complete_import(
            import_id=data.import_id,
            rows_processed=data.rows_processed,
            rows_succeeded=data.rows_succeeded,
            rows_failed=data.rows_failed,
            error=data.error,
            statement_id=statement_id,
        )
    except PayMatchServiceError as error:
        raise AppError(
            status=error.status,
            code=error.code,
            title=error.title,
            detail=error.detail,
        ) from error

    return BankStatementImportResponse.model_validate(import_record)


@router.get(
    "/bank-statements/{statement_id}/transactions", response_model=BankTransactionListResponse
)
def list_bank_transactions(
    request: Request,
    statement_id: UUID,
    is_reconciled: bool | None = Query(None),
    category_id: UUID | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_session),
) -> BankTransactionListResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = BankStatementService(db, tenant)
    transactions, total = service.list_transactions(
        bank_statement_id=statement_id,
        is_reconciled=is_reconciled,
        category_id=category_id,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )

    return BankTransactionListResponse(
        transactions=[BankTransactionResponse.model_validate(t) for t in transactions],
        total=total,
        page=page,
        page_size=page_size,
    )


# =============================================================================
# TRANSACTION CATEGORIES
# =============================================================================


@router.post(
    "/categories", response_model=TransactionCategoryResponse, status_code=status.HTTP_201_CREATED
)
def create_transaction_category(
    request: Request,
    data: TransactionCategoryCreate,
    db: Session = Depends(get_session),
) -> TransactionCategoryResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = TransactionCategoryService(db, tenant)
    try:
        category = service.create_category(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return TransactionCategoryResponse.model_validate(category)


@router.get("/categories", response_model=list[TransactionCategoryResponse])
def list_transaction_categories(
    request: Request,
    category_type: str | None = Query(None),
    is_active: bool | None = Query(True),
    parent_category_id: UUID | None = Query(None),
    include_system: bool = Query(True),
    db: Session = Depends(get_session),
) -> list[TransactionCategoryResponse]:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = TransactionCategoryService(db, tenant)
    categories = service.list_categories(
        category_type=category_type,
        is_active=is_active,
        parent_category_id=parent_category_id,
        include_system=include_system,
    )

    return [TransactionCategoryResponse.model_validate(c) for c in categories]


# =============================================================================
# CATEGORIZATION RULES (registered before /categories/{category_id})
# =============================================================================


@router.post(
    "/categories/rules",
    response_model=CategorizationRuleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_categorization_rule(
    request: Request,
    data: CategorizationRuleCreate,
    db: Session = Depends(get_session),
) -> CategorizationRuleResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = TransactionCategoryService(db, tenant)
    try:
        rule = service.create_rule(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return CategorizationRuleResponse.model_validate(rule)


@router.get("/categories/rules", response_model=tuple[list[CategorizationRuleResponse], int])
def list_categorization_rules(
    request: Request,
    category_id: UUID | None = Query(None),
    is_active: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_session),
) -> tuple[list[CategorizationRuleResponse], int]:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = TransactionCategoryService(db, tenant)
    rules, total = service.list_rules(
        category_id=category_id,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )

    return [CategorizationRuleResponse.model_validate(r) for r in rules], total


@router.get("/categories/rules/{rule_id}", response_model=CategorizationRuleResponse)
def get_categorization_rule(
    request: Request,
    rule_id: UUID,
    db: Session = Depends(get_session),
) -> CategorizationRuleResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = TransactionCategoryService(db, tenant)
    try:
        rule = service.get_rule(rule_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return CategorizationRuleResponse.model_validate(rule)


@router.patch("/categories/rules/{rule_id}", response_model=CategorizationRuleResponse)
def update_categorization_rule(
    request: Request,
    rule_id: UUID,
    data: CategorizationRuleUpdate,
    db: Session = Depends(get_session),
) -> CategorizationRuleResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = TransactionCategoryService(db, tenant)
    try:
        rule = service.update_rule(rule_id, data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return CategorizationRuleResponse.model_validate(rule)


@router.delete("/categories/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_categorization_rule(
    request: Request,
    rule_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = TransactionCategoryService(db, tenant)
    try:
        service.delete_rule(rule_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e


@router.get("/categories/{category_id}", response_model=TransactionCategoryResponse)
def get_transaction_category(
    request: Request,
    category_id: UUID,
    db: Session = Depends(get_session),
) -> TransactionCategoryResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = TransactionCategoryService(db, tenant)
    try:
        category = service.get_category(category_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return TransactionCategoryResponse.model_validate(category)


@router.patch("/categories/{category_id}", response_model=TransactionCategoryResponse)
def update_transaction_category(
    request: Request,
    category_id: UUID,
    data: TransactionCategoryUpdate,
    db: Session = Depends(get_session),
) -> TransactionCategoryResponse:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = TransactionCategoryService(db, tenant)
    try:
        category = service.update_category(category_id, data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return TransactionCategoryResponse.model_validate(category)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction_category(
    request: Request,
    category_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = TransactionCategoryService(db, tenant)
    try:
        service.delete_category(category_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e


# =============================================================================
# RECONCILIATION
# =============================================================================


@router.post(
    "/reconciliation/sessions",
    response_model=ReconciliationSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reconciliation_session(
    request: Request,
    data: ReconciliationSessionCreate,
    db: Session = Depends(get_session),
) -> ReconciliationSessionResponse:
    context, tenant, settings = _authorized_context(request, db, "reconciliation.run")
    _verify_csrf(request, db, context, settings)

    service = ReconciliationService(db, tenant)
    try:
        session = service.create_session(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return ReconciliationSessionResponse.model_validate(session)


@router.get(
    "/reconciliation/sessions", response_model=tuple[list[ReconciliationSessionResponse], int]
)
def list_reconciliation_sessions(
    request: Request,
    financial_account_id: UUID | None = Query(None),
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> tuple[list[ReconciliationSessionResponse], int]:
    context, tenant, settings = _authorized_context(request, db, "reconciliation.run")

    service = ReconciliationService(db, tenant)
    sessions, total = service.list_sessions(
        financial_account_id=financial_account_id,
        status=status,
        page=page,
        page_size=page_size,
    )

    return [ReconciliationSessionResponse.model_validate(s) for s in sessions], total


@router.get("/reconciliation/sessions/{session_id}", response_model=ReconciliationSessionResponse)
def get_reconciliation_session(
    request: Request,
    session_id: UUID,
    db: Session = Depends(get_session),
) -> ReconciliationSessionResponse:
    context, tenant, settings = _authorized_context(request, db, "reconciliation.run")

    service = ReconciliationService(db, tenant)
    try:
        session = service.get_session(session_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return ReconciliationSessionResponse.model_validate(session)


@router.post(
    "/reconciliation/sessions/{session_id}/run", response_model=ReconciliationSessionResponse
)
def run_reconciliation(
    request: Request,
    session_id: UUID,
    db: Session = Depends(get_session),
) -> ReconciliationSessionResponse:
    context, tenant, settings = _authorized_context(request, db, "reconciliation.run")
    _verify_csrf(request, db, context, settings)

    service = ReconciliationService(db, tenant)
    try:
        session = service.run_reconciliation(session_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return ReconciliationSessionResponse.model_validate(session)


@router.get(
    "/reconciliation/sessions/{session_id}/matches",
    response_model=tuple[list[ReconciliationMatchResponse], int],
)
def list_reconciliation_matches(
    request: Request,
    session_id: UUID,
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_session),
) -> tuple[list[ReconciliationMatchResponse], int]:
    context, tenant, settings = _authorized_context(request, db, "reconciliation.run")

    service = ReconciliationService(db, tenant)
    matches, total = service.list_matches(
        session_id=session_id,
        status=status,
        page=page,
        page_size=page_size,
    )

    return [ReconciliationMatchResponse.model_validate(m) for m in matches], total


@router.post(
    "/reconciliation/matches/{match_id}/confirm", response_model=ReconciliationMatchResponse
)
def confirm_reconciliation_match(
    request: Request,
    match_id: UUID,
    db: Session = Depends(get_session),
) -> ReconciliationMatchResponse:
    context, tenant, settings = _authorized_context(request, db, "reconciliation.decide")
    _verify_csrf(request, db, context, settings)

    service = ReconciliationService(db, tenant)
    try:
        match = service.confirm_match(match_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return ReconciliationMatchResponse.model_validate(match)


@router.post(
    "/reconciliation/matches/{match_id}/reject", response_model=ReconciliationMatchResponse
)
def reject_reconciliation_match(
    request: Request,
    match_id: UUID,
    db: Session = Depends(get_session),
) -> ReconciliationMatchResponse:
    context, tenant, settings = _authorized_context(request, db, "reconciliation.decide")
    _verify_csrf(request, db, context, settings)

    service = ReconciliationService(db, tenant)
    try:
        match = service.reject_match(match_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return ReconciliationMatchResponse.model_validate(match)


@router.get(
    "/reconciliation/sessions/{session_id}/exceptions",
    response_model=list[ReconciliationExceptionResponse],
)
def list_reconciliation_exceptions(
    request: Request,
    session_id: UUID,
    resolved: bool | None = Query(None),
    db: Session = Depends(get_session),
) -> list[ReconciliationExceptionResponse]:
    context, tenant, settings = _authorized_context(request, db, "reconciliation.run")

    service = ReconciliationService(db, tenant)
    exceptions = service._repo.list_exceptions(
        tenant.organization_id,
        session_id=session_id,
        resolved=resolved,
    )

    return [ReconciliationExceptionResponse.model_validate(e) for e in exceptions]


# =============================================================================
# SETTLEMENT & EXCEPTIONS
# =============================================================================


@router.post(
    "/settlement/verify",
    response_model=SettlementRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def verify_settlement(
    request: Request,
    data: SettlementRecordCreate,
    db: Session = Depends(get_session),
) -> SettlementRecordResponse:
    context, tenant, settings = _authorized_context(request, db, "reconciliation.decide")
    _verify_csrf(request, db, context, settings)

    service = SettlementService(db, tenant)
    try:
        settlement = service.verify_settlement(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return SettlementRecordResponse.model_validate(settlement)


@router.post("/refunds", response_model=RefundRecordResponse, status_code=status.HTTP_201_CREATED)
def create_refund(
    request: Request,
    data: RefundRecordCreate,
    db: Session = Depends(get_session),
) -> RefundRecordResponse:
    context, tenant, settings = _authorized_context(request, db, "payment.manage")
    _verify_csrf(request, db, context, settings)

    service = SettlementService(db, tenant)
    try:
        refund = service.create_refund(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return RefundRecordResponse.model_validate(refund)


@router.post(
    "/reversals", response_model=ReversalRecordResponse, status_code=status.HTTP_201_CREATED
)
def create_reversal(
    request: Request,
    data: ReversalRecordCreate,
    db: Session = Depends(get_session),
) -> ReversalRecordResponse:
    context, tenant, settings = _authorized_context(request, db, "payment.manage")
    _verify_csrf(request, db, context, settings)

    service = SettlementService(db, tenant)
    try:
        reversal = service.create_reversal(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return ReversalRecordResponse.model_validate(reversal)


@router.post(
    "/chargebacks", response_model=ChargebackRecordResponse, status_code=status.HTTP_201_CREATED
)
def create_chargeback(
    request: Request,
    data: ChargebackRecordCreate,
    db: Session = Depends(get_session),
) -> ChargebackRecordResponse:
    context, tenant, settings = _authorized_context(request, db, "payment.manage")
    _verify_csrf(request, db, context, settings)

    service = SettlementService(db, tenant)
    try:
        chargeback = service.create_chargeback(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return ChargebackRecordResponse.model_validate(chargeback)


# =============================================================================
# PAYMENT EVIDENCE
# =============================================================================


@router.post(
    "/evidence", response_model=EvidenceMappingResponse, status_code=status.HTTP_201_CREATED
)
def create_evidence_mapping(
    request: Request,
    data: EvidenceMappingCreate,
    db: Session = Depends(get_session),
) -> EvidenceMappingResponse:
    context, tenant, settings = _authorized_context(request, db, "discrepancy.resolve")
    _verify_csrf(request, db, context, settings)

    service = PaymentEvidenceService(db, tenant)
    try:
        mapping = service.create_mapping(data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return EvidenceMappingResponse.model_validate(mapping)


@router.patch("/evidence/mappings/{mapping_id}", response_model=EvidenceMappingResponse)
def update_evidence_mapping(
    request: Request,
    mapping_id: UUID,
    data: EvidenceMappingUpdate,
    db: Session = Depends(get_session),
) -> EvidenceMappingResponse:
    context, tenant, settings = _authorized_context(request, db, "discrepancy.resolve")
    _verify_csrf(request, db, context, settings)

    service = PaymentEvidenceService(db, tenant)
    try:
        mapping = service.update_mapping(mapping_id, data)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return EvidenceMappingResponse.model_validate(mapping)


# =============================================================================
# AUDIT & DASHBOARD
# =============================================================================


@router.get("/audit", response_model=tuple[list[PaymentAuditEventResponse], int])
def list_audit_events(
    request: Request,
    entity_type: str | None = Query(None),
    entity_id: UUID | None = Query(None),
    actor_user_id: UUID | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_session),
) -> tuple[list[PaymentAuditEventResponse], int]:
    context, tenant, settings = _authorized_context(request, db, "audit.read")

    repo = PaymentAuditRepository(db)
    events, total = repo.get_audit_events(
        tenant.organization_id,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_user_id=actor_user_id,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )

    return [PaymentAuditEventResponse.model_validate(e) for e in events], total


@router.get(
    "/status-history/{entity_type}/{entity_id}", response_model=list[PaymentStatusHistoryResponse]
)
def get_status_history(
    request: Request,
    entity_type: str,
    entity_id: UUID,
    db: Session = Depends(get_session),
) -> list[PaymentStatusHistoryResponse]:
    context, tenant, settings = _authorized_context(request, db, "audit.read")

    repo = PaymentAuditRepository(db)
    history = repo.get_status_history(tenant.organization_id, entity_type, entity_id)

    return [PaymentStatusHistoryResponse.model_validate(h) for h in history]


@router.get("/dashboard", response_model=PayMatchDashboardResponse)
def get_dashboard(
    request: Request,
    db: Session = Depends(get_session),
) -> PayMatchDashboardResponse:
    context, tenant, settings = _authorized_context(request, db, "payments.dashboard.view")

    service = PayMatchDashboardService(db, tenant)
    data = service.get_dashboard_data()

    return PayMatchDashboardResponse(**data)


# =============================================================================
# CONFIGURATION
# =============================================================================


@router.get("/config", response_model=dict)
def get_paymatch_configuration(
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Get current PayMatch configuration."""
    context, tenant, settings = _authorized_context(request, db, "policy.configure")
    config = _get_paymatch_config()
    return config.model_dump(mode="json")


# =============================================================================
# FEE RECONCILIATION (P11-030)
# =============================================================================


@router.post("/fees/detect", response_model=list[BankTransactionResponse])
def detect_fees(
    request: Request,
    bank_statement_id: UUID = Query(...),
    fee_category_name: str = Query("Bank Fees"),
    db: Session = Depends(get_session),
) -> list[BankTransactionResponse]:
    """Detect and categorize bank fees in a statement."""
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = FeeReconciliationService(db, tenant)
    try:
        fees = service.detect_fees_in_transactions(bank_statement_id, fee_category_name)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return [BankTransactionResponse.model_validate(t) for t in fees]


@router.get("/fees/net-settlement", response_model=dict)
def calculate_net_settlement(
    request: Request,
    payment_id: UUID = Query(...),
    bank_transaction_id: UUID = Query(...),
    db: Session = Depends(get_session),
) -> dict:
    """Calculate net settlement amount (gross - fees)."""
    context, tenant, settings = _authorized_context(request, db, "reconciliation.decide")

    service = FeeReconciliationService(db, tenant)
    try:
        result = service.calculate_net_settlement(payment_id, bank_transaction_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return result


@router.post("/fees/allocate", response_model=dict)
def allocate_fees(
    request: Request,
    payment_id: UUID,
    fee_allocations: list[dict[str, Any]],
    db: Session = Depends(get_session),
) -> dict:
    """Allocate detected fees to a payment record."""
    context, tenant, settings = _authorized_context(request, db, "allocation.manage")
    _verify_csrf(request, db, context, settings)

    service = FeeReconciliationService(db, tenant)
    try:
        result = service.reconcile_fees_for_payment(payment_id, fee_allocations)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return result


@router.get("/fees/report", response_model=dict)
def get_fee_report(
    request: Request,
    start_date: datetime = Query(...),
    end_date: datetime = Query(...),
    financial_account_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
) -> dict:
    """Generate fee reconciliation report for a period."""
    context, tenant, settings = _authorized_context(request, db, "report.read")

    service = FeeReconciliationService(db, tenant)
    try:
        result = service.get_fee_report(start_date, end_date, financial_account_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return result


# =============================================================================
# TRANSACTION INVESTIGATION (P11-031)
# =============================================================================


@router.get("/investigation/unidentified", response_model=tuple[list[BankTransactionResponse], int])
def get_unidentified_transactions(
    request: Request,
    financial_account_id: UUID | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    min_amount: Decimal | None = Query(None),
    max_amount: Decimal | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> tuple[list[BankTransactionResponse], int]:
    """Get transactions that are not categorized or reconciled."""
    context, tenant, settings = _authorized_context(request, db, "discrepancy.investigate")

    service = TransactionInvestigationService(db, tenant)
    try:
        transactions, total = service.get_unidentified_transactions(
            financial_account_id=financial_account_id,
            start_date=start_date,
            end_date=end_date,
            min_amount=min_amount,
            max_amount=max_amount,
            page=page,
            page_size=page_size,
        )
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return [BankTransactionResponse.model_validate(t) for t in transactions], total


@router.get("/investigation/search", response_model=tuple[list[BankTransactionResponse], int])
def search_transactions(
    request: Request,
    q: str = Query(..., min_length=1, alias="query"),
    financial_account_id: UUID | None = Query(None),
    date_from: datetime | None = Query(None),
    date_to: datetime | None = Query(None),
    amount_min: Decimal | None = Query(None),
    amount_max: Decimal | None = Query(None),
    direction: BankTransactionDirection | None = Query(None),
    is_reconciled: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> tuple[list[BankTransactionResponse], int]:
    """Full-text search across transaction fields."""
    context, tenant, settings = _authorized_context(request, db, "discrepancy.investigate")

    service = TransactionInvestigationService(db, tenant)
    try:
        transactions, total = service.search_transactions(
            query=q,
            financial_account_id=financial_account_id,
            date_from=date_from,
            date_to=date_to,
            amount_min=amount_min,
            amount_max=amount_max,
            direction=direction,
            is_reconciled=is_reconciled,
            page=page,
            page_size=page_size,
        )
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return [BankTransactionResponse.model_validate(t) for t in transactions], total


@router.get("/investigation/summary", response_model=dict)
def get_investigation_summary(
    request: Request,
    financial_account_id: UUID | None = Query(None),
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_session),
) -> dict:
    """Get summary of investigation workload."""
    context, tenant, settings = _authorized_context(request, db, "discrepancy.investigate")

    service = TransactionInvestigationService(db, tenant)
    try:
        result = service.get_investigation_summary(financial_account_id, days)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return result


@router.get("/investigation/suggest/{transaction_id}", response_model=list[dict])
def suggest_matches(
    request: Request,
    transaction_id: UUID,
    max_suggestions: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_session),
) -> list[dict]:
    """Get suggested payment/obligation matches for an unidentified transaction."""
    context, tenant, settings = _authorized_context(request, db, "discrepancy.investigate")

    service = TransactionInvestigationService(db, tenant)
    try:
        suggestions = service.suggest_matches(transaction_id, max_suggestions)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return suggestions


@router.post(
    "/investigation/match",
    response_model=EvidenceMappingResponse,
    status_code=status.HTTP_201_CREATED,
)
def manual_match_transaction(
    request: Request,
    transaction_id: UUID,
    target_type: str = Query(..., pattern="^(payment_record|payment_obligation)$"),
    target_id: UUID = Query(...),
    notes: str | None = Query(None),
    db: Session = Depends(get_session),
) -> EvidenceMappingResponse:
    """Manually match a transaction to a payment or obligation."""
    context, tenant, settings = _authorized_context(request, db, "discrepancy.resolve")
    _verify_csrf(request, db, context, settings)

    service = TransactionInvestigationService(db, tenant)
    try:
        mapping = service.manual_match_transaction(
            transaction_id=transaction_id,
            target_type=target_type,
            target_id=target_id,
            user_id=context.user_id,
            notes=notes,
        )
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return EvidenceMappingResponse.model_validate(mapping)


@router.post("/investigation/bulk-categorize", response_model=dict)
def bulk_categorize(
    request: Request,
    transaction_ids: list[UUID],
    category_id: UUID,
    db: Session = Depends(get_session),
) -> dict:
    """Bulk categorize multiple transactions."""
    context, tenant, settings = _authorized_context(request, db, "financial.adjust")
    _verify_csrf(request, db, context, settings)

    service = TransactionInvestigationService(db, tenant)
    try:
        result = service.bulk_categorize(transaction_ids, category_id, context.user_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return result


# =============================================================================
# SETTLEMENT VERIFICATION (P11-028)
# =============================================================================


@router.post(
    "/settlement/verify-with-evidence",
    response_model=SettlementRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def verify_settlement_with_evidence(
    request: Request,
    payment_id: UUID,
    bank_transaction_id: UUID,
    evidence_ids: list[UUID],
    notes: str | None = Query(None),
    db: Session = Depends(get_session),
) -> SettlementRecordResponse:
    """Verify settlement with multiple evidence documents."""
    context, tenant, settings = _authorized_context(request, db, "reconciliation.decide")
    _verify_csrf(request, db, context, settings)

    service = SettlementVerificationService(db, tenant)
    try:
        settlement = service.verify_settlement_with_evidence(
            payment_id=payment_id,
            bank_transaction_id=bank_transaction_id,
            evidence_ids=evidence_ids,
            notes=notes,
        )
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return SettlementRecordResponse.model_validate(settlement)


@router.get("/settlement/status/{payment_id}", response_model=dict)
def get_settlement_status(
    request: Request,
    payment_id: UUID,
    db: Session = Depends(get_session),
) -> dict:
    """Get detailed settlement status for a payment."""
    context, tenant, settings = _authorized_context(request, db, "financial.read")

    service = SettlementVerificationService(db, tenant)
    try:
        result = service.get_settlement_status(payment_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return result


@router.post("/settlement/dispute/{settlement_id}", response_model=SettlementRecordResponse)
def dispute_settlement(
    request: Request,
    settlement_id: UUID,
    reason: str = Query(..., min_length=1),
    db: Session = Depends(get_session),
) -> SettlementRecordResponse:
    """Dispute a previously verified settlement."""
    context, tenant, settings = _authorized_context(request, db, "discrepancy.investigate")
    _verify_csrf(request, db, context, settings)

    service = SettlementVerificationService(db, tenant)
    try:
        settlement = service.dispute_settlement(settlement_id, reason, context.user_id)
    except PayMatchServiceError as e:
        raise AppError(status=e.status, code=e.code, title=e.title, detail=e.detail) from e

    return SettlementRecordResponse.model_validate(settlement)


# =============================================================================
# METRICS & OBSERVABILITY (P11-040)
# =============================================================================


@router.get("/metrics", response_class=PlainTextResponse)
def get_paymatch_metrics(
    request: Request,
    db: Session = Depends(get_session),
) -> PlainTextResponse:
    """Expose Prometheus metrics for PayMatch."""
    context, tenant, settings = _authorized_context(request, db, "report.read")

    # Update gauges before exposing metrics
    from invoicetruth.paymatch.metrics import update_gauges_from_db

    update_gauges_from_db(db, str(tenant.organization_id))

    from invoicetruth.paymatch.metrics import generate_paymatch_metrics, get_metrics_content_type

    return PlainTextResponse(
        content=generate_paymatch_metrics().decode("utf-8"),
        media_type=get_metrics_content_type(),
    )


@router.get("/health", response_model=dict)
def get_paymatch_health(
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Health check for PayMatch module."""
    context, tenant, settings = _authorized_context(request, db, "payments.dashboard.view")

    from invoicetruth.paymatch.metrics import check_paymatch_health

    health = check_paymatch_health(db, str(tenant.organization_id))

    return health
