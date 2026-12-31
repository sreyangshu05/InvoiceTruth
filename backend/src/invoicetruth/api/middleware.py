from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from invoicetruth.core.ids import new_correlation_id
from invoicetruth.core.logging import get_logger


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        incoming = request.headers.get("x-request-id") or request.headers.get("x-correlation-id")
        correlation_id = (
            incoming
            if incoming and incoming.isalnum() and len(incoming) <= 64
            else new_correlation_id()
        )
        request.state.correlation_id = correlation_id
        logger = get_logger(
            correlation_id=correlation_id,
            http_method=request.method,
            route_template=request.url.path,
        )
        response = await call_next(request)
        response.headers["X-Request-Id"] = correlation_id
        logger.info("request_completed", status_code=response.status_code)
        return response
