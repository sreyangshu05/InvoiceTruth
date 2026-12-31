# Frontend Integration Audit

**Assessment:** 2026-12-29
**Status:** **PHASE 05 IMPLEMENTED; PRODUCTION VALIDATION OPEN**
**Scope:** Current `apps/web` and API source. Earlier rows were updated from the 2026-12-06 baseline.

## Repository implementation

| Area | Current implementation | Integration result |
|---|---|---|
| Entry point | `src/main.tsx` wraps providers, error boundary and React Router | Present |
| Routing | `src/app/router.tsx` has public home/login, tenant dashboard and not-found routes | Public/protected layout split was corrected; tenant route guards session and organization membership context |
| Authentication | `AuthContext` probes session and current-user API; OIDC redirect available | Generic OIDC flow exists; sign-in safely unavailable until provider is configured. |
| Sign out | `auth.signOut()` | Calls CSRF-protected logout; client clears auth only after server revocation succeeds. |
| Organization context | Auth-gated membership list includes verified organization details | Session-selected organization is used; active membership and organization status are checked by backend. |
| Organization switching | Organization selector calls backend switch endpoint | CSRF and active membership checked; session/CSRF digests rotate. SQLite API tests pass; live DB/provider tests remain. |
| Permissions | `GET /api/v1/organizations/{organization_id}/capabilities`; AppShell loads the active organization's effective grant list | Server resolves grants and conceals a different active-tenant selector; frontend uses the list for navigation only. Every API operation still performs its own authorization. |
| Dashboard | Page requests tenant-scoped summary API; presentational components have unavailable states | Summary API returns unavailable/null until approved business data sources exist; no metrics are fabricated. |
| Search / notification | Header search queries tenant/capability-scoped document, entity, purchase order/invoice, obligation, payment, and assigned-task records; the bell and notification center use the notification APIs | Workflow task assignments create in-app notifications and queue email jobs. Provider delivery and live browser validation remain runtime checks. |
| Shared UI | layout, feedback, navigation, charts, tables, money formatting and icons | Present in part; component coverage/accessibility evidence is incomplete. |
| Design system | `styles/tokens.css`, Tailwind CSS | Phase 02 visual direction approved per user's 2026-12-02 instruction; shell uses its tokens. Rendered visual/accessibility QA remains incomplete. |

## Backend contracts and actual state

Phase 04 provides generic OIDC and DB-backed sessions, user/membership reads, organization switch/logout, onboarding, invitations, and tenant-checked APIs. Phase 05 adds route-protected shell, dashboard measures, search, notification preferences/actions, and audit-backed activity. Local provider discovery is reachable, but the frontend/API were not running during this assessment and a complete browser journey is not recorded. SQLite tests are not live PostgreSQL evidence.

## Integration risks / required work

1. Complete and approve Phase 03 foundation gate.
2. Select an identity provider and implement authenticated sessions, logout/revocation, and protected user/membership APIs under the Phase 04 security gate.
3. Validate server-side organization switching/session rotation and tenant cache clearing against PostgreSQL and the selected IdP.
4. Keep the server capability feed informational for navigation; preserve server-side authorization on every operation and validate the flow against PostgreSQL/browser sessions.
5. Define real dashboard data contracts from implemented tenant-scoped models before populating metrics; current summary endpoint explicitly returns unavailable/null.
6. Validate the notification worker with the configured local/deployment mail provider and add search domains only with an existing tenant-scoped API and capability policy.
7. Obtain design approvals and complete keyboard, screen-reader, viewport and automated accessibility validation.

## Assessment

Current static checks pass for the edited frontend/backend files; this follow-up did not run automated tests. The production bundle builds with the existing large-chunk warning. Local Keycloak discovery returned HTTP 200, while the frontend and API endpoints were unreachable, so live browser sign-in and session checks remain open. See the [Phase 05 completion report](./phase-05-completion-report.md) and [validation results](./phase-05-validation-results.md).
