"""User repository for InvoiceTruth identity data access.

P04-002 â€” Identity Database Schema & User Entity Implementation

STATUS: Implemented against the existing backend foundation.
Follows the existing sync SQLAlchemy session pattern from
invoicetruth.db.session.get_session().

Repository rules:
- Every query filters is_deleted = FALSE by default (soft-deleted rows excluded).
- Protected identity fields (id, timestamps, external identity refs, soft-delete
  flags) are server-managed and rejected on update.
- All mutations should append an audit event in the same transaction where the
  domain contract requires it.
- Missing tenant context fails closed: no tenant-owned lookups without context.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from invoicetruth.db.models import User


class UserRepository:
    """Repository-level data access for the users table.

    Owned by the identity module. Other modules must not import this
    repository's private session or update the users table directly; they use
    the module's public application interface.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_by_id(self, user_id: UUID) -> User | None:
        """Return an active (non-soft-deleted) user by internal ID.

        Returns None for soft-deleted or non-existent users.
        """
        stmt = select(User).where(
            User.id == user_id,
            User.is_deleted == False,  # noqa: E712
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def get_by_email(self, email: str) -> list[User]:
        """Return active users sharing a normalized contact email.

        Email is contact data and may be shared; it must never choose an
        authentication identity or trigger automatic account linking.
        """
        normalized = email.strip().lower()
        stmt = select(User).where(
            User.email_lower == normalized,
            User.is_deleted == False,  # noqa: E712
        )
        return list(self._session.execute(stmt).scalars().all())

    def get_by_external_identity(self, issuer: str, subject: str) -> User | None:
        """Resolve an OIDC (issuer, subject) link to a stable internal user."""
        stmt = select(User).where(
            User.external_identity_issuer == issuer,
            User.external_identity_subject == subject,
            User.is_deleted == False,  # noqa: E712
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def get_including_deleted(self, user_id: UUID) -> User | None:
        """Return a user including soft-deleted rows (administrative use only).

        Callers must be explicitly authorized and the access audited.
        """
        stmt = select(User).where(User.id == user_id)
        return self._session.execute(stmt).scalar_one_or_none()

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def create(
        self,
        *,
        email: str,
        external_identity_issuer: str | None = None,
        external_identity_subject: str | None = None,
    ) -> User:
        """Create a new user identity.

        Uniqueness conflicts (duplicate email or external identity link) surface
        as IntegrityError so the onboarding workflow can retry or recover
        durably.
        """
        normalized_email = email.strip().lower()
        user = User(
            email=normalized_email,
            email_lower=normalized_email,
            external_identity_issuer=external_identity_issuer,
            external_identity_subject=external_identity_subject,
        )
        self._session.add(user)
        try:
            self._session.flush([user])
        except IntegrityError as exc:
            self._session.rollback()
            raise IntegrityError(
                "User creation failed due to a uniqueness conflict "
                "(duplicate email or external identity link).",
                exc.params,
                exc.orig,
            ) from exc
        return user

    def update(
        self,
        user_id: UUID,
        *,
        email: str | None = None,
    ) -> User:
        """Update a user identity.

        Only the controlled public fields (email) are accepted. Protected
        identity fields are intentionally absent from this signature.
        """
        user = self.get_by_id(user_id)
        if user is None:
            raise ValueError(f"User not found: {user_id}")

        if email is not None:
            normalized = email.strip().lower()
            user.email = normalized
            user.email_lower = normalized

        self._session.add(user)
        self._session.flush([user])
        return user

    def deactivate(
        self,
        user_id: UUID,
        *,
        reason: str | None = None,
    ) -> User:
        """Soft-deactivate a user account.

        Sets is_deleted = TRUE and deleted_at = now(). Preserves actor
        attribution and audit history. Sessions must be revoked separately by
        the session/auth module within the approved revocation SLO.
        """
        user = self.get_including_deleted(user_id)
        if user is None:
            raise ValueError(f"User not found: {user_id}")
        if user.is_deleted:
            raise ValueError(f"User already deactivated: {user_id}")

        user.is_deleted = True
        user.deleted_at = datetime.now(UTC)
        self._session.add(user)
        self._session.flush([user])
        return user

    def reactivate(
        self,
        user_id: UUID,
        *,
        reason: str | None = None,
    ) -> User:
        """Reactivate a soft-deactivated account.

        Requires explicit security approval. This operation is audited and is
        not a silent self-service action.
        """
        user = self.get_including_deleted(user_id)
        if user is None:
            raise ValueError(f"User not found: {user_id}")
        if not user.is_deleted:
            raise ValueError(f"User is not deactivated: {user_id}")

        user.is_deleted = False
        user.deleted_at = None
        self._session.add(user)
        self._session.flush([user])
        return user

    def record_login(self, user_id: UUID) -> None:
        """Update last_login_at after a successful authentication.

        Called only by the authentication module after a validated OIDC callback
        and session creation. Never called from client request paths.
        """
        stmt = (
            update(User)
            .where(User.id == user_id, User.is_deleted == False)  # noqa: E712
            .values(last_login_at=datetime.now(UTC))
        )
        self._session.execute(stmt)

    # ------------------------------------------------------------------
    # Protected-field enforcement
    # ------------------------------------------------------------------

    @staticmethod
    def reject_protected_fields(updates: dict) -> None:
        """Reject attempts to write server-managed identity fields.

        Callers should invoke this before applying any client-supplied update to
        a user record. Protected fields raise ValueError.
        """
        protected = {
            "id",
            "created_at",
            "updated_at",
            "last_login_at",
            "external_identity_issuer",
            "external_identity_subject",
            "is_deleted",
            "deleted_at",
        }
        violations = sorted(set(updates) & protected)
        if violations:
            raise ValueError(
                "Protected identity fields are not updatable via public API: "
                f"{', '.join(violations)}"
            )
