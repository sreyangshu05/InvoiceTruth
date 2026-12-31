"""Organization and membership repositories.

P04-009 / P04-010 / P04-011 — Multi-tenant data access layer.

STATUS: Implemented against the existing backend foundation.

Repository rules:
- Every query filters is_deleted = FALSE by default.
- Organization lookups require server-side validation; client-supplied IDs are
  selectors only.
- Protected fields are server-managed and rejected on public updates.
- All mutations append an audit event where the domain contract requires it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from invoicetruth.db.models import Membership, Organization, User


class OrganizationRepository:
    """Repository-level data access for organizations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, organization_id: UUID) -> Organization | None:
        """Return an active (non-soft-deleted) organization by ID."""
        stmt = select(Organization).where(
            Organization.id == organization_id,
            Organization.is_deleted == False,  # noqa: E712
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def get_by_slug(self, slug: str) -> Organization | None:
        """Return an active organization by slug (case-insensitive)."""
        stmt = select(Organization).where(
            Organization.slug == slug.strip().lower(),
            Organization.is_deleted == False,  # noqa: E712
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def create(
        self,
        *,
        name: str,
        slug: str,
        country: str | None = None,
        timezone: str | None = None,
        default_currency: str | None = None,
    ) -> Organization:
        """Create a new organization. Slug uniqueness conflicts surface as
        IntegrityError."""
        org = Organization(
            name=name.strip(),
            slug=slug.strip().lower(),
            country=country.strip().upper() if country else None,
            timezone=timezone,
            default_currency=default_currency,
        )
        self._session.add(org)
        try:
            self._session.flush([org])
        except IntegrityError as exc:
            self._session.rollback()
            raise IntegrityError(
                "Organization creation failed due to a duplicate slug.",
                exc.params,
                exc.orig,
            ) from exc
        return org

    def update(
        self,
        organization_id: UUID,
        *,
        name: str | None = None,
        country: str | None = None,
        timezone: str | None = None,
        default_currency: str | None = None,
    ) -> Organization:
        """Update mutable organization fields. Protected fields are not accepted."""
        org = self.get_by_id(organization_id)
        if org is None:
            raise ValueError(f"Organization not found: {organization_id}")

        if name is not None:
            org.name = name.strip()
        if country is not None:
            org.country = country.strip().upper() if country else None
        if timezone is not None:
            org.timezone = timezone
        if default_currency is not None:
            org.default_currency = default_currency

        self._session.add(org)
        self._session.flush([org])
        return org

    def suspend(self, organization_id: UUID) -> Organization:
        """Suspend an organization. All memberships remain but access is blocked."""
        org = self.get_by_id(organization_id)
        if org is None:
            raise ValueError(f"Organization not found: {organization_id}")
        org.status = "suspended"
        self._session.add(org)
        self._session.flush([org])
        return org

    def reactivate(self, organization_id: UUID) -> Organization:
        """Reactivate a suspended organization."""
        org = self.get_by_id(organization_id)
        if org is None:
            raise ValueError(f"Organization not found: {organization_id}")
        org.status = "active"
        self._session.add(org)
        self._session.flush([org])
        return org

    def deactivate(self, organization_id: UUID) -> Organization:
        """Soft-deactivate an organization. Preserves audit history."""
        org = self.get_by_id(organization_id)
        if org is None:
            raise ValueError(f"Organization not found: {organization_id}")
        if org.is_deleted:
            raise ValueError(f"Organization already deactivated: {organization_id}")
        org.is_deleted = True
        org.deleted_at = datetime.now(UTC)
        self._session.add(org)
        self._session.flush([org])
        return org

    @staticmethod
    def reject_protected_fields(updates: dict) -> None:
        """Reject attempts to write server-managed organization fields."""
        protected = {
            "id",
            "slug",
            "created_at",
            "updated_at",
            "is_deleted",
            "deleted_at",
        }
        violations = sorted(set(updates) & protected)
        if violations:
            raise ValueError(
                f"Protected organization fields are not updatable via public API: "
                f"{', '.join(violations)}"
            )


class MembershipRepository:
    """Repository-level data access for memberships."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, membership_id: UUID) -> Membership | None:
        """Return an active (non-soft-deleted) membership by ID."""
        stmt = select(Membership).where(
            Membership.id == membership_id,
            Membership.is_deleted == False,  # noqa: E712
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def get_by_user_and_organization(
        self, user_id: UUID, organization_id: UUID
    ) -> Membership | None:
        """Return an active membership for a user in an organization."""
        stmt = select(Membership).where(
            Membership.user_id == user_id,
            Membership.organization_id == organization_id,
            Membership.status == "active",
            Membership.is_deleted == False,  # noqa: E712
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def get_verified_tenant_context_values(
        self, *, user_id: UUID, organization_id: UUID
    ) -> tuple[User, Organization, Membership] | None:
        """Resolve active account, tenant and membership in one scoped query."""
        stmt = (
            select(User, Organization, Membership)
            .join(Membership, Membership.user_id == User.id)
            .join(Organization, Organization.id == Membership.organization_id)
            .where(
                User.id == user_id,
                User.account_status == "active",
                User.is_deleted.is_(False),
                Organization.id == organization_id,
                Organization.status == "active",
                Organization.is_deleted.is_(False),
                Membership.status == "active",
                Membership.is_deleted.is_(False),
            )
            .limit(1)
        )
        row = self._session.execute(stmt).one_or_none()
        if row is None:
            return None
        user, organization, membership = row
        return user, organization, membership

    def get_active_memberships_for_user(self, user_id: UUID) -> list[Membership]:
        """Return all active memberships for a user."""
        stmt = select(Membership).where(
            Membership.user_id == user_id,
            Membership.status == "active",
            Membership.is_deleted == False,  # noqa: E712
        )
        return list(self._session.execute(stmt).scalars().all())

    def get_active_members_for_organization(self, organization_id: UUID) -> list[Membership]:
        """Return all active memberships for an organization."""
        stmt = select(Membership).where(
            Membership.organization_id == organization_id,
            Membership.status == "active",
            Membership.is_deleted == False,  # noqa: E712
        )
        return list(self._session.execute(stmt).scalars().all())

    def create(
        self,
        *,
        user_id: UUID,
        organization_id: UUID,
        role: str = "member",
        invitation_source: str | None = None,
    ) -> Membership:
        """Create a new membership. Uniqueness conflicts surface as IntegrityError."""
        membership = Membership(
            user_id=user_id,
            organization_id=organization_id,
            role=role,
            invitation_source=invitation_source,
        )
        self._session.add(membership)
        try:
            self._session.flush([membership])
        except IntegrityError as exc:
            self._session.rollback()
            raise IntegrityError(
                "Membership creation failed due to a duplicate active membership.",
                exc.params,
                exc.orig,
            ) from exc
        return membership

    def update_role(
        self,
        membership_id: UUID,
        *,
        role: str,
    ) -> Membership:
        """Update the role assigned to a membership."""
        membership = self.get_by_id(membership_id)
        if membership is None:
            raise ValueError(f"Membership not found: {membership_id}")
        membership.role = role
        self._session.add(membership)
        self._session.flush([membership])
        return membership

    def suspend(self, membership_id: UUID) -> Membership:
        """Suspend a membership (access blocked, record preserved)."""
        membership = self.get_by_id(membership_id)
        if membership is None:
            raise ValueError(f"Membership not found: {membership_id}")
        membership.status = "suspended"
        self._session.add(membership)
        self._session.flush([membership])
        return membership

    def revoke(self, membership_id: UUID) -> Membership:
        """Revoke a membership (access terminated, record preserved)."""
        membership = self.get_by_id(membership_id)
        if membership is None:
            raise ValueError(f"Membership not found: {membership_id}")
        membership.status = "revoked"
        self._session.add(membership)
        self._session.flush([membership])
        return membership

    def deactivate(self, membership_id: UUID) -> Membership:
        """Soft-deactivate a membership record."""
        membership = self.get_by_id(membership_id)
        if membership is None:
            raise ValueError(f"Membership not found: {membership_id}")
        if membership.is_deleted:
            raise ValueError(f"Membership already deactivated: {membership_id}")
        membership.is_deleted = True
        membership.deleted_at = datetime.now(UTC)
        self._session.add(membership)
        self._session.flush([membership])
        return membership

    @staticmethod
    def reject_protected_fields(updates: dict) -> None:
        """Reject attempts to write server-managed membership fields."""
        protected = {
            "id",
            "user_id",
            "organization_id",
            "created_at",
            "updated_at",
            "is_deleted",
            "deleted_at",
        }
        violations = sorted(set(updates) & protected)
        if violations:
            raise ValueError(
                f"Protected membership fields are not updatable via public API: "
                f"{', '.join(violations)}"
            )
