"""WorkflowFlow Definition API routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.identity.tenant_context import TenantContextError
from invoicetruth.workflowflow.schemas.definitions import (
    WorkflowDefinitionClone,
    WorkflowDefinitionCreate,
    WorkflowDefinitionResponse,
    WorkflowDefinitionUpdate,
    WorkflowVersionPublish,
    WorkflowVersionResponse,
)
from invoicetruth.workflowflow.service.definitions import DefinitionService, VersionService

router = APIRouter(tags=["workflowflow-definitions"])


def _authorized_context(request: Request, db: Session, capability: str):
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    if not context.user_id or not context.organization_id:
        raise AppError(
            status=403,
            code="organization_context_required",
            title="Organization context required",
            detail="An active organization membership is required.",
        )
    organization_id = UUID(context.organization_id)
    try:
        tenant = _tenant_context(request, db, organization_id)
    except TenantContextError as exc:
        raise AppError(
            status=exc.status,
            code=exc.code,
            title=exc.title,
            detail=exc.detail,
        ) from exc
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability=capability,
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="The current principal cannot perform this action.",
        )
    return context, tenant, organization_id


def _verify_csrf(request: Request, db: Session, context, settings):
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)


@router.post("", response_model=WorkflowDefinitionResponse, status_code=status.HTTP_201_CREATED)
def create_definition(
    request: Request,
    data: WorkflowDefinitionCreate,
    db: Session = Depends(get_session),
) -> WorkflowDefinitionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DefinitionService(db)
    definition = service.create_definition(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        code=data.code,
        name=data.name,
        description=data.description,
        category=data.category,
        tags=data.tags,
        is_template=data.is_template,
    )
    return WorkflowDefinitionResponse.model_validate(definition)


@router.get("", response_model=list[WorkflowDefinitionResponse])
def list_definitions(
    request: Request,
    status_filter: str | None = None,
    is_template: bool | None = None,
    category: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[WorkflowDefinitionResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = DefinitionService(db)
    definitions = service.list_definitions(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        status=status_filter,
        is_template=is_template,
        category=category,
        limit=limit,
        offset=offset,
    )
    return [WorkflowDefinitionResponse.model_validate(d) for d in definitions]


@router.get("/{definition_id}", response_model=WorkflowDefinitionResponse)
def get_definition(
    request: Request,
    definition_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowDefinitionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = DefinitionService(db)
    definition = service.get_definition(organization_id, definition_id, UUID(context.user_id))
    return WorkflowDefinitionResponse.model_validate(definition)


@router.patch("/{definition_id}", response_model=WorkflowDefinitionResponse)
def update_definition(
    request: Request,
    definition_id: UUID,
    data: WorkflowDefinitionUpdate,
    db: Session = Depends(get_session),
) -> WorkflowDefinitionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DefinitionService(db)
    definition = service.update_definition(
        organization_id=organization_id,
        definition_id=definition_id,
        user_id=UUID(context.user_id),
        name=data.name,
        description=data.description,
        category=data.category,
        tags=data.tags,
    )
    return WorkflowDefinitionResponse.model_validate(definition)


@router.post(
    "/{definition_id}/clone",
    response_model=WorkflowDefinitionResponse,
    status_code=status.HTTP_201_CREATED,
)
def clone_definition(
    request: Request,
    definition_id: UUID,
    data: WorkflowDefinitionClone,
    db: Session = Depends(get_session),
) -> WorkflowDefinitionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DefinitionService(db)
    definition = service.clone_definition(
        organization_id=organization_id,
        source_definition_id=definition_id,
        user_id=UUID(context.user_id),
        new_code=data.new_code,
        new_name=data.new_name,
        copy_as_template=data.copy_as_template,
    )
    return WorkflowDefinitionResponse.model_validate(definition)


@router.post(
    "/{definition_id}/publish",
    response_model=WorkflowVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def publish_version(
    request: Request,
    definition_id: UUID,
    data: WorkflowVersionPublish,
    db: Session = Depends(get_session),
) -> WorkflowVersionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = VersionService(db)
    version = service.publish_version(
        organization_id=organization_id,
        definition_id=definition_id,
        user_id=UUID(context.user_id),
        change_summary=data.change_summary,
        config_overrides=data.config_overrides,
    )
    return WorkflowVersionResponse.model_validate(version)


@router.get("/{definition_id}/versions", response_model=list[WorkflowVersionResponse])
def list_versions(
    request: Request,
    definition_id: UUID,
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[WorkflowVersionResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = VersionService(db)
    versions = service.list_versions(definition_id, status_filter, limit, offset)
    return [WorkflowVersionResponse.model_validate(v) for v in versions]


@router.get("/{definition_id}/versions/{version_id}", response_model=WorkflowVersionResponse)
def get_version(
    request: Request,
    definition_id: UUID,
    version_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowVersionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = VersionService(db)
    version = service.get_version(version_id)
    if not version or version.definition_id != definition_id:
        raise AppError(
            status=404,
            code="version_not_found",
            title="Version not found",
            detail="Workflow version not found",
        )
    return WorkflowVersionResponse.model_validate(version)


@router.post("/{definition_id}/activate", response_model=WorkflowVersionResponse)
def activate_version(
    request: Request,
    definition_id: UUID,
    version_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowVersionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = VersionService(db)
    version = service.activate_version(organization_id, version_id, UUID(context.user_id))
    return WorkflowVersionResponse.model_validate(version)


@router.post("/{definition_id}/pause", response_model=WorkflowVersionResponse)
def pause_version(
    request: Request,
    definition_id: UUID,
    version_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowVersionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = VersionService(db)
    version = service.pause_version(organization_id, version_id, UUID(context.user_id))
    return WorkflowVersionResponse.model_validate(version)


@router.post("/{definition_id}/archive", response_model=WorkflowVersionResponse)
def archive_version(
    request: Request,
    definition_id: UUID,
    version_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowVersionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = VersionService(db)
    version = service.archive_version(organization_id, version_id, UUID(context.user_id))
    return WorkflowVersionResponse.model_validate(version)


@router.delete("/{definition_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_definition(
    request: Request,
    definition_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DefinitionService(db)
    service.soft_delete(organization_id, definition_id, UUID(context.user_id))
