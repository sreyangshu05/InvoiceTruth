from __future__ import annotations

import hmac
import os
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from invoicetruth.auth.rate_limit import AuthenticationRateLimiter
from invoicetruth.db.models import Document, IdentityAuditEvent, Organization, User
from invoicetruth.deliveryproof.domain.models import Shipment
from invoicetruth.entitylink.domain.models import Entity
from invoicetruth.identity.tenant_context import set_database_tenant_context
from invoicetruth.purchaseverify.domain.models import PurchaseOrder
from invoicetruth.truthocr.domain.models import OCRAttempt, OCRJob

pytestmark = pytest.mark.skipif(
    os.getenv("INVOICETRUTH_RUN_RLS_TESTS", "").lower() != "true",
    reason=(
        "Set INVOICETRUTH_RUN_RLS_TESTS=true after applying Alembic head "
        "to a disposable PostgreSQL DB."
    ),
)

_RLS_EXCLUSIONS = {
    "administrative_audit_events",
    "browser_sessions",
    "identity_audit_events",
    "memberships",
    "organization_invitations",
    "roles",
    "role_permissions",
    "support_access_requests",
    "support_access_sessions",
}


def test_document_rls_denies_missing_and_cross_tenant_context() -> None:
    database_url = os.environ["INVOICETRUTH_DATABASE_URL"]
    engine = create_engine(database_url, pool_size=1)
    tenant_a, tenant_b = uuid.uuid4(), uuid.uuid4()
    user_id = uuid.uuid4()
    doc_a, doc_b = uuid.uuid4(), uuid.uuid4()
    ocr_job_id, attempt_id = uuid.uuid4(), uuid.uuid4()
    session = Session(engine, expire_on_commit=False)
    try:
        flags = session.execute(
            text("SELECT r.rolsuper, r.rolbypassrls FROM pg_roles r WHERE r.rolname = current_user")
        ).one()
        assert flags == (False, False), "RLS validation role must not be superuser/BYPASSRLS"
        forced = session.execute(
            text("SELECT relforcerowsecurity FROM pg_class WHERE oid='documents'::regclass")
        ).scalar_one()
        assert forced is True
        protected_tables = (
            "documents",
            "document_audit_events",
            "ocr_jobs",
            "structured_extractions",
            "ocr_attempts",
            "extracted_texts",
            "document_classifications",
            "field_extractions",
            "validation_findings",
            "review_decisions",
            "provider_metadata",
        )
        protected_count = session.execute(
            text(
                "SELECT count(*) FROM pg_class c "
                "JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = current_schema() AND c.relname IN "
                "('documents','document_audit_events','ocr_jobs','structured_extractions',"
                "'ocr_attempts','extracted_texts','document_classifications','field_extractions',"
                "'validation_findings','review_decisions','provider_metadata') "
                "AND c.relrowsecurity AND c.relforcerowsecurity"
            )
        ).scalar_one()
        assert protected_count == len(protected_tables)

        session.add_all(
            [
                Organization(id=tenant_a, name="RLS A", slug=f"rls-a-{tenant_a}"),
                Organization(id=tenant_b, name="RLS B", slug=f"rls-b-{tenant_b}"),
                User(
                    id=user_id,
                    email=f"{user_id}@example.test",
                    email_lower=f"{user_id}@example.test",
                ),
            ]
        )
        session.flush()
        set_database_tenant_context(session, tenant_a)
        session.add(_document(doc_a, tenant_a, user_id))
        session.flush()
        session.add(
            OCRJob(
                id=ocr_job_id,
                document_id=doc_a,
                organization_id=tenant_a,
                idempotency_key=f"rls-{ocr_job_id}",
                status="queued",
                schema_version="1",
                correlation_id=f"rls-{ocr_job_id}",
                initiated_by_user_id=user_id,
            )
        )
        session.flush()
        session.add(
            OCRAttempt(
                id=attempt_id,
                ocr_job_id=ocr_job_id,
                attempt_number=1,
                stage="preparing",
                provider="local-test",
                status="pending",
            )
        )
        session.flush()
        set_database_tenant_context(session, tenant_b)
        session.add(_document(doc_b, tenant_b, user_id))
        session.commit()

        # SET LOCAL is cleared on commit; missing context sees no tenant rows.
        assert session.scalar(select(Document.id).where(Document.id.in_([doc_a, doc_b]))) is None
        assert session.scalar(select(OCRAttempt.id).where(OCRAttempt.id == attempt_id)) is None

        set_database_tenant_context(session, tenant_a)
        assert session.scalar(select(Document.id).where(Document.id == doc_a)) == doc_a
        assert session.scalar(select(Document.id).where(Document.id == doc_b)) is None
        assert (
            session.scalar(select(OCRAttempt.id).where(OCRAttempt.id == attempt_id)) == attempt_id
        )
        set_database_tenant_context(session, tenant_b)
        assert session.scalar(select(OCRAttempt.id).where(OCRAttempt.id == attempt_id)) is None

        # RLS blocks an attempted write into B, including when its ID is known.
        set_database_tenant_context(session, tenant_a)
        session.add(_document(uuid.uuid4(), tenant_b, user_id))
        with pytest.raises(DBAPIError):
            session.flush()
        session.rollback()

        set_database_tenant_context(session, tenant_a)
        changed = session.execute(
            text("UPDATE documents SET lifecycle_status='archived' WHERE id=:doc_id"),
            {"doc_id": doc_b},
        )
        assert changed.rowcount == 0
        session.rollback()
    finally:
        session.rollback()
        # Remove only fixtures created by this test, using each tenant context.
        try:
            set_database_tenant_context(session, tenant_a)
            session.execute(
                text("DELETE FROM ocr_attempts WHERE id=:attempt_id"),
                {"attempt_id": attempt_id},
            )
            session.execute(text("DELETE FROM ocr_jobs WHERE id=:job_id"), {"job_id": ocr_job_id})
            session.execute(text("DELETE FROM documents WHERE id=:doc_id"), {"doc_id": doc_a})
            session.commit()
            set_database_tenant_context(session, tenant_b)
            session.execute(text("DELETE FROM documents WHERE id=:doc_id"), {"doc_id": doc_b})
            session.commit()
            session.execute(text("DELETE FROM users WHERE id=:user_id"), {"user_id": user_id})
            session.execute(
                text("DELETE FROM organizations WHERE id IN (:a, :b)"),
                {"a": tenant_a, "b": tenant_b},
            )
            session.commit()
        finally:
            session.close()
            engine.dispose()


def test_every_tenant_owned_business_table_has_forced_rls_policy() -> None:
    assert os.getenv("INVOICETRUTH_RLS_SCHEMA_IS_DISPOSABLE", "").lower() == "true", (
        "The all-table A/B probe performs temporary transactional DDL; run it only in the "
        "temporary schema created by validate_phase04_postgres.py."
    )
    database_url = os.environ["INVOICETRUTH_DATABASE_URL"]
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            current_schema = connection.execute(text("SELECT current_schema()")).scalar_one()
            search_path = connection.execute(text("SHOW search_path")).scalar_one()
            rows = connection.execute(
                text(
                    """
                    SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
                           EXISTS (
                               SELECT 1 FROM pg_policy p
                               WHERE p.polrelid = c.oid
                                 AND p.polname LIKE 'it_tenant_scope_0048_%'
                           ) AS has_tenant_policy
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = current_schema()
                      AND c.relkind IN ('r', 'p')
                      AND EXISTS (
                          SELECT 1 FROM pg_attribute a
                          WHERE a.attrelid = c.oid
                            AND a.attnum > 0 AND NOT a.attisdropped
                            AND a.attname IN ('organization_id', 'tenant_id')
                      )
                    ORDER BY c.relname
                    """
                )
            ).all()
        business_rows = [row for row in rows if row.relname not in _RLS_EXCLUSIONS]
        assert len(business_rows) >= 70, {
            "current_schema": current_schema,
            "search_path": search_path,
            "tenant_table_count": len(rows),
            "tenant_table_names": [row.relname for row in rows],
        }
        uncovered = [
            row.relname
            for row in business_rows
            if not row.relrowsecurity or not row.relforcerowsecurity or not row.has_tenant_policy
        ]
        assert uncovered == []
        _assert_ab_isolation_for_all_tables(engine, [row.relname for row in business_rows])
    finally:
        engine.dispose()


def _assert_ab_isolation_for_all_tables(engine, table_names: list[str]) -> None:
    session = Session(engine)
    tenant_a, tenant_b, tenant_c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    try:
        for table_name in table_names:
            table = _quote(table_name)
            columns = session.execute(
                text(
                    "SELECT column_name, data_type, udt_name, is_nullable, column_default, "
                    "is_identity, is_generated, character_maximum_length "
                    "FROM information_schema.columns "
                    "WHERE table_schema=current_schema() AND table_name=:table_name "
                    "ORDER BY ordinal_position"
                ),
                {"table_name": table_name},
            ).all()
            tenant_column = next(
                (
                    column.column_name
                    for column in columns
                    if column.column_name in {"organization_id", "tenant_id"}
                ),
                None,
            )
            assert tenant_column is not None, table_name

            primary_key_columns = (
                session.execute(
                    text(
                        "SELECT kcu.column_name FROM information_schema.table_constraints tc "
                        "JOIN information_schema.key_column_usage kcu "
                        "ON tc.constraint_name=kcu.constraint_name "
                        "AND tc.table_schema=kcu.table_schema AND tc.table_name=kcu.table_name "
                        "WHERE tc.table_schema=current_schema() AND tc.table_name=:table_name "
                        "AND tc.constraint_type='PRIMARY KEY' ORDER BY kcu.ordinal_position"
                    ),
                    {"table_name": table_name},
                )
                .scalars()
                .all()
            )
            assert primary_key_columns, f"{table_name} needs a primary key for the A/B probe"

            foreign_keys = (
                session.execute(
                    text(
                        "SELECT conname FROM pg_constraint "
                        "WHERE conrelid=to_regclass(:table_name) "
                        "AND contype='f'"
                    ),
                    {"table_name": table_name},
                )
                .scalars()
                .all()
            )
            for constraint_name in foreign_keys:
                session.execute(
                    text(f"ALTER TABLE {table} DROP CONSTRAINT {_quote(constraint_name)}")
                )

            for column in columns:
                if (
                    column.column_name != tenant_column
                    and column.is_nullable == "NO"
                    and column.column_default is None
                    and column.is_identity == "NO"
                    and column.is_generated == "NEVER"
                    and column.column_name not in primary_key_columns
                ):
                    session.execute(
                        text(
                            f"ALTER TABLE {table} ALTER COLUMN "
                            f"{_quote(column.column_name)} DROP NOT NULL"
                        )
                    )

            insert_columns = [tenant_column]
            for column_name in primary_key_columns:
                if column_name != tenant_column:
                    column = next(item for item in columns if item.column_name == column_name)
                    if column.column_default is None and column.is_identity == "NO":
                        insert_columns.append(column_name)

            tenant_rows = {}
            for tenant_id, suffix in ((tenant_a, "a"), (tenant_b, "b")):
                values = {tenant_column: tenant_id}
                for column_name in insert_columns:
                    if column_name != tenant_column:
                        column = next(item for item in columns if item.column_name == column_name)
                        values[column_name] = _fixture_primary_key_value(column, suffix)
                set_database_tenant_context(session, tenant_id)
                names = ", ".join(_quote(name) for name in insert_columns)
                params = ", ".join(f":v{index}" for index in range(len(insert_columns)))
                session.execute(
                    text(f"INSERT INTO {table} ({names}) VALUES ({params})"),
                    {f"v{index}": values[name] for index, name in enumerate(insert_columns)},
                )
                tenant_rows[suffix] = values

            set_database_tenant_context(session, tenant_a)
            visible_to_a = session.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
            assert visible_to_a == 1, f"Tenant A read {visible_to_a} rows in {table_name}"
            hidden_update = session.execute(
                text(
                    f"UPDATE {table} SET {_quote(tenant_column)}=:tenant_b "
                    f"WHERE {_quote(tenant_column)}=:tenant_b"
                ),
                {"tenant_b": tenant_b},
            )
            assert hidden_update.rowcount == 0, f"Tenant A updated Tenant B in {table_name}"

            savepoint = session.begin_nested()
            try:
                cross_tenant_values = dict(tenant_rows["b"])
                cross_tenant_values[tenant_column] = tenant_c
                for column_name in insert_columns:
                    if column_name != tenant_column:
                        column = next(item for item in columns if item.column_name == column_name)
                        cross_tenant_values[column_name] = _fixture_primary_key_value(
                            column, "cross"
                        )
                names = ", ".join(_quote(name) for name in insert_columns)
                params = ", ".join(f":v{index}" for index in range(len(insert_columns)))
                session.execute(
                    text(f"INSERT INTO {table} ({names}) VALUES ({params})"),
                    {
                        f"v{index}": cross_tenant_values[name]
                        for index, name in enumerate(insert_columns)
                    },
                )
            except DBAPIError as exc:
                assert getattr(exc.orig, "sqlstate", None) == "42501", (
                    f"Cross-tenant insert for {table_name} failed for another reason: {exc}"
                )
                savepoint.rollback()
            else:
                savepoint.rollback()
                raise AssertionError(f"Tenant A inserted a Tenant B row in {table_name}")

            set_database_tenant_context(session, tenant_b)
            visible_to_b = session.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
            assert visible_to_b == 1, f"Tenant B read {visible_to_b} rows in {table_name}"
    finally:
        session.rollback()
        session.close()


def _quote(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _fixture_primary_key_value(column, suffix: str):
    data_type = column.data_type.lower()
    unique_int = int(uuid.uuid4().hex[:6], 16)
    if data_type == "uuid":
        return uuid.uuid4()
    if data_type in {"character varying", "character", "text"}:
        value = f"rls-{suffix}-{uuid.uuid4().hex}"
        return (
            value[: column.character_maximum_length] if column.character_maximum_length else value
        )
    if data_type in {"smallint", "integer", "bigint"}:
        ceiling = 32_000 if data_type == "smallint" else 2_000_000_000
        return unique_int % ceiling + 1
    if data_type in {"numeric", "decimal", "real", "double precision"}:
        return 1
    if data_type == "boolean":
        return True
    if data_type.startswith("timestamp"):
        return datetime.now(UTC)
    if data_type == "date":
        return datetime.now(UTC).date()
    if data_type == "time without time zone":
        return datetime.now(UTC).time().replace(tzinfo=None)
    if data_type in {"json", "jsonb"}:
        return {}
    if data_type == "array":
        return []
    if data_type == "bytea":
        return b""
    if data_type == "user-defined":
        raise AssertionError(f"Enum primary key column {column.column_name} needs a value mapper")
    raise AssertionError(
        f"Unsupported primary-key type {column.data_type} for {column.column_name}"
    )


def test_entity_purchase_and_delivery_rows_are_isolated_between_tenants() -> None:
    database_url = os.environ["INVOICETRUTH_DATABASE_URL"]
    engine = create_engine(database_url)
    tenant_a, tenant_b, user_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    entity_a, entity_b = uuid.uuid4(), uuid.uuid4()
    order_a, order_b = uuid.uuid4(), uuid.uuid4()
    shipment_a, shipment_b = uuid.uuid4(), uuid.uuid4()
    session = Session(engine, expire_on_commit=False)
    try:
        session.add_all(
            [
                Organization(id=tenant_a, name="RLS resource A", slug=f"rls-resource-a-{tenant_a}"),
                Organization(id=tenant_b, name="RLS resource B", slug=f"rls-resource-b-{tenant_b}"),
                User(
                    id=user_id,
                    email=f"{user_id}@example.test",
                    email_lower=f"{user_id}@example.test",
                ),
            ]
        )
        session.flush()

        for tenant_id, entity_id, name in (
            (tenant_a, entity_a, "Tenant A supplier"),
            (tenant_b, entity_b, "Tenant B supplier"),
        ):
            set_database_tenant_context(session, tenant_id)
            session.add(
                Entity(
                    id=entity_id,
                    organization_id=tenant_id,
                    legal_name=name,
                    normalized_legal_name=name.upper(),
                    created_by_user_id=user_id,
                )
            )
            session.flush()

        for tenant_id, entity_id, order_id, shipment_id, suffix in (
            (tenant_a, entity_a, order_a, shipment_a, "a"),
            (tenant_b, entity_b, order_b, shipment_b, "b"),
        ):
            set_database_tenant_context(session, tenant_id)
            session.add(
                PurchaseOrder(
                    id=order_id,
                    organization_id=tenant_id,
                    po_number=f"RLS-{suffix}-{order_id}",
                    supplier_id=entity_id,
                    buyer_organization_id=tenant_id,
                    issued_by_user_id=user_id,
                    created_by_user_id=user_id,
                )
            )
            session.flush()
            session.add(
                Shipment(
                    id=shipment_id,
                    organization_id=tenant_id,
                    purchase_order_id=order_id,
                    supplier_entity_id=entity_id,
                    shipment_number=f"SHIP-{suffix}-{shipment_id}",
                    shipment_number_normalized=f"SHIP-{suffix}-{shipment_id}".upper(),
                    dispatch_date=datetime.now(UTC),
                    created_by_user_id=user_id,
                )
            )
            session.flush()

        set_database_tenant_context(session, tenant_a)
        assert session.scalar(select(Entity.id).where(Entity.id == entity_a)) == entity_a
        assert session.scalar(select(Entity.id).where(Entity.id == entity_b)) is None
        assert (
            session.scalar(select(PurchaseOrder.id).where(PurchaseOrder.id == order_a)) == order_a
        )
        assert session.scalar(select(PurchaseOrder.id).where(PurchaseOrder.id == order_b)) is None
        assert session.scalar(select(Shipment.id).where(Shipment.id == shipment_a)) == shipment_a
        assert session.scalar(select(Shipment.id).where(Shipment.id == shipment_b)) is None
        hidden_update = session.execute(
            text("UPDATE entities SET legal_name='hidden' WHERE id=:entity_id"),
            {"entity_id": entity_b},
        )
        assert hidden_update.rowcount == 0

        session.add(
            Entity(
                id=uuid.uuid4(),
                organization_id=tenant_b,
                legal_name="Cross-tenant write must fail",
                normalized_legal_name="CROSS TENANT WRITE MUST FAIL",
                created_by_user_id=user_id,
            )
        )
        with pytest.raises(DBAPIError):
            session.flush()
        session.rollback()
    finally:
        session.rollback()
        session.close()
        engine.dispose()


def test_identity_and_platform_audit_rows_are_append_only() -> None:
    database_url = os.environ["INVOICETRUTH_DATABASE_URL"]
    engine = create_engine(database_url)
    event_id = uuid.uuid4()
    session = Session(engine, expire_on_commit=False)
    try:
        protected = session.execute(
            text(
                "SELECT c.relname, EXISTS (SELECT 1 FROM pg_trigger t "
                "WHERE t.tgrelid=c.oid AND NOT t.tgisinternal "
                "AND t.tgname=('it_' || c.relname || '_phase04_append_only')) "
                "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname=current_schema() AND c.relkind IN ('r','p') "
                "AND (right(c.relname,13) = '_audit_events' "
                "OR c.relname IN ('audit_events','audit_chain'))"
            )
        ).all()
        assert protected
        missing_triggers = {name for name, has_trigger in protected if not has_trigger}
        assert missing_triggers == set()

        session.add(
            IdentityAuditEvent(
                id=event_id,
                event_type="auth.login.succeeded",
                outcome="success",
                correlation_id=f"audit-{event_id}",
            )
        )
        session.commit()
        with pytest.raises(DBAPIError):
            session.execute(
                text("UPDATE identity_audit_events SET reason_code='tampered' WHERE id=:event_id"),
                {"event_id": event_id},
            )
        session.rollback()
        with pytest.raises(DBAPIError):
            session.execute(
                text("DELETE FROM identity_audit_events WHERE id=:event_id"),
                {"event_id": event_id},
            )
        session.rollback()
    finally:
        session.close()
        engine.dispose()


def test_postgres_rate_limit_is_shared_and_records_one_denial_per_window() -> None:
    database_url = os.environ["INVOICETRUTH_DATABASE_URL"]
    engine = create_engine(database_url)
    secret = "phase04-postgres-rate-limit-test"
    raw_key = f"rate-limit-test:{uuid.uuid4()}"
    digest = hmac.new(secret.encode(), raw_key.encode(), "sha256").hexdigest()
    limiter = AuthenticationRateLimiter(engine, secret=secret, allow_local_fallback=False)
    try:
        assert limiter.allow(raw_key, limit=1, window_seconds=300)
        assert not limiter.allow(raw_key, limit=1, window_seconds=300)
        assert not limiter.allow(raw_key, limit=1, window_seconds=300)
        with engine.connect() as connection:
            event_count = connection.execute(
                text("SELECT count(*) FROM api_rate_limit_events WHERE bucket_digest=:digest"),
                {"digest": digest},
            ).scalar_one()
        assert event_count == 1
        with pytest.raises(DBAPIError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE api_rate_limit_events SET denied_at=now() "
                        "WHERE bucket_digest=:digest"
                    ),
                    {"digest": digest},
                )
    finally:
        engine.dispose()


def _document(document_id: uuid.UUID, organization_id: uuid.UUID, user_id: uuid.UUID) -> Document:
    return Document(
        id=document_id,
        organization_id=organization_id,
        uploader_user_id=user_id,
        original_filename="evidence.pdf",
        storage_key=f"rls/{document_id}",
        storage_bucket="test-private",
        content_type="application/pdf",
        file_size_bytes=8,
        checksum_sha256="a" * 64,
        lifecycle_status="uploaded",
        security_scan_status="quarantined",
    )
