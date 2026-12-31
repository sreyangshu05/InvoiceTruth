# Phase 05 Dashboard Validation

**Assessment date:** 2026-12-29
**Decision:** **LOCAL STATIC CHECKS PASS; DEPLOYED TENANT / ACCESSIBILITY VALIDATION OPEN**

## Component inventory

| Component | Result | Evidence / limitation |
|---|---|---|
| KPI cards | **PASS FOR AVAILABLE DATA** | Documents received/awaiting, open obligations and unmatched bank transactions are backed by selected-period or current tenant-scoped metrics. Values remain unavailable when the actor lacks the relevant capability. |
| Reconciliation chart | **PASS IN CODE** | Accessible count bars use unmatched bank transaction and unresolved exception totals from the dashboard summary. |
| Financial trend | **PASS IN CODE** | New `payment-trend` endpoint aggregates payment amounts per UTC day and currency for the selected period; chart preserves exact API amounts. |
| Outstanding work | **PASS IN CODE** | Count bars use assigned/overdue tasks and open/overdue obligations. The task link opens the workflow task view. |
| Action center | **PASS IN CODE FOR AVAILABLE FEEDS** | Shows current user's assigned tasks and tenant-scoped in-app notifications; links to workflow and notification pages. |
| Recent activity | **PASS FOR IMPLEMENTED SOURCES** | Reads successful DocumentHub, identity, and WorkflowFlow audit events for the selected UTC period. Identity/workflow items require `audit.read`; actor labels are minimized. |
| Global search | **PASS FOR IMPLEMENTED RECORDS** | Authenticated search covers documents, entities, purchase orders/invoices, obligations, payment records, and tasks assigned to the current user. Each query checks capability and active tenant. Selected results open or select the matching resource. |
| Dashboard personalization | **PASS IN CODE; LOCAL DB MIGRATION APPLIED** | Widget visibility persists per user and workspace through GET/PUT preferences. Migration `0053` enables and forces RLS with a tenant policy. |
| Dashboard data contract | **PASS FOR AVAILABLE SOURCES** | Document, PayMatch, and WorkflowFlow measures are populated from source records. No data is invented when a capability or source is absent. |

## Tenant scope and data integrity

- Dashboard summary, payment-trend, document metrics, and activity APIs resolve the organization from the authenticated session and require capabilities for their data domains. The activity endpoint returns document events only with `document.read` and identity/workflow events only with `audit.read`.
- Workspace search uses the active organization, excludes soft-deleted records, and conditionally searches each domain only when the actor has its capability. Workflow search is limited to the current user's assignments.
- Financial amounts are grouped by currency; daily trend values are grouped by UTC date. Different currencies are never added together.
- Dashboard preferences are unique per user/organization. Local PostgreSQL was migrated to `0053`; the table's RLS-enabled, forced flags and tenant policy were inspected.
- Earlier selected SQLite API tests covered active-tenant success and other-tenant denial for implemented dashboard contracts. They were not rerun after this follow-up and do not prove PostgreSQL business-resource RLS or runtime-role behavior.

## Remaining validation

- Run the full current-head PostgreSQL tenant A/B read/write matrix under non-owner application roles.
- Record the browser identity journey against the configured provider and deployed API/database.
- Complete viewport/device and assistive-technology review; current semantic/keyboard behavior has source evidence but no comprehensive conformance report.
- Extend activity to other event domains only where their audit sources and disclosure policy are established.

See [Phase 05 completion](../application-shell/phase-05-completion-report.md) and [validation results](../application-shell/phase-05-validation-results.md).
