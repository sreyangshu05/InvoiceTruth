# InvoiceTruth Navigation Hierarchy

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-003 - Information Architecture  
**Status:** Proposed; stakeholder review pending  
**Date:** 2026-12-01

## 1. Navigation model

Use one responsive application shell for authenticated organization members. The shell keeps organization context, global search, primary destinations, notifications and user actions consistently available. The read-only external-auditor journey uses a distinct restricted shell; platform staff tools are separate from customer navigation.

The hierarchy is intentionally shallow: global actions plus one level of primary navigation, then feature-local tabs/filters only where the task requires them. This is a proposed information design aligned with the [frontend routing specification](../architecture/frontend-routing-specification.md); routes and labels can be finalized during implementation without changing product/module ownership.

## 2. Global shell hierarchy

### Desktop

1. **Organization context**
   - Organization name and optional entity label.
   - Switcher only if the signed-in user has more than one authorized organization membership.
   - V1 does not provide multi-entity accounting-practice consolidation; do not show an empty entity selector.
2. **Primary navigation**
   - Overview
   - Documents
   - Purchasing
   - Deliveries
   - Payments
   - Reconciliation
   - Exceptions
   - Tasks
   - Reports & Audit
3. **Global utilities**
   - Search
   - Quick actions
   - Notifications
   - Help
   - Profile menu: own profile/security, session actions, sign out
4. **Settings**
   - Persistent primary link only for users with organization-configuration capabilities; otherwise reachable only through an authorized setup/contextual link.
   - Contains profile, memberships, role grants, supported preferences and integrations as separately permission-checked sections.

### Mobile

- Keep organization identity and the current page title visible.
- Use a compact accessible menu for authorized primary destinations and persistent access to search, notifications and profile.
- Make role-relevant capture/upload available as a prominent quick action where authorized.
- Avoid placing critical actions only in swipe gestures, hover menus or a hidden overflow menu.
- Preserve the current queue/filter and return path when opening a record.

## 3. Primary destination map

| Primary label | Landing view | Secondary navigation / content grouping | Common contextual actions |
|---|---|---|---|
| Overview | Role/capability-specific reconciliation health and work summary | Attention needed; recent activity; matched/discrepant/unmatched/ready-to-pay summaries; exception aging | Open queue, continue assigned task, upload/import when authorized |
| Documents | Inbox/search and processing state | Needs review; processing; completed/archived if shipped; upload entry; document detail tabs: Source, Extracted data, Versions, Linked evidence | Upload, open source, review/correct extraction, attach evidence |
| Purchasing | Purchasing work summary or PO list | Suppliers; purchase orders; invoices; supplier/PO/invoice detail tabs | Import/create supported PO, open invoice, search supplier, inspect variance |
| Deliveries | Delivery evidence list or assigned capture flow | Needs review; linked to PO; capture/assigned deliveries; delivery detail: Evidence, Quantities, History | Capture/upload evidence, record permitted receipt, link to PO |
| Payments | Bank import and payment-reconciliation overview | Bank imports; imported rows; payment detail; import status/mapping | Import CSV/OFX, map columns, inspect unmatched transaction |
| Reconciliation | Match queue/overview | Candidates; exact/probable/partial/unmatched/conflicting/review states; match detail: Evidence chain, Decision, History | Inspect candidate, record authorized decision, open related exception |
| Exceptions | Investigation queue | By status; category; age; assignment; exception detail: Summary, Evidence, Investigation, History | Assign/request evidence, add note, propose resolution or approval |
| Tasks | Current user's actionable work | My tasks; approvals; delegated/assigned tasks when supported; approval detail: Request, Evidence, Decision, History | Open task, approve/reject/waive only when explicitly permitted |
| Reports & Audit | Core reports and audit entry points | Reconciliation health; authorized CSV/ZIP exports; audit timeline; export status | Filter report, request export, view status/download if still authorized |
| Settings | Organization settings index | Organization profile; members/invitations; roles; supported preferences; integrations when available | Update authorized settings, invite/revoke member, manage integration |

Do not duplicate the same full queue under multiple primary destinations. Cross-area links and contextual filters can take users to a specific task while preserving one canonical record/work queue.

## 4. Role-based landing and visibility

Landing pages are a convenience based on authorized capabilities and recent safe preference, not a permission rule. If a preferred landing becomes unauthorized, route to the next authorized default or a clear no-access page; never briefly render cached data from another tenant.

| Capability pattern | Suggested landing | Navigation emphasis |
|---|---|---|
| Owner | Overview | Exceptions, Tasks, Reports & Audit, Settings |
| Bookkeeper / Accountant | Documents or Tasks | Documents, Purchasing, Payments, Reconciliation, Exceptions, Reports & Audit |
| Finance manager | Tasks or Exceptions | Reconciliation, Exceptions, Tasks, Reports & Audit |
| Procurement | Purchasing | Deliveries, Exceptions, assigned Tasks |
| Receiver / capture-only | Assigned delivery capture | Minimal delivery/capture route; no finance destinations unless independently granted |
| Read-only auditor | Separate external audit view | Scoped evidence and audit timeline; no customer workspace navigation |
| Organization administrator | Settings or Overview | Membership/settings; financial work only with separate capabilities |

A user's actual destination set is the union of granted capabilities, with resource scope and field masking applied on every request. Do not branch access based only on display role names.

## 5. Module-level navigation

### Documents

- Inbox and search are the main discovery route.
- Document detail groups content as **Source**, **Extracted data**, **Versions**, **Linked evidence**, and **History**.
- Keep the source preview and extracted fields available together during review; do not place correction behind a separate deep settings flow.
- Upload should remain accessible from both the Documents area and authorized quick actions.

### Purchasing

- Provide one Purchasing parent with shallow tabs/links for **Suppliers**, **Purchase orders**, and **Invoices**.
- A supplier, PO or invoice detail page links to related documents, deliveries, reconciliation and exceptions.
- V1 invoice correction uses the document review flow; do not duplicate document extraction state in a separate invoice editor.

### Deliveries

- Distinguish evidence uploaded, delivery observation and accepted goods receipt.
- Receiver landing should default to assigned/capture work; finance details are not loaded into the receiver view.
- Keep source photo/challan, related PO quantities and activity/history close together.

### Payments and reconciliation

- Payments begins with import history and unmatched/imported bank rows, not a generic account-balance dashboard.
- Reconciliation detail shows candidate evidence, rule/reason, decision and history; allocation is a distinct permissioned operation.
- Keep import errors and retry state in the original import context to avoid duplicate imports.

### Exceptions and tasks

- Exceptions are case-centric; Tasks are actor/action-centric. A case can generate tasks, but these are not duplicate sources of truth.
- Queue filters should be bookmarkable where safe: status, category, assignee, date/age and source type.
- Every queue row links to one canonical detail page with a visible return-to-queue action.

### Reports & Audit

- Separate summary reports from immutable audit events and asynchronous export jobs.
- Export scope, status, expiration and current download authorization are visible before download.
- The auditor's restricted report/evidence view remains separate from the tenant's broad Reports & Audit navigation.

## 6. Breadcrumbs and orientation

Use breadcrumbs when the path provides meaningful hierarchy, particularly on nested record details:

`Workspace / Purchasing / Purchase orders / PO-1042`

or

`Workspace / Exceptions / Possible duplicate / INV-882`

Rules:

- The first item returns to the workspace overview; each intermediate item links to its canonical parent list/detail where authorized.
- Use human-readable labels and safe identifiers; do not include sensitive amounts, bank narration, customer PII, grant tokens or raw document contents.
- On narrow screens, show a compact parent/back control and page title rather than wrapping a full breadcrumb chain.
- Avoid redundant breadcrumbs on top-level pages.
- Moving focus/title to the newly navigated page must be accessible; breadcrumbs supplement, not replace, browser back or explicit return controls.

## 7. Search entry points

Provide a global search field/command entry in the authenticated workspace header and a feature-local filter in each queue/list. Global search is for locating known business records; local filters are for narrowing the current work set.

V1 global search scope, subject to effective permission:

- Documents and document references.
- Suppliers, PO numbers, invoice numbers and delivery references.
- Bank import and transaction references for finance-authorized users.
- Reconciliation and exception identifiers/statuses.

Search behavior:

- Group results by content type; display safe identifying context and status.
- Support exact identifiers and approved normalized aliases; fuzzy suggestions must be visibly suggestions and not silently merge records.
- Apply tenant/resource/field authorization before result counts, facets, snippets and ranking; avoid cross-tenant existence leaks.
- Receiver searches return receiver-safe records and fields only. An external auditor searches only explicitly shared evidence.
- Search terms and results must not be copied to analytics/logs when they contain document text, bank narration, PII or financial values.

## 8. Quick actions and contextual actions

### V1 global quick actions

- Upload document(s) (Owner, Bookkeeper/Accountant, and other authorized roles).
- Capture delivery evidence (Receiver or authorized delivery role).
- Import bank statement (finance/import capability).
- Review assigned work (all roles with tasks).
- Create/import purchase order only if the approved V1 workflow and permission enable it.
- Invite member only for authorized membership administrators.

Quick actions must not include payment execution, unsupported live connector setup, AR workflows or other deferred features. After selection, confirm destination organization/entity and required context.

### Contextual action rules

- Put frequent reversible actions near the content they affect.
- Put approval, waiver, allocation, reversal and export actions in the relevant detail view with the target, effect, actor, currency and reason visible.
- Use explicit labels; do not hide high-impact actions behind unlabeled icons or a generic “More” menu.
- Do not infer success from a click or optimistic UI; show the authoritative persisted/async result.
- Disabled actions should explain the missing requirement where safe, without disclosing protected data.

## 9. Notification access

- Use a persistent notification center linked from the global shell and announce new items accessibly.
- Group by actionable state: assigned approval/task, document requiring review, processing/import failure, or completed export.
- Each item shows concise event, affected safe reference, time and state; selecting it rechecks access and opens the correct task.
- Read/unread state is per-user presentation and must not mutate business or audit state.
- Do not treat ephemeral toast as the only evidence that an approval, upload, export or financial operation completed.
- Browser push and scheduled email digests are not assumed as V1 navigation requirements.

## 10. Settings navigation

Keep Settings as one shallow index with capability-gated sections:

1. **Organization profile** — legal/display name and supported business profile.
2. **Members and invitations** — invite, role/scope review, suspension/revocation as authorized.
3. **Roles and permissions** — only where the V1 admin model supports tenant-managed assignments.
4. **Workflow and approval preferences** — only the limited V1 configuration actually shipped; do not imply a general rule builder.
5. **Integrations and imports** — only enabled/configurable V1 channels; PDF/CSV fallback remains available.
6. **Security / retention preferences** — show only approved tenant controls; platform-level controls remain staff-only.

User profile, own authentication/security, active sessions, help and sign-out belong in the profile menu. Settings visibility never implies that the current user may edit all listed settings.

## 11. Related documents

- [Information Architecture](./information-architecture.md)
- [Content Taxonomy](./content-taxonomy.md)
- [Frontend Routing Specification](../architecture/frontend-routing-specification.md)
- [Frontend Architecture](../architecture/frontend-architecture.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Design Direction](./design-direction.md)
- [Usability Strategy](./usability-strategy.md)

