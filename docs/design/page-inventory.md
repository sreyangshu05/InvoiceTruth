# InvoiceTruth Page Inventory

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-004 - Complete Application Sitemap  
**Status:** Proposed; route and access contracts remain subject to approval  
**Date:** 2026-12-01

## 1. Conventions

- Routes are proposals based on the [frontend routing specification](../architecture/frontend-routing-specification.md). `:tenantSlug`, `:id`, `:grant`, and query values are placeholders, not literal values.
- Capability names refer to server-resolved permissions. A page may be discoverable only when at least one child is authorized; every request and field remains server-authorized.
- **V1** is MVP scope; **V1 conditional** is shown only if the channel/capability is implemented and approved; **V1.5/TBD/Staff** are not active V1 customer pages.
- Concept names map to existing pages: DocumentHub → Documents; TruthOCR → extraction review; EvidenceVault → audit/evidence/export.
- A modal/drawer or interaction entry point is called out where a separate page would add unnecessary navigation depth.

## 2. Public marketing site — separate origin, TBD

No public marketing site route is approved in the PRD or frontend route map. These candidate pages are identified for completeness only. Keep the public site's root separate from the application root, which already resolves application session/workspace routing.

The expanded public-page design for P02-017 is documented in [Marketing Website Design](./marketing-website-design.md), [Landing Page Specification](./landing-page-specification.md), and [Marketing Page Inventory](./marketing-page-inventory.md). Those documents add candidate features, industry-solutions, integrations, About, FAQ and registration-entry surfaces; all remain subject to the same separate-origin, product-scope and approval constraints.

| Page ID | Parent page | Proposed route | Access requirement | Primary purpose | Navigation placement | Relevant child pages |
|---|---|---|---|---|---|---|
| PUB-01 | None | `https://www.<domain>/` | Public | Explain InvoiceTruth and direct visitors to product information or sign in | Public header/footer | PUB-02, PUB-05, PUB-06 |
| PUB-02 | PUB-01 | `/product` | Public | Describe the AP evidence workflow without claiming unsupported outcomes | Public header | PUB-03 |
| PUB-03 | PUB-02 | `/product/ap-evidence` | Public | Explain document-to-evidence workflow at a high level | Product navigation | None |
| PUB-04 | PUB-01 | `/security` | Public; content approval required | Publish approved security/privacy posture without exposing operational details | Public footer or header | PUB-06 |
| PUB-05 | PUB-01 | `/pricing` | Public; pricing approval required | Show approved plans and pricing | Public header | None |
| PUB-06 | PUB-01 | `/legal/privacy`, `/legal/terms` | Public; Legal approval required | Present approved privacy notice and terms | Public footer | None |
| PUB-07 | PUB-01 | `/contact` | Public; contact process approved | Provide an approved inquiry/request-information path | Public header/footer | None |

## 3. Authentication and business onboarding

Detailed normal, failure and recovery states for these proposed authentication pages are specified in [Authentication Screens](./authentication-screens.md) and [Authentication Flows](./authentication-flows.md).

| Page ID | Parent page | Proposed route | Access requirement | Primary purpose | Navigation placement | Relevant child pages |
|---|---|---|---|---|---|---|
| AUTH-01 | None | `/login` | Public; rate-limited; no account enumeration | Sign in with approved local or OIDC methods | Public access entry | AUTH-02, AUTH-03 |
| AUTH-02 | AUTH-01 | `/auth/callback` | Public callback; validate OIDC state/nonce | Complete identity-provider callback and establish session | System callback, not primary navigation | ONB-01, ORG-01 |
| AUTH-03 | AUTH-01 | `/recover` | Public; generic response | Begin account recovery | Sign-in assistance | AUTH-04 |
| AUTH-04 | AUTH-03 | `/recover/confirm` | Public with valid single-use proof | Confirm recovery and establish a new session | Recovery flow | ORG-01 |
| AUTH-05 | AUTH-01 | `/verify` | Authenticated/unverified identity or single-use proof | Verify email/contact as required | Onboarding checkpoint | ONB-01 |
| AUTH-06 | None | `/invite/:inviteCode` | Public exchange; valid single-use tenant/role-bound invitation | Accept an organization invitation | Invitation link | AUTH-01, ORG-02 |
| ONB-01 | None | `/setup/organization` | Authenticated verified user with organization-create/setup capability | Create the initial organization and establish first Owner membership | First-run setup | ONB-02, ONB-03 |
| ONB-02 | ONB-01 | `/setup/organization/profile` | Organization setup capability | Enter supported organization/business profile | Setup stepper | ONB-03, ONB-04 |
| ONB-03 | ONB-02 | `/setup/organization/members` | Membership-invite capability | Invite initial team members with allowed role/scope | Setup stepper; later Settings | ONB-04 |
| ONB-04 | ONB-03 | `/setup/complete` | Active organization membership | Confirm setup and guide the first authorized action | Setup completion | DOC-01, DASH-01 |
| ORG-01 | AUTH-01 / ONB-04 | `/workspaces` | Authenticated user with multiple active organization memberships | Select among authorized organizations | Organization chooser; only when needed | DASH-01 |

## 4. Customer workspace and operational pages

| Page ID | Parent page | Proposed route | Access requirement | Primary purpose | Navigation placement | Relevant child pages |
|---|---|---|---|---|---|---|
| DASH-01 | ORG-01 / ONB-04 | `/t/:tenantSlug/dashboard` | Active membership; dashboard data individually scoped | Summarize authorized work and reconciliation health; provide role-appropriate next steps | Primary: Overview | DOC-01, PUR-01, DEL-01, PAY-01, REC-01, EXC-01, TASK-01, RPT-01 |
| DOC-01 | DASH-01 | `/t/:tenantSlug/documents` | `document.read` | Browse/search inbox and processing state (DocumentHub) | Primary: Documents | DOC-02, DOC-03, DOC-04 |
| DOC-02 | DOC-01 | `/t/:tenantSlug/documents/upload` | `document.upload`; upload policy/quota | Upload files or initiate supported intake; show destination and progress | Documents; quick action | DOC-03 |
| DOC-03 | DOC-01 / DOC-02 | `/t/:tenantSlug/documents/:documentId` | Tenant/resource-scoped `document.read`; field masking | View source, processing state, linked evidence and versions | Documents; linked from domain records | DOC-04, EV-01 |
| DOC-04 | DOC-03 | `/t/:tenantSlug/documents/:documentId/review` | `extraction.correct` or assigned review capability | Compare source with extracted fields, correct into a new version (TruthOCR) | Contextual action in Documents | None |
| PUR-01 | DASH-01 | `/t/:tenantSlug/purchasing` | At least one supplier/procurement/invoice capability | Provide shallow entry to suppliers, POs and invoices | Primary: Purchasing | SUP-01, PUR-02, PUR-03 |
| SUP-01 | PUR-01 | `/t/:tenantSlug/suppliers` | `partner.read` with tenant/entity scope | Search and browse supplier records/aliases | Purchasing > Suppliers | SUP-02 |
| SUP-02 | SUP-01 | `/t/:tenantSlug/suppliers/:supplierId` | Scoped `partner.read`; field authorization | Review supplier identity, aliases and linked purchasing evidence | Purchasing > Suppliers | PUR-02, PUR-03, DOC-03 |
| CUS-01 | Future customer module | `/t/:tenantSlug/customers` | V1.5 AR/O2C capability; not V1 | Browse customer records for AR workflows | Future Purchasing/Receivables area; not visible in V1 | CUS-02 |
| CUS-02 | CUS-01 | `/t/:tenantSlug/customers/:customerId` | V1.5 customer-read capability | Review customer profile and future receivable evidence | Future customer detail | None |
| PUR-02 | PUR-01 | `/t/:tenantSlug/purchase-orders` | Procurement-read or supported PO import capability | Browse/import POs and identify order evidence | Purchasing > Purchase orders | PUR-04, DOC-03 |
| PUR-03 | PUR-01 | `/t/:tenantSlug/invoices` | Invoice/financial read capability; field filtering | Browse supplier invoices and processing/reconciliation states | Purchasing > Invoices | PUR-04, DOC-03, REC-02 |
| PUR-04 | PUR-02 / PUR-03 | `/t/:tenantSlug/purchase-orders/:purchaseOrderId` or `/t/:tenantSlug/invoices/:invoiceId` | Tenant/resource-specific read capability; financial fields scoped | Review PO/invoice detail, lines, source and related evidence | Purchasing detail | DOC-03, DEL-03, REC-02, EXC-02 |
| DEL-01 | DASH-01 | `/t/:tenantSlug/deliveries` | `delivery.read` within entity/branch scope | Find delivery evidence and receipt records | Primary: Deliveries | DEL-02, DEL-03 |
| DEL-02 | DEL-01 / assigned task | `/t/:tenantSlug/deliveries/capture` | `delivery.capture` or assigned receiver scope; receiver-safe payload | Capture/upload delivery evidence on responsive web | Deliveries; receiver quick action | None |
| DEL-03 | DEL-01 | `/t/:tenantSlug/deliveries/:deliveryId` | Scoped delivery-read; field masking | Review evidence and recorded quantities/receipt separately | Deliveries detail; linked from PO/invoice | DOC-03, PUR-04, REC-02 |
| PAY-01 | DASH-01 | `/t/:tenantSlug/bank-imports` | Financial/import capability; bank fields scoped | Browse bank import history and statuses | Primary: Payments | PAY-02, PAY-03 |
| PAY-02 | PAY-01 | `/t/:tenantSlug/bank-imports/new` | Bank import capability and tenant policy | Upload CSV/OFX, map columns and confirm import | Payments; quick action | None |
| PAY-03 | PAY-01 | `/t/:tenantSlug/bank-imports/:importId` | Scoped finance/import read; sensitive field policy | Review import results, rejected rows and imported transactions | Payments detail | REC-01, PAY-04 |
| PAY-04 | PAY-03 / REC-02 | `/t/:tenantSlug/bank-transactions/:transactionId` | `financial.read` plus sensitive bank-data capability as required | Inspect one imported row and its recorded links | Payments; linked from Reconciliation | REC-02, EXC-02 |
| REC-01 | DASH-01 | `/t/:tenantSlug/reconciliation` | Reconciliation-read capability; tenant/entity scope | Review match queue and overall outcomes | Primary: Reconciliation | REC-02, PAY-01, PUR-03 |
| REC-02 | REC-01 | `/t/:tenantSlug/reconciliation/:matchId` | Resource-scoped reconciliation-read; decision/allocation actions separately authorized | Inspect candidates, evidence, decision history and authorized allocation controls | Reconciliation detail; linked from records | DOC-03, DEL-03, PAY-04, EXC-02 |
| EXC-01 | DASH-01 | `/t/:tenantSlug/exceptions` | Exception-read capability; scoped records/fields | Triage duplicates, variances, missing or conflicting evidence | Primary: Exceptions | EXC-02 |
| EXC-02 | EXC-01 | `/t/:tenantSlug/exceptions/:exceptionId` | Exception-review capability; assignment/resolve/waive individually authorized | Investigate with evidence, notes, assignment and resolution/approval proposal | Exceptions detail; linked from Tasks | DOC-03, REC-02, TASK-02 |
| TASK-01 | DASH-01 | `/t/:tenantSlug/workflow-tasks` | Active membership and eligible-task scope | List work assigned/available to the current actor | Primary: Tasks | TASK-02 |
| TASK-02 | TASK-01 | `/t/:tenantSlug/approvals/:approvalId` | Approval-read; decision requires current approval capability, SoD and state checks | Review request/evidence and record allowed decision with reason | Tasks > Approvals | EXC-02, EV-01 |
| RPT-01 | DASH-01 | `/t/:tenantSlug/reports` | `report.read`; role/field-scoped aggregates | View core reconciliation health and authorized summary reports | Primary: Reports & Audit | RPT-02, EV-02 |
| RPT-02 | RPT-01 | `/t/:tenantSlug/audit` | `audit.read` or explicit auditor grant scope | Search/view chronological audit history | Reports & Audit | EV-02 |
| EV-01 | DOC-03 / RPT-02 / AUD-02 | `/t/:tenantSlug/evidence/:evidenceId` (route proposal) | Explicit resource/evidence authorization | Navigate a linked source/version and its provenance (EvidenceVault concept) | Contextual; not a separate primary nav item | None |
| EV-02 | RPT-01 | `/t/:tenantSlug/exports` | `export.create` / `export.read`; reauthorize at generation and download | Request/view evidence package or CSV export; inspect scope, status, expiry | Reports & Audit | EV-03 |
| EV-03 | EV-02 | `/t/:tenantSlug/exports/:exportId` | Export owner/authorized recipient; current membership and field scope rechecked | View export status and download only while authorized/valid | Reports & Audit detail | EV-01 |

## 5. Global, profile and settings entry points

| Page ID | Parent page | Proposed route | Access requirement | Primary purpose | Navigation placement | Relevant child pages |
|---|---|---|---|---|---|---|
| NOT-01 | Workspace shell | `/t/:tenantSlug/notifications` (or shell notification center) | Authenticated membership; each linked target separately authorized | Review durable in-app task and processing notifications | Global bell / menu | TASK-01, DOC-01, EV-02 |
| PROF-01 | Workspace shell | `/profile` | Authenticated user; own profile only | Manage own display/contact preferences and identity context | Global profile menu | PROF-02 |
| PROF-02 | PROF-01 | `/profile/security` | Authenticated user; step-up authentication for sensitive changes | Review own sessions and supported security controls | Profile menu | AUTH-03 |
| SET-01 | DASH-01 | `/t/:tenantSlug/settings` | `organization.read` or applicable settings capability | Landing/index for available organization settings | Settings; visible only when useful/authorized | SET-02, SET-03, SET-04, SET-05, SET-06 |
| SET-02 | SET-01 | `/t/:tenantSlug/settings/profile` | `organization.configure`; non-financial fields only | View/update supported organization profile | Settings > Organization | None |
| SET-03 | SET-01 | `/t/:tenantSlug/settings/members` | Membership read/invite/manage capability per action | Invite, review, revoke or change members within grant ceiling | Settings > Members | None |
| SET-04 | SET-01 | `/t/:tenantSlug/settings/roles` | Role-assignment capability and grant ceiling | Review/assign supported role templates and scope | Settings > Roles; omit if not tenant-configurable | None |
| SET-05 | SET-01 | `/t/:tenantSlug/settings/workflows` | `workflow.configure` for explicitly shipped V1 settings | Configure limited approved workflow/approval preferences | Settings > Workflow; conditional, no general rule builder | None |
| SET-06 | SET-01 | `/t/:tenantSlug/settings/integrations` | `integration.manage`; provider/channel individually enabled | View/manage only supported integration status and consent/configuration | Settings > Integrations; conditional | None |

## 6. Restricted auditor, errors and staff operations

| Page ID | Parent page | Proposed route | Access requirement | Primary purpose | Navigation placement | Relevant child pages |
|---|---|---|---|---|---|---|
| AUD-01 | None | `/external/audit/:grant` then clean redirect | Valid, unexpired, unrevoked, scoped grant; exchange only | Exchange a grant for restricted read-only session; remove credential from URL | Email/shared link; never normal tenant nav | AUD-02 |
| AUD-02 | AUD-01 | `/external/audit/view` | Active auditor session; explicitly shared record scope | Review shared evidence, versions and approval/audit timeline | Separate auditor shell | AUD-03 |
| AUD-03 | AUD-02 | `/external/audit/exports/:exportId` | Explicit export grant; recheck expiry/revocation | Download permitted audit package | Auditor evidence view | None |
| SYS-01 | Any route | `*` | Public-safe fallback; no resource existence leakage | Show not found for missing or intentionally indistinguishable inaccessible routes | System route | None |
| SYS-02 | Protected route | Route-level forbidden/no-access view | Authenticated but unauthorized or out of scope | Explain access is unavailable and provide safe navigation | System route | SYS-01 |
| SYS-03 | Any route | Route-level error boundary / service error | No additional access; sanitize details | Explain recoverable/unrecoverable load failure and correlation ID | System route | SYS-01 |
| ADM-01 | Separate staff application | Staff route TBD; not under `/t/:tenantSlug` | Staff identity; least privilege; no default tenant data | Operate approved platform health, quota and lifecycle tasks | Separate staff navigation | ADM-02 |
| ADM-02 | ADM-01 | Staff support-grant workflow TBD | `platform.support.grant`, time limit, justification and audit; dual control where required | Grant narrowly scoped support access when explicitly approved | Staff-only | None |

## 7. Coverage and release notes

- Every V1 feature family in the PRD has a page or interaction entry point above. Upload, capture, import, extraction correction, match decision, exception investigation, approval, audit and export also have contextual entry points.
- TruthOCR is represented as a document-review page, not an independent navigation tree. EvidenceVault is represented by evidence links, audit history and export pages.
- Customer management and customer receivables are future pages because V1 explicitly excludes AR/O2C. The customer API model does not itself approve a V1 UI.
- Marketing pages are candidates only; the current product documents do not approve marketing content, pricing, or a marketing domain.
- Platform administration is not part of the customer app. Only the user/organization administrative surfaces needed for approved V1 management appear in the tenant workspace.
- Update this inventory when requirements or the canonical route specification change; do not silently activate a deferred page because it appears here.

## 8. Related documents

- [Application Sitemap](./sitemap.md)
- [Route Hierarchy](./route-hierarchy.md)
- [Information Architecture](./information-architecture.md)
- [Navigation Hierarchy](./navigation-hierarchy.md)
- [Frontend Routing Specification](../architecture/frontend-routing-specification.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)
- [InvoiceTruth PRD](../InvoiceTruth_PRD_v1.0.md)

