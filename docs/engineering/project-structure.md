# Project Structure

**Updated:** 2026-12-02  
**Status:** Phase 03 foundation layout

```text
InvoiceTruth/
├── .github/workflows/ci.yml
├── apps/web/                 Frontend (React + Vite)
├── backend/                  FastAPI API, workers, Alembic
│   ├── alembic/
│   ├── src/invoicetruth/
│   └── tests/
├── contracts/                Job envelope and shared TypeScript types
├── docs/                     Phase 00–03 documentation
├── infrastructure/
│   ├── docker/
│   └── postgres/init.sql
├── scripts/                  Database and quality utilities
├── tests/                    Cross-package contract and integration tests
├── compose.yaml
├── .env.example
├── .nvmrc
├── .python-version
└── README.md
```

## Module boundaries

| Path | Owns | Does not own |
|---|---|---|
| `apps/web` | Browser shell, routing, design tokens, public pages | Authorization, financial truth, document storage |
| `backend/src/invoicetruth/api` | HTTP, health, jobs demo, auth session probe | OCR, reconciliation, tenant product APIs |
| `backend/src/invoicetruth/jobs` | Queue, outbox/inbox, demonstration worker | Business job handlers |
| `backend/src/invoicetruth/auth` | Session cookie conventions and fail-closed checks | OIDC callback, password storage |
| `contracts/` | Shared envelope and money/problem types | Runtime validation of tenant data |
| `infrastructure/` | Local PostgreSQL initialization and optional container definitions | Hosted infrastructure |

Shared Python types live in `invoicetruth.core` and `invoicetruth.jobs.contracts`. Frontend money helpers in `apps/web/src/lib/money.ts` must stay aligned with `invoicetruth.core.money`.
