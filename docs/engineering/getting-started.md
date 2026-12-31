# Getting Started

**Updated:** 2026-12-02  
**Status:** Local, self-hosted setup using open-source dependencies. No hosted vendor account is required.

## Prerequisites

- Node.js 24.6.x (see `.nvmrc`)
- Python 3.14.x (see `.python-version`)
- PostgreSQL 18, installed natively or through Docker Engine with Compose
- Git

Details: [Development prerequisites](./development-prerequisites.md).

## Install

From the repository root in PowerShell:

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
$env:INVOICETRUTH_ENVIRONMENT = "development"
Get-Content .env | ForEach-Object {
  if ($_ -match "^\s*#" -or $_ -notmatch "=") { return }
  $name, $value = $_.Split("=", 2)
  Set-Item -Path "Env:$name" -Value $value
}
backend\.venv\Scripts\python scripts/db-migrate.py
backend\.venv\Scripts\python scripts/db-seed.py
npm.cmd --prefix apps/web ci
```

Alembic and the API read `INVOICETRUTH_*` variables. Copying `.env.example` is required; never commit a filled `.env`.

## Run

API:

```powershell
backend\.venv\Scripts\python -m uvicorn invoicetruth.api.app:app --app-dir backend/src --host 127.0.0.1 --port 8000
```

Worker:

```powershell
backend\.venv\Scripts\python -m invoicetruth.workers.document
```

Web:

```powershell
npm.cmd --prefix apps/web run dev
```

- Web: http://127.0.0.1:5173
- API health: http://127.0.0.1:8000/healthz
- API readiness: http://127.0.0.1:8000/readyz
- OpenAPI (development): http://127.0.0.1:8000/api/docs

## Tests and quality

```powershell
npm.cmd --prefix apps/web run lint
npm.cmd --prefix apps/web run typecheck
npm.cmd --prefix apps/web run format:check
npm.cmd --prefix apps/web test
npm.cmd --prefix apps/web run build
backend\.venv\Scripts\python -m ruff check backend/src backend/tests
backend\.venv\Scripts\python -m ruff format --check backend/src backend/tests
backend\.venv\Scripts\python -m pytest backend/tests
backend\.venv\Scripts\python -m pip_audit -r backend/requirements.lock
```

`scripts/quality.ps1` runs the same frontend and backend gates.

The job round-trip test is skipped when PostgreSQL is not reachable. Start Compose, migrate, then re-run pytest.

## Common failures

| Symptom | Cause | Fix |
|---|---|---|
| `docker compose` cannot connect to the engine | Docker Desktop is not running | Start Docker Desktop, wait until the engine is healthy, retry Compose |
| `/readyz` returns `database: down` | Postgres is not running or migrations have not been applied | `docker compose up -d postgres` then `alembic upgrade head` |
| Configuration error on API start | Missing `INVOICETRUTH_*` variables | Copy `.env.example` and export the values into the process environment |
| `/api/v1/auth/session` reports `authenticated: false` | Expected without a session cookie | No provider is configured; `/api/v1/auth/oidc/login` returns a safe 503 until issuer/client settings are supplied |

See [Troubleshooting](./troubleshooting.md).
