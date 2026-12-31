# InvoiceTruth Application Shell Architecture

**Prompt:** P05-001 — Complete Application Shell Architecture & Frontend Integration Assessment  
**Phase:** 05 — Core Application Shell, Navigation & Dashboard Foundation  
**Status:** Candidate architecture inventory; Phase 02 visual direction approved per user instruction; Phase 03/04 runtime/identity gates remain unresolved  
**Date:** 2026-12-02  
**Approval evidence:** User confirmed Phase 02 approval for the visual/interaction direction on 2026-12-02. This architecture inventory is not a separate architecture approval; Phase 03/04 gates remain unresolved.

## 1. Purpose and Scope

This document establishes the technical and UX architecture of the InvoiceTruth authenticated application shell. The shell provides a consistent, reusable frame across all business modules (DocumentHub, TruthOCR, EntityLink, PurchaseVerify, DeliveryProof, PayMatch, DiscrepancyIQ, WorkflowFlow, EvidenceVault, BusinessPulse, IntegrationHub, AdminControl).

The shell keeps organization context, destination navigation, search, notifications and account utilities consistent without changing feature ownership or authorization. It is the authenticated customer workspace frame; public identity/authentication screens are not tenant workspace pages.

## 2. Existing Infrastructure Assessment

### Frontend stack (repository configuration; Phase 03 gate remains blocked)

| Layer | Choice | Version |
|---|---|---|
| Framework | React | 19.2.1 |
| Language | TypeScript | 5.9.3 |
| Build tool | Vite | 7.3.8 |
| Styling | Tailwind CSS | 4.1.17 |
| Routing | React Router | 7.18.7 |
| Testing | Vitest + Testing Library | 4.1.12 / 16.3.0 |
| Linting | ESLint | 9.39.1 |
| Formatting | Prettier | 3.6.2 |

### Existing frontend source

| File | Purpose | Status |
|---|---|---|
| `src/main.tsx` | React entry point, ErrorBoundary + RouterProvider | Implemented |
| `src/app/router.tsx` | React Router public and tenant route tree | Implemented; tenant layout is gated by frontend session/context only |
| `src/components/shell/AppShell.tsx` | Header, sidebar, main workspace frame | Partial; cannot operate against current identity backend |
| `src/components/ErrorBoundary.tsx` | React error boundary | Implemented |
| `src/components/LoadingState.tsx` | Simple loading indicator | Implemented |
| `src/routes/HomePage.tsx` | Foundation home page | Implemented |
| `src/routes/LoginPage.tsx` | Login placeholder | Implemented |
| `src/routes/NotFoundPage.tsx` | 404 page | Implemented |
| `src/auth/index.ts` | User types, session/current-user/sign-out API helpers | Implemented (P04-002) |
| `src/lib/env.ts` | API base URL from VITE env | Implemented |
| `src/lib/money.ts` | Decimal string validation | Implemented |
| `src/styles/global.css` | Tailwind import, base styles | Implemented |
| `src/styles/tokens.css` | Design tokens (colors, spacing, radius, header height) | Implemented |

### Backend API shapes currently integrated (Phase 04 remains blocked)

| Route | Method | Purpose | Auth required |
|---|---|---|---|
| `/api/v1/auth/session` | GET | Session probe | Anonymous returns `authenticated:false`; valid opaque session returns resolved user and active organization |
| `/api/v1/users` | POST | Registration | Deliberately disabled (503) |
| `/api/v1/users/me` | GET | Current user profile | Requires valid server session; mutation remains unavailable |
| `/api/v1/organizations/users/me/memberships` | GET | Current user's active memberships and org summaries | Requires valid server session |
| `/api/v1/organizations/{id}` | GET | Tenant-scoped organization read | Requires active session tenant and `organization.read` grant |
| `/api/v1/auth/organizations/switch` | POST | Change active organization context | Requires CSRF and current active membership; rotates session credentials |
| `/api/v1/auth/logout` | POST | Revoke current session | Requires CSRF |
| `/api/v1/organizations/{id}/dashboard/summary` | GET | Dashboard availability contract | Requires active tenant and `organization.read`; current metrics unavailable/null |

### Missing dependencies (documented blockers)

| Dependency | Status | Impact |
|---|---|---|
| OIDC identity provider | Not selected/configured | OIDC login returns safe 503 until issuer/client credentials are configured |
| Organization context state management | Partial integration | Membership list and server-side switch exist; live IdP/PostgreSQL validation remains |
| Permission utilities | Client-side helper exists | UX-only role mapping, not an authoritative server permission feed |
| Dashboard data API | Partial | Summary returns unavailable/null; no business metric sources exist yet |
| Global search API | Not implemented | No search routes exist yet |
| Notification API | Not implemented | No notification routes exist yet |

## 3. Application Shell Structure

### Shell anatomy (desktop, per Phase 02 design doc)

```
┌─────────────────────────────────────────────────────────────────────┐
│ Brand | Org context | Global search | Quick action | Bell │
│                                             Help | Profile          │
├───────────────┬─────────────────────────────────────────────────────┤
│ Main sidebar  │ Breadcrumbs (when useful)                           │
│               │ Page title                           Page actions    │
│ Overview      │                                                     │
│ Documents     │ Module content                                      │
│ Purchasing    │                                                     │
│ Deliveries    │                                                     │
│ Payments      │                                                     │
│ Reconciliation│                                                     │
│ Exceptions    │                                                     │
│ Tasks         │                                                     │
│ Reports & Audit                                                     │
│ Settings*     │                                                     │
└───────────────┴─────────────────────────────────────────────────────┘
```

### Layout hierarchy

```
App (RouterProvider)
  └── ErrorBoundary
        └── AuthProvider (session + user + organization context)
              └── AppShell (header + sidebar + main)
                    ├── PublicLayout (/login) — no org context, no sidebar
                    ├── AuthenticatedLayout (/t/:orgSlug/*)
                    │     ├── SidebarNavigation
                    │     ├── GlobalHeader (org switcher, search, notifications, profile)
                    │     ├── PageFrame (breadcrumbs, title, actions)
                    │     └── Outlet (page content)
                    └── NotFoundLayout (*)
```

### Route architecture

| Route pattern | Layout | Auth required | Organization context |
|---|---|---|---|
| `/login` | PublicLayout | No | No |
| `/` (index) | Redirect to dashboard or login | No | No |
| `/t/:orgSlug/dashboard` | AuthenticatedLayout | Yes | Yes |
| `/t/:orgSlug/documents*` | AuthenticatedLayout | Yes | Yes |
| `/t/:orgSlug/purchasing*` | AuthenticatedLayout | Yes | Yes |
| `/t/:orgSlug/deliveries*` | AuthenticatedLayout | Yes | Yes |
| `/t/:orgSlug/payments*` | AuthenticatedLayout | Yes | Yes |
| `/t/:orgSlug/reconciliation*` | AuthenticatedLayout | Yes | Yes |
| `/t/:orgSlug/exceptions*` | AuthenticatedLayout | Yes | Yes |
| `/t/:orgSlug/workflow-tasks*` | AuthenticatedLayout | Yes | Yes |
| `/t/:orgSlug/reports*` | AuthenticatedLayout | Yes | Yes |
| `/t/:orgSlug/settings*` | AuthenticatedLayout | Yes | Yes |
| `*` | NotFoundLayout | No | No |

### Identity integration

- Session state comes from the backend `/api/v1/auth/session` (HttpOnly cookie, no client token storage).
- User profile comes from `/api/v1/users/me`.
- Organization memberships come from `/api/v1/organizations/users/me/memberships`.
- Organization switcher validates membership server-side; frontend selection is a request only.
- No tokens are stored in browser storage, localStorage or sessionStorage.
- Session expiration and revocation are handled by the backend; frontend shows a neutral session-ended state.

### Organization context — current behavior and remaining work

- Tenant context is established server-side and validated on every protected API call.
- The frontend tracks the active organization slug in React context.
- Switching organizations clears tenant-scoped client data (caches, selections, search results, open overlays) before rendering the new context.
- Single-organization users see a non-interactive context label, not a dead switch control.

### Permission integration — delivered for navigation

- Frontend permission checks are usability aids only; every backend operation independently enforces authentication, membership and authorization.
- Navigation visibility is derived from server-resolved capabilities, not hard-coded roles.
- Hidden navigation is never the security boundary.
- Access-denied handling shows a safe forbidden/not-found result without confirming protected record existence.
- `GET /api/v1/organizations/{organization_id}/capabilities` resolves the active user's effective grants server-side and returns a concealed unavailable response for a different tenant selector. SQLite tests cover both cases; live PostgreSQL validation remains.

### Dashboard architecture — target behavior, not yet delivered

- The dashboard is the Overview module at `/t/:orgSlug/dashboard`.
- It consumes organization-scoped API data only; no cross-tenant data is ever requested or displayed.
- Dashboard widgets fail in isolation; one widget error does not suppress other sections.
- Missing, stale or partial data is labeled, not rendered as zero.

## 4. Shared Component Boundaries

| Component | Proposed boundary | Purpose | Shared? |
|---|---|---|---|
| AppShell | `src/components/shell/AppShell.tsx` | Header + sidebar + main frame | Yes |
| SidebarNavigation | `src/components/navigation/SidebarNavigation.tsx` | Primary destination navigation | Yes |
| GlobalHeader | `src/components/shell/GlobalHeader.tsx` | Org switcher, search, notifications, profile | Yes |
| OrganizationSwitcher | `src/components/organization/OrganizationSwitcher.tsx` | Active org display + selector | Yes |
| UserProfileMenu | `src/components/auth/UserProfileMenu.tsx` | Account actions + sign out | Yes |
| Breadcrumb | `src/components/layout/Breadcrumb.tsx` | Page context trail | Yes |
| PageHeader | `src/components/layout/PageHeader.tsx` | H1, description, actions | Yes |
| KPICard | `src/components/dashboard/KPICard.tsx` | Metric display card | Yes |
| DataTable | `src/components/table/DataTable.tsx` | Reusable financial records table | Yes |
| LoadingState | `src/components/feedback/LoadingState.tsx` | Loading indicator | Yes (existing) |
| ErrorBoundary | `src/components/ErrorBoundary.tsx` | React error boundary | Yes (existing) |

## 5. Public versus Authenticated Layouts

### PublicLayout
- Used for `/login` and other unauthenticated routes.
- No organization context, no sidebar, no header utilities.
- Centered card frame; brand only.

### AuthenticatedLayout
- Used for all `/t/:orgSlug/*` routes.
- Full shell: header, sidebar, main content.
- Requires active organization context.
- Shows organization-specific navigation, search, notifications, profile.

## 6. Remaining Dependencies and Gaps

1. **Identity/provider/session APIs** — Generic OIDC and DB-backed session/revocation flows are implemented; provider configuration and live protocol verification are absent.
2. **Organization APIs and switch operation** — Membership list and server-side switching/session rotation are implemented and SQLite-tested; creation/admin APIs and PostgreSQL validation are absent.
3. **Permission feed** — Implemented for navigation through a server-resolved capability endpoint; live PostgreSQL/browser validation remains.
4. **Dashboard data** — A tenant-protected summary route returns explicit unavailable/null metrics; business data models and KPI/activity sources do not exist.
5. **Search/notification APIs** — Workspace search and notification APIs are implemented for the record and event sources listed in the [Phase 05 completion report](./phase-05-completion-report.md). Email delivery uses a separate worker/provider channel.
6. **Accessibility and responsive evidence** — Source includes semantic markup and responsive classes, but automated/manual accessibility validation has not been completed.
7. **Upstream approvals** — Phase 02 design-system approval is recorded per user instruction; Phase 03 foundation and Phase 04 security decisions remain unresolved. This inventory is not an architecture approval.

## 7. Approval Conditions

This document is a candidate architecture inventory, not a separate architecture approval. Phase 02 visual/interaction approval is recorded above. It does not:
- Select an OIDC identity provider or approve a session vendor.
- Approve production deployment or managed services.
- Claim security certification or compliance.
- Implement complete business modules (DocumentHub, TruthOCR, etc.); those belong to later phases and remain gated by identity/tenant isolation readiness.

## 8. Related Documents

- [Application Shell (Phase 02 design)](../design/application-shell.md)
- [Global Navigation (Phase 02 design)](../design/global-navigation.md)
- [Business Dashboard (Phase 02 design)](../design/business-dashboard.md)
- [Navigation Hierarchy (Phase 02 design)](../design/navigation-hierarchy.md)
- [Authentication Screens (Phase 02 design)](../design/authentication-screens.md)
- [Identity Architecture (P04-001)](../identity/identity-architecture.md)
- [Authentication Strategy (P04-001)](../identity/authentication-strategy.md)
