# Troubleshooting

**Updated:** 2026-12-02

## Docker engine unavailable

```
failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine
```

Start Docker Desktop and wait until `docker info` prints a server version. Then:

```powershell
docker compose up -d postgres
```

Without Docker Engine, install and start PostgreSQL natively or use another
local PostgreSQL instance; `/readyz` reports the database down until it is up.

## API will not start

Confirm environment variables from `.env.example` are present in the process. `INVOICETRUTH_SESSION_SECRET` must be at least 32 characters. Production environment values must not use `invoicetruth_dev_only` or `http://`.

## Frontend will not start

Use Node 24.6.x. In PowerShell install with `npm.cmd --prefix apps/web ci` so the lockfile is used. Port 5173 must be free (`strictPort` is enabled).

## Tests skip the job round trip

`test_foundation_ping_job_round_trip` skips when PostgreSQL is unreachable. Start Compose, run migrations against `invoicetruth_test` if needed, then re-run pytest.

## Quality commands

Frontend Prettier failures: `npm.cmd --prefix apps/web run format`.  
Backend Ruff failures: `backend\.venv\Scripts\python -m ruff check --fix backend/src backend/tests` and `ruff format`.
