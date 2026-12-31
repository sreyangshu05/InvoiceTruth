# InvoiceTruth Global Navigation

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-016 - Application Shell & Global Navigation  
**Status:** Proposed navigation specification; approval pending  
**Date:** 2026-12-01

## 1. Navigation principles

- Use the user's task and business work areas as destination labels, not backend service names.
- Keep global navigation shallow and consistent. Use feature-local navigation for subtasks.
- Show current organization and current location across modules.
- Keep one canonical queue/list per work area; cross-area links preserve record identity and return context.
- Capability-aware visibility is a usability aid only; direct route/API access is authorized independently.
- Do not show empty or deferred destinations as active V1 product features.

## 2. Primary destination map

| Destination | Proposed route family | Purpose and local navigation | Visibility |
|---|---|---|---|
| Overview | `/t/:tenantSlug/dashboard` | Role-appropriate work and reconciliation summary; attention queue/recent activity | Available when overview data is authorized; field-level content remains permission-scoped |
| Documents | `/t/:tenantSlug/documents*` | Inbox/search, upload, document detail and extraction review | Documents capability |
| Purchasing | `/t/:tenantSlug/purchasing`, `/t/:tenantSlug/suppliers*`, `/t/:tenantSlug/purchase-orders*`, `/t/:tenantSlug/invoices*` | Suppliers, purchase orders, supplier invoices and related evidence | Relevant purchasing capabilities; child links only when shipped/allowed |
| Deliveries | `/t/:tenantSlug/deliveries*` | Assigned capture, delivery evidence and receipt review | Delivery/capture capability; receiver-safe data |
| Payments | `/t/:tenantSlug/bank-imports*`, `/t/:tenantSlug/bank-transactions*` | Bank statement import, mapping, transaction evidence and payment records | Finance/import/read capability, individually scoped |
| Reconciliation | `/t/:tenantSlug/reconciliation*` | Candidate queue, evidence comparison, decisions and allocations | Reconciliation permissions; settlement remains a distinct state |
| Exceptions | `/t/:tenantSlug/exceptions*` | Discrepancy and investigation queue; assignment/reason/history | Exception read/action capabilities |
| Tasks | `/t/:tenantSlug/workflow-tasks*`, `/t/:tenantSlug/approvals*` | Current user's actionable work and authorized decision queues | Per-task action permission; only allowed decisions appear |
| Reports & Audit | `/t/:tenantSlug/reports`, `/t/:tenantSlug/audit`, `/t/:tenantSlug/exports*` | Core reports, immutable audit timeline, export jobs/downloads | Report/audit/export scopes and field permissions |
| Settings | `/t/:tenantSlug/settings*` | Organization profile, members, supported roles/preferences/integrations | Show parent only when at least one shipped section is authorized |

Route proposals follow the [Route Hierarchy](./route-hierarchy.md); final labels remain subject to product approval. “DocumentHub,” “TruthOCR” and “EvidenceVault” remain conceptual capability names, not separate top-level destinations.

## 3. Global utilities

### Organization context

Show the active organization name in the header. If multiple memberships exist, provide an organization switcher listing only authorized, active memberships; otherwise show a static label. Do not show an entity/practice switcher for the V1 single-organization model. Switching clears tenant-scoped state before loading the new workspace.

### Search

Global search locates known records; module-local search narrows the current list. Group results by safe type and use authorized display fields only. Apply tenant/resource/field checks before ranking, counts, facets, snippets and links. Receiver searches remain receiver-safe; auditor search is limited to the grant scope. Never log document text, bank narration, financial amounts or unnecessary PII.

### Notifications

Use a persistent center for assigned tasks/approvals, document review, processing/import failures and completed export status. Each item shows concise event, safe reference, time and state; clicking rechecks access and opens the canonical task/record. Unread/read is per-user presentation and does not change audit/business state. A toast is not the durable notification center.

### Quick actions

Only offer shipped and authorized actions, with role-appropriate labels:

- Upload document(s).
- Capture delivery evidence.
- Import bank statement.
- Review assigned work.
- Create/import a purchase order only if the workflow is approved and enabled.
- Invite member only for a membership administrator.

Do not include payment execution, unsupported live connectors, AR/O2C or other deferred features. Before a consequential or organization-sensitive action, confirm the active organization and required context.

### Help and profile

- Help opens approved contextual guidance tied to the current module; it does not expose customer data to analytics or third parties.
- Profile contains the user's own profile/security options, active-session actions and sign out.
- Organization configuration remains in Settings, not Profile.
- Sign out clears user and tenant-scoped browser state.

## 4. Breadcrumbs and contextual location

Show breadcrumbs on nested record details when they clarify hierarchy, for example `Workspace / Purchasing / Purchase orders / PO-1042`. Top-level pages do not need a redundant breadcrumb. Intermediate items link to canonical authorized destinations; the current page is text with `aria-current="page"`.

Use human-readable safe identifiers only. Never include amounts, bank narration, PII, document contents, invitation/grant tokens or signed URLs. On mobile, replace a long chain with a parent/back control plus the page title.

## 5. Permission-aware menu visibility

Build the visible navigation from effective server-resolved capabilities, not a hard-coded display role. Parent sections show only when at least one child is both shipped and available. Overview may show a limited safe shell even when some modules are unavailable; its data fields remain separately authorized.

| Capability pattern | Typical destinations |
|---|---|
| Owner | Overview and explicitly granted work areas; Settings sections as separately granted |
| Bookkeeper/accountant | Documents, Purchasing, Payments, Reconciliation, Exceptions, Tasks, Reports & Audit as granted |
| Finance manager/approver | Tasks/Approvals, Reconciliation, Exceptions, Reports & Audit as granted |
| Procurement | Purchasing, Deliveries, Exceptions and assigned Tasks; finance data only with separate grants |
| Receiver/capture-only | Assigned delivery capture and receiver-safe tasks; no supplier pricing, invoice totals or bank balances |
| Organization administrator | Authorized Settings; no implicit financial read or approval rights |
| External auditor | Separate read-only grant shell; shared evidence, timeline and permitted downloads only |
| Platform staff | Separate staff application and identity; no default customer financial access |

On permission revocation, update menu and route state, clear protected cached data, and show a safe forbidden/not-found result without confirming protected record existence. Hidden nav is never the security boundary.

## 6. Consistency and navigation state

- Keep labels, icon semantics and route destinations stable in every module.
- Use one canonical detail route per record type. Linked records open with clear organization and type context.
- Preserve queue filters, sort, pagination and return path when opening details; do not preserve sensitive values in URLs.
- Route transition updates page title, H1 and focus. Browser Back and an explicit return-to-queue action both remain usable.
- Deep links are reauthorized and resolve to an appropriate loading/forbidden/not-found/error state without tenant data flash.
- Search results, notifications and quick actions recheck permission at destination and on submit.

## 7. Related documents

- [Application Shell](./application-shell.md)
- [Navigation Interaction Specification](./navigation-interaction-spec.md)
- [Navigation Hierarchy](./navigation-hierarchy.md)
- [Information Architecture](./information-architecture.md)
- [Content Taxonomy](./content-taxonomy.md)
- [Icon Inventory](./icon-inventory.md)

