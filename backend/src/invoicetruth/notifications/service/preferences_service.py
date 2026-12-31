"""Notification Preferences Service.

P18-028 — User Notification Preferences.
P18-029 — Organization-Level Notification Policies.
P18-030 — Notification Subscription & Event Category Management.
P18-031 — Quiet Hours, Timezones & Delivery Scheduling.
"""

from __future__ import annotations

from datetime import time
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.notifications.domain.models import (
    NotificationSubscription,
    OrganizationNotificationPolicy,
    UserNotificationPreference,
)


class PreferencesService:
    """Manages user notification preferences and organization policies."""

    # Default categories
    DEFAULT_CATEGORIES = [
        "security",
        "approval",
        "document",
        "payment",
        "discrepancy",
        "delivery",
        "investigation",
        "evidence",
        "integration",
        "billing",
        "analytics",
        "marketing",
        "feature_announcement",
    ]

    # Default channels
    DEFAULT_CHANNELS = ["email", "in_app", "digest"]

    def __init__(self, session: Session) -> None:
        self._session = session

    # =========================================================================
    # USER PREFERENCES
    # =========================================================================

    def get_user_preferences(
        self,
        user_id: UUID,
    ) -> list[UserNotificationPreference]:
        """Get all notification preferences for a user."""
        return list(
            self._session.scalars(
                select(UserNotificationPreference)
                .where(UserNotificationPreference.user_id == user_id)
                .order_by(UserNotificationPreference.channel, UserNotificationPreference.category)
            ).all()
        )

    def get_user_preference(
        self,
        user_id: UUID,
        channel: str,
        category: str,
    ) -> UserNotificationPreference | None:
        """Get a specific user preference."""
        return self._session.scalar(
            select(UserNotificationPreference).where(
                UserNotificationPreference.user_id == user_id,
                UserNotificationPreference.channel == channel,
                UserNotificationPreference.category == category,
            )
        )

    def set_user_preference(
        self,
        user_id: UUID,
        channel: str,
        category: str,
        enabled: bool = True,
        frequency: str = "immediate",
        quiet_hours_start: time | None = None,
        quiet_hours_end: time | None = None,
        timezone: str = "UTC",
    ) -> UserNotificationPreference:
        """Set or update a user notification preference."""
        # Validate
        if channel not in self.DEFAULT_CHANNELS:
            raise AppError(
                status=400,
                code="invalid_channel",
                title="Invalid channel",
                detail=f"Channel must be one of: {', '.join(self.DEFAULT_CHANNELS)}",
            )

        if frequency not in ["immediate", "digest_daily", "digest_weekly", "never"]:
            raise AppError(
                status=400,
                code="invalid_frequency",
                title="Invalid frequency",
                detail="Frequency must be one of: immediate, digest_daily, digest_weekly, never",
            )

        pref = self.get_user_preference(user_id, channel, category)

        if pref:
            pref.enabled = enabled
            pref.frequency = frequency
            pref.quiet_hours_start = quiet_hours_start
            pref.quiet_hours_end = quiet_hours_end
            pref.timezone = timezone
        else:
            pref = UserNotificationPreference(
                preference_id=new_id(),
                user_id=user_id,
                channel=channel,
                category=category,
                enabled=enabled,
                frequency=frequency,
                quiet_hours_start=quiet_hours_start,
                quiet_hours_end=quiet_hours_end,
                timezone=timezone,
            )
            self._session.add(pref)

        self._session.flush()
        return pref

    def set_user_preferences_bulk(
        self,
        user_id: UUID,
        preferences: list[dict[str, Any]],
    ) -> list[UserNotificationPreference]:
        """Set multiple user preferences at once."""
        results = []
        for pref_data in preferences:
            pref = self.set_user_preference(
                user_id=user_id,
                channel=pref_data["channel"],
                category=pref_data["category"],
                enabled=pref_data.get("enabled", True),
                frequency=pref_data.get("frequency", "immediate"),
                quiet_hours_start=pref_data.get("quiet_hours_start"),
                quiet_hours_end=pref_data.get("quiet_hours_end"),
                timezone=pref_data.get("timezone", "UTC"),
            )
            results.append(pref)
        return results

    def delete_user_preference(
        self,
        user_id: UUID,
        channel: str,
        category: str,
    ) -> bool:
        """Delete a user preference (reverts to org/system defaults)."""
        pref = self.get_user_preference(user_id, channel, category)
        if pref:
            self._session.delete(pref)
            self._session.flush()
            return True
        return False

    def initialize_default_preferences(
        self, user_id: UUID, timezone: str = "UTC"
    ) -> list[UserNotificationPreference]:
        """Initialize default preferences for a new user."""
        prefs = []
        for category in self.DEFAULT_CATEGORIES:
            for channel in self.DEFAULT_CHANNELS:
                # Default: in_app immediate, email/digest daily for important categories
                if channel == "in_app":
                    frequency = "immediate"
                    enabled = True
                elif channel == "digest":
                    frequency = "digest_daily"
                    enabled = True
                else:  # email
                    frequency = (
                        "digest_daily"
                        if category in ["security", "approval", "payment", "discrepancy"]
                        else "never"
                    )
                    enabled = category in ["security", "approval", "payment", "discrepancy"]

                pref = self.set_user_preference(
                    user_id=user_id,
                    channel=channel,
                    category=category,
                    enabled=enabled,
                    frequency=frequency,
                    timezone=timezone,
                )
                prefs.append(pref)

        return prefs

    # =========================================================================
    # ORGANIZATION POLICIES
    # =========================================================================

    def get_organization_policies(
        self,
        organization_id: UUID,
    ) -> list[OrganizationNotificationPolicy]:
        """Get all notification policies for an organization."""
        return list(
            self._session.scalars(
                select(OrganizationNotificationPolicy)
                .where(OrganizationNotificationPolicy.organization_id == organization_id)
                .order_by(
                    OrganizationNotificationPolicy.channel, OrganizationNotificationPolicy.category
                )
            ).all()
        )

    def get_organization_policy(
        self,
        organization_id: UUID,
        channel: str,
        category: str,
    ) -> OrganizationNotificationPolicy | None:
        """Get a specific organization policy."""
        return self._session.scalar(
            select(OrganizationNotificationPolicy).where(
                OrganizationNotificationPolicy.organization_id == organization_id,
                OrganizationNotificationPolicy.channel == channel,
                OrganizationNotificationPolicy.category == category,
            )
        )

    def set_organization_policy(
        self,
        organization_id: UUID,
        channel: str,
        category: str,
        created_by_user_id: UUID,
        required: bool = False,
        default_enabled: bool = True,
        default_frequency: str = "immediate",
        quiet_hours_start: time | None = None,
        quiet_hours_end: time | None = None,
        escalation_enabled: bool = False,
        escalation_delay_minutes: int | None = None,
    ) -> OrganizationNotificationPolicy:
        """Set or update an organization notification policy."""
        # Validate permissions - would check AdminControl RBAC in production

        if channel not in self.DEFAULT_CHANNELS:
            raise AppError(
                status=400,
                code="invalid_channel",
                title="Invalid channel",
                detail=f"Channel must be one of: {', '.join(self.DEFAULT_CHANNELS)}",
            )

        if default_frequency not in ["immediate", "digest_daily", "digest_weekly", "never"]:
            raise AppError(
                status=400,
                code="invalid_frequency",
                title="Invalid frequency",
                detail="Frequency must be one of: immediate, digest_daily, digest_weekly, never",
            )

        policy = self.get_organization_policy(organization_id, channel, category)

        if policy:
            policy.required = required
            policy.default_enabled = default_enabled
            policy.default_frequency = default_frequency
            policy.quiet_hours_start = quiet_hours_start
            policy.quiet_hours_end = quiet_hours_end
            policy.escalation_enabled = escalation_enabled
            policy.escalation_delay_minutes = escalation_delay_minutes
            policy.updated_by_user_id = created_by_user_id
        else:
            policy = OrganizationNotificationPolicy(
                policy_id=new_id(),
                organization_id=organization_id,
                channel=channel,
                category=category,
                required=required,
                default_enabled=default_enabled,
                default_frequency=default_frequency,
                quiet_hours_start=quiet_hours_start,
                quiet_hours_end=quiet_hours_end,
                escalation_enabled=escalation_enabled,
                escalation_delay_minutes=escalation_delay_minutes,
                created_by_user_id=created_by_user_id,
            )
            self._session.add(policy)

        self._session.flush()
        return policy

    def delete_organization_policy(
        self,
        organization_id: UUID,
        channel: str,
        category: str,
    ) -> bool:
        """Delete an organization policy."""
        policy = self.get_organization_policy(organization_id, channel, category)
        if policy:
            self._session.delete(policy)
            self._session.flush()
            return True
        return False

    def initialize_default_policies(
        self,
        organization_id: UUID,
        created_by_user_id: UUID,
    ) -> list[OrganizationNotificationPolicy]:
        """Initialize default policies for a new organization."""
        policies = []

        # Security: mandatory in-app and email
        for channel in ["in_app", "email"]:
            policy = self.set_organization_policy(
                organization_id=organization_id,
                channel=channel,
                category="security",
                created_by_user_id=created_by_user_id,
                required=True,
                default_enabled=True,
                default_frequency="immediate",
            )
            policies.append(policy)

        # Approval: mandatory in-app, default email
        for channel in ["in_app", "email"]:
            policy = self.set_organization_policy(
                organization_id=organization_id,
                channel=channel,
                category="approval",
                created_by_user_id=created_by_user_id,
                required=(channel == "in_app"),
                default_enabled=True,
                default_frequency="immediate",
            )
            policies.append(policy)

        # Payment: mandatory in-app, default email
        for channel in ["in_app", "email"]:
            policy = self.set_organization_policy(
                organization_id=organization_id,
                channel=channel,
                category="payment",
                created_by_user_id=created_by_user_id,
                required=(channel == "in_app"),
                default_enabled=True,
                default_frequency="immediate",
            )
            policies.append(policy)

        # Discrepancy: mandatory in-app, default email
        for channel in ["in_app", "email"]:
            policy = self.set_organization_policy(
                organization_id=organization_id,
                channel=channel,
                category="discrepancy",
                created_by_user_id=created_by_user_id,
                required=(channel == "in_app"),
                default_enabled=True,
                default_frequency="immediate",
            )
            policies.append(policy)

        # Other categories: default in_app, digest
        other_categories = [
            "document",
            "delivery",
            "investigation",
            "evidence",
            "integration",
            "billing",
            "analytics",
        ]

        for category in other_categories:
            for channel in ["in_app", "digest"]:
                policy = self.set_organization_policy(
                    organization_id=organization_id,
                    channel=channel,
                    category=category,
                    created_by_user_id=created_by_user_id,
                    required=False,
                    default_enabled=True,
                    default_frequency="immediate" if channel == "in_app" else "digest_daily",
                )
                policies.append(policy)

        # Marketing/feature announcements: opt-in only
        for category in ["marketing", "feature_announcement"]:
            for channel in ["email", "in_app", "digest"]:
                policy = self.set_organization_policy(
                    organization_id=organization_id,
                    channel=channel,
                    category=category,
                    created_by_user_id=created_by_user_id,
                    required=False,
                    default_enabled=False,
                    default_frequency="never",
                )
                policies.append(policy)

        return policies

    # =========================================================================
    # SUBSCRIPTIONS
    # =========================================================================

    def get_user_subscriptions(
        self,
        user_id: UUID,
    ) -> list[NotificationSubscription]:
        """Get all subscriptions for a user."""
        return list(
            self._session.scalars(
                select(NotificationSubscription)
                .where(
                    NotificationSubscription.user_id == user_id,
                    NotificationSubscription.is_active.is_(True),
                )
                .order_by(NotificationSubscription.channel, NotificationSubscription.event_category)
            ).all()
        )

    def get_subscription(
        self,
        user_id: UUID,
        event_category: str,
        channel: str,
    ) -> NotificationSubscription | None:
        """Get a specific subscription."""
        return self._session.scalar(
            select(NotificationSubscription).where(
                NotificationSubscription.user_id == user_id,
                NotificationSubscription.event_category == event_category,
                NotificationSubscription.channel == channel,
            )
        )

    def subscribe(
        self,
        user_id: UUID,
        event_category: str,
        channel: str,
    ) -> NotificationSubscription:
        """Subscribe a user to an event category via a channel."""
        sub = self.get_subscription(user_id, event_category, channel)

        if sub:
            sub.is_active = True
        else:
            sub = NotificationSubscription(
                subscription_id=new_id(),
                user_id=user_id,
                event_category=event_category,
                channel=channel,
                is_active=True,
            )
            self._session.add(sub)

        self._session.flush()
        return sub

    def unsubscribe(
        self,
        user_id: UUID,
        event_category: str,
        channel: str,
    ) -> bool:
        """Unsubscribe a user from an event category via a channel."""
        sub = self.get_subscription(user_id, event_category, channel)
        if sub:
            sub.is_active = False
            self._session.flush()
            return True
        return False

    # =========================================================================
    # EFFECTIVE PREFERENCE RESOLUTION
    # =========================================================================

    def get_effective_preference(
        self,
        user_id: UUID,
        organization_id: UUID,
        category: str,
        channel: str,
    ) -> dict[str, Any]:
        """Get the effective preference for a user, combining user pref, org policy, and defaults.

        Returns dict with: enabled, frequency, quiet_hours_start, quiet_hours_end, timezone
        """
        # Get user preference
        user_pref = self.get_user_preference(user_id, channel, category)

        # Get org policy
        org_policy = self.get_organization_policy(organization_id, channel, category)

        # Determine enabled
        if org_policy and org_policy.required:
            enabled = True
        elif user_pref:
            enabled = user_pref.enabled
        elif org_policy:
            enabled = org_policy.default_enabled
        else:
            # System defaults
            if channel == "in_app":
                enabled = True
            elif channel == "digest":
                enabled = True
            else:  # email
                enabled = category in ["security", "approval", "payment", "discrepancy"]

        # Determine frequency
        if user_pref:
            frequency = user_pref.frequency
        elif org_policy:
            frequency = org_policy.default_frequency
        else:
            if channel == "in_app":
                frequency = "immediate"
            elif channel == "digest":
                frequency = "digest_daily"
            else:
                frequency = (
                    "digest_daily"
                    if category in ["security", "approval", "payment", "discrepancy"]
                    else "never"
                )

        # Determine quiet hours
        quiet_hours_start = None
        quiet_hours_end = None
        timezone = "UTC"

        if user_pref:
            quiet_hours_start = user_pref.quiet_hours_start
            quiet_hours_end = user_pref.quiet_hours_end
            timezone = user_pref.timezone
        elif org_policy:
            quiet_hours_start = org_policy.quiet_hours_start
            quiet_hours_end = org_policy.quiet_hours_end

        return {
            "enabled": enabled,
            "frequency": frequency,
            "quiet_hours_start": quiet_hours_start,
            "quiet_hours_end": quiet_hours_end,
            "timezone": timezone,
            "required_by_org": org_policy.required if org_policy else False,
        }

    def is_delivery_allowed(
        self,
        user_id: UUID,
        organization_id: UUID,
        category: str,
        channel: str,
        priority: str = "normal",
    ) -> bool:
        """Check if delivery is allowed for a user/category/channel combination."""
        effective = self.get_effective_preference(user_id, organization_id, category, channel)

        if not effective["enabled"]:
            return False

        if effective["frequency"] == "never":
            return False

        # Check quiet hours for non-urgent
        if priority not in ["urgent", "critical"]:
            # Would check timezone-aware quiet hours here
            pass

        return True


def get_preferences_service(session: Session) -> PreferencesService:
    """Dependency injection for PreferencesService."""
    return PreferencesService(session)
