"""Configure a separate, no-cost local Keycloak realm for platform staff OIDC.

This provisions a realm and confidential API client only. It never creates a
staff user or maps an email address to an existing application identity.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8081"
REALM = "invoicetruth-staff-local"
CLIENT_ID = "invoicetruth-platform-api"
REDIRECT_URI = "http://127.0.0.1:8000/api/v1/admin/auth/oidc/callback"


def request(method: str, path: str, *, token: str | None = None, body=None, form=None):
    headers = {"Accept": "application/json"}
    payload = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(body).encode()
    elif form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        payload = urlencode(form).encode()
    call = Request(BASE_URL + path, data=payload, headers=headers, method=method)
    try:
        with urlopen(call, timeout=10) as response:
            raw = response.read()
            return json.loads(raw) if raw else None
    except HTTPError as exc:
        raise RuntimeError(f"Local Keycloak {method} {path} returned HTTP {exc.code}.") from exc
    except URLError as exc:
        raise RuntimeError("Local Keycloak is unavailable at 127.0.0.1:8081.") from exc


def write_environment(values: dict[str, str]) -> None:
    env_path = ROOT / ".env"
    if not env_path.is_file():
        raise RuntimeError("Repository .env file is missing.")
    lines = env_path.read_text(encoding="utf-8").splitlines()
    for name, value in values.items():
        prefix = name + "="
        indices = [index for index, line in enumerate(lines) if line.startswith(prefix)]
        if indices:
            lines[indices[0]] = prefix + value
            for index in reversed(indices[1:]):
                del lines[index]
        else:
            lines.append(prefix + value)
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    admin_secret = ROOT / ".local-data" / "keycloak-admin.secret"
    if not admin_secret.is_file():
        raise RuntimeError("Start local Keycloak before provisioning its staff realm.")
    token_response = request(
        "POST",
        "/realms/master/protocol/openid-connect/token",
        form={
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": "invoicetruth-local-admin",
            "password": admin_secret.read_text(encoding="utf-8").strip(),
        },
    )
    token = token_response["access_token"]
    admin_root = f"/admin/realms/{REALM}"
    realms = request("GET", "/admin/realms", token=token)
    if not any(item.get("realm") == REALM for item in realms):
        request(
            "POST",
            "/admin/realms",
            token=token,
            body={
                "realm": REALM,
                "enabled": True,
                "registrationAllowed": False,
                "resetPasswordAllowed": True,
                "rememberMe": False,
                "loginWithEmailAllowed": False,
                "otpPolicyType": "totp",
                "otpPolicyAlgorithm": "HmacSHA1",
                "otpPolicyDigits": 6,
                "otpPolicyPeriod": 30,
                "smtpServer": {
                    "host": "127.0.0.1",
                    "port": "1025",
                    "from": "no-reply@local.invoicetruth",
                    "auth": "false",
                    "ssl": "false",
                    "starttls": "false",
                },
            },
        )
    realm = request("GET", admin_root, token=token)
    realm.update(
        {
            "enabled": True,
            "registrationAllowed": False,
            "resetPasswordAllowed": True,
            "otpPolicyType": "totp",
            "otpPolicyAlgorithm": "HmacSHA1",
            "otpPolicyDigits": 6,
            "otpPolicyPeriod": 30,
            "smtpServer": {
                "host": "127.0.0.1",
                "port": "1025",
                "from": "no-reply@local.invoicetruth",
                "auth": "false",
                "ssl": "false",
                "starttls": "false",
            },
        }
    )
    request("PUT", admin_root, token=token, body=realm)

    totp_action_path = admin_root + "/authentication/required-actions/CONFIGURE_TOTP"
    totp_action = request("GET", totp_action_path, token=token)
    totp_action["enabled"] = True
    totp_action["defaultAction"] = True
    request("PUT", totp_action_path, token=token, body=totp_action)

    clients_path = admin_root + "/clients?clientId=" + CLIENT_ID
    clients = request("GET", clients_path, token=token)
    client = next((item for item in clients if item.get("clientId") == CLIENT_ID), None)
    if client is None:
        request(
            "POST",
            admin_root + "/clients",
            token=token,
            body={
                "clientId": CLIENT_ID,
                "name": "InvoiceTruth local platform staff API",
                "description": "Confidential OIDC client for the separate local staff realm.",
                "enabled": True,
                "protocol": "openid-connect",
                "publicClient": False,
                "standardFlowEnabled": True,
                "implicitFlowEnabled": False,
                "directAccessGrantsEnabled": False,
                "serviceAccountsEnabled": False,
                "redirectUris": [REDIRECT_URI],
                "webOrigins": [],
                "clientAuthenticatorType": "client-secret",
            },
        )
        clients = request("GET", clients_path, token=token)
        client = next((item for item in clients if item.get("clientId") == CLIENT_ID), None)
    if client is None:
        raise RuntimeError("Keycloak did not return the platform API client.")

    internal_id = client["id"]
    client.update(
        {
            "publicClient": False,
            "enabled": True,
            "standardFlowEnabled": True,
            "implicitFlowEnabled": False,
            "directAccessGrantsEnabled": False,
            "serviceAccountsEnabled": False,
            "redirectUris": [REDIRECT_URI],
            "webOrigins": [],
        }
    )
    request("PUT", admin_root + "/clients/" + internal_id, token=token, body=client)

    mapper_path = admin_root + f"/clients/{internal_id}/protocol-mappers/models"
    mapper_name = "InvoiceTruth authentication method reference"
    mappers = request("GET", mapper_path, token=token)
    mapper = next((item for item in mappers if item.get("name") == mapper_name), None)
    mapper_body = {
        "name": mapper_name,
        "protocol": "openid-connect",
        "protocolMapper": "oidc-amr-mapper",
        "config": {
            "access.token.claim": "true",
            "id.token.claim": "true",
            "userinfo.token.claim": "true",
        },
    }
    if mapper:
        request("PUT", mapper_path + "/" + mapper["id"], token=token, body=mapper_body)
    else:
        request("POST", mapper_path, token=token, body=mapper_body)

    client_secret = request(
        "GET", admin_root + f"/clients/{internal_id}/client-secret", token=token
    )["value"]
    issuer = f"{BASE_URL}/realms/{REALM}"
    discovery = request("GET", f"/realms/{REALM}/.well-known/openid-configuration")
    if discovery.get("issuer") != issuer or not discovery.get("authorization_endpoint"):
        raise RuntimeError("The local staff realm returned invalid OIDC discovery metadata.")
    write_environment(
        {
            "INVOICETRUTH_PLATFORM_OIDC_ISSUER": issuer,
            "INVOICETRUTH_PLATFORM_OIDC_CLIENT_ID": CLIENT_ID,
            "INVOICETRUTH_PLATFORM_OIDC_CLIENT_SECRET": client_secret,
            "INVOICETRUTH_PLATFORM_OIDC_REDIRECT_URI": REDIRECT_URI,
            "INVOICETRUTH_PLATFORM_OIDC_REQUIRED_AMR": "otp",
        }
    )
    print(f"Configured separate local platform issuer: {issuer}")
    print(f"Configured confidential client: {CLIENT_ID}")
    print("OTP-derived AMR is required; self-registration is disabled; no staff user was created.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit(str(error)) from error
