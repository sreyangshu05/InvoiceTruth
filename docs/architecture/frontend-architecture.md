# InvoiceTruth Frontend Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-004 - Frontend Architecture Design  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Design goals

- Provide one coherent product application for owners, finance teams, accountants, procurement users, receivers, and administrators.
- Reuse a common shell and shared design primitives while exposing only the navigation and data each authorized user needs.
- Keep authorization authoritative on the server; the UI is a usability layer, not a security boundary.
- Make the highest-frequency work fast: mobile evidence capture, bookkeeper review, discrepancy handling, approvals, and audit exports.
- Keep feature code cohesive and avoid a generic component/framework layer that duplicates domain rules.
- Meet the PRD's proposed WCAG 2.1 AA, responsive-browser, and time-to-first-upload targets.

The proposed implementation uses **React + TypeScript + Vite**, Tailwind CSS, and accessible Radix-based primitives as recommended in [the final stack](./final-technology-stack.md). It is a static browser application; public SEO pages and native mobile applications are not V1 requirements.

## 2. Shared application shell and role-aware experiences

Use **one application shell**, not separate applications for owners, accountants, procurement, receivers, and administrators. These roles share tenant identity, evidence records, navigation conventions, accessibility needs, and review workflows. Separate applications would duplicate session handling, design components, upload behavior, and release effort.

The shell provides:

- Tenant/workspace selector, active organization context, global navigation, profile/session actions, and a consistent responsive layout.
- A capability-aware navigation model based on permissions returned by the API.
- Role-specific landing pages and task queues within the same route/component system.
- Contextual help, loading/error surfaces, toasts, and an accessible notification region.

Role differences are expressed through permissions and focused workflow screens, not `if (role === ...)` branches scattered throughout reusable components. For example:

| User type | Typical first destination | UI emphasis |
|---|---|---|
| Business owner / organization admin | Dashboard and exceptions | Cash-risk overview, duplicates, approvals, organization setup |
| Finance manager | Review/approval queue | Exceptions, tolerances, separation of duties, audit |
| Accountant / bookkeeper | Document processing queue | OCR review, bank import, reconciliation, exports |
| Procurement user | Purchase orders and delivery verification | PO lines, quantity/price variance, delivery evidence |
| Warehouse receiver | Mobile capture / assigned deliveries | Minimal photo capture and delivery status; no supplier prices, invoice totals, or bank balances |
| External auditor | Time-bound read-only audit view/export | Restricted evidence and approval timeline; no tenant administration |

These are defaults, not exclusive personas. A user can have multiple capabilities, and the API's effective permissions determine the available actions. The receiver's restricted fields must be omitted from API responses, not merely hidden by CSS or navigation.

## 3. Application structure

Organize by product feature, with a small set of stable shared foundations. The exact source tree is a proposed convention; it does not imply a repository implementation already exists.

```text
src/
  app/
    bootstrap/             # providers, application startup, global error boundary
    router/                # route tree, lazy route loading, route metadata
    shell/                 # tenant shell, navigation, responsive frame
  features/
    onboarding/
    dashboard/
    documents/
    procurement/
    deliveries/
    bank-import/
    reconciliation/
    exceptions/
    approvals/
    entities/
    audit-exports/
    organization-admin/
    external-audit/
  shared/
    api/                   # generated API types, transport, error mapping
    auth/                  # session and permission hooks
    forms/                 # form primitives and server validation mapping
    notifications/         # toast and persistent in-app notification UI
    ui/                    # generic design-system primitives
    utils/                 # small framework/domain-agnostic helpers
  styles/
```

Each feature owns its routes, page components, feature-specific UI, query hooks, form schemas, and API operations. Shared UI contains generic controls (buttons, dialog, table primitives, status badge); feature semantics such as `DiscrepancyApprovalPanel` or `ExtractionReview` remain in their owning feature.

Keep the dependency direction simple:

1. `app` composes feature routes and shared providers.
2. A feature may depend on `shared` and on documented public exports from another feature when needed.
3. `shared` never imports a feature.
4. Cross-feature business behavior goes through typed API/use-case contracts, not imports of another feature's private components or state.
5. Promote a component to `shared/ui` only when it is genuinely generic and reused; do not generalize a one-off workflow for hypothetical future reuse.

## 4. Routing and page organization

Use a declarative, lazy-loaded route tree (React Router is the recommended routing library). Group authenticated routes by tenant/workspace and feature. The route parameter identifies the requested workspace for navigation; it is **not proof of authorization**. The API validates active membership and permissions on every request.

Top-level route areas:

- Public/auth: login, OIDC callback, account recovery and invitation acceptance.
- Onboarding: organization setup and first-user/team setup.
- Tenant workspace: dashboard, documents, procurement/deliveries, bank imports, reconciliation, exceptions, approvals, reports/audit, settings.
- External auditor: isolated, time-limited, read-only experience.
- Not found / forbidden / service unavailable: explicit route-level states.

Route metadata may describe required capabilities for navigation and early UX checks. A loader or route guard can redirect unauthenticated users, but backend `401`/`403` responses remain authoritative. Pages must handle a permission change after the app has loaded. See the [routing specification](./frontend-routing-specification.md) for the initial route map.

Use URL search parameters for shareable or reload-safe view state: active filters, sort order, page/cursor, selected date range, and queue tabs where appropriate. Keep transient state such as an open modal, unsaved form draft, or current upload progress local to its owning feature. Avoid putting sensitive document data in route paths, query strings, or browser history.

## 5. Shared component and design-system architecture

Use Tailwind design tokens (CSS variables for color, spacing, typography, radius, elevation, and focus treatment) with a small library of accessible primitives. Radix-based components can provide behavior for dialogs, menus, popovers, tabs, and selects; product components compose them with InvoiceTruth labels and interaction patterns.

Component layers:

1. **Primitives:** Button, input, checkbox, select, dialog, tooltip, tabs, progress, status indicator.
2. **Composites:** Search/filter bar, pagination, upload drop zone, confirmation dialog, data table, empty state.
3. **Domain components:** Document preview, extraction field editor, reconciliation evidence panel, variance summary, approval panel, bank-row mapping.
4. **Pages:** Compose feature components and route data; do not become a second source of business logic.

Accessibility requirements apply at every layer: semantic HTML, keyboard operation and visible focus, screen-reader labels, correct focus management, reduced-motion support, non-color-only status, sufficient contrast, and mobile touch targets of at least 44px where specified. Automated axe checks are necessary but not a substitute for keyboard and assistive-technology review.

## 6. State management

Use the smallest state mechanism that matches the lifetime and ownership of the data:

| State | Owner and approach |
|---|---|
| Server entities, queues, documents, permissions, dashboard data | TanStack Query (server-state cache), keyed by tenant and query parameters |
| Search filters, sort, pagination, selected queue tab | URL search parameters when users should be able to reload/share the view |
| Open dialog, current field edit, upload progress, temporary selection | Feature/component state |
| Authenticated user and active tenant summary | Auth/session provider; refetch and validate against the API |
| Cross-page unsaved business workflow | Feature-owned state with explicit persistence/expiry; avoid a global mutable singleton |
| Design preferences such as density/theme | Local preference storage only if approved; never use it for authorization or business records |

Do not introduce Redux or a global client-side copy of the server database initially. Add a dedicated client-state store only if a measured workflow has complex, genuinely shared transient state that cannot be represented cleanly by URL state, local feature state, or persisted server state.

When the active tenant changes or the user signs out, cancel in-flight requests and clear tenant-scoped query caches before displaying the next workspace. Do not allow cached data from one tenant to flash in another tenant's view.

## 7. Server state and API client

### Server-state management

- Use TanStack Query for request deduplication, caching, cancellation, invalidation, retry policy, and mutation lifecycle.
- Include the effective tenant and all filters in query keys. Use short stale times for sensitive review/approval data and invalidate after mutations.
- Do not optimistically show a financial match, approval, waiver, or corrected extraction as committed before the API confirms it.
- Poll async document/job status with bounded backoff while a job is active; stop polling for completed, failed, or quarantined states. Introduce SSE only if measured UX needs justify a persistent connection.
- Handle stale or conflicting writes with server version/ETag checks where supported and a clear reload/resolve-conflict flow.

### API client architecture

- Generate TypeScript request/response types from the FastAPI OpenAPI schema in CI; do not maintain a second handwritten contract.
- Provide one shared transport that sets credentials/session behavior, correlation ID, active workspace selection, timeout/cancellation, and normalized error handling.
- Feature API modules own endpoint-specific query keys and typed operations (for example `documents.api`, `bank-import.api`); components call feature hooks rather than `fetch` directly.
- Never log document contents, bank narrations, PII, or financial amounts in client diagnostics. Error telemetry carries correlation IDs and sanitized codes only.
- Map validation errors to fields and show a useful generic fallback for unexpected server errors. A network failure must not look like a successful save.

The active tenant selector may submit a tenant/workspace identifier as context, but the backend must independently verify membership and establish tenant-scoped database/object access.

## 8. Authentication and authorization-aware navigation

Use OIDC authorization-code flow with PKCE and the managed identity direction from the stack recommendation. Prefer a same-site `Secure`, `HttpOnly`, appropriately `SameSite` session cookie issued by the API/session boundary; protect state-changing requests against CSRF. If deployment constraints require browser-held bearer tokens, keep access tokens in memory, never in `localStorage` or URLs, and do not persist refresh tokens in browser storage.

The auth provider exposes only what the UI needs: loading/authenticated state, user identity summary, tenant memberships, active tenant, and effective capabilities. It must not be a source of policy truth.

Navigation behavior:

- Render only menu items the current user can use, based on API-provided capabilities.
- Route guards provide a fast, friendly UX and redirect to login or a no-access page.
- Each API request re-checks tenant and permission. For a `403`, show a no-access state; for `401`, re-establish the session; for cross-tenant resource probes, do not reveal whether the target exists.
- Remove privileged controls immediately after a permission/session refresh. Never rely on obscured buttons to protect data or actions.
- Receiver screens and response payloads must exclude price, invoice-total, and bank-balance fields by design.
- External auditor links are read-only, scoped, revocable and expiring. If a link contains a one-time grant, exchange it for a restricted session and remove the grant from the visible URL/history; use `no-referrer` and prevent the session from entering normal tenant navigation.

## 9. Forms and validation

Use React Hook Form with Zod schemas for complex forms and field arrays; use native HTML constraints for simple controls where sufficient. Keep form schemas close to their feature and derive TypeScript form types from the schema. Server-side validation remains authoritative.

- Validate shape, required fields, file limits, and obvious format errors on the client for fast feedback.
- Revalidate all inputs on the API. Map structured server errors to fields without exposing internals.
- Use exact string/decimal representations for monetary values; avoid JavaScript floating-point arithmetic for authoritative financial calculations.
- Show units/currency, accepted formats, limits, and accessible inline error text. Focus the first invalid field on submit.
- Warn before losing unsaved changes; do not silently discard a correction or approval reason.
- Treat user-entered OCR corrections as new versions with explicit save/confirm feedback.

## 10. File-upload architecture

Use a feature-owned upload manager shared by direct document intake and delivery-photo capture:

1. Client-side checks provide early feedback for supported format, size, and batch limits; the server repeats all security checks.
2. Request an authorized upload intent from the API, then upload bytes directly to private object storage using a short-lived scoped URL. Do not base64-encode large files or send them through general JSON endpoints.
3. Track per-file states: `selected`, `validating`, `uploading`, `uploaded`, `processing`, `needs_review`, `complete`, `failed`, or `quarantined`.
4. Show progress, allow cancellation before finalization, and allow retry with an idempotency key. A retry must not create duplicate evidence.
5. Finalize only after the backend confirms object durability, malware/MIME checks and checksum metadata. Never claim processing succeeded while OCR is still queued.
6. On mobile, provide a camera-friendly delivery-photo path (capture input where supported, clear preview/retake, minimal taps); native mobile apps are out of scope.

Display actionable recovery guidance and a supportable correlation ID for failures. Do not show raw storage URLs, provider errors, or sensitive document contents in error telemetry.

## 11. Dashboard, errors, loading, and notifications

### Dashboard

Use one dashboard framework with capability-specific cards and role-aware defaults, not separate dashboard applications. Dashboard API responses are tenant-scoped and aggregated server-side; the client composes cards and links to the underlying review queue. Keep filter/sort/date range in the URL. Prioritize task/action views over decorative charts and test large queues for keyboard and screen-reader usability.

### Errors and loading

- Add a root React error boundary and route/feature boundaries around substantial workflows. Boundaries catch render failures, not all async API errors.
- Provide explicit `loading`, `empty`, `stale`, `offline`, `failed`, `processing`, `needs review`, and `complete` states. Skeletons are for initial loading, not indefinite failure.
- Preserve recoverable form state after network failures where safe; never display a success-shaped fallback.
- Use request cancellation on navigation/tenant switch; show retry only for operations safe to retry or protected by idempotency.
- Display a correlation ID for unexpected failures so support can trace the request without revealing sensitive data.

### Notifications

Provide a shared notification service with two distinct channels:

- **Transient toast:** Saved, upload queued, or non-blocking status; accessible live-region announcement; auto-dismiss only when not actionable or critical.
- **Persistent in-app notification/task:** Approval requested, extraction needs review, or background job failed; stored/delivered by the backend, acknowledged explicitly, linked to the authorized task.

Do not use color alone or a toast as the only evidence that a sensitive approval, export, or financial action completed. Browser push/email notifications are not assumed by this design.

## 12. Responsive architecture

Design from 360px mobile viewport upward. Mobile optimizes camera/photo capture and short assigned tasks; desktop optimizes high-volume review, side-by-side document verification, tables, and exception investigation. Use responsive layouts, not separate role-specific codebases.

- Capture flows should meet the PRD's <=3-tap proposal and keep primary controls reachable.
- For narrow layouts, convert dense tables to labeled cards or focused detail views rather than simply shrinking columns.
- In side-by-side review, preserve source and field context on small screens through a deliberate tab/stacked layout.
- Support the latest two major versions of Chrome, Edge, Safari, and Firefox on desktop and mobile viewports per PRD.

## 13. Testing boundaries

| Test layer | Responsibility |
|---|---|
| Unit/component (Vitest + Testing Library) | Form validation/mapping, permissions-driven rendering, state transitions, accessible controls, upload-state presentation |
| Feature integration | API hooks, query invalidation, tenant changes, loading/error/empty states, server validation errors, mutation conflict handling |
| API contract | Generated client types compile against OpenAPI; request/response error envelopes stay compatible |
| Browser E2E (Playwright) | Registration/login, workspace switching, direct upload and retry, OCR review/correction, bank import, reconciliation, discrepancy approval/SoD, audit export |
| Accessibility | axe-core on upload, side-by-side review, exception and approval journeys; keyboard-only and screen-reader walkthroughs |
| Cross-browser/responsive | Latest two major browser versions; viewport from 360px; mobile camera capture/manual fallback |
| Security-sensitive UX | Receiver never sees restricted fields in rendered UI or API response; unauthorized route/action degrades safely; auditor link expires/revokes |

UI tests do not replace backend tenant-isolation, RBAC, decimal arithmetic, malware validation, immutable-storage, or audit-integrity tests. Use synthetic/redacted fixtures only.

## 14. Related documents

- [Frontend Module Map](./frontend-module-map.md)
- [Frontend Routing Specification](./frontend-routing-specification.md)
- [High-Level System Architecture](./high-level-architecture.md)
- [Final Technology Stack Recommendation](./final-technology-stack.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)

