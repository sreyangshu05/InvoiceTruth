"""Run Phase 04 PostgreSQL isolation and concurrency checks in a temp schema.

Run from the repository root with the backend's Python environment. The script
creates a uniquely named schema in the configured PostgreSQL database, applies
the complete migration chain there, runs opt-in integration tests, then drops
only that schema. It never upgrades or removes tables in the configured schema.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from invoicetruth.core.config import get_settings
from invoicetruth.db.models import Organization, Role, RolePermission
from invoicetruth.identity.role_templates import OWNER_PERMISSIONS, ROLE_TEMPLATES


def main() -> int:
    base_url = make_url(get_settings().database_url)
    schema = "phase04_validation_" + uuid.uuid4().hex[:12]
    admin_engine = create_engine(base_url)
    created = False
    try:
        with admin_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(
                text(
                    f'CREATE TABLE "{schema}".alembic_version '
                    "(version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
                )
            )
        created = True

        isolated_url = (
            base_url.render_as_string(hide_password=False)
            + f"?options=-csearch_path={schema},public"
        )
        os.environ["INVOICETRUTH_DATABASE_URL"] = isolated_url
        os.environ["INVOICETRUTH_RUN_RLS_TESTS"] = "true"
        os.environ["INVOICETRUTH_RLS_SCHEMA_IS_DISPOSABLE"] = "true"
        os.environ["INVOICETRUTH_RUN_IDENTITY_PG_TESTS"] = "true"
        get_settings.cache_clear()

        config = Config(str(Path(__file__).with_name("alembic.ini")))
        command.upgrade(config, "0048")
        seed_engine = create_engine(isolated_url)
        seed_organization_id = uuid.uuid4()
        with Session(seed_engine) as session:
            organization = Organization(
                id=seed_organization_id,
                name="Phase 04 migration fixture",
                slug=f"phase04-migration-{seed_organization_id}",
            )
            owner_role = Role(
                name="owner",
                organization_id=seed_organization_id,
                description="Legacy foundation-only owner fixture",
                is_system=False,
                is_deleted=False,
            )
            session.add_all([organization, owner_role])
            session.flush()
            session.add_all(
                RolePermission(role_id=owner_role.id, permission=permission)
                for permission in (
                    "organization.read",
                    "organization.configure",
                    "membership.read",
                    "membership.invite",
                    "membership.manage",
                    "membership.transfer_owner",
                )
            )
            session.commit()
        seed_engine.dispose()

        command.upgrade(config, "head")
        verify_engine = create_engine(isolated_url)
        with Session(verify_engine) as session:
            owner = session.scalar(
                select(Role).where(
                    Role.organization_id == seed_organization_id,
                    Role.name == "owner",
                )
            )
            assert owner is not None
            owner_permissions = set(
                session.scalars(
                    select(RolePermission.permission).where(RolePermission.role_id == owner.id)
                ).all()
            )
            assert owner_permissions == set(OWNER_PERMISSIONS)
            for role_name, (_, expected_permissions) in ROLE_TEMPLATES.items():
                role = session.scalar(
                    select(Role).where(
                        Role.organization_id == seed_organization_id,
                        Role.name == role_name,
                    )
                )
                assert role is not None
                actual_permissions = set(
                    session.scalars(
                        select(RolePermission.permission).where(RolePermission.role_id == role.id)
                    ).all()
                )
                assert actual_permissions == set(expected_permissions)
        verify_engine.dispose()
        tests = [
            "tests/test_postgres_tenant_rls.py",
            "tests/test_postgres_identity_concurrency.py",
        ]
        return int(pytest.main([*tests, "-o", "addopts=", "-q", "--tb=short"]))
    finally:
        if created:
            with admin_engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin_engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
