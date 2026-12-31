"""Notification Templates API Routes.

P18-013 — Email Template Management System.
P18-014 — Responsive Transactional Email Design System.
P18-015 — Dynamic Email Template Rendering Engine.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.notifications.service.template_service import TemplateService

router = APIRouter(prefix="/api/v1/notifications", tags=["notification-templates"])


# =============================================================================
# SCHEMAS
# =============================================================================


class TemplateResponse(BaseModel):
    template_id: UUID
    key: str
    name: str
    description: str | None
    channel: str
    subject_template: str | None
    html_body_template: str
    text_body_template: str
    required_variables: list[str]
    optional_variables: list[str]
    status: str
    current_version: int
    created_by_user_id: UUID
    updated_by_user_id: UUID | None
    created_at: str
    updated_at: str
    archived_at: str | None


class TemplateCreateRequest(BaseModel):
    key: str = Field(min_length=1, max_length=128, pattern="^[a-z][a-z0-9_.-]*$")
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    channel: str = Field(pattern="^(email|in_app|digest)$")
    subject_template: str | None = None
    html_body_template: str
    text_body_template: str
    required_variables: list[str] = Field(default_factory=list)
    optional_variables: list[str] = Field(default_factory=list)


class TemplateUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    subject_template: str | None = None
    html_body_template: str | None = None
    text_body_template: str | None = None
    required_variables: list[str] | None = None
    optional_variables: list[str] | None = None
    create_new_version: bool = True


class TemplatePreviewRequest(BaseModel):
    variables: dict[str, Any] = Field(default_factory=dict)
    version: int | None = None


class TemplatePreviewResponse(BaseModel):
    subject: str
    html_body: str
    text_body: str


class TemplateVersionResponse(BaseModel):
    version_id: UUID
    template_id: UUID
    version: int
    subject_template: str | None
    html_body_template: str
    text_body_template: str
    required_variables: list[str]
    optional_variables: list[str]
    created_by_user_id: UUID
    created_at: str
    is_active: bool


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_template_service(
    db: Session = Depends(get_session),
) -> TemplateService:
    return TemplateService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# TEMPLATE ENDPOINTS
# =============================================================================


@router.get("/templates", response_model=list[TemplateResponse])
def list_templates(
    request: Request,
    channel: str | None = Query(None, pattern="^(email|in_app|digest)$"),
    status: str | None = Query(None, pattern="^(draft|active|archived)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[TemplateResponse]:
    """List notification templates."""
    tenant = _tenant_context(request)

    # Check permission
    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read notification templates",
        )

    templates = template_service.list_templates(
        channel=channel,
        status=status,
        limit=limit,
        offset=offset,
    )

    return [
        TemplateResponse(
            template_id=t.template_id,
            key=t.key,
            name=t.name,
            description=t.description,
            channel=t.channel,
            subject_template=t.subject_template,
            html_body_template=t.html_body_template,
            text_body_template=t.text_body_template,
            required_variables=t.required_variables,
            optional_variables=t.optional_variables,
            status=t.status,
            current_version=t.current_version,
            created_by_user_id=t.created_by_user_id,
            updated_by_user_id=t.updated_by_user_id,
            created_at=t.created_at.isoformat(),
            updated_at=t.updated_at.isoformat(),
            archived_at=t.archived_at.isoformat() if t.archived_at else None,
        )
        for t in templates
    ]


@router.get("/templates/{template_id}", response_model=TemplateResponse)
def get_template(
    template_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TemplateResponse:
    """Get a template by ID."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read notification templates",
        )

    template = template_service.get_template(template_id)
    if not template:
        raise AppError(
            status=404,
            code="template_not_found",
            title="Template not found",
            detail="Template not found",
        )

    return TemplateResponse(
        template_id=template.template_id,
        key=template.key,
        name=template.name,
        description=template.description,
        channel=template.channel,
        subject_template=template.subject_template,
        html_body_template=template.html_body_template,
        text_body_template=template.text_body_template,
        required_variables=template.required_variables,
        optional_variables=template.optional_variables,
        status=template.status,
        current_version=template.current_version,
        created_by_user_id=template.created_by_user_id,
        updated_by_user_id=template.updated_by_user_id,
        created_at=template.created_at.isoformat(),
        updated_at=template.updated_at.isoformat(),
        archived_at=template.archived_at.isoformat() if template.archived_at else None,
    )


@router.get("/templates/key/{key}/{channel}", response_model=TemplateResponse)
def get_template_by_key(
    key: str,
    channel: str,
    request: Request,
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TemplateResponse:
    """Get active template by key and channel."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read notification templates",
        )

    template = template_service.get_template_by_key(key, channel)
    if not template:
        raise AppError(
            status=404,
            code="template_not_found",
            title="Template not found",
            detail=f"No active template found for key '{key}' and channel '{channel}'",
        )

    return TemplateResponse(
        template_id=template.template_id,
        key=template.key,
        name=template.name,
        description=template.description,
        channel=template.channel,
        subject_template=template.subject_template,
        html_body_template=template.html_body_template,
        text_body_template=template.text_body_template,
        required_variables=template.required_variables,
        optional_variables=template.optional_variables,
        status=template.status,
        current_version=template.current_version,
        created_by_user_id=template.created_by_user_id,
        updated_by_user_id=template.updated_by_user_id,
        created_at=template.created_at.isoformat(),
        updated_at=template.updated_at.isoformat(),
        archived_at=template.archived_at.isoformat() if template.archived_at else None,
    )


@router.post("/templates", response_model=TemplateResponse, status_code=201)
def create_template(
    request: Request,
    template_data: TemplateCreateRequest,
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TemplateResponse:
    """Create a new notification template."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create notification templates",
        )

    template = template_service.create_template(
        key=template_data.key,
        name=template_data.name,
        channel=template_data.channel,
        subject_template=template_data.subject_template,
        html_body_template=template_data.html_body_template,
        text_body_template=template_data.text_body_template,
        required_variables=template_data.required_variables,
        optional_variables=template_data.optional_variables,
        created_by_user_id=tenant.user_id,
        description=template_data.description,
    )

    return TemplateResponse(
        template_id=template.template_id,
        key=template.key,
        name=template.name,
        description=template.description,
        channel=template.channel,
        subject_template=template.subject_template,
        html_body_template=template.html_body_template,
        text_body_template=template.text_body_template,
        required_variables=template.required_variables,
        optional_variables=template.optional_variables,
        status=template.status,
        current_version=template.current_version,
        created_by_user_id=template.created_by_user_id,
        updated_by_user_id=template.updated_by_user_id,
        created_at=template.created_at.isoformat(),
        updated_at=template.updated_at.isoformat(),
        archived_at=template.archived_at.isoformat() if template.archived_at else None,
    )


@router.patch("/templates/{template_id}", response_model=TemplateResponse)
def update_template(
    template_id: UUID,
    request: Request,
    template_data: TemplateUpdateRequest,
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TemplateResponse:
    """Update a notification template."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update notification templates",
        )

    template = template_service.update_template(
        template_id=template_id,
        updated_by_user_id=tenant.user_id,
        name=template_data.name,
        description=template_data.description,
        subject_template=template_data.subject_template,
        html_body_template=template_data.html_body_template,
        text_body_template=template_data.text_body_template,
        required_variables=template_data.required_variables,
        optional_variables=template_data.optional_variables,
        create_new_version=template_data.create_new_version,
    )

    return TemplateResponse(
        template_id=template.template_id,
        key=template.key,
        name=template.name,
        description=template.description,
        channel=template.channel,
        subject_template=template.subject_template,
        html_body_template=template.html_body_template,
        text_body_template=template.text_body_template,
        required_variables=template.required_variables,
        optional_variables=template.optional_variables,
        status=template.status,
        current_version=template.current_version,
        created_by_user_id=template.created_by_user_id,
        updated_by_user_id=template.updated_by_user_id,
        created_at=template.created_at.isoformat(),
        updated_at=template.updated_at.isoformat(),
        archived_at=template.archived_at.isoformat() if template.archived_at else None,
    )


@router.post("/templates/{template_id}/activate", response_model=TemplateResponse)
def activate_template(
    template_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TemplateResponse:
    """Activate a template."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot activate notification templates",
        )

    template = template_service.activate_template(template_id)

    return TemplateResponse(
        template_id=template.template_id,
        key=template.key,
        name=template.name,
        description=template.description,
        channel=template.channel,
        subject_template=template.subject_template,
        html_body_template=template.html_body_template,
        text_body_template=template.text_body_template,
        required_variables=template.required_variables,
        optional_variables=template.optional_variables,
        status=template.status,
        current_version=template.current_version,
        created_by_user_id=template.created_by_user_id,
        updated_by_user_id=template.updated_by_user_id,
        created_at=template.created_at.isoformat(),
        updated_at=template.updated_at.isoformat(),
        archived_at=template.archived_at.isoformat() if template.archived_at else None,
    )


@router.post("/templates/{template_id}/archive", response_model=TemplateResponse)
def archive_template(
    template_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TemplateResponse:
    """Archive a template."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot archive notification templates",
        )

    template = template_service.archive_template(template_id)

    return TemplateResponse(
        template_id=template.template_id,
        key=template.key,
        name=template.name,
        description=template.description,
        channel=template.channel,
        subject_template=template.subject_template,
        html_body_template=template.html_body_template,
        text_body_template=template.text_body_template,
        required_variables=template.required_variables,
        optional_variables=template.optional_variables,
        status=template.status,
        current_version=template.current_version,
        created_by_user_id=template.created_by_user_id,
        updated_by_user_id=template.updated_by_user_id,
        created_at=template.created_at.isoformat(),
        updated_at=template.updated_at.isoformat(),
        archived_at=template.archived_at.isoformat() if template.archived_at else None,
    )


@router.delete("/templates/{template_id}", response_model=dict[str, bool])
def delete_template(
    template_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Delete a template (only if draft)."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.delete",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot delete notification templates",
        )

    deleted = template_service.delete_template(template_id)
    return {"deleted": deleted}


@router.post("/templates/{template_id}/preview", response_model=TemplatePreviewResponse)
def preview_template(
    template_id: UUID,
    request: Request,
    preview_data: TemplatePreviewRequest,
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TemplatePreviewResponse:
    """Preview a template with variables."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot preview notification templates",
        )

    preview = template_service.preview_template(
        template_id=template_id,
        variables=preview_data.variables,
        version=preview_data.version,
    )

    return TemplatePreviewResponse(**preview)


@router.get("/templates/{template_id}/versions", response_model=list[TemplateVersionResponse])
def list_template_versions(
    template_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[TemplateVersionResponse]:
    """List all versions of a template."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read notification templates",
        )

    versions = template_service.get_template_versions(template_id)
    return [
        TemplateVersionResponse(
            version_id=v.version_id,
            template_id=v.template_id,
            version=v.version,
            subject_template=v.subject_template,
            html_body_template=v.html_body_template,
            text_body_template=v.text_body_template,
            required_variables=v.required_variables,
            optional_variables=v.optional_variables,
            created_by_user_id=v.created_by_user_id,
            created_at=v.created_at.isoformat(),
            is_active=v.is_active,
        )
        for v in versions
    ]


@router.post("/templates/initialize-defaults", response_model=list[TemplateResponse])
def initialize_default_templates(
    request: Request,
    db: Session = Depends(get_session),
    template_service: TemplateService = Depends(get_template_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[TemplateResponse]:
    """Initialize default notification templates."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.template.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot initialize default templates",
        )

    templates = template_service.initialize_default_templates(tenant.user_id)
    return [
        TemplateResponse(
            template_id=t.template_id,
            key=t.key,
            name=t.name,
            description=t.description,
            channel=t.channel,
            subject_template=t.subject_template,
            html_body_template=t.html_body_template,
            text_body_template=t.text_body_template,
            required_variables=t.required_variables,
            optional_variables=t.optional_variables,
            status=t.status,
            current_version=t.current_version,
            created_by_user_id=t.created_by_user_id,
            updated_by_user_id=t.updated_by_user_id,
            created_at=t.created_at.isoformat(),
            updated_at=t.updated_at.isoformat(),
            archived_at=t.archived_at.isoformat() if t.archived_at else None,
        )
        for t in templates
    ]


def get_template_service(
    db: Session = Depends(get_session),
) -> TemplateService:
    return TemplateService(db)
