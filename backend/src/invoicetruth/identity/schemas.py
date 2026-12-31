"""Identity validation schemas.

P04-002 / P04-009 / P04-010 / P04-011 — Identity and multi-tenant validation schemas.

STATUS: Implemented against the existing backend foundation (Pydantic v2).

Security notes:
- Public DTOs never expose internal security metadata (external identity refs,
  soft-delete flags, deleted timestamps, protected audit fields).
- Email and slugs are normalized before validation/storage; they are mutable
  contact/routing data, never primary identity keys.
- Protected identity fields (id, timestamps, external identity refs, soft-delete
  flags) are not settable through public request schemas.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

# ---------------------------------------------------------------------------
# User identity schemas (P04-002)
# ---------------------------------------------------------------------------


class UserCreate(BaseModel):
    """Public registration request shape, kept closed until OIDC is configured.

    External identity links are trusted server-side data and are never accepted
    from browser registration requests.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        from_attributes=True,
        extra="forbid",
    )

    email: EmailStr = Field(
        ...,
        description="User's contact email address (mutable, not a primary identity key)",
        examples=["user@example.com"],
    )

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        """Normalize email to lowercase for case-insensitive handling."""
        return v.strip().lower()


class UserUpdate(BaseModel):
    """Schema for updating a user identity.

    Only a controlled subset of fields is updatable through public APIs.
    Protected identity fields are intentionally absent.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        from_attributes=True,
        extra="forbid",
    )

    email: EmailStr | None = Field(
        default=None,
        description="New contact email address (enters verified-contact workflow)",
        examples=["user@example.com"],
    )

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str | None) -> str | None:
        """Normalize email to lowercase when provided."""
        if v is not None:
            return v.strip().lower()
        return v


class UserResponse(BaseModel):
    """Public user DTO returned to API clients.

    Never exposes internal security metadata: external identity references,
    soft-delete flags/timestamps, or provider tokens.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Stable internal user identifier")
    email: str = Field(..., description="Contact email address")
    account_status: str = Field(..., description="Account lifecycle state")
    verification_state: str = Field(..., description="Email/contact verification state")
    created_at: datetime = Field(..., description="Account creation timestamp")
    updated_at: datetime = Field(..., description="Last account update timestamp")
    last_login_at: datetime | None = Field(
        default=None, description="Last successful login timestamp"
    )


class EmailVerificationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class EmailVerificationStartResponse(BaseModel):
    detail: str
    verification_url: str | None = None
    expires_at: datetime | None = None


class EmailVerificationConfirmRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    token: str = Field(min_length=32, max_length=256)


class AccountStatusTransition(BaseModel):
    """Schema for audited account status changes.

    Status transitions are explicit, audited, and never silently granted.
    """

    model_config = ConfigDict(from_attributes=True)

    from_status: str = Field(
        ...,
        description="Current account status (must match the stored value)",
        examples=["active"],
    )
    to_status: str = Field(
        ...,
        description="Target account status",
        examples=["suspended"],
    )
    reason: str = Field(
        ...,
        min_length=1,
        description="Audited reason for the status change",
        examples=["Security review"],
    )

    @field_validator("from_status", "to_status")
    @classmethod
    def validate_status_value(cls, v: str) -> str:
        allowed = {"active", "suspended", "closed"}
        if v not in allowed:
            raise ValueError(f"Invalid account status: {v}. Allowed: {sorted(allowed)}")
        return v

    @model_validator(mode="after")
    def validate_transition(self) -> AccountStatusTransition:
        """Reject no-op transitions (status must actually change)."""
        if self.from_status == self.to_status:
            raise ValueError(
                f"Account status transition must change state; "
                f"from_status and to_status are both '{self.from_status}'"
            )
        return self


# ---------------------------------------------------------------------------
# Organization and membership schemas (P04-009, P04-010, P04-011)
# ---------------------------------------------------------------------------


class OrganizationCreate(BaseModel):
    """Schema for creating a new organization.

    Used during onboarding after an authenticated user is resolved.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        from_attributes=True,
        extra="forbid",
    )

    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Business or trading name",
        examples=["Acme Contracting Ltd"],
    )
    slug: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="URL-safe organization identifier",
        examples=["acme-contracting"],
    )
    country: str | None = Field(
        default=None,
        min_length=2,
        max_length=2,
        description="ISO 3166-1 alpha-2 country code",
        examples=["US", "IN", "GB"],
    )
    timezone: str | None = Field(
        default=None,
        max_length=64,
        description="IANA time zone identifier",
        examples=["America/New_York", "Asia/Kolkata"],
    )
    default_currency: str | None = Field(
        default=None,
        min_length=3,
        max_length=3,
        description="ISO 4217 currency code",
        examples=["USD", "INR", "GBP"],
    )

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, v: str) -> str:
        """Normalize slug to lowercase and replace spaces with hyphens."""
        normalized = v.strip().lower().replace(" ", "-")
        if not normalized:
            raise ValueError("slug must not be empty after normalization")
        return normalized

    @field_validator("country")
    @classmethod
    def normalize_country(cls, v: str | None) -> str | None:
        """Normalize country code to uppercase."""
        if v is not None:
            return v.strip().upper()
        return v

    @field_validator("default_currency")
    @classmethod
    def normalize_currency(cls, v: str | None) -> str | None:
        """Normalize currency code to uppercase."""
        if v is not None:
            return v.strip().upper()
        return v


class OrganizationUpdate(BaseModel):
    """Schema for updating an organization.

    Only mutable fields are accepted. Protected fields are intentionally absent.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        from_attributes=True,
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Business or trading name",
    )
    country: str | None = Field(
        default=None,
        min_length=2,
        max_length=2,
        description="ISO 3166-1 alpha-2 country code",
    )
    timezone: str | None = Field(
        default=None,
        max_length=64,
        description="IANA time zone identifier",
    )
    default_currency: str | None = Field(
        default=None,
        min_length=3,
        max_length=3,
        description="ISO 4217 currency code",
    )

    @field_validator("country")
    @classmethod
    def normalize_country(cls, v: str | None) -> str | None:
        if v is not None:
            return v.strip().upper()
        return v

    @field_validator("default_currency")
    @classmethod
    def normalize_currency(cls, v: str | None) -> str | None:
        if v is not None:
            return v.strip().upper()
        return v


class OrganizationResponse(BaseModel):
    """Public organization DTO returned to API clients.

    Never exposes soft-delete flags or internal audit metadata beyond what the
    caller is authorized to see.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Stable internal organization identifier")
    name: str = Field(..., description="Business or trading name")
    slug: str = Field(..., description="URL-safe organization identifier")
    status: str = Field(..., description="Organization lifecycle state")
    country: str | None = Field(default=None, description="ISO 3166-1 alpha-2 country code")
    timezone: str | None = Field(default=None, description="IANA time zone identifier")
    default_currency: str | None = Field(default=None, description="ISO 4217 currency code")
    created_at: datetime = Field(..., description="Organization creation timestamp")
    updated_at: datetime = Field(..., description="Last organization update timestamp")


class MembershipCreate(BaseModel):
    """Schema for creating a membership.

    Role assignment is server-controlled; callers cannot self-assign privileged
    roles through this schema alone.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        from_attributes=True,
    )

    user_id: UUID = Field(..., description="Stable internal user identifier")
    organization_id: UUID = Field(..., description="Stable internal organization identifier")
    role: str | None = Field(
        default="member",
        max_length=64,
        description="Role assigned within the organization",
    )
    invitation_source: str | None = Field(
        default=None,
        max_length=128,
        description="Origin of the membership",
    )


class MembershipResponse(BaseModel):
    """Public membership DTO returned to API clients."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Stable internal membership identifier")
    user_id: UUID = Field(..., description="Stable internal user identifier")
    organization_id: UUID = Field(..., description="Stable internal organization identifier")
    role: str = Field(..., description="Role assigned within the organization")
    status: str = Field(..., description="Membership lifecycle state")
    invitation_source: str | None = Field(default=None, description="Origin of the membership")
    created_at: datetime = Field(..., description="Membership creation timestamp")
    updated_at: datetime = Field(..., description="Last membership update timestamp")


class RoleAssignment(BaseModel):
    """Schema for assigning or changing a role on a membership.

    Used by authorized administrators only. Role changes are audited.
    """

    model_config = ConfigDict(from_attributes=True)

    role: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Role to assign (e.g. owner, admin, finance_manager, viewer)",
    )
