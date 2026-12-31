from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_BASE = "https://api.invoicetruth.example/problems"


class FieldError(BaseModel):
    pointer: str
    code: str
    message: str


class ProblemDetails(BaseModel):
    type: str
    title: str
    status: int
    detail: str
    instance: str | None = None
    code: str
    trace_id: str = Field(serialization_alias="traceId")
    errors: list[FieldError] | None = None

    model_config = {"populate_by_name": True}


class AppError(Exception):
    def __init__(
        self,
        *,
        status: int,
        code: str,
        title: str,
        detail: str,
        errors: list[FieldError] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status = status
        self.code = code
        self.title = title
        self.detail = detail
        self.errors = errors


def problem_type(code: str) -> str:
    return f"{PROBLEM_BASE}/{code.replace('_', '-')}"


def problem_response(
    *,
    status: int,
    code: str,
    title: str,
    detail: str,
    instance: str,
    trace_id: str,
    errors: list[FieldError] | None = None,
) -> JSONResponse:
    body = ProblemDetails(
        type=problem_type(code),
        title=title,
        status=status,
        detail=detail,
        instance=instance,
        code=code,
        trace_id=trace_id,
        errors=errors,
    )
    return JSONResponse(
        status_code=status,
        content=body.model_dump(by_alias=True, exclude_none=True),
        media_type="application/problem+json",
    )


def _trace_id(request: Request) -> str:
    return getattr(request.state, "correlation_id", "unknown")


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return problem_response(
        status=exc.status,
        code=exc.code,
        title=exc.title,
        detail=exc.detail,
        instance=str(request.url.path),
        trace_id=_trace_id(request),
        errors=exc.errors,
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    mapping: dict[int, tuple[str, str]] = {
        400: ("invalid_request", "Bad request"),
        401: ("authentication_required", "Authentication required"),
        403: ("permission_denied", "Permission denied"),
        404: ("resource_not_found", "Resource not found"),
        409: ("state_conflict", "Conflict"),
        413: ("upload_too_large", "Request too large"),
        415: ("unsupported_media_type", "Unsupported media type"),
        422: ("validation_failed", "Request validation failed"),
        429: ("rate_limited", "Too many requests"),
        503: ("temporarily_unavailable", "Service unavailable"),
    }
    code, title = mapping.get(exc.status_code, ("internal_error", "Internal error"))
    detail = "An unexpected error occurred." if exc.status_code >= 500 else str(exc.detail)
    return problem_response(
        status=exc.status_code,
        code=code,
        title=title,
        detail=detail,
        instance=str(request.url.path),
        trace_id=_trace_id(request),
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors: list[FieldError] = []
    for item in exc.errors():
        loc = item.get("loc", ())
        pointer = "/" + "/".join(str(part) for part in loc if part != "body")
        code = "unknown_field" if item.get("type") == "extra_forbidden" else "validation_failed"
        errors.append(
            FieldError(
                pointer=pointer or "/",
                code=code,
                message="This value is invalid.",
            )
        )
    return problem_response(
        status=422,
        code="validation_failed",
        title="Request validation failed",
        detail="One or more request values are invalid.",
        instance=str(request.url.path),
        trace_id=_trace_id(request),
        errors=errors,
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    del exc
    return problem_response(
        status=500,
        code="internal_error",
        title="Internal error",
        detail="An unexpected error occurred.",
        instance=str(request.url.path),
        trace_id=_trace_id(request),
    )


def register_exception_handlers(app: Any) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
