"""DiscrepancyIQ Investigations API routes."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import get_settings
from invoicetruth.db.session import get_session
from invoicetruth.discrepancyiq.schemas import (
    CorrectiveActionCreate,
    CorrectiveActionResponse,
    CorrectiveActionUpdate,
    InvestigationCaseCreate,
    InvestigationCaseResponse,
    InvestigationCaseUpdate,
    InvestigationDecisionCreate,
    InvestigationDecisionResponse,
    InvestigationNoteCreate,
    InvestigationNoteResponse,
    InvestigationTaskCreate,
    InvestigationTaskResponse,
    InvestigationTaskUpdate,
    ResolutionRecordCreate,
    ResolutionRecordResponse,
)
from invoicetruth.discrepancyiq.service import InvestigationService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["discrepancyiq-investigations"])


def _authorized_context(request, db, capability: str):
    settings = getattr(request.app.state, "settings", None) or get_settings()

    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    if not context.user_id or not context.organization_id:
        from invoicetruth.core.errors import AppError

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
            status=404,
            code="resource_unavailable",
            title="Resource unavailable",
            detail="The requested resource is unavailable.",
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


def _verify_csrf(request, db, context, settings):
    from uuid import UUID

    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )

    verify_csrf_request(request, session=record, settings=settings)


@router.post(
    "/cases", response_model=InvestigationCaseResponse, status_code=status.HTTP_201_CREATED
)
def create_case(
    request: Request,
    data: InvestigationCaseCreate,
    db: Session = Depends(get_session),
) -> InvestigationCaseResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.investigate")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import InvestigationService

    service = InvestigationService(db)
    case = service.create_case(context.organization_id, data.model_dump(), UUID(context.user_id))
    from invoicetruth.discrepancyiq.schemas import InvestigationCaseResponse

    return InvestigationCaseResponse.model_validate(case)


@router.get("/cases", response_model=list[InvestigationCaseResponse])
def list_cases(
    request: Request,
    status: str | None = Query(None),
    priority: str | None = Query(None),
    case_type: str | None = Query(None),
    assigned_to_user_id: UUID | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> list[InvestigationCaseResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = InvestigationService(db)
    cases, _ = service.cases.list_cases(
        organization_id=context.organization_id,
        status=status,
        priority=priority,
        case_type=case_type,
        assigned_to_user_id=assigned_to_user_id,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )
    from invoicetruth.discrepancyiq.schemas import InvestigationCaseResponse

    return [InvestigationCaseResponse.model_validate(c) for c in cases]


@router.get("/cases/{case_id}", response_model=InvestigationCaseResponse)
def get_case(
    request: Request,
    case_id: UUID,
    db: Session = Depends(get_session),
) -> InvestigationCaseResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = InvestigationService(db)
    case = service.cases.get_by_id(context.organization_id, case_id)
    if not case:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=404,
            code="case_not_found",
            title="Case not found",
            detail=f"Case {case_id} not found",
        )
    from invoicetruth.discrepancyiq.schemas import InvestigationCaseResponse

    return InvestigationCaseResponse.model_validate(case)


@router.patch("/cases/{case_id}", response_model=InvestigationCaseResponse)
def update_case(
    request: Request,
    case_id: UUID,
    data: InvestigationCaseUpdate,
    db: Session = Depends(get_session),
) -> InvestigationCaseResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.investigate")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )

    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import InvestigationService

    service = InvestigationService(db)
    case = service.update_case(
        organization_id=context.organization_id,
        case_id=case_id,
        data=data.model_dump(exclude_unset=True),
        actor_id=UUID(context.user_id),
    )
    from invoicetruth.discrepancyiq.schemas import InvestigationCaseResponse

    return InvestigationCaseResponse.model_validate(case)


@router.post(
    "/cases/{case_id}/tasks",
    response_model=InvestigationTaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    request: Request,
    case_id: UUID,
    data: InvestigationTaskCreate,
    db: Session = Depends(get_session),
) -> InvestigationTaskResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.investigate")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import InvestigationService

    service = InvestigationService(db)
    data_dict = data.model_dump()
    data_dict["case_id"] = case_id
    task = service.create_task(context.organization_id, data_dict, UUID(context.user_id))
    from invoicetruth.discrepancyiq.schemas import InvestigationTaskResponse

    return InvestigationTaskResponse.model_validate(task)


@router.get("/cases/{case_id}/tasks", response_model=list[InvestigationTaskResponse])
def list_tasks(
    request: Request,
    case_id: UUID,
    status: str | None = Query(None),
    assigned_to_user_id: UUID | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> list[InvestigationTaskResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = InvestigationService(db)
    tasks, _ = service.tasks.list_tasks(
        organization_id=context.organization_id,
        case_id=case_id,
        status=status,
        assigned_to_user_id=assigned_to_user_id,
        page=page,
        page_size=page_size,
    )
    from invoicetruth.discrepancyiq.schemas import InvestigationTaskResponse

    return [InvestigationTaskResponse.model_validate(t) for t in tasks]


@router.patch("/tasks/{task_id}", response_model=InvestigationTaskResponse)
def update_task(
    request: Request,
    task_id: UUID,
    data: InvestigationTaskUpdate,
    db: Session = Depends(get_session),
) -> InvestigationTaskResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.investigate")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import InvestigationService

    service = InvestigationService(db)
    task = service.tasks.get_by_id(context.organization_id, task_id)
    if not task:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=404,
            code="task_not_found",
            title="Task not found",
            detail=f"Task {task_id} not found",
        )

    for key, value in data.model_dump(exclude_unset=True).items():
        if key == "status" and value == "completed" and not task.completed_at:
            value = {
                "status": value,
                "completed_at": datetime.now(),
                "completed_by_user_id": UUID(context.user_id),
            }
        setattr(task, key, value)

    task = service.tasks.update(task)
    from invoicetruth.discrepancyiq.schemas import InvestigationTaskResponse

    return InvestigationTaskResponse.model_validate(task)


@router.post(
    "/cases/{case_id}/notes",
    response_model=InvestigationNoteResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_note(
    request: Request,
    case_id: UUID,
    data: InvestigationNoteCreate,
    db: Session = Depends(get_session),
) -> InvestigationNoteResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.investigate")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import InvestigationService

    service = InvestigationService(db)
    data_dict = data.model_dump()
    data_dict["case_id"] = case_id
    note = service.add_note(context.organization_id, data_dict, UUID(context.user_id))
    from invoicetruth.discrepancyiq.schemas import InvestigationNoteResponse

    return InvestigationNoteResponse.model_validate(note)


@router.get("/cases/{case_id}/notes", response_model=list[InvestigationNoteResponse])
def list_notes(
    request: Request,
    case_id: UUID,
    task_id: UUID | None = Query(None),
    finding_id: UUID | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> list[InvestigationNoteResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = InvestigationService(db)
    if task_id:
        notes = service.notes.get_by_task(context.organization_id, task_id)
    elif finding_id:
        notes = service.notes.get_by_finding(context.organization_id, finding_id)
    else:
        notes, _ = service.notes.get_by_case(
            context.organization_id, case_id, page=page, page_size=page_size
        )
    from invoicetruth.discrepancyiq.schemas import InvestigationNoteResponse

    return [InvestigationNoteResponse.model_validate(n) for n in notes]


@router.post(
    "/cases/{case_id}/decisions",
    response_model=InvestigationDecisionResponse,
    status_code=status.HTTP_201_CREATED,
)
def make_decision(
    request: Request,
    case_id: UUID,
    data: InvestigationDecisionCreate,
    db: Session = Depends(get_session),
) -> InvestigationDecisionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.investigate")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import InvestigationService

    service = InvestigationService(db)
    data_dict = data.model_dump()
    data_dict["case_id"] = case_id
    decision = service.make_decision(context.organization_id, data_dict, UUID(context.user_id))
    from invoicetruth.discrepancyiq.schemas import InvestigationDecisionResponse

    return InvestigationDecisionResponse.model_validate(decision)


@router.get("/cases/{case_id}/decisions", response_model=list[InvestigationDecisionResponse])
def list_decisions(
    request: Request,
    case_id: UUID,
    finding_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
) -> list[InvestigationDecisionResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = InvestigationService(db)
    if finding_id:
        decisions = service.decisions.get_by_finding(context.organization_id, finding_id)
    else:
        decisions = service.decisions.get_by_case(context.organization_id, case_id)
    from invoicetruth.discrepancyiq.schemas import InvestigationDecisionResponse

    return [InvestigationDecisionResponse.model_validate(d) for d in decisions]


@router.post(
    "/cases/{case_id}/actions",
    response_model=CorrectiveActionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_action(
    request: Request,
    case_id: UUID,
    data: CorrectiveActionCreate,
    db: Session = Depends(get_session),
) -> CorrectiveActionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.investigate")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import InvestigationService

    service = InvestigationService(db)
    data_dict = data.model_dump()
    data_dict["case_id"] = case_id
    action = service.create_corrective_action(
        context.organization_id, data_dict, UUID(context.user_id)
    )
    from invoicetruth.discrepancyiq.schemas import CorrectiveActionResponse

    return CorrectiveActionResponse.model_validate(action)


@router.get("/cases/{case_id}/actions", response_model=list[CorrectiveActionResponse])
def list_actions(
    request: Request,
    case_id: UUID,
    status: str | None = Query(None),
    finding_id: UUID | None = Query(None),
    assigned_to_user_id: UUID | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
) -> list[CorrectiveActionResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = InvestigationService(db)
    actions, _ = service.corrective.list_actions(
        organization_id=context.organization_id,
        case_id=case_id,
        finding_id=finding_id,
        status=status,
        assigned_to_user_id=assigned_to_user_id,
        page=page,
        page_size=page_size,
    )
    from invoicetruth.discrepancyiq.schemas import CorrectiveActionResponse

    return [CorrectiveActionResponse.model_validate(a) for a in actions]


@router.patch("/actions/{action_id}", response_model=CorrectiveActionResponse)
def update_action(
    request: Request,
    action_id: UUID,
    data: CorrectiveActionUpdate,
    db: Session = Depends(get_session),
) -> CorrectiveActionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.investigate")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import InvestigationService

    service = InvestigationService(db)
    action = service.corrective.get_by_id(context.organization_id, action_id)
    if not action:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=404,
            code="action_not_found",
            title="Action not found",
            detail=f"Action {action_id} not found",
        )

    for key, value in data.model_dump(exclude_unset=True).items():
        if key == "status" and value == "completed" and not action.completed_at:
            value = {
                "status": value,
                "completed_at": datetime.now(),
                "completed_by_user_id": UUID(context.user_id),
            }
        setattr(action, key, value)

    action = service.corrective.update(action)
    from invoicetruth.discrepancyiq.schemas import CorrectiveActionResponse

    return CorrectiveActionResponse.model_validate(action)


@router.post(
    "/findings/{finding_id}/resolve",
    response_model=ResolutionRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def resolve_finding(
    request: Request,
    finding_id: UUID,
    data: ResolutionRecordCreate,
    db: Session = Depends(get_session),
) -> ResolutionRecordResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.manage")

    settings = getattr(request.app.state, "settings", None) or get_settings()
    from uuid import UUID

    from invoicetruth.auth.session import verify_csrf_request
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)

    from invoicetruth.discrepancyiq.service import InvestigationService

    service = InvestigationService(db)
    data_dict = data.model_dump()
    resolution, finding = service.resolve_finding(
        context.organization_id, finding_id, data_dict, UUID(context.user_id)
    )
    from invoicetruth.discrepancyiq.schemas import ResolutionRecordResponse

    return ResolutionRecordResponse.model_validate(resolution)
