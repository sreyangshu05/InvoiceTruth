"""Notification Preferences API Routes.

P18-028 — User Notification Preferences.
P18-029 — Organization-Level Notification Policies.
P18-030 — Notification Subscription & Event Category Management.
P18-031 — Quiet Hours, Timezones & Delivery Scheduling.
"""

from __future__ import annotations

from datetime import time
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.notifications.api.tenant_context import (
    notification_mutation_context,
    notification_tenant_context,
)
from invoicetruth.notifications.service.preferences_service import PreferencesService

router = APIRouter(prefix="/api/v1/notifications", tags=["notification-preferences"])


# =============================================================================
# SCHEMAS
# =============================================================================


class UserPreferenceResponse(BaseModel):
    preference_id: UUID
    user_id: UUID
    channel: str
    category: str
    enabled: bool
    frequency: str
    quiet_hours_start: str | None
    quiet_hours_end: str | None
    timezone: str
    created_at: str
    updated_at: str


class UserPreferenceCreateRequest(BaseModel):
    channel: str = Field(pattern="^(email|in_app|digest)$")
    category: str
    enabled: bool = True
    frequency: str = Field(
        default="immediate", pattern="^(immediate|digest_daily|digest_weekly|never)$"
    )
    quiet_hours_start: str | None = None  # HH:MM format
    quiet_hours_end: str | None = None
    timezone: str = "UTC"


class UserPreferenceUpdateRequest(BaseModel):
    enabled: bool | None = None
    frequency: str | None = Field(
        default=None, pattern="^(immediate|digest_daily|digest_weekly|never)$"
    )
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    timezone: str | None = None


class OrganizationPolicyResponse(BaseModel):
    policy_id: UUID
    organization_id: UUID
    category: str
    channel: str
    required: bool
    default_enabled: bool
    default_frequency: str
    quiet_hours_start: str | None
    quiet_hours_end: str | None
    escalation_enabled: bool
    escalation_delay_minutes: int | None
    created_at: str
    updated_at: str


class OrganizationPolicyCreateRequest(BaseModel):
    category: str
    channel: str = Field(pattern="^(email|in_app|digest)$")
    required: bool = False
    default_enabled: bool = True
    default_frequency: str = Field(
        default="immediate", pattern="^(immediate|digest_daily|digest_weekly|never)$"
    )
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    escalation_enabled: bool = False
    escalation_delay_minutes: int | None = None


class OrganizationPolicyUpdateRequest(BaseModel):
    required: bool | None = None
    default_enabled: bool | None = None
    default_frequency: str | None = Field(
        default=None, pattern="^(immediate|digest_daily|digest_weekly|never)$"
    )
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    escalation_enabled: bool | None = None
    escalation_delay_minutes: int | None = None


class SubscriptionResponse(BaseModel):
    subscription_id: UUID
    user_id: UUID
    event_category: str
    channel: str
    is_active: bool
    created_at: str
    updated_at: str


class SubscriptionCreateRequest(BaseModel):
    event_category: str
    channel: str = Field(pattern="^(email|in_app|digest)$")


class EffectivePreferenceResponse(BaseModel):
    enabled: bool
    frequency: str
    quiet_hours_start: str | None
    quiet_hours_end: str | None
    timezone: str
    required_by_org: bool


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_preferences_service(
    db: Session = Depends(get_session),
) -> PreferencesService:
    return PreferencesService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# USER PREFERENCES ENDPOINTS
# =============================================================================


@router.get("/preferences", response_model=list[UserPreferenceResponse])
def list_user_preferences(
    request: Request,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
) -> list[UserPreferenceResponse]:
    """List all notification preferences for the current user."""
    tenant = notification_tenant_context(request, db)

    prefs = preferences_service.get_user_preferences(tenant.user_id)
    return [
        UserPreferenceResponse(
            preference_id=p.preference_id,
            user_id=p.user_id,
            channel=p.channel,
            category=p.category,
            enabled=p.enabled,
            frequency=p.frequency,
            quiet_hours_start=p.quiet_hours_start.isoformat() if p.quiet_hours_start else None,
            quiet_hours_end=p.quiet_hours_end.isoformat() if p.quiet_hours_end else None,
            timezone=p.timezone,
            created_at=p.created_at.isoformat(),
            updated_at=p.updated_at.isoformat(),
        )
        for p in prefs
    ]


@router.get("/preferences/{channel}/{category}", response_model=UserPreferenceResponse)
def get_user_preference(
    channel: str,
    category: str,
    request: Request,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
) -> UserPreferenceResponse:
    """Get a specific user preference."""
    tenant = notification_tenant_context(request, db)

    pref = preferences_service.get_user_preference(tenant.user_id, channel, category)
    if not pref:
        raise AppError(
            status=404,
            code="preference_not_found",
            title="Preference not found",
            detail="User preference not found",
        )

    return UserPreferenceResponse(
        preference_id=pref.preference_id,
        user_id=pref.user_id,
        channel=pref.channel,
        category=pref.category,
        enabled=pref.enabled,
        frequency=pref.frequency,
        quiet_hours_start=pref.quiet_hours_start.isoformat() if pref.quiet_hours_start else None,
        quiet_hours_end=pref.quiet_hours_end.isoformat() if pref.quiet_hours_end else None,
        timezone=pref.timezone,
        created_at=pref.created_at.isoformat(),
        updated_at=pref.updated_at.isoformat(),
    )


@router.put("/preferences/{channel}/{category}", response_model=UserPreferenceResponse)
def set_user_preference(
    channel: str,
    category: str,
    request: Request,
    pref_data: UserPreferenceCreateRequest,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
) -> UserPreferenceResponse:
    """Set or update a user notification preference."""
    tenant = notification_mutation_context(request, db)

    # Parse time strings
    quiet_hours_start = None
    quiet_hours_end = None

    if pref_data.quiet_hours_start:
        try:
            h, m = map(int, pref_data.quiet_hours_start.split(":"))
            quiet_hours_start = time(h, m)
        except ValueError:
            raise AppError(
                status=400,
                code="invalid_time_format",
                title="Invalid time format",
                detail="quiet_hours_start must be in HH:MM format",
            ) from None

    if pref_data.quiet_hours_end:
        try:
            h, m = map(int, pref_data.quiet_hours_end.split(":"))
            quiet_hours_end = time(h, m)
        except ValueError:
            raise AppError(
                status=400,
                code="invalid_time_format",
                title="Invalid time format",
                detail="quiet_hours_end must be in HH:MM format",
            ) from None

    pref = preferences_service.set_user_preference(
        user_id=tenant.user_id,
        channel=channel,
        category=category,
        enabled=pref_data.enabled,
        frequency=pref_data.frequency,
        quiet_hours_start=quiet_hours_start,
        quiet_hours_end=quiet_hours_end,
        timezone=pref_data.timezone,
    )
    db.commit()

    return UserPreferenceResponse(
        preference_id=pref.preference_id,
        user_id=pref.user_id,
        channel=pref.channel,
        category=pref.category,
        enabled=pref.enabled,
        frequency=pref.frequency,
        quiet_hours_start=pref.quiet_hours_start.isoformat() if pref.quiet_hours_start else None,
        quiet_hours_end=pref.quiet_hours_end.isoformat() if pref.quiet_hours_end else None,
        timezone=pref.timezone,
        created_at=pref.created_at.isoformat(),
        updated_at=pref.updated_at.isoformat(),
    )


@router.patch("/preferences/{channel}/{category}", response_model=UserPreferenceResponse)
def update_user_preference(
    channel: str,
    category: str,
    request: Request,
    pref_data: UserPreferenceUpdateRequest,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
) -> UserPreferenceResponse:
    """Update a user notification preference (partial)."""
    tenant = notification_mutation_context(request, db)

    # Get existing preference
    existing = preferences_service.get_user_preference(tenant.user_id, channel, category)
    if not existing:
        raise AppError(
            status=404,
            code="preference_not_found",
            title="Preference not found",
            detail="User preference not found",
        )

    # Parse time strings
    quiet_hours_start = existing.quiet_hours_start
    quiet_hours_end = existing.quiet_hours_end

    if pref_data.quiet_hours_start is not None:
        if pref_data.quiet_hours_start:
            try:
                h, m = map(int, pref_data.quiet_hours_start.split(":"))
                quiet_hours_start = time(h, m)
            except ValueError:
                raise AppError(
                    status=400,
                    code="invalid_time_format",
                    title="Invalid time format",
                    detail="quiet_hours_start must be in HH:MM format",
                ) from None
        else:
            quiet_hours_start = None

    if pref_data.quiet_hours_end is not None:
        if pref_data.quiet_hours_end:
            try:
                h, m = map(int, pref_data.quiet_hours_end.split(":"))
                quiet_hours_end = time(h, m)
            except ValueError:
                raise AppError(
                    status=400,
                    code="invalid_time_format",
                    title="Invalid time format",
                    detail="quiet_hours_end must be in HH:MM format",
                ) from None
        else:
            quiet_hours_end = None

    pref = preferences_service.set_user_preference(
        user_id=tenant.user_id,
        channel=channel,
        category=category,
        enabled=pref_data.enabled if pref_data.enabled is not None else existing.enabled,
        frequency=pref_data.frequency if pref_data.frequency is not None else existing.frequency,
        quiet_hours_start=quiet_hours_start,
        quiet_hours_end=quiet_hours_end,
        timezone=pref_data.timezone if pref_data.timezone is not None else existing.timezone,
    )
    db.commit()

    return UserPreferenceResponse(
        preference_id=pref.preference_id,
        user_id=pref.user_id,
        channel=pref.channel,
        category=pref.category,
        enabled=pref.enabled,
        frequency=pref.frequency,
        quiet_hours_start=pref.quiet_hours_start.isoformat() if pref.quiet_hours_start else None,
        quiet_hours_end=pref.quiet_hours_end.isoformat() if pref.quiet_hours_end else None,
        timezone=pref.timezone,
        created_at=pref.created_at.isoformat(),
        updated_at=pref.updated_at.isoformat(),
    )


@router.delete("/preferences/{channel}/{category}", response_model=dict[str, bool])
def delete_user_preference(
    channel: str,
    category: str,
    request: Request,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
) -> dict[str, bool]:
    """Delete a user preference (reverts to org/system defaults)."""
    tenant = notification_mutation_context(request, db)

    deleted = preferences_service.delete_user_preference(
        user_id=tenant.user_id,
        channel=channel,
        category=category,
    )
    db.commit()

    return {"deleted": deleted}


@router.post("/preferences/initialize", response_model=list[UserPreferenceResponse])
def initialize_default_preferences(
    request: Request,
    timezone: str = "UTC",
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
) -> list[UserPreferenceResponse]:
    """Initialize default preferences for the current user."""
    tenant = notification_mutation_context(request, db)

    prefs = preferences_service.initialize_default_preferences(tenant.user_id, timezone)
    db.commit()
    return [
        UserPreferenceResponse(
            preference_id=p.preference_id,
            user_id=p.user_id,
            channel=p.channel,
            category=p.category,
            enabled=p.enabled,
            frequency=p.frequency,
            quiet_hours_start=p.quiet_hours_start.isoformat() if p.quiet_hours_start else None,
            quiet_hours_end=p.quiet_hours_end.isoformat() if p.quiet_hours_end else None,
            timezone=p.timezone,
            created_at=p.created_at.isoformat(),
            updated_at=p.updated_at.isoformat(),
        )
        for p in prefs
    ]


# =============================================================================
# ORGANIZATION POLICIES ENDPOINTS (Admin only)
# =============================================================================


@router.get(
    "/admin/organizations/{organization_id}/policies",
    response_model=list[OrganizationPolicyResponse],
)
def list_organization_policies(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[OrganizationPolicyResponse]:
    """List all notification policies for an organization."""
    tenant = notification_tenant_context(request, db, organization_id)

    # Check admin permission
    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=organization_id,
        capability="notification.policy.manage",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot manage organization notification policies",
        )

    policies = preferences_service.get_organization_policies(organization_id)
    return [
        OrganizationPolicyResponse(
            policy_id=p.policy_id,
            organization_id=p.organization_id,
            category=p.category,
            channel=p.channel,
            required=p.required,
            default_enabled=p.default_enabled,
            default_frequency=p.default_frequency,
            quiet_hours_start=p.quiet_hours_start.isoformat() if p.quiet_hours_start else None,
            quiet_hours_end=p.quiet_hours_end.isoformat() if p.quiet_hours_end else None,
            escalation_enabled=p.escalation_enabled,
            escalation_delay_minutes=p.escalation_delay_minutes,
            created_at=p.created_at.isoformat(),
            updated_at=p.updated_at.isoformat(),
        )
        for p in policies
    ]


@router.put(
    "/admin/organizations/{organization_id}/policies/{channel}/{category}",
    response_model=OrganizationPolicyResponse,
)
def set_organization_policy(
    organization_id: UUID,
    channel: str,
    category: str,
    request: Request,
    policy_data: OrganizationPolicyCreateRequest,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> OrganizationPolicyResponse:
    """Set or update an organization notification policy."""
    tenant = notification_tenant_context(request, db, organization_id, mutation=True)

    # Check admin permission
    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=organization_id,
        capability="notification.policy.manage",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot manage organization notification policies",
        )

    # Parse time strings
    quiet_hours_start = None
    quiet_hours_end = None

    if policy_data.quiet_hours_start:
        try:
            h, m = map(int, policy_data.quiet_hours_start.split(":"))
            quiet_hours_start = time(h, m)
        except ValueError:
            raise AppError(
                status=400,
                code="invalid_time_format",
                title="Invalid time format",
                detail="quiet_hours_start must be in HH:MM format",
            ) from None

    if policy_data.quiet_hours_end:
        try:
            h, m = map(int, policy_data.quiet_hours_end.split(":"))
            quiet_hours_end = time(h, m)
        except ValueError:
            raise AppError(
                status=400,
                code="invalid_time_format",
                title="Invalid time format",
                detail="quiet_hours_end must be in HH:MM format",
            ) from None

    policy = preferences_service.set_organization_policy(
        organization_id=organization_id,
        channel=channel,
        category=category,
        created_by_user_id=tenant.user_id,
        required=policy_data.required,
        default_enabled=policy_data.default_enabled,
        default_frequency=policy_data.default_frequency,
        quiet_hours_start=quiet_hours_start,
        quiet_hours_end=quiet_hours_end,
        escalation_enabled=policy_data.escalation_enabled,
        escalation_delay_minutes=policy_data.escalation_delay_minutes,
    )
    db.commit()

    return OrganizationPolicyResponse(
        policy_id=policy.policy_id,
        organization_id=policy.organization_id,
        category=policy.category,
        channel=policy.channel,
        required=policy.required,
        default_enabled=policy.default_enabled,
        default_frequency=policy.default_frequency,
        quiet_hours_start=policy.quiet_hours_start.isoformat()
        if policy.quiet_hours_start
        else None,
        quiet_hours_end=policy.quiet_hours_end.isoformat() if policy.quiet_hours_end else None,
        escalation_enabled=policy.escalation_enabled,
        escalation_delay_minutes=policy.escalation_delay_minutes,
        created_at=policy.created_at.isoformat(),
        updated_at=policy.updated_at.isoformat(),
    )


@router.patch(
    "/admin/organizations/{organization_id}/policies/{channel}/{category}",
    response_model=OrganizationPolicyResponse,
)
def update_organization_policy(
    organization_id: UUID,
    channel: str,
    category: str,
    request: Request,
    policy_data: OrganizationPolicyUpdateRequest,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> OrganizationPolicyResponse:
    """Update an organization notification policy (partial)."""
    tenant = notification_tenant_context(request, db, organization_id, mutation=True)

    # Check admin permission
    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=organization_id,
        capability="notification.policy.manage",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot manage organization notification policies",
        )

    # Get existing policy
    existing = preferences_service.get_organization_policy(organization_id, channel, category)
    if not existing:
        raise AppError(
            status=404,
            code="policy_not_found",
            title="Policy not found",
            detail="Organization notification policy not found",
        )

    # Parse time strings
    quiet_hours_start = existing.quiet_hours_start
    quiet_hours_end = existing.quiet_hours_end

    if policy_data.quiet_hours_start is not None:
        if policy_data.quiet_hours_start:
            try:
                h, m = map(int, policy_data.quiet_hours_start.split(":"))
                quiet_hours_start = time(h, m)
            except ValueError:
                raise AppError(
                    status=400,
                    code="invalid_time_format",
                    title="Invalid time format",
                    detail="quiet_hours_start must be in HH:MM format",
                ) from None
        else:
            quiet_hours_start = None

    if policy_data.quiet_hours_end is not None:
        if policy_data.quiet_hours_end:
            try:
                h, m = map(int, policy_data.quiet_hours_end.split(":"))
                quiet_hours_end = time(h, m)
            except ValueError:
                raise AppError(
                    status=400,
                    code="invalid_time_format",
                    title="Invalid time format",
                    detail="quiet_hours_end must be in HH:MM format",
                ) from None
        else:
            quiet_hours_end = None

    policy = preferences_service.set_organization_policy(
        organization_id=organization_id,
        channel=channel,
        category=category,
        created_by_user_id=tenant.user_id,
        required=policy_data.required if policy_data.required is not None else existing.required,
        default_enabled=policy_data.default_enabled
        if policy_data.default_enabled is not None
        else existing.default_enabled,
        default_frequency=policy_data.default_frequency
        if policy_data.default_frequency is not None
        else existing.default_frequency,
        quiet_hours_start=quiet_hours_start,
        quiet_hours_end=quiet_hours_end,
        escalation_enabled=policy_data.escalation_enabled
        if policy_data.escalation_enabled is not None
        else existing.escalation_enabled,
        escalation_delay_minutes=policy_data.escalation_delay_minutes
        if policy_data.escalation_delay_minutes is not None
        else existing.escalation_delay_minutes,
    )
    db.commit()

    return OrganizationPolicyResponse(
        policy_id=policy.policy_id,
        organization_id=policy.organization_id,
        category=policy.category,
        channel=policy.channel,
        required=policy.required,
        default_enabled=policy.default_enabled,
        default_frequency=policy.default_frequency,
        quiet_hours_start=policy.quiet_hours_start.isoformat()
        if policy.quiet_hours_start
        else None,
        quiet_hours_end=policy.quiet_hours_end.isoformat() if policy.quiet_hours_end else None,
        escalation_enabled=policy.escalation_enabled,
        escalation_delay_minutes=policy.escalation_delay_minutes,
        created_at=policy.created_at.isoformat(),
        updated_at=policy.updated_at.isoformat(),
    )


@router.delete(
    "/admin/organizations/{organization_id}/policies/{channel}/{category}",
    response_model=dict[str, bool],
)
def delete_organization_policy(
    organization_id: UUID,
    channel: str,
    category: str,
    request: Request,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Delete an organization notification policy."""
    tenant = notification_tenant_context(request, db, organization_id, mutation=True)

    # Check admin permission
    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=organization_id,
        capability="notification.policy.manage",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot manage organization notification policies",
        )

    deleted = preferences_service.delete_organization_policy(
        organization_id=organization_id,
        channel=channel,
        category=category,
    )
    db.commit()

    return {"deleted": deleted}


@router.post(
    "/admin/organizations/{organization_id}/policies/initialize",
    response_model=list[OrganizationPolicyResponse],
)
def initialize_default_policies(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[OrganizationPolicyResponse]:
    """Initialize default policies for an organization."""
    tenant = notification_tenant_context(request, db, organization_id, mutation=True)

    # Check admin permission
    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=organization_id,
        capability="notification.policy.manage",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot manage organization notification policies",
        )

    policies = preferences_service.initialize_default_policies(
        organization_id=organization_id,
        created_by_user_id=tenant.user_id,
    )
    db.commit()

    return [
        OrganizationPolicyResponse(
            policy_id=p.policy_id,
            organization_id=p.organization_id,
            category=p.category,
            channel=p.channel,
            required=p.required,
            default_enabled=p.default_enabled,
            default_frequency=p.default_frequency,
            quiet_hours_start=p.quiet_hours_start.isoformat() if p.quiet_hours_start else None,
            quiet_hours_end=p.quiet_hours_end.isoformat() if p.quiet_hours_end else None,
            escalation_enabled=p.escalation_enabled,
            escalation_delay_minutes=p.escalation_delay_minutes,
            created_at=p.created_at.isoformat(),
            updated_at=p.updated_at.isoformat(),
        )
        for p in policies
    ]


# =============================================================================
# SUBSCRIPTIONS ENDPOINTS
# =============================================================================


@router.get("/subscriptions", response_model=list[SubscriptionResponse])
def list_subscriptions(
    request: Request,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
) -> list[SubscriptionResponse]:
    """List all active subscriptions for the current user."""
    tenant = notification_tenant_context(request, db)

    subs = preferences_service.get_user_subscriptions(tenant.user_id)
    return [
        SubscriptionResponse(
            subscription_id=s.subscription_id,
            user_id=s.user_id,
            event_category=s.event_category,
            channel=s.channel,
            is_active=s.is_active,
            created_at=s.created_at.isoformat(),
            updated_at=s.updated_at.isoformat(),
        )
        for s in subs
    ]


@router.post("/subscriptions", response_model=SubscriptionResponse)
def subscribe(
    request: Request,
    sub_data: SubscriptionCreateRequest,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
) -> SubscriptionResponse:
    """Subscribe to an event category via a channel."""
    tenant = notification_mutation_context(request, db)

    sub = preferences_service.subscribe(
        user_id=tenant.user_id,
        event_category=sub_data.event_category,
        channel=sub_data.channel,
    )
    db.commit()

    return SubscriptionResponse(
        subscription_id=sub.subscription_id,
        user_id=sub.user_id,
        event_category=sub.event_category,
        channel=sub.channel,
        is_active=sub.is_active,
        created_at=sub.created_at.isoformat(),
        updated_at=sub.updated_at.isoformat(),
    )


@router.delete("/subscriptions/{event_category}/{channel}", response_model=dict[str, bool])
def unsubscribe(
    event_category: str,
    channel: str,
    request: Request,
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
) -> dict[str, bool]:
    """Unsubscribe from an event category via a channel."""
    tenant = notification_mutation_context(request, db)

    unsubscribed = preferences_service.unsubscribe(
        user_id=tenant.user_id,
        event_category=event_category,
        channel=channel,
    )
    db.commit()

    return {"unsubscribed": unsubscribed}


# =============================================================================
# EFFECTIVE PREFERENCE RESOLUTION
# =============================================================================


@router.get(
    "/effective-preference/{category}/{channel}", response_model=EffectivePreferenceResponse
)
def get_effective_preference(
    category: str,
    channel: str,
    request: Request,
    organization_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    preferences_service: PreferencesService = Depends(get_preferences_service),
) -> EffectivePreferenceResponse:
    """Get the effective preference for the current user."""
    tenant = notification_tenant_context(request, db, organization_id)

    org_id = organization_id or tenant.organization_id

    effective = preferences_service.get_effective_preference(
        user_id=tenant.user_id,
        organization_id=org_id,
        category=category,
        channel=channel,
    )

    return EffectivePreferenceResponse(**effective)


def get_preferences_service(
    db: Session = Depends(get_session),
) -> PreferencesService:
    return PreferencesService(db)
