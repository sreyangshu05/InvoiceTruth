"""Exercise the configured local Keycloak and email-verification flow.

The script creates a temporary PostgreSQL schema and Keycloak user, runs the
API on loopback, completes a live local OIDC authorization-code flow, changes
and verifies the contact email through the local mailbox, and logs out. It
checks the recovery/MFA redirects without claiming those provider journeys are
complete. It removes the temporary schema and Keycloak user after validation.
"""

from __future__ import annotations

import email.policy
import html
import html.parser
import os
import re
import secrets
import threading
import time
from email.parser import BytesParser
from pathlib import Path
from urllib.parse import urljoin
from uuid import uuid4

import httpx
import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from invoicetruth.core.config import get_settings

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
MAILBOX_DIRECTORY = REPOSITORY_ROOT / ".local-data" / "mailbox"


class FormParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict[str, object]] = []
        self.current: dict[str, object] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "form":
            self.current = {"action": values.get("action", ""), "fields": {}}
        elif tag == "input" and self.current is not None:
            name = values.get("name")
            if name:
                fields = self.current["fields"]
                assert isinstance(fields, dict)
                fields[name] = values.get("value", "") or ""

    def handle_endtag(self, tag: str) -> None:
        if tag == "form" and self.current is not None:
            self.forms.append(self.current)
            self.current = None


def _login_form(response: httpx.Response) -> tuple[str, dict[str, str]]:
    parser = FormParser()
    parser.feed(response.text)
    for form in parser.forms:
        fields = form["fields"]
        assert isinstance(fields, dict)
        if "username" in fields and "password" in fields:
            action = str(form["action"])
            return urljoin(str(response.url), action), {
                str(name): str(value) for name, value in fields.items()
            }
    raise RuntimeError("Keycloak did not return its expected username/password form.")


def _loopback_form_cookies(client: httpx.Client, url: str) -> str:
    """Return this flow's cookies for a loopback-only local Keycloak form POST.

    Keycloak marks its local auth-session cookies Secure even for its HTTP
    development listener. httpx correctly omits those cookies on HTTP, so the
    integration harness explicitly carries them only to the loopback server.
    """
    target = httpx.URL(url)
    if (
        target.scheme != "http"
        or target.host not in {"127.0.0.1", "localhost", "::1"}
        or target.port != 8081
    ):
        raise RuntimeError("Local form-cookie forwarding is restricted to loopback HTTP.")
    pairs = []
    for cookie in client.cookies.jar:
        domain = cookie.domain.lstrip(".")
        if (
            domain == target.host
            and target.path.startswith(cookie.path)
            and (not cookie.secure or target.scheme == "http")
        ):
            pairs.append(f"{cookie.name}={cookie.value}")
    return "; ".join(pairs)


def _admin_client(settings) -> tuple[httpx.Client, dict[str, str], str]:
    issuer = settings.oidc_issuer.rstrip("/")
    server_root, realm_name = issuer.split("/realms/", maxsplit=1)
    password_path = REPOSITORY_ROOT / ".local-data" / "keycloak-admin.secret"
    admin_password = password_path.read_text(encoding="utf-8").strip()
    client = httpx.Client(timeout=15)
    token_response = client.post(
        f"{server_root}/realms/master/protocol/openid-connect/token",
        data={
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": "invoicetruth-local-admin",
            "password": admin_password,
        },
    )
    token_response.raise_for_status()
    headers = {"Authorization": f"Bearer {token_response.json()['access_token']}"}
    return client, headers, f"{server_root}/admin/realms/{realm_name}"


def _wait_for_api() -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            response = httpx.get("http://127.0.0.1:8000/healthz", timeout=1)
            if response.status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.25)
    raise RuntimeError("The temporary local API did not become healthy.")


def _verification_token(recipient: str) -> str:
    for path in sorted(MAILBOX_DIRECTORY.glob("*.eml"), reverse=True):
        message = BytesParser(policy=email.policy.default).parsebytes(path.read_bytes())
        if str(message.get("To", "")).lower() != recipient.lower():
            continue
        body = message.get_body(preferencelist=("plain",))
        content = body.get_content() if body is not None else ""
        match = re.search(r"/verify-email\?token=([A-Za-z0-9_-]+)", content)
        if match:
            return match.group(1)
    raise RuntimeError("The local mailbox did not receive the verification link.")


def main() -> int:
    settings = get_settings()
    base_url = make_url(settings.database_url)
    schema = "phase04_oidc_" + uuid4().hex[:12]
    admin_engine = create_engine(base_url)
    keycloak, admin_headers, realm_admin_url = _admin_client(settings)
    temporary_user_id: str | None = None
    api_server: uvicorn.Server | None = None
    api_thread: threading.Thread | None = None
    schema_created = False
    mailbox_files_before = {path.resolve() for path in MAILBOX_DIRECTORY.glob("*.eml")}
    test_email = f"phase04-{uuid4().hex}@example.com"
    changed_email = f"phase04-contact-{uuid4().hex}@example.com"
    password = secrets.token_urlsafe(28)
    try:
        with admin_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(
                text(
                    f'CREATE TABLE "{schema}".alembic_version '
                    "(version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
                )
            )
        schema_created = True
        isolated_url = (
            base_url.render_as_string(hide_password=False)
            + f"?options=-csearch_path={schema},public"
        )
        os.environ["INVOICETRUTH_DATABASE_URL"] = isolated_url
        get_settings.cache_clear()
        command.upgrade(Config(str(Path(__file__).with_name("alembic.ini"))), "head")

        user = {
            "username": test_email,
            "email": test_email,
            "firstName": "Phase04",
            "lastName": "TemporaryValidation",
            "enabled": True,
            "emailVerified": True,
            "credentials": [{"type": "password", "value": password, "temporary": False}],
        }
        created_user = keycloak.post(f"{realm_admin_url}/users", headers=admin_headers, json=user)
        created_user.raise_for_status()
        user_location = created_user.headers.get("Location", "")
        temporary_user_id = user_location.rstrip("/").rsplit("/", maxsplit=1)[-1]
        if not temporary_user_id:
            raise RuntimeError("Keycloak did not identify the temporary test user.")

        app_server = uvicorn.Server(
            uvicorn.Config(
                "invoicetruth.api.app:app",
                host="127.0.0.1",
                port=8000,
                log_level="error",
                access_log=False,
            )
        )
        api_server = app_server
        api_thread = threading.Thread(target=api_server.run, daemon=True)
        api_thread.start()
        _wait_for_api()

        with httpx.Client(timeout=20, follow_redirects=False) as browser:
            recovery = browser.get("http://127.0.0.1:8000/api/v1/auth/recovery")
            if recovery.status_code != 303 or "protocol/openid-connect/auth" not in (
                recovery.headers.get("location", "")
            ):
                raise RuntimeError("The local recovery route did not reach Keycloak sign-in.")
            mfa = browser.get("http://127.0.0.1:8000/api/v1/auth/mfa")
            if mfa.status_code != 303 or not mfa.headers.get("location", "").endswith("/account/"):
                raise RuntimeError(
                    "The local MFA route did not reach the Keycloak account console."
                )

            started = browser.get("http://127.0.0.1:8000/api/v1/auth/oidc/login")
            if started.status_code not in {302, 303, 307}:
                raise RuntimeError(
                    "The app did not redirect to the local OIDC authorization endpoint."
                )
            login_page = browser.get(started.headers["location"], follow_redirects=True)
            action_url, fields = _login_form(login_page)
            fields["username"] = test_email
            fields["password"] = password
            login_post = browser.post(
                action_url,
                data=fields,
                headers={"Cookie": _loopback_form_cookies(browser, action_url)},
            )
            if login_post.status_code not in {302, 303}:
                parser = FormParser()
                parser.feed(login_post.text)
                field_names = [
                    sorted(str(name) for name in form["fields"])
                    for form in parser.forms
                    if isinstance(form["fields"], dict)
                ]
                title = re.search(r"<title>(.*?)</title>", login_post.text, re.IGNORECASE)
                message_text = html.unescape(re.sub(r"<[^>]+>", " ", login_post.text))
                message_text = " ".join(message_text.split())[:240]
                cookie_names = sorted(
                    f"{cookie.domain}:{cookie.path}:{cookie.name}:secure={cookie.secure}"
                    for cookie in browser.cookies.jar
                )
                login_page_location = httpx.URL(str(login_page.url))
                action_location = httpx.URL(action_url)
                sent_cookie_names = sorted(
                    part.split("=", maxsplit=1)[0].strip()
                    for part in login_post.request.headers.get("cookie", "").split(";")
                    if "=" in part
                )
                raise RuntimeError(
                    "Keycloak login did not advance: "
                    f"HTTP {login_post.status_code}; "
                    f"title={title.group(1) if title else 'unavailable'}; "
                    f"form_fields={field_names}; body={message_text}."
                    f" page_url={login_page_location.netloc}{login_page_location.path};"
                    f" action_url={action_location.netloc}{action_location.path};"
                    f" post_url={login_post.url.netloc}{login_post.url.path};"
                    f" cookies={cookie_names}; sent_cookies={sent_cookie_names};"
                    f" redirect_hosts={[str(item.url.host) for item in login_page.history]}"
                )
            callback_url = urljoin(str(login_post.url), login_post.headers["location"])
            callback = browser.get(callback_url)
            if callback.status_code != 303:
                raise RuntimeError(f"The OIDC callback returned HTTP {callback.status_code}.")

            session = browser.get("http://127.0.0.1:8000/api/v1/auth/session")
            if session.status_code != 200 or session.json().get("authenticated") is not True:
                raise RuntimeError("The OIDC callback did not create an authenticated app session.")

            from invoicetruth.auth.session import csrf_cookie_name

            csrf = browser.cookies.get(csrf_cookie_name(settings))
            if not csrf:
                raise RuntimeError("The app session did not issue a CSRF cookie.")
            headers = {"Origin": settings.web_origin, "X-CSRF-Token": csrf}
            update = browser.patch(
                "http://127.0.0.1:8000/api/v1/users/me",
                json={"email": changed_email},
                headers=headers,
            )
            if update.status_code != 200:
                raise RuntimeError(
                    f"The authenticated email-update route returned HTTP {update.status_code}."
                )
            token = _verification_token(changed_email)
            confirmed = browser.post(
                "http://127.0.0.1:8000/api/v1/users/email-verification/confirm",
                json={"token": token},
            )
            if confirmed.status_code != 200 or confirmed.json().get("verified") is not True:
                raise RuntimeError("The one-time email verification did not complete.")
            profile = browser.get("http://127.0.0.1:8000/api/v1/users/me")
            if profile.status_code != 200 or profile.json().get("email") != changed_email:
                raise RuntimeError("The verified contact email was not saved to the profile.")

            logout = browser.post("http://127.0.0.1:8000/api/v1/auth/logout", headers=headers)
            if logout.status_code != 204:
                raise RuntimeError(f"The OIDC session logout returned HTTP {logout.status_code}.")
            final_session = browser.get("http://127.0.0.1:8000/api/v1/auth/session")
            if final_session.json().get("authenticated") is not False:
                raise RuntimeError("Logout did not revoke the app session.")

        print(
            "Local Keycloak authorization-code login, app session, profile-email "
            "verification, recovery/MFA redirects, and logout passed."
        )
        return 0
    finally:
        if temporary_user_id:
            keycloak.delete(f"{realm_admin_url}/users/{temporary_user_id}", headers=admin_headers)
        if api_server is not None:
            api_server.should_exit = True
        if api_thread is not None:
            api_thread.join(timeout=10)
        for path in MAILBOX_DIRECTORY.glob("*.eml"):
            if path.resolve() not in mailbox_files_before:
                message = BytesParser(policy=email.policy.default).parsebytes(path.read_bytes())
                if str(message.get("To", "")).lower() in {
                    test_email.lower(),
                    changed_email.lower(),
                }:
                    path.unlink(missing_ok=True)
        if schema_created:
            with admin_engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        keycloak.close()
        admin_engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
