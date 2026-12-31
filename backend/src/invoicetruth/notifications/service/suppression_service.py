"""Email Suppression Service.

P18-019 — Bounce, Complaint & Suppression Management.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.notifications.domain.models import EmailSuppression


class SuppressionService:
    """Manages email suppression list for bounce/complaint handling."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # =========================================================================
    # SUPPRESSION MANAGEMENT
    # =========================================================================

    def add_suppression(
        self,
        email: str,
        reason: str,
        source: str = "manual_admin",
        provider: str | None = None,
        provider_event_id: str | None = None,
        expires_at: datetime | None = None,
        created_by_user_id: UUID | None = None,
        notes: str | None = None,
    ) -> EmailSuppression:
        """Add an email to the suppression list."""
        email_lower = email.lower().strip()

        # Validate reason
        valid_reasons = [
            "hard_bounce",
            "soft_bounce",
            "complaint",
            "unsubscribe",
            "invalid_recipient",
            "manual_block",
        ]
        if reason not in valid_reasons:
            raise AppError(
                status=400,
                code="invalid_suppression_reason",
                title="Invalid suppression reason",
                detail=f"Reason must be one of: {', '.join(valid_reasons)}",
            )

        # Validate source
        if source not in ["provider_webhook", "manual_admin"]:
            raise AppError(
                status=400,
                code="invalid_suppression_source",
                title="Invalid suppression source",
                detail="Source must be provider_webhook or manual_admin",
            )

        # Check existing
        existing = self._session.scalar(
            select(EmailSuppression).where(EmailSuppression.email_lower == email_lower)
        )

        # Severity order for conflict resolution
        severity_order = {
            "hard_bounce": 6,
            "complaint": 5,
            "unsubscribe": 4,
            "invalid_recipient": 3,
            "soft_bounce": 2,
            "manual_block": 1,
        }

        if existing:
            # Update if new reason is more severe
            if severity_order.get(reason, 0) > severity_order.get(existing.reason, 0):
                existing.reason = reason
                existing.source = source
                existing.provider = provider
                existing.provider_event_id = provider_event_id
                existing.suppressed_at = datetime.now(UTC)
                if expires_at:
                    existing.expires_at = expires_at
                if notes:
                    existing.notes = notes
                if created_by_user_id:
                    existing.created_by_user_id = created_by_user_id
                self._session.flush()
            return existing

        suppression = EmailSuppression(
            suppression_id=new_id(),
            email_lower=email_lower,
            reason=reason,
            source=source,
            provider=provider,
            provider_event_id=provider_event_id,
            expires_at=expires_at,
            created_by_user_id=created_by_user_id,
            notes=notes,
        )

        self._session.add(suppression)
        self._session.flush()
        return suppression

    def remove_suppression(self, email: str) -> bool:
        """Remove an email from the suppression list."""
        email_lower = email.lower().strip()

        suppression = self._session.scalar(
            select(EmailSuppression).where(EmailSuppression.email_lower == email_lower)
        )

        if suppression:
            self._session.delete(suppression)
            self._session.flush()
            return True

        return False

    def is_suppressed(self, email: str) -> tuple[bool, EmailSuppression | None]:
        """Check if an email is currently suppressed."""
        email_lower = email.lower().strip()

        suppression = self._session.scalar(
            select(EmailSuppression).where(
                EmailSuppression.email_lower == email_lower,
                or_(
                    EmailSuppression.expires_at.is_(None),
                    EmailSuppression.expires_at > datetime.now(UTC),
                ),
            )
        )

        return (suppression is not None, suppression)

    def get_suppression(self, email: str) -> EmailSuppression | None:
        """Get suppression record for an email."""
        return self._session.scalar(
            select(EmailSuppression).where(
                EmailSuppression.email_lower == email.lower().strip(),
            )
        )

    def list_suppressions(
        self,
        reason: str | None = None,
        provider: str | None = None,
        active_only: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> list[EmailSuppression]:
        """List suppressions with filters."""
        query = select(EmailSuppression)

        if active_only:
            query = query.where(
                or_(
                    EmailSuppression.expires_at.is_(None),
                    EmailSuppression.expires_at > datetime.now(UTC),
                )
            )

        if reason:
            query = query.where(EmailSuppression.reason == reason)

        if provider:
            query = query.where(EmailSuppression.provider == provider)

        query = query.order_by(EmailSuppression.suppressed_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def get_suppression_stats(self) -> dict[str, Any]:
        """Get suppression statistics."""
        now = datetime.now(UTC)

        total = self._session.scalar(select(func.count(EmailSuppression.suppression_id)))

        active = self._session.scalar(
            select(func.count(EmailSuppression.suppression_id)).where(
                or_(
                    EmailSuppression.expires_at.is_(None),
                    EmailSuppression.expires_at > now,
                )
            )
        )

        expired = self._session.scalar(
            select(func.count(EmailSuppression.suppression_id)).where(
                EmailSuppression.expires_at <= now,
            )
        )

        by_reason = dict(
            self._session.execute(
                select(EmailSuppression.reason, func.count(EmailSuppression.suppression_id))
                .where(
                    or_(
                        EmailSuppression.expires_at.is_(None),
                        EmailSuppression.expires_at > now,
                    )
                )
                .group_by(EmailSuppression.reason)
            ).all()
        )

        by_provider = dict(
            self._session.execute(
                select(EmailSuppression.provider, func.count(EmailSuppression.suppression_id))
                .where(
                    or_(
                        EmailSuppression.expires_at.is_(None),
                        EmailSuppression.expires_at > now,
                    )
                )
                .group_by(EmailSuppression.provider)
            ).all()
        )

        by_source = dict(
            self._session.execute(
                select(EmailSuppression.source, func.count(EmailSuppression.suppression_id))
                .where(
                    or_(
                        EmailSuppression.expires_at.is_(None),
                        EmailSuppression.expires_at > now,
                    )
                )
                .group_by(EmailSuppression.source)
            ).all()
        )

        return {
            "total": total or 0,
            "active": active or 0,
            "expired": expired or 0,
            "by_reason": by_reason,
            "by_provider": by_provider,
            "by_source": by_source,
        }

    def cleanup_expired_suppressions(self) -> int:
        """Remove expired suppressions.

        Returns number of removed suppressions.
        """
        now = datetime.now(UTC)

        result = self._session.execute(
            select(EmailSuppression).where(
                EmailSuppression.expires_at <= now,
            )
        )

        count = 0
        for suppression in result.scalars().all():
            self._session.delete(suppression)
            count += 1

        self._session.flush()
        return count

    def bulk_add_suppressions(
        self,
        emails: list[str],
        reason: str,
        source: str = "manual_admin",
        provider: str | None = None,
        notes: str | None = None,
        created_by_user_id: UUID | None = None,
    ) -> dict[str, int]:
        """Bulk add suppressions.

        Returns dict with added, skipped, failed counts.
        """
        added = 0
        skipped = 0
        failed = 0

        for email in emails:
            try:
                result = self.add_suppression(
                    email=email,
                    reason=reason,
                    source=source,
                    provider=provider,
                    notes=notes,
                    created_by_user_id=created_by_user_id,
                )
                if result:
                    added += 1
                else:
                    skipped += 1
            except Exception:
                failed += 1

        return {"added": added, "skipped": skipped, "failed": failed}

    def sync_provider_suppressions(
        self,
        provider: str,
        suppressions: list[dict[str, Any]],
    ) -> dict[str, int]:
        """Sync suppressions from a provider.

        Expected format for each suppression:
        {
            "email": "user@example.com",
            "reason": "hard_bounce",
            "provider_event_id": "event-id",
            "timestamp": "2026-01-01T00:00:00Z",
        }
        """
        added = 0
        updated = 0
        failed = 0

        for supp in suppressions:
            try:
                email = supp["email"]
                reason = supp["reason"]

                # Map provider reason to standard reason
                standard_reason = self._map_provider_reason(provider, reason)

                existing = self.get_suppression(email)

                if existing:
                    # Update if more severe
                    severity_order = {
                        "hard_bounce": 6,
                        "complaint": 5,
                        "unsubscribe": 4,
                        "invalid_recipient": 3,
                        "soft_bounce": 2,
                        "manual_block": 1,
                    }
                    if severity_order.get(standard_reason, 0) > severity_order.get(
                        existing.reason, 0
                    ):
                        existing.reason = standard_reason
                        existing.provider = provider
                        existing.provider_event_id = supp.get("provider_event_id")
                        existing.suppressed_at = datetime.now(UTC)
                        updated += 1
                else:
                    self.add_suppression(
                        email=email,
                        reason=standard_reason,
                        source="provider_webhook",
                        provider=provider,
                        provider_event_id=supp.get("provider_event_id"),
                    )
                    added += 1
            except Exception:
                failed += 1

        return {"added": added, "updated": updated, "failed": failed}

    def _map_provider_reason(self, provider: str, reason: str) -> str:
        """Map provider-specific reason to standard reason."""
        # Common mappings
        reason_lower = reason.lower()

        if "hard" in reason_lower or "permanent" in reason_lower:
            return "hard_bounce"
        if "soft" in reason_lower or "temporary" in reason_lower:
            return "soft_bounce"
        if "complaint" in reason_lower or "spam" in reason_lower or "abuse" in reason_lower:
            return "complaint"
        if "unsub" in reason_lower or "opt-out" in reason_lower:
            return "unsubscribe"
        if "invalid" in reason_lower or "not found" in reason_lower or "unknown" in reason_lower:
            return "invalid_recipient"

        return "hard_bounce"  # Default to most restrictive


def get_suppression_service(session: Session) -> SuppressionService:
    """Dependency injection for SuppressionService."""
    return SuppressionService(session)
