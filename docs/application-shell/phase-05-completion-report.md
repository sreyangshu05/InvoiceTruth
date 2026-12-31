# Phase 05 Application Shell Completion Report

**Assessment date:** 2026-12-29
**Decision:** **IMPLEMENTATION COMPLETE FOR AVAILABLE MODULES; PRODUCTION GATE BLOCKED**

## Summary

The Phase 05 frontend and API gaps listed in the prior assessment are implemented for the modules and data sources present in this repository. The workspace header searches documents, business entities, purchase orders, purchase invoices, payment obligations, payment records, and the signed-in user's assigned workflow tasks. Search is capability and tenant scoped, and record links open or select the matching resource. Workflow task assignment now creates an in-app notification and queues email delivery through the notification worker. Dashboard activity includes DocumentHub, identity, and WorkflowFlow audit events according to the actor's capabilities.

Current static checks pass for TypeScript, ESLint (with one existing warning), Ruff, Python compilation, formatting, and the production build. The build emits a large JavaScript-chunk warning. Earlier frontend/backend tests passed before this follow-up, but were not rerun after its latest changes. The local database has migration `0053_dashboard_preferences`; this is not evidence of a deployed database migration. Live OIDC operation, production PostgreSQL role/RLS coverage, provider-backed notification delivery, and manual screen-reader/device validation remain open, so this report does not certify production readiness.

## Completion matrix

| Component | Current status | Evidence | Remaining limit |
|---|---|---|---|
| Shell / layout | **PASS IN LOCAL IMPLEMENTATION** | Protected workspace layout, active organization, server capability feed, navigation, header, and account menu are connected | Live IdP and deployed PostgreSQL/browser journey not recorded |
| Navigation and organization switch | **PASS IN CODE; RUNTIME CHECK OPEN** | Capability-filtered destinations and CSRF-protected organization switch are covered by route and API checks | Live provider/PostgreSQL operation remains unverified |
| Header | **PASS FOR IMPLEMENTED FEATURES** | Workspace search and notification bell are mounted in the shell; search covers documents, entities, purchase orders/invoices, payment obligations/records, and assigned tasks | Search does not index every module's records or notification text; email delivery is a separate channel and requires a running worker and configured provider |
| User menu / session / profile | **PASS IN CODE; PROVIDER CHECK OPEN** | Current-user read, server session, CSRF logout, organization switch, Account page, and verified email-change request are wired | Provider-backed browser session and the complete email delivery journey still need runtime validation |
| Breadcrumbs / page context | **PASS IN CODE** | Shared breadcrumb resolver supplies route labels; breadcrumbs use ordered-list and current-page semantics; route inventory test covers registered tenant paths | Manual screen-reader and route-by-route visual review remain |
| Route protection | **PASS FOR IMPLEMENTED CONTRACTS; RUNTIME CHECK OPEN** | Client waits for session and membership; APIs re-check session, active organization, capability, and resource tenant | Frontend route checks are not an authorization boundary; production browser/provider validation remains |
| Dashboard data and KPIs | **PASS FOR AVAILABLE SOURCES** | Document counts, payment obligations, invoice balances, payment totals, reconciliation counts, assigned/overdue tasks, and activity sources are tenant scoped and capability gated | Metrics for domains with no authoritative source remain unavailable; audit activity is shown only to members with `audit.read` |
| Charts and action center | **PASS FOR AVAILABLE SOURCES** | Accessible count bars show reconciliation and outstanding work; daily payment bars use a selected-period API; action center reads assigned tasks and in-app notifications | Activity is limited to implemented document, identity, and workflow audit sources; external identity providers may emit events outside this feed |
| Search and notifications | **PASS FOR IMPLEMENTED RECORDS** | `GET /api/v1/search` searches documents, entities, purchase orders/invoices, obligations, payment records, and assigned tasks using active-session tenant and capabilities; selected results open their record or owning module | Search does not index every module or notification text. Workflow assignment produces in-app and queued email notifications; external email delivery requires a configured provider and running worker |
| Tables / filters / pagination | **PASS FOR DOCUMENTHUB** | DocumentHub search, category/status/date filters, sort, and offset pagination use its tenant-scoped query | Other tables retain their module-specific APIs and controls |
| Responsive / accessibility | **PARTIAL** | Responsive layouts, semantic labels, visible focus, keyboard drawer/popover behavior, Escape handling, and focus restoration have source and component-test evidence | No complete viewport matrix, assistive-technology session, or WCAG conformance report has been performed |
| Dashboard personalization | **PASS IN CODE; LOCAL DB APPLIED** | User/org-specific visibility choices persist through API and `dashboard_preferences`; migration `0053` enables and forces tenant RLS; local PostgreSQL reports revision `0053` and its tenant policy | Deployment migration and production-role RLS verification remain |
| Backend tests | **PREVIOUS EVIDENCE; NOT RE-RUN** | Earlier report recorded 33 selected authenticated tenant/dashboard/notification tests passing | Current follow-up changes need the focused suite rerun; PostgreSQL and production runtime matrix remain |
| Frontend checks | **PASS WITH WARNINGS** | Current typecheck, Prettier, lint, and production build pass; 32 tests were reported before this follow-up and were not rerun | Bundle is 987.41 kB minified and exceeds Vite's 500 kB advisory threshold |

## Security and data integrity

- Workspace search derives its organization from the authenticated server session. Each result family is queried only when the actor has its corresponding capability, and every query includes the active organization. Workflow search is restricted to tasks assigned to the current user.
- Notification operations resolve the authenticated tenant and recipient. Mutations validate CSRF and commit their changes.
- Dashboard financial and workflow values come from existing records. Missing permissions or unsupported sources are shown as unavailable rather than represented as zero.
- Dashboard preferences are per user and organization. Migration `0053` was applied to the local database and the preference table's RLS policy was inspected there.
- Client route checks and local SQLite tests do not replace deployed API authorization or production PostgreSQL/RLS verification.

## Phase decision

**Implementation complete for the listed Phase 05 code gaps; production gate remains blocked.** The requested header, profile/session controls, route breadcrumbs, source-backed dashboard measures and charts, search, notifications, personalization, and API paths are in place. Production closure still requires the Phase 04/03 runtime gates, deployed migration and PostgreSQL tenant tests, live browser identity validation, configured email delivery, and manual assistive-technology/device review.

See [validation results](./phase-05-validation-results.md), [dashboard validation](../dashboard/phase-05-dashboard-validation.md), and [known issues](../engineering/phase-05-known-issues.md).
