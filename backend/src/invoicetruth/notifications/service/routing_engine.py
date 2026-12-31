"""Notification Routing Engine.

P18-005 — Notification Rules & Routing Engine Architecture.
P18-009 — Notification Idempotency & Duplicate Prevention.
P18-010 — Notification Priority & Urgency Management.

Determines which users receive notifications, via which channels,
based on preferences, policies, and business rules.
"""

from __future__ import annotations

from datetime import UTC, datetime, time
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.db.models import Membership, User
from invoicetruth.notifications.domain.models import (
    BusinessEvent,
    Notification,
    NotificationSubscription,
    NotificationTemplate,
    OrganizationNotificationPolicy,
    UserNotificationPreference,
)


class NotificationRoutingEngine:
    """Routes notifications to recipients based on rules, preferences, and policies."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    def resolve_recipients(
        self,
        event: BusinessEvent,
        notification: Notification,
        template: NotificationTemplate,
    ) -> list[dict[str, Any]]:
        """Resolve recipients for a notification.

        Returns list of dicts: {"user_id": UUID, "channel": str}
        """
        # Get base recipients from event routing rules
        base_recipients = self._get_base_recipients(event, notification)

        # Apply preferences and policies
        resolved = []
        for recipient in base_recipients:
            user_id = recipient["user_id"]
            channels = recipient.get("channels", ["in_app"])

            for channel in channels:
                if self._should_deliver(
                    user_id,
                    event.organization_id,
                    notification.category,
                    channel,
                    notification.priority,
                ):
                    resolved.append(
                        {
                            "user_id": user_id,
                            "channel": channel,
                        }
                    )

        return resolved

    def _get_base_recipients(
        self,
        event: BusinessEvent,
        notification: Notification,
    ) -> list[dict[str, Any]]:
        """Get base recipients from event routing rules."""
        routing_rules = self._get_routing_rules(event.event_type, event.source_module)

        recipients = []
        for rule in routing_rules:
            users = self._resolve_rule_users(rule, event, notification)
            for user_id in users:
                recipients.append(
                    {
                        "user_id": user_id,
                        "channels": rule.get("channels", ["in_app"]),
                    }
                )

        return recipients

    def _get_routing_rules(self, event_type: str, source_module: str) -> list[dict[str, Any]]:
        """Get routing rules for an event type.

        In production, this could be configurable via AdminControl.
        For now, hardcoded rules based on event type.
        """
        # Default routing rules per event type
        rules_map = {
            "document.uploaded": [
                {"role": "owner", "channels": ["in_app", "digest"]},
                {"role": "admin", "channels": ["in_app", "digest"]},
            ],
            "document.scan.completed": [
                {"role": "owner", "channels": ["in_app", "digest"]},
            ],
            "workflow.task.assigned": [
                {"role": "assignee", "channels": ["in_app", "email"]},
            ],
            "ocr.job.completed": [
                {"role": "owner", "channels": ["in_app", "email", "digest"]},
            ],
            "ocr.job.review_required": [
                {"role": "reviewer", "channels": ["in_app", "email"]},
                {"role": "admin", "channels": ["in_app", "digest"]},
            ],
            "supplier.unresolved": [
                {"role": "ap_team", "channels": ["in_app", "email"]},
                {"role": "admin", "channels": ["in_app", "digest"]},
            ],
            "purchase_order.approved": [
                {"role": "requester", "channels": ["in_app", "email", "digest"]},
                {"role": "approver", "channels": ["in_app", "digest"]},
            ],
            "discrepancy.detected": [
                {"role": "ap_team", "channels": ["in_app", "email"]},
                {"role": "admin", "channels": ["in_app", "email", "digest"]},
            ],
            "delivery.delivered": [
                {"role": "recipient", "channels": ["in_app", "digest"]},
                {"role": "admin", "channels": ["in_app", "digest"]},
            ],
            "delivery.exception": [
                {"role": "recipient", "channels": ["in_app", "email"]},
                {"role": "logistics_team", "channels": ["in_app", "email"]},
                {"role": "admin", "channels": ["in_app", "email", "digest"]},
            ],
            "payment.reconciled": [
                {"role": "finance_team", "channels": ["in_app", "digest"]},
            ],
            "payment.mismatch": [
                {"role": "finance_team", "channels": ["in_app", "email"]},
                {"role": "approver", "channels": ["in_app", "email"]},
                {"role": "admin", "channels": ["in_app", "email", "digest"]},
            ],
            "investigation.assigned": [
                {"role": "assignee", "channels": ["in_app", "email"]},
            ],
            "approval.requested": [
                {"role": "approver", "channels": ["in_app", "email"]},
            ],
            "evidence.access_requested": [
                {"role": "owner", "channels": ["in_app", "email"]},
                {"role": "legal", "channels": ["in_app", "email"]},
            ],
            "integration.disconnected": [
                {"role": "integration_owner", "channels": ["in_app", "email"]},
                {"role": "admin", "channels": ["in_app", "email", "digest"]},
            ],
            "subscription.limit_approaching": [
                {"role": "billing_admin", "channels": ["in_app", "email"]},
                {"role": "owner", "channels": ["in_app", "email"]},
            ],
            "security.incident.created": [
                {"role": "security_admin", "channels": ["in_app", "email"]},
                {"role": "platform_admin", "channels": ["in_app", "email"]},
            ],
        }

        return rules_map.get(
            event_type,
            [
                {"role": "owner", "channels": ["in_app", "digest"]},
                {"role": "admin", "channels": ["in_app", "digest"]},
            ],
        )

    def _resolve_rule_users(
        self,
        rule: dict[str, Any],
        event: BusinessEvent,
        notification: Notification,
    ) -> list[UUID]:
        """Resolve users matching a routing rule."""
        role = rule.get("role")
        org_id = event.organization_id

        # Special handling for specific roles
        if role == "owner":
            return self._get_organization_owners(org_id)
        elif role == "admin":
            return self._get_organization_admins(org_id)
        elif role == "reviewer":
            return self._get_document_reviewers(event, org_id)
        elif role == "ap_team":
            return self._get_ap_team_members(org_id)
        elif role == "requester":
            return self._get_requester(event)
        elif role == "approver":
            return self._get_approvers(event)
        elif role == "recipient":
            return self._get_delivery_recipient(event)
        elif role == "logistics_team":
            return self._get_logistics_team(org_id)
        elif role == "finance_team":
            return self._get_finance_team(org_id)
        elif role == "assignee":
            return self._get_assignee(event)
        elif role == "approver":
            return self._get_approvers(event)
        elif role == "owner":
            return self._get_evidence_owner(event)
        elif role == "legal":
            return self._get_legal_team(org_id)
        elif role == "integration_owner":
            return self._get_integration_owner(event)
        elif role == "billing_admin":
            return self._get_billing_admins(org_id)
        elif role == "security_admin":
            return self._get_security_admins()
        elif role == "platform_admin":
            return self._get_platform_admins()

        return []

    def _get_organization_owners(self, org_id: UUID) -> list[UUID]:
        """Get organization owners."""
        return [
            r[0]
            for r in self._session.execute(
                select(User.id)
                .join(Membership, Membership.user_id == User.id)
                .where(
                    Membership.organization_id == org_id,
                    Membership.role == "owner",
                    Membership.status == "active",
                    User.is_deleted.is_(False),
                    User.account_status == "active",
                )
            ).all()
        ]

    def _get_organization_admins(self, org_id: UUID) -> list[UUID]:
        """Get organization admins."""
        return [
            r[0]
            for r in self._session.execute(
                select(User.id)
                .join(Membership, Membership.user_id == User.id)
                .where(
                    Membership.organization_id == org_id,
                    Membership.role.in_(["owner", "admin"]),
                    Membership.status == "active",
                    User.is_deleted.is_(False),
                    User.account_status == "active",
                )
            ).all()
        ]

    def _get_document_reviewers(self, event: BusinessEvent, org_id: UUID) -> list[UUID]:
        """Get document reviewers for OCR review events."""
        # In production, would link to TruthOCR review assignments
        # For now, return admins
        return self._get_organization_admins(org_id)

    def _get_ap_team_members(self, org_id: UUID) -> list[UUID]:
        """Get AP team members."""
        # Users with AP-related permissions
        return self._get_users_with_capability(org_id, "payables.manage")

    def _get_requester(self, event: BusinessEvent) -> list[UUID]:
        """Get requester from event payload."""
        user_id = event.payload.get("requested_by_user_id") or event.payload.get(
            "created_by_user_id"
        )
        if user_id:
            return [UUID(user_id)]
        return []

    def _get_approvers(self, event: BusinessEvent) -> list[UUID]:
        """Get approvers from event payload."""
        approver_id = event.payload.get("approver_user_id") or event.payload.get(
            "approved_by_user_id"
        )
        if approver_id:
            return [UUID(approver_id)]
        return []

    def _get_delivery_recipient(self, event: BusinessEvent) -> list[UUID]:
        """Get delivery recipient from event payload."""
        user_id = event.payload.get("recipient_user_id") or event.payload.get("contact_user_id")
        if user_id:
            return [UUID(user_id)]
        return []

    def _get_logistics_team(self, org_id: UUID) -> list[UUID]:
        """Get logistics team members."""
        return self._get_users_with_capability(org_id, "delivery.manage")

    def _get_finance_team(self, org_id: UUID) -> list[UUID]:
        """Get finance team members."""
        return self._get_users_with_capability(org_id, "finance.manage")

    def _get_assignee(self, event: BusinessEvent) -> list[UUID]:
        """Get investigation assignee."""
        user_id = event.payload.get("assignee_user_id") or event.payload.get("assigned_to_user_id")
        if user_id:
            return [UUID(user_id)]
        return []

    def _get_evidence_owner(self, event: BusinessEvent) -> list[UUID]:
        """Get evidence owner."""
        user_id = event.payload.get("owner_user_id")
        if user_id:
            return [UUID(user_id)]
        return []

    def _get_legal_team(self, org_id: UUID) -> list[UUID]:
        """Get legal team members."""
        return self._get_users_with_capability(org_id, "evidence.manage")

    def _get_integration_owner(self, event: BusinessEvent) -> list[UUID]:
        """Get integration owner."""
        user_id = event.payload.get("owner_user_id") or event.payload.get("created_by_user_id")
        if user_id:
            return [UUID(user_id)]
        return []

    def _get_billing_admins(self, org_id: UUID) -> list[UUID]:
        """Get billing admins."""
        return self._get_users_with_capability(org_id, "billing.manage")

    def _get_security_admins(self) -> list[UUID]:
        """Get platform security admins."""
        from invoicetruth.admincontrol.domain.models import PlatformRole, PlatformUserAssignment

        return [
            r[0]
            for r in self._session.execute(
                select(PlatformUserAssignment.user_id)
                .join(PlatformRole, PlatformUserAssignment.role_id == PlatformRole.id)
                .where(
                    PlatformRole.role_type == "security_admin",
                    PlatformUserAssignment.status == "active",
                )
            ).all()
        ]

    def _get_platform_admins(self) -> list[UUID]:
        """Get platform admins."""
        from invoicetruth.admincontrol.domain.models import PlatformRole, PlatformUserAssignment

        return [
            r[0]
            for r in self._session.execute(
                select(PlatformUserAssignment.user_id)
                .join(PlatformRole, PlatformUserAssignment.role_id == PlatformRole.id)
                .where(
                    PlatformRole.role_type.in_(["super_admin", "platform_admin"]),
                    PlatformUserAssignment.status == "active",
                )
            ).all()
        ]

    def _get_users_with_capability(self, org_id: UUID, capability: str) -> list[UUID]:
        """Get users in organization with a specific capability."""
        # This would check tenant-level permissions
        # For now, return admins as fallback
        return self._get_organization_admins(org_id)

    def _should_deliver(
        self,
        user_id: UUID,
        org_id: UUID,
        category: str,
        channel: str,
        priority: str,
    ) -> bool:
        """Determine if a notification should be delivered to a user via a channel.

        Applies the preference/policy resolution algorithm from P18-002.
        """
        # 1. Check org policy
        org_policy = self._session.scalar(
            select(OrganizationNotificationPolicy).where(
                OrganizationNotificationPolicy.organization_id == org_id,
                OrganizationNotificationPolicy.category == category,
                OrganizationNotificationPolicy.channel == channel,
            )
        )

        if org_policy and org_policy.required:
            # Org mandates this channel - cannot opt out
            pass  # Continue to check user preference for frequency
        elif org_policy and not org_policy.default_enabled:
            # Org defaults to disabled - user must explicitly enable
            user_pref = self._get_user_preference(user_id, channel, category)
            if not user_pref or not user_pref.enabled:
                return False

        # 2. Check user preference
        user_pref = self._get_user_preference(user_id, channel, category)
        if user_pref:
            if not user_pref.enabled:
                return False
            if user_pref.frequency == "never":
                return False
        else:
            # No user preference - use org default or system default
            if org_policy:
                if org_policy.default_frequency == "never":
                    return False
            # System default: enabled for in_app, digest; email requires opt-in for some categories
            if channel == "email" and category not in ["security", "approval", "payment"]:
                # Check if user has subscription for this category
                sub = self._session.scalar(
                    select(NotificationSubscription).where(
                        NotificationSubscription.user_id == user_id,
                        NotificationSubscription.event_category == category,
                        NotificationSubscription.channel == channel,
                        NotificationSubscription.is_active.is_(True),
                    )
                )
                if not sub:
                    return False

        # 3. Check quiet hours (for non-urgent/critical)
        if priority not in ["urgent", "critical"]:
            if self._is_in_quiet_hours(user_id, org_id, category, channel):
                return False

        # 4. Check subscription (opt-in categories)
        if category in ["analytics", "marketing", "feature_announcement"]:
            sub = self._session.scalar(
                select(NotificationSubscription).where(
                    NotificationSubscription.user_id == user_id,
                    NotificationSubscription.event_category == category,
                    NotificationSubscription.channel == channel,
                    NotificationSubscription.is_active.is_(True),
                )
            )
            if not sub:
                return False

        return True

    def _get_user_preference(
        self,
        user_id: UUID,
        channel: str,
        category: str,
    ) -> UserNotificationPreference | None:
        """Get user notification preference."""
        return self._session.scalar(
            select(UserNotificationPreference).where(
                UserNotificationPreference.user_id == user_id,
                UserNotificationPreference.channel == channel,
                UserNotificationPreference.category == category,
            )
        )

    def _is_in_quiet_hours(
        self,
        user_id: UUID,
        org_id: UUID,
        category: str,
        channel: str,
    ) -> bool:
        """Check if current time is in quiet hours for user/org."""
        now = datetime.now(UTC).time()

        # Check user preference quiet hours
        user_pref = self._get_user_preference(user_id, channel, category)
        if user_pref and user_pref.quiet_hours_start and user_pref.quiet_hours_end:
            if self._time_in_range(now, user_pref.quiet_hours_start, user_pref.quiet_hours_end):
                return True

        # Check org policy quiet hours
        org_policy = self._session.scalar(
            select(OrganizationNotificationPolicy).where(
                OrganizationNotificationPolicy.organization_id == org_id,
                OrganizationNotificationPolicy.category == category,
                OrganizationNotificationPolicy.channel == channel,
            )
        )
        if org_policy and org_policy.quiet_hours_start and org_policy.quiet_hours_end:
            if self._time_in_range(now, org_policy.quiet_hours_start, org_policy.quiet_hours_end):
                return True

        return False

    def _time_in_range(self, current: time, start: time, end: time) -> bool:
        """Check if current time is in range [start, end)."""
        if start <= end:
            return start <= current < end
        else:  # Overnight range (e.g., 22:00 to 07:00)
            return current >= start or current < end

    def get_delivery_timing(
        self,
        user_id: UUID,
        org_id: UUID,
        category: str,
        channel: str,
        priority: str,
    ) -> str:
        """Get delivery timing for a notification.

        Returns: "immediate", "digest_daily", "digest_weekly", "scheduled"
        """
        # Urgent/critical always immediate
        if priority in ["urgent", "critical"]:
            return "immediate"

        # Check user preference
        user_pref = self._get_user_preference(user_id, channel, category)
        if user_pref:
            return user_pref.frequency

        # Check org policy
        org_policy = self._session.scalar(
            select(OrganizationNotificationPolicy).where(
                OrganizationNotificationPolicy.organization_id == org_id,
                OrganizationNotificationPolicy.category == category,
                OrganizationNotificationPolicy.channel == channel,
            )
        )
        if org_policy:
            return org_policy.default_frequency

        # System defaults
        if channel == "in_app":
            return "immediate"
        elif channel == "digest":
            return "digest_daily"
        elif channel == "email":
            return "digest_daily"  # Default to daily digest for email

        return "immediate"


def get_routing_engine(session: Session) -> NotificationRoutingEngine:
    """Dependency injection for NotificationRoutingEngine."""
    return NotificationRoutingEngine(session)
