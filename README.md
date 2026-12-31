# InvoiceTruth

Multi-tenant financial evidence and reconciliation SaaS. This repository currently contains the **Phase 03 development foundation**: documentation from Phases 00–02 plus a runnable web, API, worker, and local infrastructure scaffold.

Business modules (DocumentHub, TruthOCR, reconciliation, and related workflows) are not implemented yet.

## Approved foundation stack

| Layer | Choice |
|---|---|
| Web | React 19, TypeScript, Vite, Tailwind CSS, React Router |
| API / workers | Python 3.14, FastAPI, Pydantic, SQLAlchemy 2, Alembic |
| Database | Self-hosted PostgreSQL 18 |
| Local queue | PostgreSQL durable jobs + outbox (`SKIP LOCKED`) |
| Local object storage | Local filesystem (no cloud bucket or MinIO required) |
| Local auth | Opaque server sessions; OIDC is optional |

Exact pins live in `.nvmrc`, `.python-version`, `apps/web/package-lock.json`, `backend/pyproject.toml`, and `backend/requirements.lock`.

## Prerequisites

- Node.js 24.6.x (see `.nvmrc`)
- Python 3.14.x (see `.python-version`)
- PostgreSQL 18 (native install, or free/open-source Docker Engine with Compose)
- Git

Details: [Development prerequisites](docs/engineering/development-prerequisites.md) and [Getting started](docs/engineering/getting-started.md).

## Quick start

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$sessionSecret = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
$envText = Get-Content .env -Raw
$envText = $envText -replace '(?m)^INVOICETRUTH_SESSION_SECRET=.*$', "INVOICETRUTH_SESSION_SECRET=$sessionSecret"
Set-Content -Path .env -Value $envText -NoNewline -Encoding utf8
Remove-Variable sessionSecret, envText
docker compose up -d postgres
python -m venv backend/.venv
backend\.venv\Scripts\python -m pip install -r backend/requirements.lock
backend\.venv\Scripts\python -m pip install --no-deps --no-build-isolation -e backend
backend\.venv\Scripts\python scripts/db-migrate.py
backend\.venv\Scripts\python scripts/db-seed.py
npm.cmd --prefix apps/web ci
```

Run the API and web (separate terminals):

```powershell
backend\.venv\Scripts\python -m uvicorn invoicetruth.api.app:app --app-dir backend/src --host 127.0.0.1 --port 8000
npm.cmd --prefix apps/web run dev
```

Run the document worker:

```powershell
backend\.venv\Scripts\python -m invoicetruth.workers.document
```

- Web: http://127.0.0.1:5173
- API health: http://127.0.0.1:8000/healthz
- OpenAPI (development): http://127.0.0.1:8000/api/docs

## Local identity workflows

The account page can request a contact-email change. The API stores a hashed,
single-use verification token in `email_verification_challenges`; the token
expires after 30 minutes. In development, when SMTP is not configured, the
account page displays the local verification link directly. This keeps local
verification usable without a paid mail service. To send real mail, set
`INVOICETRUTH_EMAIL_SMTP_HOST`, `INVOICETRUTH_EMAIL_SMTP_PORT`,
`INVOICETRUTH_EMAIL_SMTP_USERNAME`, `INVOICETRUTH_EMAIL_SMTP_PASSWORD`, and
`INVOICETRUTH_EMAIL_FROM_ADDRESS` in `.env`.

Account recovery and MFA remain owned by the configured OIDC provider. Run
`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-local-keycloak.ps1`
to start local Keycloak, enable realm password reset and TOTP setup, and direct
recovery emails to the local mailbox at `http://127.0.0.1:8025`. The mailbox
stores messages only under `.local-data/mailbox`; it is a development tool and
is bound to loopback. The local Keycloak admin password is generated once and
stored under `.local-data/keycloak-admin.secret`. No hosted identity or email
account is needed for local development. SMTP stays unset, so verification
links are shown locally.

## Tests and quality

```powershell
npm.cmd --prefix apps/web test
npm.cmd --prefix apps/web run lint
npm.cmd --prefix apps/web run build
backend\.venv\Scripts\python -m pytest
backend\.venv\Scripts\python -m ruff check backend/src backend/tests
```

## Repository layout

```text
apps/web                 Frontend application
backend                  API, workers, migrations
contracts                Job envelope and OpenAPI artifacts
docs                     Phase 00–03 documentation
infrastructure           Docker and local Postgres init
scripts                  Database and quality utilities
tests                    Cross-package contract and integration tests
```

See [Project structure](docs/engineering/project-structure.md) and [Contributing](CONTRIBUTING.md).

For the Render API + Neon demo setup, see
[Render deployment](docs/deployment/neon-render-vercel.md). The Render Blueprint
is in `render.yaml`; it targets a synthetic-data staging deployment on Render
Free, not a production service.
