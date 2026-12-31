# DocumentHub Regression Report

**Status:** Local checks pass; infrastructure regressions unverified

The backend suite passed 183 tests with 19 database-dependent skips. Frontend tests passed 19 tests. Typecheck, production build, formatting, Ruff, and frontend lint completed successfully (three Fast Refresh warnings remain). The prior upload MIME/extension mismatch failure was fixed and the full backend suite rerun successfully.

No live Docker Compose, PostgreSQL, MinIO, scanner, hosted CI, or browser end-to-end regression run was possible. See [validation results](./phase-06-validation-results.md) for commands and limits.
