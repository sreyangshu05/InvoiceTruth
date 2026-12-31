# InvoiceTruth Frontend Module Map

**Phase:** 01 - System Architecture  
**Prompt:** P01-004 - Frontend Architecture Design  
**Status:** Proposed module map  
**Date:** 2026-11-30

## 1. Organization principles

Use feature-oriented modules inside one React application. Each feature owns its page-level behavior, query hooks, form schemas, and domain components. Cross-feature reuse belongs in `shared` only when it is genuinely generic. This avoids separate applications and avoids turning every component into a framework.

```text
src/
  app/
    bootstrap/
    router/
    shell/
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
    api/
    auth/
    forms/
    notifications/
    ui/
    utils/
  styles/
```

## 2. Module ownership map

| Module | Owns screens and behavior | Representative components | API/server-state ownership |
|---|---|---|---|
| `app/bootstrap` | Provider composition, startup, global error handling | `AppProviders`, root error boundary | Creates shared query client and session bootstrap |
| `app/router` | Lazy route tree, route metadata, public/private route grouping | `RequireSession`, `RequireCapability`, not-found/forbidden routes | Reads session/capabilities; never grants authorization |
| `app/shell` | Shared workspace frame, navigation, responsive header/sidebar | `WorkspaceShell`, `TenantSwitcher`, capability-filtered navigation | Workspace and user summary; tenant changes clear caches |
| `features/onboarding` | Registration, organization setup, invitations and first-run checklist | `OrganizationSetupForm`, `InviteMembersForm` | Organization/membership queries and mutations |
| `features/dashboard` | Owner, finance, procurement and receiver landing views | `DashboardLayout`, `TaskSummaryCard`, `RiskQueueLink` | Tenant-scoped server aggregates; capability-selected cards |
| `features/documents` | Upload inbox, document search/detail, OCR review, corrections and evidence preview | `UploadQueue`, `DocumentPreview`, `ExtractionReview`, `VersionHistory` | Upload intent/finalize, documents, extraction versions and job status |
| `features/procurement` | Suppliers, purchase orders, invoice records and supplier lines | `SupplierList`, `PurchaseOrderDetail`, `InvoiceLineEditor` | Tenant-scoped suppliers, PO, invoice and tolerances |
| `features/deliveries` | Delivery challans/GRNs, delivery-photo capture, quantity verification | `DeliveryCapture`, `DeliveryDetail`, `QuantityCheck` | Delivery evidence and PO-related quantities; receiver-safe responses |
| `features/bank-import` | CSV/OFX statement upload, column mapping, import status and row review | `BankStatementUpload`, `ColumnMapper`, `ImportResults` | Import job, format issues, imported bank rows |
| `features/reconciliation` | Match overview, evidence chain, allocations and match status | `MatchWorkspace`, `EvidenceChain`, `AllocationPanel` | Reconciliation queries and commands; server is authoritative |
| `features/exceptions` | Duplicate, mismatch, variance and exception triage | `ExceptionQueue`, `VarianceSummary`, `DuplicateEvidencePanel` | Exception list/detail, resolution status and evidence links |
| `features/approvals` | Approval queue, reason capture, approve/waive and SoD checks | `ApprovalQueue`, `DecisionForm`, `ApprovalHistory` | Permission-aware commands; no optimistic final approval |
| `features/entities` | Canonical suppliers/customers, aliases and ambiguous resolution | `EntityAliasEditor`, `ResolveEntityDialog` | Entity search, suggestions and audited merge/resolve mutations |
| `features/audit-exports` | Audit timeline, reports, export requests/downloads | `AuditTimeline`, `ExportRequestForm`, `ExportStatus` | Audit queries and async export job state |
| `features/organization-admin` | Tenant profile, members, roles, preferences and enabled integrations | `MemberManagement`, `RolePolicyEditor`, `OrganizationSettings` | Admin endpoints; capabilities gate each action |
| `features/external-audit` | Read-only auditor landing, scoped records and authorized downloads | `AuditorEvidenceView`, `AuditorExportDownload` | Restricted, expiring read-only session; no tenant switching |
| `shared/api` | Transport, generated OpenAPI types, error normalization, correlation IDs | `apiClient`, `ApiError`, query-key helpers | Shared request behavior; no feature-specific endpoints |
| `shared/auth` | Session loading, current user, active tenant and capability hooks | `useSession`, `useActiveTenant`, `useCan` | Session/identity summary only |
| `shared/forms` | Common accessible input bindings and validation display | `FormField`, `FieldError`, `CurrencyInput` | No business endpoint ownership |
| `shared/notifications` | Toast and persistent notification presentation | `ToastRegion`, `NotificationCenter` | Persistent notifications come from backend state |
| `shared/ui` | Generic design-system primitives | `Button`, `Dialog`, `DataTablePrimitives`, `StatusBadge` | No domain API or permission policy |
| `shared/utils` | Small generic helpers | date/format helpers, abort utilities | Must not duplicate server business rules |

The exact PRD capability-to-module mapping is summarized in the [frontend architecture](./frontend-architecture.md). V1.5 accounting features and V2.0 live bank feeds extend their owning feature modules; they do not justify separate frontend applications.

## 3. Module contracts and dependency rules

### Feature exports

Each feature exposes only its route definitions (or route elements), public page entry points, and any documented reusable domain component. Keep feature internals private. Suggested internal structure:

```text
features/<feature>/
  api/          # typed feature endpoint operations and query keys
  components/   # feature/domain components
  hooks/        # feature hooks and mutations
  routes/       # lazy route/page entry points
  schemas/      # form validation schemas
  types/        # feature-only view types; generated API types stay shared/api
```

Do not create all subfolders for every feature by default; a small feature can begin with only `routes/` and `api/`.

### Dependency rules

1. Feature modules may use `shared` and their own internals.
2. `shared` cannot import feature modules.
3. Feature-to-feature imports are discouraged. If a cross-feature page needs data, consume the public API/query contract or a narrowly exported component; avoid reaching into `components/` internals.
4. No frontend module may treat hidden navigation as access control. The API enforces the action and filters sensitive fields.
5. Generated API types come from the backend OpenAPI schema. Do not manually define a parallel version of server entities.
6. UI models may be purpose-built projections over API types. They must not alter authoritative financial calculations.
7. Avoid a top-level global store for server data. Use TanStack Query and invalidate relevant feature query keys after a mutation.

## 4. Cross-feature shared primitives

Keep reusable primitives generic:

- `DocumentStatusBadge` can be a shared status primitive only if it represents stable visual states without owning document workflow logic.
- `DocumentPreview` belongs to the documents feature because source rendering and extraction evidence are domain-specific.
- A generic `DataTable` may provide keyboard/accessibility mechanics; columns, row actions, masking, and sorting behavior remain feature-owned.
- `CurrencyInput` formats/edit values but does not calculate authoritative totals or rounding.
- `ConfirmDialog` is generic; the reason, policy, and permission checks for a waiver remain in approvals.

Use explicit composition rather than a large shared component with many role/feature flags.

## 5. State and API ownership map

| State/data | Owner |
|---|---|
| Authenticated session and effective capabilities | `shared/auth`, refreshed from the API |
| Active tenant selection | `app/shell` + `shared/auth`; every server request revalidates membership |
| Server documents, entities, jobs, queues and dashboards | Feature API hooks backed by TanStack Query |
| Filters, sort, page, selected tab | Feature route URL/search parameters |
| Form edits and upload progress | Owning feature/component |
| Toasts and persistent notification feed | `shared/notifications` presentation; backend remains source for durable notifications |
| Design tokens and generic controls | `shared/ui` and `styles` |

Query keys include the active tenant and relevant filters. On logout or workspace switch, cancel in-flight queries, clear prior-tenant caches, then load the new tenant data.

## 6. Planned feature expansion

- **V1.5 accounting sync:** Add connector status/import mapping screens under `organization-admin` and relevant document/procurement features. Reuse shared OAuth connection and import-status patterns; keep provider details behind adapter APIs.
- **V1.5 AR/O2C:** Extend `reconciliation`, `bank-import`, `deliveries`, `exceptions`, and dashboard modules with customer/POD flows. Do not clone the AP pages into a separate app; extract shared workflows only where behavior is truly common.
- **V2.0 live bank feeds:** Add consent/connection screens and feed status under `bank-import`; preserve CSV/OFX as manual fallback.
- **More industries:** Use configurable server-defined labels/tolerances surfaced through feature forms. Avoid separate industry frontends unless usability research proves materially different tasks.

## 7. Related documents

- [Frontend Architecture](./frontend-architecture.md)
- [Frontend Routing Specification](./frontend-routing-specification.md)
- [Final Technology Stack Recommendation](./final-technology-stack.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)

