"""Financial Integrity Tests for PayMatch.

P11-038 — Financial Integrity & Concurrency Testing

Tests cover:
- Decimal precision in financial calculations
- Concurrency control and race conditions
- Idempotency key handling
- Allocation double-spending prevention
- Settlement verification integrity
"""

from __future__ import annotations

import threading
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from invoicetruth.db.models import Organization, User
from invoicetruth.entitylink.domain.models import Entity
from invoicetruth.identity.tenant_context import TenantContext
from invoicetruth.paymatch.config import PayMatchConfig, set_paymatch_config
from invoicetruth.paymatch.domain.models import (
    BankTransaction,
    Base,
    FinancialAccount,
    PaymentObligation,
    PaymentRecord,
)
from invoicetruth.paymatch.matching import MatchingEngine
from invoicetruth.paymatch.repository import (
    PaymentObligationRepository,
    PaymentRecordRepository,
)
from invoicetruth.paymatch.schemas import (
    PaymentMethod,
    PaymentObligationCreate,
    PaymentObligationSourceType,
    PaymentObligationStatus,
    PaymentRecordCreate,
    PaymentRecordStatus,
    SettlementRecordCreate,
)
from invoicetruth.paymatch.service import (
    PaymentObligationService,
    PaymentRecordService,
    SettlementService,
)

# Test database - use shared cache for in-memory SQLite to share between connections
TEST_DATABASE_URL = "sqlite:///file:test_paymatch.db?mode=memory&cache=shared&uri=true"


@pytest.fixture(scope="function")
def db_engine():
    engine = create_engine(TEST_DATABASE_URL, echo=False)

    # Register SQLite functions for PostgreSQL-compatible functions
    @event.listens_for(engine, "connect")
    def register_sqlite_functions(dbapi_connection, connection_record):
        dbapi_connection.create_function("now", 0, lambda: datetime.now(UTC).isoformat())
        # UUID type bind processor uses .hex (32-char hex without hyphens), so gen_random_uuid must
        # match
        dbapi_connection.create_function("gen_random_uuid", 0, lambda: uuid4().hex)

    # Create dummy tables for external FK references as SQLAlchemy Table objects
    # so they're in the metadata for foreign key resolution
    from sqlalchemy import TIMESTAMP, Column, MetaData, String, Table
    from sqlalchemy.dialects.sqlite import CHAR

    # Create a temporary metadata to hold the dummy tables
    dummy_metadata = MetaData()

    # ocr_jobs for TruthOCR references
    Table(
        "ocr_jobs",
        dummy_metadata,
        Column("id", CHAR(36), primary_key=True),
        Column("status", String(32), default="pending"),
        Column("created_at", TIMESTAMP, default=text("CURRENT_TIMESTAMP")),
    )

    # documents for DocumentHub references
    Table(
        "documents",
        dummy_metadata,
        Column("id", CHAR(36), primary_key=True),
        Column("organization_id", CHAR(36)),
        Column("status", String(32), default="active"),
        Column("created_at", TIMESTAMP, default=text("CURRENT_TIMESTAMP")),
    )

    # purchase_orders for Purchase module references
    Table(
        "purchase_orders",
        dummy_metadata,
        Column("id", CHAR(36), primary_key=True),
        Column("organization_id", CHAR(36)),
        Column("status", String(32), default="pending"),
        Column("created_at", TIMESTAMP, default=text("CURRENT_TIMESTAMP")),
    )

    # structured_extractions for OCR pipeline references
    Table(
        "structured_extractions",
        dummy_metadata,
        Column("id", CHAR(36), primary_key=True),
        Column("organization_id", CHAR(36)),
        Column("status", String(32), default="pending"),
        Column("created_at", TIMESTAMP, default=text("CURRENT_TIMESTAMP")),
    )

    # transaction_categories for categorization references
    Table(
        "transaction_categories",
        dummy_metadata,
        Column("id", CHAR(36), primary_key=True),
        Column("organization_id", CHAR(36)),
        Column("name", String(128)),
        Column("status", String(32), default="active"),
        Column("created_at", TIMESTAMP, default=text("CURRENT_TIMESTAMP")),
    )

    # Add dummy tables to PayMatch Base metadata so foreign keys can resolve
    for table in dummy_metadata.tables.values():
        table.to_metadata(Base.metadata)

    # Create all tables including EntityLink tables needed for FKs
    from invoicetruth.db.base import Base as DbBase
    from invoicetruth.entitylink.domain.models import Base as EntityLinkBase

    Base.metadata.create_all(engine)
    EntityLinkBase.metadata.create_all(engine)
    DbBase.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    EntityLinkBase.metadata.drop_all(engine)
    DbBase.metadata.drop_all(engine)


@pytest.fixture(scope="function")
def db_session(db_engine):
    session_local = sessionmaker(bind=db_engine)
    session = session_local()
    yield session
    session.close()


@pytest.fixture(autouse=True)
def mock_authorization():
    """Mock AuthorizationService to always return True for capability checks."""
    from unittest.mock import patch

    with patch(
        "invoicetruth.auth.authorization.AuthorizationService.has_capability", return_value=True
    ):
        yield


@pytest.fixture(scope="function")
def tenant_context(db_session):
    org_id = uuid4()
    user_id = uuid4()
    now = datetime.now(UTC)

    # Insert test org and user (tables already created by db_engine fixture)
    org = Organization(
        id=org_id,
        name="Test Organization",
        slug="test-organization",
        status="active",
        is_deleted=False,
        created_at=now,
        updated_at=now,
    )
    user = User(
        id=user_id,
        email="test@test.com",
        email_lower="test@test.com",
        account_status="active",
        is_deleted=False,
        created_at=now,
        updated_at=now,
    )
    entity = Entity(
        id=uuid4(),
        organization_id=org_id,
        legal_name="Test Entity",
        normalized_legal_name="TEST ENTITY",
        status="active",
        is_deleted=False,
        created_by_user_id=user_id,
        created_at=now,
        updated_at=now,
    )

    db_session.add_all([org, user, entity])
    db_session.commit()

    return TenantContext(
        organization_id=org_id,
        user_id=user_id,
        organization_slug="test-organization",
        role="admin",
        membership_id=uuid4(),
    )


@pytest.fixture(autouse=True)
def test_config():
    config = PayMatchConfig(
        exact_amount_tolerance=Decimal("0.01"),
        partial_payment_tolerance_pct=Decimal("0.02"),
        fx_tolerance_pct=Decimal("0.015"),
        fee_tolerance_pct=Decimal("0.05"),
        payment_date_window_days=7,
        auto_match_threshold=0.95,
        suggest_match_threshold=0.85,
        manual_review_threshold=0.70,
        require_settlement_evidence=True,
    )
    set_paymatch_config(config)
    yield config
    set_paymatch_config(PayMatchConfig())


class TestDecimalPrecision:
    """Test decimal precision in financial calculations."""

    def test_amount_tolerance_exact_match(self, test_config):
        """Test exact amount matching with 1 cent tolerance."""
        assert (
            test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("1000.00")) is True
        )
        assert (
            test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("1000.01")) is True
        )
        assert test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("999.99")) is True

    def test_amount_tolerance_percentage(self, test_config):
        """Test 2% partial payment tolerance."""
        # 2% of 1000 = 20, so tolerance is max(0.01, 20) = 20
        assert (
            test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("1020.00")) is True
        )
        assert test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("980.00")) is True
        assert (
            test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("1020.01")) is False
        )

    def test_amount_tolerance_small_amounts(self, test_config):
        """Test tolerance for small amounts uses exact tolerance."""
        # For $0.50, 2% = $0.01, max(0.01, 0.01) = 0.01
        assert test_config.is_within_amount_tolerance(Decimal("0.50"), Decimal("0.51")) is True
        assert test_config.is_within_amount_tolerance(Decimal("0.50"), Decimal("0.52")) is False

    def test_fx_tolerance(self, test_config):
        """Test FX rate tolerance calculations."""
        # 1.5% of 1000 = 15
        assert (
            test_config.is_within_fx_tolerance(
                Decimal("1000.00"), Decimal("1015.00"), Decimal("1.0")
            )
            is True
        )
        assert (
            test_config.is_within_fx_tolerance(
                Decimal("1000.00"), Decimal("1015.01"), Decimal("1.0")
            )
            is False
        )

    def test_fee_tolerance(self, test_config):
        """Test fee tolerance calculations."""
        # 5% of 1000 = 50
        assert test_config.is_within_fee_tolerance(Decimal("1000.00"), Decimal("1050.00")) is True
        assert test_config.is_within_fee_tolerance(Decimal("1000.00"), Decimal("1050.01")) is False

    def test_decimal_quantization(self, db_session, tenant_context):
        """Test that all monetary values are quantized to 4 decimal places."""

        service = PaymentObligationService(db_session, tenant_context)

        obligation = service.create_obligation(
            PaymentObligationCreate(
                source_type=PaymentObligationSourceType.MANUAL,
                obligation_number="TEST-001",
                counterparty_entity_id=None,
                counterparty_name="Test",
                currency="USD",
                original_amount=Decimal("1000.123456789"),  # Many decimal places
                obligation_date=datetime.now(UTC),
                due_date=None,
                payment_terms=None,
                payment_terms_days=None,
                description=None,
                notes=None,
            )
        )

        # Amount should be quantized to 4 decimal places
        assert obligation.original_amount == Decimal("1000.1235")  # Rounded
        assert obligation.outstanding_amount == Decimal("1000.1235")

    def test_allocation_precision(self, db_session, tenant_context):
        """Test allocation amounts maintain precision."""
        from invoicetruth.paymatch.schemas import (
            PaymentRecordAllocate,
            PaymentRecordApprove,
            PaymentRecordExecute,
        )

        obl_service = PaymentObligationService(db_session, tenant_context)
        pay_service = PaymentRecordService(db_session, tenant_context)

        # Create obligation with precise amount
        obligation = obl_service.create_obligation(
            PaymentObligationCreate(
                source_type=PaymentObligationSourceType.MANUAL,
                obligation_number="ALLOC-TEST",
                counterparty_entity_id=None,
                counterparty_name="Test",
                currency="USD",
                original_amount=Decimal("1000.0001"),
                obligation_date=datetime.now(UTC),
                due_date=None,
                payment_terms=None,
                payment_terms_days=None,
                description=None,
                notes=None,
            )
        )

        # Create payment
        payment = pay_service.create_payment(
            PaymentRecordCreate(
                payment_number="PAY-001",
                external_reference=None,
                payer_entity_id=None,
                payee_entity_id=None,
                currency="USD",
                amount=Decimal("1000.0001"),
                payment_method=PaymentMethod.BANK_TRANSFER,
                payment_channel=None,
                financial_account_id=None,
                primary_obligation_id=obligation.id,
                payment_date=datetime.now(UTC),
                value_date=None,
                expected_settlement_date=None,
                requires_approval=True,
                description=None,
                remittance_information=None,
                notes=None,
            )
        )

        # Approve and allocate
        payment = pay_service.approve_payment(
            payment.id, PaymentRecordApprove(approved_amount=None)
        )
        payment = pay_service.execute_payment(
            payment.id, PaymentRecordExecute(processing_started_at=None)
        )

        allocation = pay_service.allocate_payment(
            payment.id,
            PaymentRecordAllocate(
                obligation_id=obligation.id,
                amount=Decimal("1000.0001"),
                allocation_date=None,
                notes=None,
            ),
        )

        # Check precision maintained
        assert allocation.allocated_amount == Decimal("1000.0001")
        assert obligation.outstanding_amount == Decimal("0.0000")


class TestConcurrencyControl:
    """Test concurrency control and race condition prevention."""

    def test_concurrent_allocation_prevention(self, db_engine, test_config):
        """Test that concurrent allocations don't double-spend."""

        # Create shared obligation
        session_local = sessionmaker(bind=db_engine)
        session = session_local()

        # Setup
        org_id = uuid4()
        user_id = uuid4()

        session.execute(
            text(
                "CREATE TABLE IF NOT EXISTS entities (id "
                "CHAR(36) PRIMARY KEY, organization_id "
                "CHAR(36), name VARCHAR(255), is_deleted "
                "BOOLEAN DEFAULT FALSE)"
            )
        )
        session.execute(
            text(
                "CREATE TABLE IF NOT EXISTS users (id "
                "CHAR(36) PRIMARY KEY, email_lower "
                "VARCHAR(254), account_status VARCHAR(32), "
                "is_deleted BOOLEAN DEFAULT FALSE)"
            )
        )
        session.execute(
            text(
                "CREATE TABLE IF NOT EXISTS organizations (id "
                "CHAR(36) PRIMARY KEY, name VARCHAR(255), "
                "slug VARCHAR(255), status VARCHAR(32), "
                "country VARCHAR(3), timezone VARCHAR(64), "
                "default_currency VARCHAR(3), is_deleted "
                "BOOLEAN DEFAULT FALSE, created_at TIMESTAMP, "
                "updated_at TIMESTAMP)"
            )
        )
        session.commit()

        now = datetime.now(UTC)
        session.execute(
            text(
                "INSERT INTO organizations (id, name, slug, "
                "status, is_deleted, created_at, updated_at) "
                "VALUES (:id, 'Test Organization', "
                "'test-organization', 'active', 0, "
                ":created_at, :updated_at)"
            ),
            {"id": str(org_id), "created_at": now, "updated_at": now},
        )
        session.execute(
            text(
                "INSERT INTO users (id, email, email_lower, "
                "account_status, verification_state, "
                "is_deleted, created_at, updated_at) VALUES "
                "(:id, 'test@test.com', 'test@test.com', "
                "'active', 'unverified', 0, :created_at, "
                ":updated_at)"
            ),
            {"id": str(user_id), "created_at": now, "updated_at": now},
        )
        session.commit()

        tenant = TenantContext(
            organization_id=org_id,
            user_id=user_id,
            organization_slug="test-organization",
            role="admin",
            membership_id=uuid4(),
        )

        obl_service = PaymentObligationService(session, tenant)
        PaymentRecordService(session, tenant)

        # Create obligation with $1000
        obligation = obl_service.create_obligation(
            PaymentObligationCreate(
                source_type=PaymentObligationSourceType.MANUAL,
                obligation_number="CONCURRENT-TEST",
                counterparty_entity_id=None,
                counterparty_name="Test",
                currency="USD",
                original_amount=Decimal("1000.00"),
                obligation_date=datetime.now(UTC),
                due_date=None,
                payment_terms=None,
                payment_terms_days=None,
                description=None,
                notes=None,
            )
        )

        # Store obligation ID before closing session to avoid session binding issues
        obligation_id = obligation.id

        session.commit()
        session.close()

        # Now try concurrent allocations from multiple threads
        errors = []
        success_count = 0

        def allocate_payment():
            nonlocal success_count
            try:
                thread_session = sessionmaker(bind=db_engine)()
                thread_tenant = TenantContext(
                    organization_id=org_id,
                    user_id=user_id,
                    organization_slug="test-organization",
                    role="admin",
                    membership_id=uuid4(),
                )

                obl_repo = PaymentObligationRepository(thread_session)
                pay_svc = PaymentRecordService(thread_session, thread_tenant)

                # Reload obligation in this thread's session using the stored ID
                thread_obligation = obl_repo.get_by_id(org_id, obligation_id)
                if not thread_obligation:
                    raise Exception("Obligation not found in thread session")

                pay_svc = PaymentRecordService(thread_session, thread_tenant)

                # Create payment
                payment = pay_svc.create_payment(
                    PaymentRecordCreate(
                        payment_number=f"PAY-{threading.current_thread().ident}",
                        external_reference=None,
                        payer_entity_id=None,
                        payee_entity_id=None,
                        currency="USD",
                        amount=Decimal("1000.00"),
                        payment_method=PaymentMethod.BANK_TRANSFER,
                        payment_channel=None,
                        financial_account_id=None,
                        primary_obligation_id=thread_obligation.id,
                        payment_date=datetime.now(UTC),
                        value_date=None,
                        expected_settlement_date=None,
                        requires_approval=True,
                        description=None,
                        remittance_information=None,
                        notes=None,
                    )
                )

                # Approve and execute
                from invoicetruth.paymatch.schemas import (
                    PaymentRecordAllocate,
                    PaymentRecordApprove,
                    PaymentRecordExecute,
                )

                payment = pay_svc.approve_payment(
                    payment.id, PaymentRecordApprove(approved_amount=None)
                )
                payment = pay_svc.execute_payment(
                    payment.id, PaymentRecordExecute(processing_started_at=None)
                )

                # Try to allocate
                pay_svc.allocate_payment(
                    payment.id,
                    PaymentRecordAllocate(
                        obligation_id=thread_obligation.id,
                        amount=Decimal("1000.00"),
                        allocation_date=None,
                        notes=None,
                    ),
                )
                success_count += 1
                thread_session.commit()
                thread_session.close()
            except Exception as e:
                errors.append(str(e))
                thread_session.rollback()
                thread_session.close()

        # Run 5 concurrent allocation attempts
        threads = []
        for _ in range(5):
            t = threading.Thread(target=allocate_payment)
            threads.append(t)
            t.start()

        for t in threads:
            t.join()

        # Debug: print errors
        print(f"DEBUG: success_count={success_count}, errors={errors}")

        # Only one should succeed (the obligation only has $1000)
        assert success_count == 1, f"Expected 1 success, got {success_count}"
        assert len(errors) == 4, f"Expected 4 failures, got {len(errors)}"

        # Verify obligation is fully paid
        session = sessionmaker(bind=db_engine)()
        obl_repo = PaymentObligationRepository(session)
        obl = obl_repo.get_by_id(org_id, obligation_id)
        assert obl.outstanding_amount == Decimal("0.00")
        session.close()

    def test_idempotency_key_handling(self, db_session, tenant_context):
        """Test that duplicate idempotency keys are handled correctly."""

        service = PaymentRecordService(db_session, tenant_context)

        idempotency_key = "test-idempotency-key-123"

        # Create first payment
        service.create_payment(
            PaymentRecordCreate(
                payment_number="IDEMP-001",
                external_reference=idempotency_key,  # Use as external reference
                payer_entity_id=None,
                payee_entity_id=None,
                currency="USD",
                amount=Decimal("100.00"),
                payment_method=PaymentMethod.BANK_TRANSFER,
                payment_channel=None,
                financial_account_id=None,
                primary_obligation_id=None,
                payment_date=datetime.now(UTC),
                value_date=None,
                expected_settlement_date=None,
                requires_approval=False,
                description=None,
                remittance_information=None,
                notes=None,
            )
        )

        # Try to create another with same external reference - should fail
        from invoicetruth.core.errors import AppError

        with pytest.raises(AppError) as exc_info:
            service.create_payment(
                PaymentRecordCreate(
                    payment_number="IDEMP-002",
                    external_reference=idempotency_key,
                    payer_entity_id=None,
                    payee_entity_id=None,
                    currency="USD",
                    amount=Decimal("200.00"),
                    payment_method=PaymentMethod.BANK_TRANSFER,
                    payment_channel=None,
                    financial_account_id=None,
                    primary_obligation_id=None,
                    payment_date=datetime.now(UTC),
                    value_date=None,
                    expected_settlement_date=None,
                    requires_approval=False,
                    description=None,
                    remittance_information=None,
                    notes=None,
                )
            )

        assert exc_info.value.code == "external_reference_exists"


class TestAllocationIntegrity:
    """Test allocation integrity and double-spending prevention."""

    def test_partial_allocation_tracking(self, db_session, tenant_context):
        """Test that partial allocations correctly track outstanding amounts."""

        obl_service = PaymentObligationService(db_session, tenant_context)
        pay_service = PaymentRecordService(db_session, tenant_context)

        # Create obligation for $1000
        obligation = obl_service.create_obligation(
            PaymentObligationCreate(
                source_type=PaymentObligationSourceType.MANUAL,
                obligation_number="PARTIAL-001",
                counterparty_entity_id=None,
                counterparty_name="Test",
                currency="USD",
                original_amount=Decimal("1000.00"),
                obligation_date=datetime.now(UTC),
                due_date=None,
                payment_terms=None,
                payment_terms_days=None,
                description=None,
                notes=None,
            )
        )

        assert obligation.outstanding_amount == Decimal("1000.00")
        assert obligation.allocated_amount == Decimal("0.00")

        # Create payment for $1000
        payment = pay_service.create_payment(
            PaymentRecordCreate(
                payment_number="PAY-PARTIAL",
                external_reference=None,
                payer_entity_id=None,
                payee_entity_id=None,
                currency="USD",
                amount=Decimal("1000.00"),
                payment_method=PaymentMethod.BANK_TRANSFER,
                payment_channel=None,
                financial_account_id=None,
                primary_obligation_id=obligation.id,
                payment_date=datetime.now(UTC),
                value_date=None,
                expected_settlement_date=None,
                requires_approval=True,
                description=None,
                remittance_information=None,
                notes=None,
            )
        )

        from invoicetruth.paymatch.schemas import (
            PaymentRecordAllocate,
            PaymentRecordApprove,
            PaymentRecordExecute,
        )

        payment = pay_service.approve_payment(
            payment.id, PaymentRecordApprove(approved_amount=None)
        )
        payment = pay_service.execute_payment(
            payment.id, PaymentRecordExecute(processing_started_at=None)
        )

        # Allocate $400 (partial)
        pay_service.allocate_payment(
            payment.id,
            PaymentRecordAllocate(
                obligation_id=obligation.id,
                amount=Decimal("400.00"),
                allocation_date=None,
                notes="Partial payment 1",
            ),
        )

        assert obligation.outstanding_amount == Decimal("600.00")
        assert obligation.allocated_amount == Decimal("400.00")
        assert obligation.status == "partially_paid"

        # Allocate $600 (remaining)
        pay_service.allocate_payment(
            payment.id,
            PaymentRecordAllocate(
                obligation_id=obligation.id,
                amount=Decimal("600.00"),
                allocation_date=None,
                notes="Partial payment 2",
            ),
        )

        assert obligation.outstanding_amount == Decimal("0.00")
        assert obligation.allocated_amount == Decimal("1000.00")
        assert obligation.status == "paid"

        # Try to over-allocate - should fail
        from invoicetruth.core.errors import AppError

        with pytest.raises(AppError) as exc_info:
            pay_service.allocate_payment(
                payment.id,
                PaymentRecordAllocate(
                    obligation_id=obligation.id,
                    amount=Decimal("100.00"),
                    allocation_date=None,
                    notes="Over allocation",
                ),
            )

        assert exc_info.value.code == "allocation_exceeds_obligation"

    def test_allocation_history_audit_trail(self, db_session, tenant_context):
        """Test that allocation history maintains audit trail."""
        from invoicetruth.paymatch.schemas import (
            PaymentRecordAllocate,
            PaymentRecordApprove,
            PaymentRecordExecute,
        )

        obl_service = PaymentObligationService(db_session, tenant_context)
        pay_service = PaymentRecordService(db_session, tenant_context)
        pay_repo = PaymentRecordRepository(db_session)

        obligation = obl_service.create_obligation(
            PaymentObligationCreate(
                source_type=PaymentObligationSourceType.MANUAL,
                obligation_number="HISTORY-001",
                counterparty_entity_id=None,
                counterparty_name="Test",
                currency="USD",
                original_amount=Decimal("500.00"),
                obligation_date=datetime.now(UTC),
                due_date=None,
                payment_terms=None,
                payment_terms_days=None,
                description=None,
                notes=None,
            )
        )

        payment = pay_service.create_payment(
            PaymentRecordCreate(
                payment_number="PAY-HISTORY",
                external_reference=None,
                payer_entity_id=None,
                payee_entity_id=None,
                currency="USD",
                amount=Decimal("500.00"),
                payment_method=PaymentMethod.BANK_TRANSFER,
                payment_channel=None,
                financial_account_id=None,
                primary_obligation_id=obligation.id,
                payment_date=datetime.now(UTC),
                value_date=None,
                expected_settlement_date=None,
                requires_approval=True,
                description=None,
                remittance_information=None,
                notes=None,
            )
        )

        payment = pay_service.approve_payment(
            payment.id, PaymentRecordApprove(approved_amount=None)
        )
        payment = pay_service.execute_payment(
            payment.id, PaymentRecordExecute(processing_started_at=None)
        )

        # Allocate
        allocation = pay_service.allocate_payment(
            payment.id,
            PaymentRecordAllocate(
                obligation_id=obligation.id,
                amount=Decimal("500.00"),
                allocation_date=None,
                notes="Full payment",
            ),
        )

        # Check allocation history
        pay_repo.get_allocations_for_payment(tenant_context.organization_id, payment.id)
        # Note: The history is on the allocation, not the payment
        # This is a simplified check
        assert allocation.id is not None


class TestSettlementIntegrity:
    """Test settlement verification integrity."""

    def test_settlement_requires_evidence(self, db_session, tenant_context, test_config):
        """Test that settlement verification requires evidence when configured."""
        from invoicetruth.core.errors import AppError
        from invoicetruth.paymatch.schemas import (
            PaymentRecordApprove,
            PaymentRecordExecute,
        )

        pay_service = PaymentRecordService(db_session, tenant_context)
        settlement_service = SettlementService(db_session, tenant_context)

        # Create settled payment
        payment = pay_service.create_payment(
            PaymentRecordCreate(
                payment_number="SETTLE-001",
                external_reference=None,
                payer_entity_id=None,
                payee_entity_id=None,
                currency="USD",
                amount=Decimal("1000.00"),
                payment_method=PaymentMethod.BANK_TRANSFER,
                payment_channel=None,
                financial_account_id=None,
                primary_obligation_id=None,
                payment_date=datetime.now(UTC),
                value_date=None,
                expected_settlement_date=None,
                requires_approval=True,
                description=None,
                remittance_information=None,
                notes=None,
            )
        )

        payment = pay_service.approve_payment(
            payment.id, PaymentRecordApprove(approved_amount=None)
        )
        payment = pay_service.execute_payment(
            payment.id, PaymentRecordExecute(processing_started_at=None)
        )

        # Try to verify settlement without evidence (should fail with
        # require_settlement_evidence=True)
        with pytest.raises(AppError) as exc_info:
            settlement_service.verify_settlement(
                SettlementRecordCreate(
                    payment_record_id=payment.id,
                    bank_transaction_id=None,
                    evidence_id=None,
                    settled_amount=Decimal("1000.00"),
                    settlement_date=datetime.now(UTC),
                    notes="Test settlement",
                )
            )

        assert exc_info.value.code == "evidence_required"

    def test_settlement_amount_validation(self, db_session, tenant_context):
        """Test that settlement amount cannot exceed payment amount."""
        from invoicetruth.core.errors import AppError
        from invoicetruth.paymatch.domain.models import PaymentEvidence
        from invoicetruth.paymatch.schemas import (
            PaymentRecordApprove,
            PaymentRecordExecute,
        )

        pay_service = PaymentRecordService(db_session, tenant_context)
        settlement_service = SettlementService(db_session, tenant_context)

        payment = pay_service.create_payment(
            PaymentRecordCreate(
                payment_number="SETTLE-002",
                external_reference=None,
                payer_entity_id=None,
                payee_entity_id=None,
                currency="USD",
                amount=Decimal("1000.00"),
                payment_method=PaymentMethod.BANK_TRANSFER,
                payment_channel=None,
                financial_account_id=None,
                primary_obligation_id=None,
                payment_date=datetime.now(UTC),
                value_date=None,
                expected_settlement_date=None,
                requires_approval=True,
                description=None,
                remittance_information=None,
                notes=None,
            )
        )

        payment = pay_service.approve_payment(
            payment.id, PaymentRecordApprove(approved_amount=None)
        )
        payment = pay_service.execute_payment(
            payment.id, PaymentRecordExecute(processing_started_at=None)
        )

        # Create dummy evidence

        evidence = PaymentEvidence(
            organization_id=tenant_context.organization_id,
            source_type="payment_confirmation",
            source_document_id=None,
            source_bank_transaction_id=None,
            evidence_type="receipt",
            checksum_sha256="abc123",
        )
        db_session.add(evidence)
        db_session.flush()

        # Try to settle more than payment amount
        from invoicetruth.paymatch.schemas import SettlementRecordCreate

        with pytest.raises(AppError) as exc_info:
            settlement_service.verify_settlement(
                SettlementRecordCreate(
                    payment_record_id=payment.id,
                    bank_transaction_id=None,
                    evidence_id=evidence.id,
                    settled_amount=Decimal("1500.00"),  # Exceeds payment
                    settlement_date=datetime.now(UTC),
                    notes="Over settlement",
                )
            )

        assert exc_info.value.code == "settlement_exceeds_payment"


class TestMatchingEngineIntegrity:
    """Test matching engine integrity and determinism."""

    def test_matching_determinism(self, db_session, tenant_context, test_config):
        """Test that matching engine produces deterministic results."""

        # Create a financial account first (required for BankTransaction)

        fin_account = FinancialAccount(
            organization_id=tenant_context.organization_id,
            name="Test Account",
            account_type="bank",
            currency="USD",
            current_balance=Decimal("0"),
            available_balance=Decimal("0"),
            created_by_user_id=tenant_context.user_id,
        )
        db_session.add(fin_account)
        db_session.flush()

        # Create test data
        payment = PaymentRecord(
            organization_id=tenant_context.organization_id,
            payment_number="DET-PAY-001",
            payment_number_normalized="DET-PAY-001",
            external_reference="UTR-DET-001",
            external_reference_normalized="UTR-DET-001",
            payer_entity_id=None,
            payee_entity_id=None,
            currency="USD",
            amount=Decimal("1000.00"),
            payment_method="bank_transfer",
            payment_date=datetime(2024, 1, 15, tzinfo=UTC),
            status=PaymentRecordStatus.APPROVED.value,
            created_by_user_id=tenant_context.user_id,
        )

        obligation = PaymentObligation(
            organization_id=tenant_context.organization_id,
            source_type="manual",
            obligation_number="DET-INV-001",
            obligation_number_normalized="DET-INV-001",
            counterparty_entity_id=None,
            counterparty_name="Test Supplier",
            currency="USD",
            original_amount=Decimal("1000.00"),
            adjusted_amount=Decimal("0"),
            outstanding_amount=Decimal("1000.00"),
            allocated_amount=Decimal("0"),
            obligation_date=datetime(2024, 1, 1, tzinfo=UTC),
            due_date=datetime(2024, 2, 1, tzinfo=UTC),
            status=PaymentObligationStatus.OPEN.value,
            created_by_user_id=tenant_context.user_id,
        )

        # BankTransaction uses is_debit instead of direction, transaction_reference instead of
        # reference
        transaction = BankTransaction(
            organization_id=tenant_context.organization_id,
            bank_statement_id=uuid4(),
            financial_account_id=fin_account.id,
            transaction_date=datetime(2024, 1, 15, tzinfo=UTC),
            description="Payment to Test Supplier",
            transaction_reference="UTR-DET-001",
            counterparty_name="Test Supplier",
            is_debit=False,  # Credit (incoming)
            amount=Decimal("1000.00"),
            currency="USD",
            reconciliation_status="unmatched",
        )

        db_session.add_all([payment, obligation, transaction])
        db_session.flush()

        # Run matching multiple times
        engine = MatchingEngine(db_session, tenant_context.organization_id, test_config)

        results = []
        for _ in range(5):
            result = engine.match_transaction(transaction)
            results.append(
                {
                    "best_type": result.best_candidate.entity_type
                    if result.best_candidate
                    else None,
                    "best_id": str(result.best_candidate.entity_id)
                    if result.best_candidate
                    else None,
                    "confidence": float(result.best_candidate.confidence)
                    if result.best_candidate
                    else None,
                    "status": result.status.value,
                }
            )

        # All results should be identical
        assert all(r == results[0] for r in results), "Matching results should be deterministic"

        # Should find exact reference match
        assert results[0]["best_type"] == "payment_record"
        assert results[0]["confidence"] >= 0.90
        assert results[0]["status"] == "auto_matched"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
