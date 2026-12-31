# DocumentHub Test Report

**Status:** PASS WITH INFRASTRUCTURE SKIPS

- Backend full suite: `183 passed, 19 skipped`; 18 DB-backed document model tests and one PostgreSQL job test skip because no database is available.
- Frontend: `npm.cmd run test` — 3 files, 19 tests passed, including DocumentHub page tests.
- Typecheck, Ruff, frontend lint, formatting, and production build pass; frontend lint has 3 Fast Refresh warnings.
- Alembic renders offline through revision `0009_document_security_audit`.

Live PostgreSQL/MinIO tests, scanner integration, browser end-to-end tests, and hosted CI remain unverified. See [validation results](./phase-06-validation-results.md).
