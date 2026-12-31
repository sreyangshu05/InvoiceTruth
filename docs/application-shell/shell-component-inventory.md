# Application Shell Component Inventory

**Assessment date:** 2026-12-03  
**Status:** **PARTIAL / NOT APPROVED AS A COMPLETE PRODUCT SHELL**

## Application and route foundations

| Component | Current file | State |
|---|---|---|
| Entry and providers | `apps/web/src/main.tsx` | Auth, organization, error-boundary and router providers wired; IdP remains unconfigured |
| Route tree | `apps/web/src/app/router.tsx` | Public home/login and tenant dashboard/not-found routes; route guard UX only |
| Auth context | `apps/web/src/contexts/AuthContext.tsx` | Session/user probe and server-backed logout; provider redirect available but IdP unconfigured |
| Organization context | `apps/web/src/contexts/OrganizationContext.tsx` | Loads active server memberships and uses CSRF-protected backend switching/session rotation |
| Error boundary | `apps/web/src/components/ErrorBoundary.tsx` | Present |

## Shell and navigation

| Component | Current file | State |
|---|---|---|
| Workspace shell | `apps/web/src/components/shell/AppShell.tsx` | Header/sidebar/main; session and membership-context guard; mobile menu control |
| Sidebar navigation | `apps/web/src/components/navigation/SidebarNavigation.tsx` | Navigation groups, active-path styling and collapse state; client role mapping only |
| Organization switcher | `apps/web/src/components/organization/OrganizationSwitcher.tsx` | Displays membership list and calls server switch endpoint; API validates and rotates session |
| User profile menu | `apps/web/src/components/auth/UserProfileMenu.tsx` | Profile UI with server-side logout/revocation |
| Layouts | `apps/web/src/components/layout/index.tsx` | PageFrame, breadcrumbs, page header/actions |
| Icons | `apps/web/src/components/icons/index.tsx` | Inline SVG icon exports; no external icon system |

## Dashboard and data components

| Component | Current file | State |
|---|---|---|
| Dashboard page | `apps/web/src/pages/dashboard/DashboardPage.tsx` | Attempts organization request; data route unavailable under current backend; must not be treated as live dashboard |
| KPI card/grid | `apps/web/src/components/dashboard/KPICard.tsx` | Presentational, no approved dashboard data; responsive grid |
| Charts | `apps/web/src/components/dashboard/Charts.tsx` | Explicit unavailable states; no chart data or historical claims |
| Activity | `apps/web/src/components/dashboard/ActivityFeed.tsx` | Explicit unavailable state |
| Action center | `apps/web/src/components/dashboard/ActionCenter.tsx` | Explicit unavailable state; no fake tasks or upload link |
| Search | `apps/web/src/components/dashboard/GlobalSearch.tsx` | Disabled unavailable control |
| Notifications | `apps/web/src/components/dashboard/NotificationCenter.tsx` | Empty/unavailable display only |

## Shared records and feedback

| Component | Current file | State |
|---|---|---|
| Data table / financial cell | `apps/web/src/components/table/` | Presentational table and status/currency cells |
| Filters / pagination | `apps/web/src/components/table/Filtering.tsx`, `Pagination.tsx` | Presentational callbacks only; no server query integration |
| Feedback states | `apps/web/src/components/feedback/index.tsx`, `LoadingState.tsx` | Loading/empty/error/success primitives exist; integration coverage partial |
| Money helper | `apps/web/src/lib/money.ts` | Exact decimal validation/formatting utility |
| Permission helper | `apps/web/src/lib/permissions.ts` | UX-only role map; no authoritative permission service connection |

## Verification limits

Presence in this inventory does not prove authenticated, tenant-isolated operation. P04 APIs intentionally fail closed, no organization switch/logout endpoint exists, and dashboard APIs are proposals only. Tests validate selected components and provider behavior; they do not establish full end-to-end shell, accessibility conformance, or tenant isolation.
