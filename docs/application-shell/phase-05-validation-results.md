# Phase 05 Validation Results

**Assessment date:** 2026-12-29
**Environment:** Windows PowerShell; Node v24.6.0; local PostgreSQL; local Python virtual environment
**Result:** **STATIC CHECKS PASS; BROWSER AND PRODUCTION VALIDATION REMAIN OPEN**

## Checks run

| Check | Result | Evidence / limitation |
|---|---|---|
| Frontend typecheck | **PASS** | Current edited frontend files typecheck successfully |
| Frontend tests | **NOT RUN IN THIS FOLLOW-UP** | Earlier report recorded 32 passing tests before the search, activity, and notification worker changes in this follow-up |
| Prettier | **PASS** | Changed frontend files are formatted |
| Production build | **PASS WITH WARNING** | Current build succeeded; JavaScript bundle is 987.41 kB minified, over Vite's 500 kB advisory threshold |
| ESLint | **PASS WITH WARNING** | Current lint has 0 errors and one Fast Refresh warning in `src/components/layout/index.tsx` |
| Backend Ruff | **PASS** | Changed backend source files pass Ruff |
| Python compilation | **PASS** | Changed backend modules compile with `py_compile` |
| Backend tests | **NOT RUN IN THIS FOLLOW-UP** | Earlier report recorded 33 selected API tests before the current backend changes |
| Local identity/app endpoints | **PARTIAL** | Keycloak discovery on `127.0.0.1:8081` returned HTTP 200; frontend `127.0.0.1:5173` and API `127.0.0.1:8000` were unreachable, so the browser login/session/logout flow could not run |
| Dashboard preference migration | **PASS LOCALLY** | Migration `0053_dashboard_preferences` applied; local PostgreSQL reports revision `0053`, RLS enabled/forced, and the tenant policy present |

## Implemented in this update

- Mounted the notification preferences and notification APIs; wired the shell bell and dashboard action center to tenant-scoped in-app notifications. List responses use the API's array contract, mutations send CSRF, and the bell clears old-organization results by scoping its stored snapshot.
- Added a centralized breadcrumb resolver and semantic breadcrumb list markup; route tests check tenant routes have labels.
- Added dashboard preference GET/PUT persistence per user and organization, a local browser fallback, migration `0053`, and RLS policy.
- Added source-backed reconciliation and outstanding-work charts, daily payment trend data, and actionable links to assigned workflow tasks.
- Added tenant/capability-scoped workspace search for documents, business entities, purchase orders/invoices, payment obligations, payment records, and the current user's assigned tasks. Search links load the exact selected resource where needed.
- Added dashboard identity and workflow audit events, guarded by `audit.read`, alongside DocumentHub activity.
- Added workflow task assignment notifications to the in-app feed and an outbox-driven email worker path. Development SMTP is allowed only in development; production requires a configured delivery provider.
- Updated dashboard labels to describe the actual metrics rather than implying a completion percentage.

## Limits

- Selected backend checks are not a full backend suite and do not prove tenant isolation on production PostgreSQL roles.
- The live browser flow against a configured OIDC provider is not recorded here. The local database migration is not evidence it was applied in a deployment.
- Manual screen-reader, viewport/device, and complete WCAG review remain open.
- Search covers the listed record types, not every module's records or notification text. Search result disclosure remains gated by the relevant capability and active organization.
- Dashboard activity includes successful DocumentHub, identity, and workflow audit events where the viewer has the relevant capability. The feed does not replace provider logs or expose raw audit payloads.
- Workflow task assignment creates in-app notifications and queues email delivery. Delivery requires the worker and SMTP/provider configuration; this follow-up did not send a real email.
- Vite reports the large-chunk advisory; it does not fail the production build.

See the [completion report](./phase-05-completion-report.md) and [known issues](../engineering/phase-05-known-issues.md) for the gate decision.
