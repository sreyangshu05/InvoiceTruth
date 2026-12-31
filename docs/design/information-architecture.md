# InvoiceTruth Information Architecture

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-003 - Information Architecture  
**Status:** Proposed; stakeholder review pending  
**Date:** 2026-12-01

## 1. Purpose and constraints

This document defines how users find product capabilities and understand where their work lives. It translates the V1 AP evidence loop into a shallow, permission-aware information hierarchy; it does not change domain boundaries, backend authorization, or MVP scope.

The structure follows the single shared application shell in the [frontend architecture](../architecture/frontend-architecture.md) and [routing specification](../architecture/frontend-routing-specification.md). V1 is a single-organization AP evidence product for wholesale/distribution and multi-supplier retail, with PDF/CSV fallbacks. Multi-entity CA switching, AR/O2C, payment execution, full ERP/GL, and live accounting connectors are not V1 destinations; see [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md).

## 2. Information architecture principles

1. **Organize around user work, not backend service names.** Documents, delivery evidence, reconciliations, exceptions and approvals are recognizable work areas.
2. **Keep the hierarchy shallow.** Primary destinations are visible in one workspace navigation; module tabs or filters are used only when they clarify a real subtask.
3. **Keep context persistent.** Show active organization, current area and record identity without repeating long IDs as navigation labels.
4. **Make evidence findable from more than one valid route.** Users can search or follow linked evidence from a document, PO, delivery, invoice or reconciliation.
5. **Use one shared shell with capability-based navigation.** Roles influence landing and available destinations; they do not create separate applications.
6. **Hide unavailable destinations for clarity, never as security.** Every page, API, search result, export and field still requires server-side authorization.
7. **Separate user-facing capabilities from internal platform operations.** Platform administration is not an organization settings item.
8. **Do not advertise unavailable features as active.** Deferred areas may appear in roadmap/help material, but not as clickable V1 modules.
9. **Prioritize the next authorized action.** The home view and task queues should expose current work without forcing users through nested menus.
10. **Maintain state and accessibility.** Bookmarkable filters belong in safe URLs; navigation is keyboard- and screen-reader-accessible.

## 3. Product module inventory

| User-facing module | Information owned | V1 placement | V1 visibility / notes |
|---|---|---|---|
| Onboarding and organization setup | Organization profile, first-run setup, invitations, setup checklist | Setup flow; not a persistent primary module | Active during setup; membership actions require capability |
| Overview | Reconciliation health, matched/discrepant/unmatched/ready-to-pay summaries, aging, assigned work | Primary destination: **Overview** | Cards and rows are filtered by server-side field and resource authorization; see [Business Dashboard](./business-dashboard.md), [Widget Specifications](./dashboard-widget-specifications.md), and [Role Variations](./dashboard-role-variations.md) |
| Documents | Upload inbox, search, source files, classification, extraction review, version history | Primary destination: **Documents** | Supports web/mobile upload and approved inbound email; source document is immutable |
| Suppliers and entities | Supplier directory, aliases, identity-resolution review, supplier detail | **Suppliers** under **Purchasing** | Only expose customer/AR pages if future scope is approved; supplier fields remain permission-scoped |
| Purchasing | Purchase orders, supplier invoices, related lines and purchasing review | Primary destination: **Purchasing** | PO/import and invoice work live together; links lead to source Documents and evidence |
| Deliveries | Delivery challans/photos, GRNs/receipt observations, quantity evidence and review | Primary destination: **Deliveries** | Receiver gets a focused capture/assigned-task view; no unit prices, invoice totals or bank balances |
| Bank imports | CSV/OFX import, mapping, import status, normalized bank rows | **Payments** area | V1 import and AP payment matching only; no live feed or payment execution |
| Reconciliation | Match queue/overview, evidence chain, candidates, decisions, allocations and status | Primary destination: **Reconciliation** | Separate evidence match from verification, approval and settlement |
| Exceptions | Duplicates, quantity/price/tax variance, missing/partial evidence and investigation | Primary destination: **Exceptions** | Neutral language; group by actionable status, age and reason |
| Approvals and tasks | Assigned workflow tasks, approval queue, decisions, reasons and history | **Tasks** destination with approval-specific queue/filter | Only show actions the current user can take; preserve SoD and workflow authorization |
| Reports and audit | Core dashboard/report views, immutable audit timeline, evidence export jobs | Primary destination: **Reports & Audit** | V1 core report and authorized ZIP/CSV exports; auditor gets separate restricted view |
| Organization settings | Business profile, members/invitations, role grants, supported preferences and enabled integration settings | Secondary destination: **Settings** | Section links appear only when the required capability is present |
| Notifications | Persistent in-app tasks and relevant processing/approval updates | Global notification center | Each item links to an authorized task; informational toast is not the only evidence of completion |
| Identity and personal settings | Own profile, sessions/security options, help, sign-out | Global profile menu | Separate from organization-level configuration |
| External auditor experience | Explicitly shared evidence, audit history, permitted downloads | Separate restricted route group | Time-bound, read-only, scoped; no tenant selector or organization administration |
| Platform operations | Platform health, quotas, support grants and staff-only operations | Separate staff application/identity boundary | Not part of customer-facing organization navigation |

### Deferred or excluded areas

- V1.5: full partial-fulfillment ledger/returns, expanded credit/debit handling, AR/O2C, multi-invoice allocation, multi-entity accountant switcher, live accounting connectors and advanced workflow/rule builder.
- V2 or explicitly excluded: direct payment execution, general ledger, tax-return filing, inventory/ERP, direct bank/WhatsApp scraping and native mobile applications.
- Keep extension points within owning modules where possible; do not expose empty menu destinations to imply delivery.

## 4. Information categories and page hierarchy

```text
Public identity
  Sign in / recovery / invitation acceptance

Authenticated customer workspace
  Organization chooser (only when user has multiple authorized memberships)
  Organization setup (first run)
  Workspace shell
    Overview
    Documents
      Inbox / search
      Upload
      Document detail
        Source / extraction / versions / linked evidence
    Purchasing
      Suppliers
      Purchase orders
      Invoices
    Deliveries
      Assigned capture / delivery list
      Delivery detail / evidence
    Payments
      Bank imports
      Bank rows / payment detail
    Reconciliation
      Queue / overview
      Match detail / evidence chain
    Exceptions
      Exception queue
      Investigation detail / history
    Tasks
      My tasks / approvals
      Approval detail / decision history
    Reports & Audit
      Core reports
      Audit timeline
      Export list / status / authorized download
    Settings
      Organization profile
      Members and invitations
      Roles and permissions (if granted)
      Supported preferences / integrations (if shipped and granted)

Restricted external auditor
  Grant exchange
  Shared evidence / audit timeline / permitted download

Separate platform staff experience
  Staff-authorized operational tools
```

Documents are a shared evidence source, not a document-type-only silo: users can arrive through search, Purchasing, Deliveries, Reconciliation, Exceptions or an audit record. Cross-links preserve the current organization and resource context.

## 5. Global and contextual entry points

- **Global search:** Available from the workspace shell. Searches only record types the current user is authorized to discover (V1: documents, suppliers, POs, invoices, deliveries, bank imports/rows, reconciliations and exceptions as permitted). Results are grouped by type and show enough context to disambiguate without exposing masked fields. Auditor search is restricted to the grant's allowed evidence.
- **Notifications:** A persistent center for assigned approvals/tasks, document review needs and relevant job failures. Every item has a human-readable status and a permission-checked destination. Do not mix transient toast messages with the durable work queue.
- **Quick actions:** An action menu and role-relevant empty states may offer Upload documents, Capture delivery evidence, Import bank statement, Review assigned work, Create/import a PO where supported, and Invite member where authorized. Hide unsupported or unauthorized actions; retain explicit confirmation for consequential actions.
- **Contextual actions:** Place actions next to the object they affect (e.g. correct extraction on document review; import from Bank imports; decide within approval detail). Never expose a financial action merely because a user can open the related record.
- **Settings:** Keep organization profile/members/roles/integrations under one Settings destination with shallow section navigation. Own profile/security and sign-out remain under the user's profile menu. Show only sections that are both shipped and authorized.

## 6. Permission visibility

The following is a navigation-level guide, not an authorization matrix. Capabilities may be combined; effective server-resolved permissions determine each destination, row, field and action. Parent navigation appears only when at least one visible child is authorized, except explicitly shared destinations such as Overview.

| User capability pattern | Likely landing destination | Primary destinations commonly shown | Restricted / separate behavior |
|---|---|---|---|
| Owner | Overview | Overview, Documents, Purchasing, Deliveries, Payments, Reconciliation, Exceptions, Tasks, Reports & Audit, Settings | Financial and membership actions remain individually authorized; Owner does not bypass SoD |
| Bookkeeper / Accountant | Documents or assigned work | Overview, Documents, Purchasing, Deliveries, Payments, Reconciliation, Exceptions, Tasks, Reports & Audit | Corrections and reconciliation are not approval or payment-execution authority |
| Finance manager / approver | Tasks or Exceptions | Overview, Reconciliation, Exceptions, Tasks, Reports & Audit; other areas if granted | Approval actions require current policy, SoD, scope and state checks |
| Procurement | Purchasing or assigned work | Overview, Purchasing, Deliveries, Exceptions, Tasks | Financial fields/actions remain hidden unless separately granted |
| Receiver / capture-only | Assigned delivery capture | Capture/assigned deliveries; minimal Overview only if helpful | No supplier pricing, invoice totals or bank balances in UI, API, search, export or notification |
| Organization administrator | Settings or Overview | Overview and authorized organization settings; other work only with separate grants | Admin status alone does not grant financial read or approval rights |
| Auditor read-only | Restricted evidence view | Shared evidence, timeline, permitted reports/downloads | Separate shell; no tenant switch, mutation, approvals or broad tenant discovery |
| Platform administrator | Staff operational landing | Separate platform tools only | Not a tenant role; no default customer financial access |

The full role and operation rules remain in [Role and Permission Model](../architecture/role-permission-model.md) and [Authorization Matrix](../architecture/authorization-matrix.md).

## 7. Related documents

- [Navigation Hierarchy](./navigation-hierarchy.md)
- [Content Taxonomy](./content-taxonomy.md)
- [Design Direction](./design-direction.md)
- [UX Research Synthesis](./ux-research.md)
- [Usability Strategy](./usability-strategy.md)
- [Frontend Routing Specification](../architecture/frontend-routing-specification.md)
- [Frontend Architecture](../architecture/frontend-architecture.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)

