from __future__ import annotations

import ipaddress
import logging
from time import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from invoicetruth.auth.rate_limit import AuthenticationRateLimiter, RateLimitUnavailableError
from invoicetruth.core.config import Settings, get_settings
from invoicetruth.core.errors import problem_response
from invoicetruth.db.session import get_engine
from invoicetruth.identity.email_delivery import deliver_security_alert

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
}
logger = logging.getLogger(__name__)


def _is_client_ip_allowed(client_host: str, allowlist: list[str]) -> bool:
    if not allowlist:
        return True
    try:
        client_ip = ipaddress.ip_address(client_host)
    except ValueError:
        return False
    for entry in allowlist:
        try:
            if "/" in entry:
                if client_ip in ipaddress.ip_network(entry, strict=False):
                    return True
            elif client_ip == ipaddress.ip_address(entry):
                return True
        except ValueError:
            continue
    return False


class RequestLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_body_bytes: int) -> None:
        super().__init__(app)
        self.max_body_bytes = max_body_bytes
        self._rate_limiter: AuthenticationRateLimiter | None = None

    def _get_rate_limiter(self, settings: Settings) -> AuthenticationRateLimiter:
        if self._rate_limiter is None:
            try:
                engine = get_engine()
            except RuntimeError as exc:
                if settings.is_production:
                    raise RateLimitUnavailableError from exc
                engine = create_engine("sqlite+pysqlite://")
            self._rate_limiter = AuthenticationRateLimiter(
                engine,
                secret=settings.session_secret,
                allow_local_fallback=not settings.is_production,
            )
        return self._rate_limiter

    @staticmethod
    def _auth_budget(path: str) -> tuple[int, int] | None:
        if path in {
            "/api/v1/auth/oidc/callback",
            "/api/v1/admin/auth/oidc/callback",
        }:
            return 12, 300
        if path in {
            "/api/v1/auth/recovery",
            "/api/v1/auth/email-verification/consume",
            "/api/v1/admin/auth/oidc/login",
        }:
            return 8, 300
        if path.startswith("/api/v1/auth/") or path.startswith("/api/v1/admin/auth/"):
            return 90, 60
        return None

    async def dispatch(self, request: Request, call_next) -> Response:
        settings = getattr(request.app.state, "settings", None) or get_settings()
        if settings.allowed_client_ip_list:
            client_host = request.client.host if request.client else ""
            if not _is_client_ip_allowed(client_host, settings.allowed_client_ip_list):
                return problem_response(
                    status=403,
                    code="ip_not_allowed",
                    title="Access denied",
                    detail="Client IP address is not in the configured allowlist.",
                    instance=str(request.url.path),
                    trace_id=getattr(request.state, "correlation_id", "unknown"),
                )
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                length = int(content_length)
            except ValueError:
                length = 0
            if length > self.max_body_bytes:
                return problem_response(
                    status=413,
                    code="upload_too_large",
                    title="Request too large",
                    detail="The request exceeds the allowed size.",
                    instance=str(request.url.path),
                    trace_id=getattr(request.state, "correlation_id", "unknown"),
                )
        budget = self._auth_budget(request.url.path)
        if budget is not None:
            settings = getattr(request.app.state, "settings", None) or get_settings()
            limit, window_seconds = budget
            client_host = request.client.host if request.client else "unknown"
            bucket_key = f"{request.url.path}:{client_host}"
            try:
                decision = self._get_rate_limiter(settings).check(
                    bucket_key,
                    limit=limit,
                    window_seconds=window_seconds,
                )
            except RateLimitUnavailableError:
                response = problem_response(
                    status=503,
                    code="abuse_limit_unavailable",
                    title="Request unavailable",
                    detail="The security request limit could not be checked.",
                    instance=str(request.url.path),
                    trace_id=getattr(request.state, "correlation_id", "unknown"),
                )
                return response
            if not decision.allowed:
                retry_after = window_seconds - int(time()) % window_seconds
                logger.warning(
                    "Authentication endpoint rate limit reached",
                    extra={
                        "security_event": "auth.rate_limited",
                        "route": request.url.path,
                        "trace_id": getattr(request.state, "correlation_id", "unknown"),
                    },
                )
                if decision.first_denial_in_window:
                    if settings.security_alert_email_to:
                        try:
                            delivered = await run_in_threadpool(
                                deliver_security_alert,
                                settings=settings,
                                recipient=settings.security_alert_email_to,
                                route=request.url.path,
                                trace_id=getattr(request.state, "correlation_id", "unknown"),
                                retry_after=retry_after,
                            )
                            if not delivered:
                                logger.error(
                                    "Security alert email is missing SMTP configuration",
                                    extra={"security_event": "auth.alert_delivery_unconfigured"},
                                )
                        except Exception as exc:
                            logger.error(
                                "Security alert email delivery failed (%s)",
                                type(exc).__name__,
                                extra={"security_event": "auth.alert_delivery_failed"},
                            )
                    else:
                        logger.error(
                            "Security alert email has no destination configured",
                            extra={"security_event": "auth.alert_destination_missing"},
                        )
                response = problem_response(
                    status=429,
                    code="rate_limited",
                    title="Too many requests",
                    detail="Wait before trying this identity operation again.",
                    instance=str(request.url.path),
                    trace_id=getattr(request.state, "correlation_id", "unknown"),
                )
                response.headers["Retry-After"] = str(retry_after)
                return response
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, production: bool) -> None:
        super().__init__(app)
        self.production = production

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        for header, value in SECURITY_HEADERS.items():
            response.headers.setdefault(header, value)
        if self.production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response


def apply_security(app: FastAPI, settings: Settings) -> None:
    app.add_middleware(SecurityHeadersMiddleware, production=settings.is_production)
    app.add_middleware(RequestLimitMiddleware, max_body_bytes=settings.request_body_limit_bytes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-CSRF-Token",
            "X-Request-Id",
            "Idempotency-Key",
        ],
        expose_headers=["X-Request-Id"],
        max_age=600,
    )
    if settings.trusted_proxy_ip_list:
        from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

        app.add_middleware(
            ProxyHeadersMiddleware,
            trusted_hosts=settings.trusted_proxy_ip_list,
        )
