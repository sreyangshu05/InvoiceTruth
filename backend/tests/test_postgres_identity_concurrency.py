from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from invoicetruth.auth.session import SessionContext
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import (
    IdentityAuditEvent,
    Membership,
    Organization,
    Role,
    RolePermission,
    User,
)
from invoicetruth.identity.workflows import (
    manage_organization_member,
    transfer_organization_ownership,
)

pytestmark = pytest.mark.skipif(
    os.getenv("INVOICETRUTH_RUN_IDENTITY_PG_TESTS", "").lower() != "true",
    reason=(
        "Set INVOICETRUTH_RUN_IDENTITY_PG_TESTS=true on an isolated current-head PostgreSQL schema."
    ),
)


def test_concurrent_owner_transfer_and_member_suspend_preserve_single_owner() -> None:
    """Run only in a disposable schema; owner-transfer audit is append-only."""
    database_url = os.environ["INVOICETRUTH_DATABASE_URL"]
    engine = create_engine(database_url, pool_size=4)
    organization_id = uuid4()
    owner_id, member_a_id, member_b_id = uuid4(), uuid4(), uuid4()
    owner_role_id, member_role_id = uuid4(), uuid4()
    owner_membership_id, member_a_membership_id, member_b_membership_id = (
        uuid4(),
        uuid4(),
        uuid4(),
    )
    user_ids = (owner_id, member_a_id, member_b_id)
    try:
        with Session(engine) as session:
            session.add_all(
                [
                    User(
                        id=user_id,
                        email=f"{user_id}@example.test",
                        email_lower=f"{user_id}@example.test",
                        verification_state="verified",
                        account_status="active",
                    )
                    for user_id in user_ids
                ]
                + [
                    Organization(
                        id=organization_id,
                        name="Concurrency test",
                        slug=f"owner-{organization_id}",
                    )
                ]
            )
            session.flush()
            session.add_all(
                [
                    Role(
                        id=owner_role_id,
                        organization_id=organization_id,
                        name="owner",
                        is_system=False,
                    ),
                    Role(
                        id=member_role_id,
                        organization_id=organization_id,
                        name="member",
                        is_system=False,
                    ),
                ]
            )
            session.flush()
            session.add_all(
                [
                    RolePermission(
                        id=uuid4(), role_id=owner_role_id, permission="membership.manage"
                    ),
                    RolePermission(
                        id=uuid4(),
                        role_id=owner_role_id,
                        permission="membership.transfer_owner",
                    ),
                    Membership(
                        id=owner_membership_id,
                        user_id=owner_id,
                        organization_id=organization_id,
                        role="owner",
                        status="active",
                    ),
                    Membership(
                        id=member_a_membership_id,
                        user_id=member_a_id,
                        organization_id=organization_id,
                        role="member",
                        status="active",
                    ),
                    Membership(
                        id=member_b_membership_id,
                        user_id=member_b_id,
                        organization_id=organization_id,
                        role="member",
                        status="active",
                    ),
                ]
            )
            session.commit()

        actor = SessionContext(
            session_id="postgres-owner-transfer-test",
            user_id=str(owner_id),
            organization_id=str(organization_id),
        )
        start = Barrier(2)

        def transfer() -> bool:
            with Session(engine) as session:
                start.wait(timeout=10)
                try:
                    transfer_organization_ownership(
                        session,
                        actor=actor,
                        organization_id=organization_id,
                        target_membership_id=member_a_membership_id,
                        correlation_id=f"concurrent-owner-{member_a_membership_id}",
                    )
                    session.commit()
                    return True
                except AppError:
                    session.rollback()
                    return False

        def suspend_member() -> bool:
            with Session(engine) as session:
                start.wait(timeout=10)
                try:
                    manage_organization_member(
                        session,
                        actor=actor,
                        organization_id=organization_id,
                        membership_id=member_a_membership_id,
                        new_status="suspended",
                        correlation_id=f"concurrent-suspend-{member_a_membership_id}",
                    )
                    session.commit()
                    return True
                except AppError:
                    session.rollback()
                    return False

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(lambda action: action(), (transfer, suspend_member)))

        assert sorted(outcomes) == [False, True]
        with Session(engine) as session:
            owners = session.scalars(
                select(Membership).where(
                    Membership.organization_id == organization_id,
                    Membership.role == "owner",
                    Membership.status == "active",
                )
            ).all()
            assert len(owners) == 1
            assert owners[0].id in {owner_membership_id, member_a_membership_id}
            assert (
                session.scalar(
                    select(IdentityAuditEvent.id).where(
                        IdentityAuditEvent.organization_id == organization_id,
                        IdentityAuditEvent.event_type.in_(
                            {
                                "organization.owner.transferred",
                                "membership.status.changed",
                            }
                        ),
                    )
                )
                is not None
            )
    finally:
        engine.dispose()


def test_contact_email_can_be_shared_without_sharing_identity() -> None:
    database_url = os.environ["INVOICETRUTH_DATABASE_URL"]
    engine = create_engine(database_url)
    contact = f"shared-{uuid4()}@example.test"
    user_a_id, user_b_id = uuid4(), uuid4()
    try:
        with Session(engine) as session:
            session.add_all(
                [
                    User(
                        id=user_a_id,
                        email=contact,
                        email_lower=contact,
                        external_identity_issuer="https://issuer.example.test",
                        external_identity_subject=str(uuid4()),
                        verification_state="verified",
                        account_status="active",
                    ),
                    User(
                        id=user_b_id,
                        email=contact,
                        email_lower=contact,
                        external_identity_issuer="https://issuer.example.test",
                        external_identity_subject=str(uuid4()),
                        verification_state="verified",
                        account_status="active",
                    ),
                ]
            )
            session.commit()
            rows = session.scalars(select(User).where(User.email_lower == contact)).all()
            assert {user.id for user in rows} == {user_a_id, user_b_id}
    finally:
        with Session(engine) as session:
            session.query(User).filter(User.id.in_((user_a_id, user_b_id))).delete(
                synchronize_session=False
            )
            session.commit()
        engine.dispose()
