# Local OIDC setup

Use a self-hosted identity provider for local development so no paid identity service or shared account is needed. Keycloak is the recommended local option here: it is an open-source OIDC provider that can run as a native Windows process. Download the ZIP distribution from the [official Keycloak downloads page](https://www.keycloak.org/downloads). The instructions below keep the local, Docker, and production configurations separate.

## Local development: API runs on the host

The official Windows ZIP setup currently requires OpenJDK 25. Install a JDK such as [Eclipse Temurin 25](https://adoptium.net/temurin/releases/?package=jdk&version=25), then open a new PowerShell window and verify:

```powershell
java -version
```

Download the Keycloak ZIP (the current guide uses `keycloak-26.8.2.zip`) and extract it outside the InvoiceTruth repository. This machine has it at `D:\DevTools\keycloak-26.8.2`. Start it with the repository helper, which waits for the configured realm discovery endpoint:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-local-keycloak.ps1 -KeycloakHome 'D:\DevTools\keycloak-26.8.2'
```

Keep this terminal open while using InvoiceTruth. The explicit host binding keeps the development server on loopback; Keycloak's documented HTTP host setting controls its bind address. On first startup, open `http://127.0.0.1:8081/` and create the initial local administrator in the welcome screen. Keycloak has no default admin password. Then use `http://127.0.0.1:8081/admin/` for the Admin Console. [Windows ZIP quickstart](https://www.keycloak.org/getting-started/getting-started-zip) · [Keycloak HTTP host setting](https://www.keycloak.org/server/all-config).

The ZIP distribution keeps its development database under the extracted Keycloak directory. Keep that directory outside Git and do not delete it if you want to preserve your local realm and users. Stop Keycloak with Ctrl+C; start it again with the same command. This is a local-only development server. Do not expose it to your network or use `start-dev` in production.

In Keycloak, create a realm named `invoicetruth-local`, then create an OIDC client:

1. Set the client ID to `invoicetruth-local`.
2. Enable **Client authentication** (confidential client) and **Standard flow** (Authorization Code). Leave Direct Access Grants and Implicit Flow disabled.
3. Register this exact valid redirect URI:
   `http://127.0.0.1:8000/api/v1/auth/oidc/callback`
4. Restrict the client web origin to `http://127.0.0.1:5173` for local browser use.
5. Open the client's credentials page and copy the generated client secret into the ignored root `.env` file. Do not commit or share it.
6. Set the issuer to the realm issuer shown by Keycloak discovery. For a local Keycloak configured at `http://127.0.0.1:8081`, it is normally:
   `http://127.0.0.1:8081/realms/invoicetruth-local`
   Confirm it by opening `<issuer>/.well-known/openid-configuration` and checking that its `issuer` exactly matches the URL.

To create a local sign-in user, switch to the `invoicetruth-local` realm, open **Users** → **Create new user**, enter a username and an email address you control, and create the user. Open that user's **Details** and set **Email verified** to **On** for this disposable local test account. The application specifically requires a verified email claim; this local toggle does not verify a real mailbox. Then open **Credentials** → **Set password**, choose a local-only password, and turn **Temporary** off. Do not use a real customer identity or password.

Set only the local API's OIDC values in the root `.env`:

```dotenv
INVOICETRUTH_OIDC_ISSUER=http://127.0.0.1:8081/realms/invoicetruth-local
INVOICETRUTH_OIDC_CLIENT_ID=invoicetruth-local
INVOICETRUTH_OIDC_CLIENT_SECRET=<copy-from-local-keycloak-client-credentials>
INVOICETRUTH_OIDC_REDIRECT_URI=http://127.0.0.1:8000/api/v1/auth/oidc/callback
```

The angle-bracket value is an instruction, not a valid secret. Replace it locally. Keep the session secret separate from the OIDC client secret. The client secret belongs only to the backend; never put it in Vite variables, frontend code, a realm export, or a tracked file.

The callback in the user-provided sample was missing `/oidc`: `/api/v1/auth/callback` is not the route registered by this API. Also use a plain `http://` URL in `.env`; do not escape the colon.

## Docker scope (separate from localhost)

Docker's `localhost` points to the current container. A host-run backend can use the loopback issuer above; a backend container cannot. The existing Compose file does not define Keycloak or containerized API/web services, and no Docker OIDC flow has been validated. Do not copy the host `.env` unchanged into a container.

When containerized app services are added, configure a separate Docker-only identity-provider issuer that is reachable both by the browser during redirects and by the API for discovery/token exchange, with the issuer claim and discovery `issuer` exactly matching. Give Docker its own realm/client and credentials, supplied through Docker-specific ignored local config or a secret mechanism. Do not commit a realm export containing client secrets or bootstrap admin credentials. Validate the complete browser-to-callback flow before calling the Docker setup ready. The current repository does not yet provide this Docker application scope.

## Production

Production must use its own approved HTTPS identity provider, realm/tenant, client registration, redirect URI, and secret. Inject its secret through the production secret manager or deployment secret store. Never copy local Keycloak credentials, local `.env`, HTTP issuer URLs, or development users into staging or production. Production OIDC requires HTTPS and an approved MFA assurance policy in this repository. Local `.env`, Docker configuration, and production secret injection are three distinct scopes; they must not share credential values.

## Other free/self-hosted choices

- **Keycloak:** recommended for this local setup; open-source, self-hosted, includes user administration and OIDC.
- **Authentik:** another open-source, self-hosted identity provider with OIDC support; use its own isolated instance and credentials if selected.

Choose one local provider instance and use its discovery document as the source of truth for issuer/endpoints. These options do not establish a production provider decision.
