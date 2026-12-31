"""Full OIDC login -> callback -> session -> org switch -> logout integration tests."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest
from fastapi.responses import RedirectResponse
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from invoicetruth.api.app import create_app
from invoicetruth.auth.session import csrf_cookie_name
from invoicetruth.core.config import Settings, get_settings, reset_settings_cache
from invoicetruth.db.models import (
    BrowserSession,
    IdentityAuditEvent,
    Membership,
    OidcLoginTransaction,
    Organization,
    Role,
    RolePermission,
    User,
)
from invoicetruth.db.session import get_session


class _FakeOidcClient:
    """Deterministic OIDC client test double preserving state/nonce round-trip."""

    def __init__(self, claims: dict) -> None:
        self._claims = claims

    async def authorize_redirect(self, request, redirect_uri: str) -> RedirectResponse:
        state = "test-oidc-state-" + uuid4().hex[:12]
        request.session["_state_oidc_" + state] = {
            "data": {"redirect_uri": redirect_uri, "nonce": "test-nonce"}
        }
        return RedirectResponse(
            f"https://idp.example.com/protocol/openid-connect/auth?state={state}&code_challenge=abc",
            status_code=302,
        )

    async def authorize_access_token(self, request, leeway: int = 60) -> dict:
        state = request.query_params.get("state")
        if f"_state_oidc_{state}" not in request.session:
            raise ValueError("Missing OIDC transaction state")
        return {"access_token": "opaque-token", "userinfo": dict(self._claims)}


@pytest.fixture()
def oidc_flow_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Session, dict]]:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(
        engine,
        "connect",
        lambda connection, _: (
            connection.create_function("gen_random_uuid", 0, lambda: uuid4().hex),
            connection.create_function("now", 0, lambda: datetime.now(UTC).isoformat(sep=" ")),
        ),
    )
    for table in (
        User.__table__,
        Organization.__table__,
        Membership.__table__,
        Role.__table__,
        RolePermission.__table__,
        IdentityAuditEvent.__table__,
        BrowserSession.__table__,
        OidcLoginTransaction.__table__,
    ):
        table.create(engine)

    user_id = uuid4()
    org_a_id = uuid4()
    org_b_id = uuid4()
    role_id = uuid4()

    db = Session(engine, expire_on_commit=False)
    db.add_all(
        [
            User(
                id=user_id,
                email="oidc-user@example.com",
                email_lower="oidc-user@example.com",
                account_status="active",
                verification_state="verified",
                external_identity_issuer="http://127.0.0.1:8081/realms/invoicetruth-local",
                external_identity_subject="kc-sub-123",
            ),
            Organization(id=org_a_id, name="Org Alpha", slug="org-alpha"),
            Organization(id=org_b_id, name="Org Beta", slug="org-beta"),
            Membership(
                id=uuid4(),
                user_id=user_id,
                organization_id=org_a_id,
                role="owner",
                status="active",
            ),
            Membership(
                id=uuid4(),
                user_id=user_id,
                organization_id=org_b_id,
                role="member",
                status="active",
            ),
            Role(id=role_id, organization_id=None, name="owner", is_system=True),
            RolePermission(role_id=role_id, permission="organization.read"),
        ]
    )
    db.commit()

    monkeypatch.setenv("INVOICETRUTH_ENVIRONMENT", "test")
    monkeypatch.setenv("INVOICETRUTH_SESSION_SECRET", "test-signing-key-at-least-32-chars!!")
    monkeypatch.setenv(
        "INVOICETRUTH_OIDC_ISSUER", "http://127.0.0.1:8081/realms/invoicetruth-local"
    )
    monkeypatch.setenv("INVOICETRUTH_OIDC_CLIENT_ID", "invoicetruth-local")
    monkeypatch.setenv("INVOICETRUTH_OIDC_CLIENT_SECRET", "local-secret")
    monkeypatch.setenv(
        "INVOICETRUTH_OIDC_REDIRECT_URI",
        "http://127.0.0.1:8000/api/v1/auth/oidc/callback",
    )
    monkeypatch.setenv("INVOICETRUTH_WEB_ORIGIN", "http://127.0.0.1:5173")
    reset_settings_cache()

    claims = {
        "iss": "http://127.0.0.1:8081/realms/invoicetruth-local",
        "sub": "kc-sub-123",
        "email": "oidc-user@example.com",
        "email_verified": True,
    }
    import invoicetruth.api.routes.auth as auth_routes

    monkeypatch.setattr(auth_routes, "_oidc_client", lambda _settings: _FakeOidcClient(claims))

    settings = get_settings()
    app = create_app()

    def override_session():
        yield db

    app.dependency_overrides[get_session] = override_session
    app.state.settings = settings

    try:
        with TestClient(app) as client:
            yield (
                client,
                db,
                {
                    "user_id": user_id,
                    "org_a_id": org_a_id,
                    "org_b_id": org_b_id,
                    "claims": claims,
                    "settings": settings,
                },
            )
    finally:
        from invoicetruth.truthocr.providers.registry import shutdown_provider_registry

        shutdown_provider_registry()
        reset_settings_cache()
        db.close()


def test_full_oidc_login_callback_switch_and_logout(oidc_flow_client) -> None:
    client, db, ctx = oidc_flow_client
    settings: Settings = ctx["settings"]

    # 1. Start login -> 302 to IdP with state and browser-binding cookie
    login_resp = client.get("/api/v1/auth/oidc/login?next=/documents", follow_redirects=False)
    assert login_resp.status_code == 302
    state = parse_qs(urlparse(login_resp.headers["location"]).query)["state"][0]
    assert state.startswith("test-oidc-state-")
    assert "invoicetruth_oidc_transaction" in login_resp.cookies

    # 2. Missing binding cookie must fail closed
    no_cookie_client = TestClient(client.app)
    rejected = no_cookie_client.get(
        f"/api/v1/auth/oidc/callback?state={state}&code=auth-code",
        follow_redirects=False,
    )
    assert rejected.status_code == 401
    assert rejected.json()["code"] == "authentication_failed"

    # 3. Valid callback creates session, sets HttpOnly session + CSRF cookie, redirects to
    # web_origin
    callback_resp = client.get(
        f"/api/v1/auth/oidc/callback?state={state}&code=auth-code",
        follow_redirects=False,
    )
    assert callback_resp.status_code == 303
    assert callback_resp.headers["location"] == "http://127.0.0.1:5173/documents"
    assert settings.session_cookie_name in client.cookies
    csrf_token = client.cookies.get(csrf_cookie_name(settings))
    assert csrf_token

    # 4. State replay must be rejected
    replay_resp = client.get(
        f"/api/v1/auth/oidc/callback?state={state}&code=auth-code",
        follow_redirects=False,
    )
    assert replay_resp.status_code == 401

    # 5. Session and /users/me reflect authenticated identity
    session_resp = client.get("/api/v1/auth/session")
    assert session_resp.status_code == 200
    assert session_resp.json()["authenticated"] is True
    assert session_resp.json()["user_id"] == str(ctx["user_id"])
    # User has multiple organizations, so initial organization_id is None (must explicitly select)
    assert session_resp.json()["organization_id"] is None

    me_resp = client.get("/api/v1/users/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "oidc-user@example.com"

    # 6. Switch organization rotates CSRF & updates active org
    switch_resp = client.post(
        "/api/v1/auth/organizations/switch",
        json={"organization_id": str(ctx["org_a_id"])},
        headers={"X-CSRF-Token": csrf_token, "Origin": "http://127.0.0.1:5173"},
    )
    assert switch_resp.status_code == 200
    assert switch_resp.json()["organization_id"] == str(ctx["org_a_id"])
    rotated_csrf = client.cookies.get(csrf_cookie_name(settings))
    assert rotated_csrf

    # 7. Logout revokes session cleanly
    logout_resp = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": rotated_csrf, "Origin": "http://127.0.0.1:5173"},
    )
    assert logout_resp.status_code == 204
    after_logout = client.get("/api/v1/auth/session")
    assert after_logout.status_code == 200
    assert after_logout.json() == {"authenticated": False, "user_id": None, "organization_id": None}


def test_oidc_callback_rejects_unverified_email(oidc_flow_client) -> None:
    client, db, ctx = oidc_flow_client
    ctx["claims"]["email_verified"] = False

    login_resp = client.get("/api/v1/auth/oidc/login", follow_redirects=False)
    assert login_resp.status_code == 302
    state = parse_qs(urlparse(login_resp.headers["location"]).query)["state"][0]

    callback_resp = client.get(
        f"/api/v1/auth/oidc/callback?state={state}&code=auth-code",
        follow_redirects=False,
    )
    assert callback_resp.status_code == 401
    assert callback_resp.json()["code"] == "authentication_failed"

    events = db.scalars(
        select(IdentityAuditEvent).where(IdentityAuditEvent.event_type == "auth.login.failed")
    ).all()
    assert len(events) >= 1
