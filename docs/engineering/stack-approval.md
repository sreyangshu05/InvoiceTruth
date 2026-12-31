# Engineering stack authorization

**Date:** 2026-12-02  
**Scope:** Phase 03 development foundation only  
**Status:** Authorized for local engineering implementation

**Updated by owner directive (2026-12-31):** Current setup is strictly
local/self-hosted and free/open-source. Earlier cloud/vendor plans below do not
apply to the current implementation. See [the owner decision record](./owner-decisions-2026-12-29.md#5-owner-directive--strict-free-and-open-source-local-baseline-2026-12-31).

## Decision

The product owner authorized implementation of the Phase 01 candidate stack for the InvoiceTruth development foundation. This is an engineering authorization for scaffolding, local services, tests and CI. It does not close P00-018 production vendor, geography, residency, OCR-provider or customer-validation gates.

## Authorized foundation stack

| Layer | Choice | Pin |
|---|---|---|
| Web runtime | Node.js 24.6.x | `.nvmrc` |
| Web framework | React 19 + TypeScript 5.9 + Vite 7 + Tailwind CSS 4 + React Router 7 | `apps/web/package.json` and `package-lock.json` |
| API / worker runtime | Python 3.14.x | `.python-version` |
| API framework | FastAPI + Pydantic + Uvicorn | `backend/pyproject.toml` |
| Persistence | PostgreSQL 18 + SQLAlchemy 2 + Alembic | `compose.yaml`, `backend/alembic` |
| Local queue | PostgreSQL `SKIP LOCKED` jobs + outbox | `invoicetruth.jobs` |
| Local object storage | Filesystem | `.env.example`, `backend/src/invoicetruth/storage/adapter.py` |
| Auth pattern | Local opaque server sessions; optional self-hosted OIDC | Provider not required |
| Package managers | npm (web), pip/setuptools (Python) | lockfiles required |
| CI | GitHub Actions | `.github/workflows/ci.yml` |

**Local database image pin:** `compose.yaml` uses `postgres:18.7-alpine3.23`. No object-storage image is needed; uploads use local filesystem storage.

## Explicitly not authorized by this record

- Production cloud region, managed PostgreSQL, managed queue, managed object storage or OIDC vendor.
- OCR, VLM or document-intelligence provider.
- Business modules (DocumentHub, TruthOCR, reconciliation, payments).
- Application-managed password authentication as a fallback.

## Related documents

- [Technology stack](./technology-stack.md)
- [Runtime versions](./runtime-versions.md)
- [Phase 03 completion report](./phase-03-completion-report.md)
