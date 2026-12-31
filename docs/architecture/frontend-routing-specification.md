# InvoiceTruth Frontend Routing Specification

**Phase:** 01 - System Architecture  
**Prompt:** P01-004 - Frontend Architecture Design  
**Status:** Proposed route map  
**Date:** 2026-11-30

## 1. Routing model

Use one React Router route tree with:

- Public authentication/invitation routes.
- An authenticated tenant workspace shell.
- Feature routes lazy-loaded at page boundaries.
- A separate restricted external-auditor route group.
- Explicit loading, forbidden, not-found, and service-error routes.

Use a stable tenant slug or identifier in workspace URLs to make navigation/reload deterministic. It is only a selection hint; the API must verify membership and permissions on every request. Do not place financial values, document contents, email addresses, or bearer credentials in URLs.

After login, resolve the user's memberships from the API. Send a single-tenant user to their workspace; send a multi-tenant user to the last authorized workspace or a workspace chooser. If the slug is stale, inaccessible, or belongs to another tenant, show a generic no-access/not-found response without confirming resource existence.

## 2. Route map

The path names below are proposed defaults; final URL naming can be adjusted without changing module boundaries.

| Route | Feature/page | Access expectation |
|---|---|---|
| `/login` | Sign-in / SSO start | Public |
| `/auth/callback` | OIDC callback and session completion | Public callback; validates state/nonce |
| `/invite/:inviteCode` | Accept organization invitation | Public, one-time/expiring invite validated by API |
| `/recover` | Account recovery if local login is enabled | Public; avoid account-enumeration responses |
| `/` | Resolve session and redirect to setup, workspace chooser, or default authorized workspace | Session-dependent |
| `/setup/organization` | First-run organization setup | Authenticated user with setup capability |
| `/workspaces` | Workspace chooser | Authenticated member |
| `/t/:tenantSlug` | Authenticated workspace shell and dashboard redirect | Active membership required |
| `/t/:tenantSlug/dashboard` | Role/capability-specific dashboard composition | Tenant member; card data remains server-authorized |
| `/t/:tenantSlug/documents` | Document inbox/search | Document-read capability |
| `/t/:tenantSlug/documents/upload` | Multi-file upload | Document-create capability |
| `/t/:tenantSlug/documents/:documentId` | Document detail and evidence chain | Tenant-scoped document access |
| `/t/:tenantSlug/documents/:documentId/review` | Side-by-side extraction correction | Extraction-review capability |
| `/t/:tenantSlug/suppliers` | Supplier/entity list and aliases | Entity-read capability |
| `/t/:tenantSlug/suppliers/:supplierId` | Supplier detail and aliases | Tenant-scoped entity access |
| `/t/:tenantSlug/purchase-orders` | PO list/import | Procurement-read or import capability |
| `/t/:tenantSlug/purchase-orders/:purchaseOrderId` | PO lines and linked evidence | Tenant-scoped procurement access |
| `/t/:tenantSlug/deliveries` | Delivery/GRN list | Delivery-read capability |
| `/t/:tenantSlug/deliveries/capture` | Mobile photo capture / receiving flow | Receiver or delivery-create capability; masked payload |
| `/t/:tenantSlug/deliveries/:deliveryId` | Delivery evidence and quantity review | Tenant-scoped delivery access, field masking |
| `/t/:tenantSlug/bank-imports` | Bank statement import history | Finance/import capability |
| `/t/:tenantSlug/bank-imports/new` | CSV/OFX upload and column mapping | Finance/import capability |
| `/t/:tenantSlug/bank-imports/:importId` | Import status, rows and validation results | Tenant-scoped import access |
| `/t/:tenantSlug/reconciliation` | Match queue and overview | Reconciliation-read capability |
| `/t/:tenantSlug/reconciliation/:matchId` | Match detail, allocations, evidence links | Tenant-scoped finance/procurement access |
| `/t/:tenantSlug/exceptions` | Duplicate/discrepancy queue | Exception-read capability |
| `/t/:tenantSlug/exceptions/:exceptionId` | Investigation, reason and evidence | Exception-review capability |
| `/t/:tenantSlug/approvals` | Approval queue | Approval-read capability |
| `/t/:tenantSlug/approvals/:approvalId` | Approve/waive/reject with reason | Specific approval capability plus SoD check |
| `/t/:tenantSlug/reports` | Core reports/dashboard views | Report-read capability |
| `/t/:tenantSlug/audit` | Chronological audit history | Audit-read capability |
| `/t/:tenantSlug/exports` | Export request/list/status | Export capability |
| `/t/:tenantSlug/exports/:exportId` | Export status and authorized download | Tenant-scoped export capability |
| `/t/:tenantSlug/settings` | Tenant profile and preferences | Tenant admin capability |
| `/t/:tenantSlug/settings/members` | Invitations and member management | User-admin capability |
| `/t/:tenantSlug/settings/roles` | Role and permission management | Role-admin capability |
| `/t/:tenantSlug/settings/integrations` | Enabled integration configuration/status | Integration-admin capability |
| `/external/audit/:grant` | One-time exchange for a restricted auditor session | Expiring, revocable, read-only grant |
| `/external/audit/view` | Auditor evidence timeline and permitted downloads | Restricted auditor session; no tenant switch |
| `*` | Not found | Public-safe route |

Routes for V1.5 accounting connectors, V1.5 AR, and V2.0 live bank feeds are extension points, not required V1 screens. Do not show non-shipped features as active routes.

## 3. Route metadata and authorization behavior

Each protected route may declare:

- Required authentication.
- Required capability (for example `document.read`, `document.correct`, `approval.decide`, `tenant.user.manage`).
- Required tenant/workspace context.
- Whether a read-only auditor session is allowed.
- Page-level title/breadcrumb and navigation grouping.

Capabilities are preferred to hard-coded role-name checks because a user may hold multiple roles and tenant permissions may evolve. The API remains authoritative for route data and mutations.

| API/session outcome | Frontend behavior |
|---|---|
| Session loading | Render a neutral shell/loading state; do not briefly render a prior user's cached tenant data |
| `401 Unauthorized` | Clear protected state and begin login/session recovery |
| `403 Forbidden` | Show a no-access page or remove the action; do not retry automatically |
| `404 Not Found` | Show not found; where tenant isolation requires it, use the same presentation as inaccessible resources |
| Validation `4xx` | Preserve form values and associate safe field errors |
| `409 Conflict` / stale version | Preserve draft and ask user to reload or resolve the conflict |
| `429 Too Many Requests` | Respect retry guidance and prevent repeated submissions |
| `5xx` / network error | Show recoverable error with correlation ID; never show a success-shaped fallback |

The UI may hide unavailable navigation items for clarity, but direct URL access and crafted requests must still be rejected by the server.

## 4. Navigation and role-specific landing

The workspace shell is shared across roles. Navigation groups are assembled from capability metadata, with a configurable/default landing route:

- Owner/admin: dashboard, exceptions, approvals, organization settings.
- Bookkeeper/accountant: documents, OCR review, bank imports, reconciliation, audit/export.
- Finance manager: reconciliation, exceptions, approval queue, audit.
- Procurement: suppliers, purchase orders, delivery verification, exceptions.
- Receiver: capture and assigned delivery tasks only.
- External auditor: separate restricted audit view, not the tenant workspace shell.

A user with multiple capabilities can see the union of permitted destinations. The default landing route is a convenience preference, not an access rule. Receiver permissions require data-level masking in API responses and a simplified UI; do not merely omit links to finance screens.

## 5. URL and navigation state

Store state in the URL when a user should be able to bookmark, reload, or share the view within the same authorized tenant:

- Search text and safe filter values.
- Sort key/direction.
- Cursor/page number.
- Date range and queue tab.
- Selected non-sensitive view mode.

Keep modal visibility, unsaved form values, upload progress, and temporary field edits in feature-local state. Never encode authentication tokens, upload URLs, PII, bank narration, financial amounts, or raw document data in URLs.

When changing workspaces, update the route, verify membership with the API, cancel in-flight requests, and clear the previous tenant's query cache before rendering the new workspace.

## 6. External auditor grant handling

The PRD calls for time-bound, revocable, read-only auditor access. A grant route must be treated as a credential exchange, not as ordinary tenant navigation:

1. API validates that the grant is valid, unexpired, unrevoked, and scoped.
2. Exchange the grant for a restricted auditor session; do not reuse normal tenant-admin capabilities.
3. Replace the grant-bearing URL with a clean route immediately and avoid third-party scripts/analytics on the exchange page.
4. Set a restrictive referrer policy; ensure edge/application logs redact the grant.
5. Disable workspace switching and all mutation routes. Re-check grant validity on each sensitive API request.
6. On expiry/revocation, clear cached evidence and show an access-expired state.

## 7. Route loading, errors, and accessibility

- Lazy-load feature route bundles; show a meaningful route-level loading state.
- Preserve navigation context and safe unsaved form state when a route loader fails.
- Provide error boundaries at the application and substantial workflow boundaries.
- Set page title and a single main heading on navigation; move focus to the new page heading or announced route region as appropriate.
- Maintain keyboard focus when dialogs open/close and after queue actions.
- Use breadcrumbs only where they improve orientation; do not replace accessible back/navigation controls with color-only state.
- Test browser back/forward, direct deep links, expired sessions, workspace switching, keyboard-only flows, and responsive states.

## 8. Related documents

- [Frontend Architecture](./frontend-architecture.md)
- [Frontend Module Map](./frontend-module-map.md)
- [High-Level System Architecture](./high-level-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)

