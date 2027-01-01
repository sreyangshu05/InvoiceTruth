# Neon + Render + Vercel (free demo setup)

This setup keeps the frontend on Vercel, runs the API on a Render Free Web
Service, and uses Neon for PostgreSQL and private document objects. It is for a
small demo with synthetic data. Neon Free currently has hard limits: 1 GB of
Postgres per project, 5 GB of Object Storage, and 5 GB/month of public network
transfer shared by database and object requests. At the storage limit, writes
that grow the database fail; at the transfer limit, Neon suspends project
compute until the allowance resets.

## 1. Create the Neon project

1. Create a Neon Free project in **AWS Asia Pacific (Singapore)**. Neon Object
   Storage is currently available there; use the same project for the database
   and file bucket.
2. Create a private Object Storage bucket, for example `invoicetruth-files`.
3. Create a storage credential with both `storage:read` and `storage:write`
   scopes. Keep the credential values private.
4. Copy the PostgreSQL connection string and S3-compatible storage endpoint,
   bucket, region, access key, and secret key into Render environment variables
   using the mapping below. Use the standard PostgreSQL URL Neon displays; the
   app converts its scheme for psycopg. Neon currently displays
   `ap-southeast-1` as the storage region. Never commit credentials.

## 2. Configure Render

The repository's `render.yaml` Blueprint defines the API **Web Service** using
`infrastructure/docker/api.Dockerfile`. Deploy Keycloak as a separate Blueprint
using the custom path `render-keycloak.yaml`; this avoids creating a duplicate
API service. It builds Keycloak from
`infrastructure/docker/keycloak.Dockerfile`. Both use Free instances. Keycloak
uses the existing Neon PostgreSQL `public` schema; the API database URL
remains separate. Keycloak does not create a custom schema automatically, so
the Blueprint targets `public`, which already exists on Neon. Render Free has
512 MB RAM per service, sleeps after
inactivity, and can restart. Keycloak may exceed the Free memory limit, so this
is a best-effort demo setup. Render has no free Background Worker service; the
document worker must be run from a machine you control.

The Keycloak Dockerfile sets `KC_CACHE=local` because this free demo runs a
single Keycloak instance. This disables unused distributed cluster ports; do
not scale this service to multiple instances with that setting.

Set these variables in the Render dashboard:

| Render variable | Value |
|---|---|
| `INVOICETRUTH_ENVIRONMENT` | `staging` for the synthetic-data demo; do not call this production-ready |
| `INVOICETRUTH_DATABASE_URL` | Neon URL as displayed, including `sslmode=require` |
| `INVOICETRUTH_OBJECT_STORAGE_BACKEND` | `s3` |
| `INVOICETRUTH_OBJECT_STORAGE_ENDPOINT` | Neon branch's S3 endpoint URL |
| `INVOICETRUTH_OBJECT_STORAGE_BUCKET` | Exact private Neon bucket name |
| `INVOICETRUTH_OBJECT_STORAGE_REGION` | `ap-southeast-1` for Singapore |
| `INVOICETRUTH_OBJECT_STORAGE_ACCESS_KEY` | Neon storage credential access key ID |
| `INVOICETRUTH_OBJECT_STORAGE_SECRET_KEY` | Neon storage credential secret key |
| `INVOICETRUTH_OBJECT_STORAGE_USE_SSL` | `true` |
| `INVOICETRUTH_API_PUBLIC_BASE_URL` | Automatically mapped to Render's `RENDER_EXTERNAL_URL` in the Blueprint |
| `INVOICETRUTH_WEB_ORIGIN` | Vercel site HTTPS origin, with no path |
| `INVOICETRUTH_SESSION_SECRET` | Unique random value, at least 32 characters |
| `INVOICETRUTH_EMAIL_PROVIDER` | `resend_api` for a one-inbox demo |
| `INVOICETRUTH_EMAIL_API_KEY` | Resend API key with sending access |
| `INVOICETRUTH_EMAIL_FROM_ADDRESS` | `onboarding@resend.dev` for test delivery to the Resend account email |
| `INVOICETRUTH_SECURITY_ALERT_EMAIL_TO` | Use the same email address as the Resend account for the demo |

Create a separate Render Blueprint: choose **New → Blueprint**, connect this
repository and the `master` branch, and set **Blueprint Path** to
`render-keycloak.yaml`. Deploy it; it creates `invoicetruth-keycloak-managed`
from the repo Dockerfile. Its Render URL is wired automatically to
`KC_HOSTNAME`. Enter the three requested database values during Blueprint
setup:

| Keycloak variable | Value |
|---|---|
| `KC_DB_SCHEMA` | `public` (already exists in Neon) |
| `KC_DB_URL` | `jdbc:postgresql://<direct-Neon-host>/<database>?sslmode=verify-full` |
| `KC_DB_USERNAME` | Neon database role with permission to create tables in `public` |
| `KC_DB_PASSWORD` | That role's password |

Use Neon's direct (non-pooler) hostname. The Blueprint sets `KC_DB_SCHEMA` to
`public`, which exists already; this avoids Keycloak's startup failure when a
configured custom schema has not been created. Do not include `channel_binding` in
the JDBC URL; Neon documents that JDBC uses a different parameter name and
recommends `sslmode=verify-full` when a driver rejects the libpq-style
`channel_binding` parameter. The Blueprint generates a Keycloak bootstrap admin
password in Render; retrieve it only from the Keycloak service's Render
environment settings. After the first successful start, open
`https://invoicetruth-keycloak-managed.onrender.com/realms/master/.well-known/openid-configuration`
to verify discovery.

In the hosted Keycloak Admin Console, create the `invoicetruth` realm and a
confidential `invoicetruth` client with Standard Flow enabled. Add
`https://invoicetruth-api.onrender.com/api/v1/auth/oidc/callback` under Valid
Redirect URIs. Put that hosted realm's issuer, client ID, and client secret in
the API service's `INVOICETRUTH_OIDC_*` variables. Do not use the local
`127.0.0.1` issuer for Render.

The S3 adapter is configured for path-style requests, which Neon requires. The
API image now binds to Render's `PORT` value and defaults to 8000 locally.

Run database migrations against Neon before the API uses the schema. Do this
from a trusted local checkout with the Neon URL in the ignored local `.env` or
the current shell environment; do not put it in a migration command committed
to the repo. Do not run the sample data seed against a real user database.
The Render service will restart after environment changes; check `/healthz`
and Render logs after the first deploy.

## 3. Configure Vercel

Import the same GitHub repository into Vercel and select the `master` production
branch. Configure the project with:

- Root directory: `apps/web`
- Framework preset: `Vite`
- Build command: `npm run build`
- Output directory: `dist`
- Node.js version: `24.x` (the app requires Node.js 22.22 or newer and the
  repository's `.nvmrc` selects Node.js 24)
- Production API requests use Vercel's same-origin `/api/*` rewrite to
  `https://invoicetruth-api.onrender.com`; no `VITE_API_BASE_URL` variable is
  needed in Vercel. This keeps the OIDC callback and session cookies on the
  Vercel origin.

Remove any existing `VITE_API_BASE_URL` variable from the Vercel project. The
production build deliberately sends API calls through the same-origin rewrite.
The `vercel.json` in `apps/web` sends browser routes back to `index.html`, so
direct visits and page refreshes on routes such as `/login` work.

After Vercel's first deployment, use its production HTTPS origin, currently
`https://invoice-truth.vercel.app` (no path and no trailing slash). In Render,
set `INVOICETRUTH_WEB_ORIGIN` to that exact origin and set
`INVOICETRUTH_OIDC_REDIRECT_URI` to
`https://invoice-truth.vercel.app/api/v1/auth/oidc/callback`. Save the
environment change so the API restarts. In the Keycloak `invoicetruth` realm,
add that exact callback under the `invoicetruth` client's Valid redirect URIs.
If you later add a custom Vercel domain, update both Render variables and the
Keycloak redirect URI to match it.

Open the Vercel production URL, then refresh a nested route such as `/login`.
Check `/healthz` on the Render API separately if the frontend reports a network
or CORS error. Render Free may sleep while idle, so the first API request can
take time to wake it.

## 4. Demo scope and production requirements

The deployment blueprint runs in `staging` mode and is only for a synthetic
data demo. Production configuration requires tenant OIDC, a separate
platform-admin OIDC client, MFA settings, and security alert delivery. Render
Free blocks outbound SMTP on ports 25, 465, and 587; the configured Resend API
integration sends over HTTPS. Resend's shared `onboarding@resend.dev` sender
only delivers to the Resend account email, so this is for one-inbox testing. To
send account verification to other users, configure and verify a domain you
control and use a sender on that domain. Render Free also has no background
worker service, so run `python -m invoicetruth.workers.document` on a trusted
machine for queued jobs. Do not upload real financial documents or claim
production readiness with this free setup.

Keep the IntegrationHub provider flags off and use synthetic documents only.
Neon Free is quota-limited and this deployment has no production backup or
availability guarantee.
