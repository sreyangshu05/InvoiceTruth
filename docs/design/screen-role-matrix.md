# InvoiceTruth Screen Role Matrix

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-006 - Complete Screen Inventory & Design Specification  
**Status:** Proposed navigation/interaction matrix; API authorization remains authoritative  
**Date:** 2026-12-01

## 1. Purpose and notation

This matrix describes likely visibility and action affordances for documented screen families. It is not a substitute for the [Authorization Matrix](../architecture/authorization-matrix.md) or [Role and Permission Model](../architecture/role-permission-model.md). Actual authorization is resolved per actor, tenant, entity/branch, resource, action, field, state, SoD and current policy on the server.

**Codes**

- **V** — may view when capability and resource scope authorize.
- **C** — may create/submit the screen's narrowly defined action when separately authorized.
- **E** — may edit/correct through the owning versioned workflow when separately authorized.
- **D** — may make an approval/financial decision only when individually eligible and SoD permits.
- **R** — read-only, scoped access only.
- **—** — no default visibility/access; an additional explicit capability may still grant limited access.
- **F** — public.
- **S** — separate platform staff identity/application.

A code never grants access by itself. A menu item may be omitted if no child destination/action is authorized. Direct route/API requests must still be denied if unauthorized.

## 2. Role abbreviations

| Abbreviation | Default role profile |
|---|---|
| Owner | Organization Owner, still subject to SoD and policy |
| Org Admin | Administrative capabilities only; not financial superuser |
| Finance | Finance Manager |
| Bookkeeper | Bookkeeper |
| Accountant | Accountant/CA with granted tenant scope |
| Procurement | Procurement role |
| Receiver | Branch/entity-scoped capture-only role |
| Auditor | Time-bound external read-only grant |
| Platform | Separate platform staff identity/role |
| Public | Unauthenticated site visitor |
| Future AR | Future customer/AR manager after release approval |

## 3. Screen access and action matrix

| Screen family / IDs | Owner | Org Admin | Finance | Bookkeeper | Accountant | Procurement | Receiver | Auditor | Platform | Public / Future |
|---|---|---|---|---|---|---|---|---|---|---|
| Public marketing PUB-01–07 | F | F | F | F | F | F | F | F | F | F |
| Authentication AUTH-01–06 | C/V own identity | C/V own identity | C/V own identity | C/V own identity | C/V own identity | C/V own identity | C/V own identity | R grant flow only | C/V staff identity separately | F where flow permits |
| Onboarding ONB-01–04 | C/V | C/V only if initial authorized creator | C/V if granted | — by default | C/V if granted | — by default | — | — | S; no tenant data by default | Public invite acceptance only |
| Workspace chooser ORG-01 | V memberships | V memberships | V memberships | V memberships | V memberships | V memberships | V memberships | — | S staff app | — |
| Overview DASH-01 | V | V admin-safe summaries | V financial summaries | V assigned/task summaries | V granted summaries | V procurement summaries | V capture tasks only if configured | — | S, no default customer view | — |
| Documents list/upload/detail DOC-01–03 | V/C | V/C only if capability | V/C | V/C | V/C | V/C in scope | C capture-only/assigned safe documents | R explicitly shared records | S only by support grant | — |
| Extraction review DOC-04 | V/E | — by default | V/E if granted | V/E | V/E if granted | V/E if assigned | — | R source/history only if shared | S only by support grant | — |
| Purchasing landing/PO/invoice PUR-01–04 | V/E if granted | — finance data by default | V/E | V/E | V/E if granted | V/E in procurement scope | — price/invoice views | R if explicitly shared | S only by support grant | — |
| Supplier directory/detail SUP-01–02 | V/E | — by default | V/E | V/E | V/E | V/E in scope | — by default | R if shared | S only by support grant | — |
| Customer screens CUS-01–02 | — V1 | — V1 | — V1 | — V1 | — V1 | — V1 | — V1 | — V1 | Future AR only, V1.5 |
| Delivery list/detail DEL-01/03 | V | — by default | V | V | V if granted | V/E | V assigned, masked | R if shared | S only by support grant | — |
| Delivery capture DEL-02 | C if granted | — by default | C if assigned | C if assigned | C if assigned | C | C assigned capture-only | — | S only by support grant | — |
| Payments/bank import PAY-01–04 | V/C if granted | — by default | V/C | V/C if granted | V/C if granted | — by default | — no bank data | R only if explicitly shared | S only by support grant | — |
| Reconciliation REC-01–02 | V/D if granted | — by default | V/D if policy permits | V/E; D only if explicitly eligible | V/E; D if eligible | V/E for procurement decisions | — | R if shared | S only by support grant | — |
| Exceptions/investigation EXC-01–02 | V/E/D if eligible | — financial decision by default | V/E/D if eligible | V/E; D if eligible | V/E; D if eligible | V/E for assigned categories | C evidence only if explicitly assigned | R if shared | S only by support grant | — |
| Tasks/approval TASK-01–02 | V/D if assigned and eligible | V/D only with explicit capability | V/D | V assigned tasks; D only if policy permits | V/D if eligible | V/D for assigned procurement stage | V assigned capture tasks; no financial approval | — | S staff tasks separate | — |
| Reports RPT-01 | V | — financial reports by default | V | V if granted | V | V scoped if granted | — financial summaries | R approved shared report only | S separate operational metrics | — |
| Audit/evidence RPT-02, EV-01 | V | V within admin-safe scope | V | V within granted scope | V | V within granted scope | R only safe/assigned evidence | R explicit grant only | S only support grant; staff audit separate | — |
| Export request/status EV-02–03 | C/V if granted | C/V only explicit export grant | C/V | C/V if granted | C/V | — by default | — | R/download only explicit grant | S support/export operations separately | — |
| Notifications NOT-01 | V own | V own | V own | V own | V own | V own | V own safe tasks | V own grant notifications | V own staff notifications | — |
| Personal profile/security PROF-01–02 | V/E own | V/E own | V/E own | V/E own | V/E own | V/E own | V/E own | V/E own restricted identity | V/E own staff identity separately | — |
| Org settings index/profile SET-01/02 | V/E if granted | V/E non-financial settings | V/E only granted settings | — by default | V/E if granted | V/E procurement settings if granted | — | — | S staff app | — |
| Members/roles SET-03/04 | V/E within grant ceiling | V/E within grant ceiling | — by default | — | — by default | — | — | — | S staff identity operations separate | — |
| Workflow/integration settings SET-05/06 | V/E if granted | E only explicit capability | V/E if granted | — | — by default | — | — | — | S operations only, no tenant config by default | — |
| Auditor experience AUD-01–03 | — unless separate auditor grant | — | — unless separate grant | — unless separate grant | — unless separate grant | — | — | R explicit scope | S; cannot impersonate by default | Public grant exchange only |
| System routes SYS-01–03 | V safe response | V safe response | V safe response | V safe response | V safe response | V safe response | V safe response | V safe restricted response | V safe response | V safe response |
| Platform admin ADM-01–02 | — | — | — | — | — | — | — | — | S least privilege | — |

## 4. Mandatory field and action constraints

1. **Receiver blind receiving:** Unit prices, supplier rates, invoice totals and bank balances are omitted from API responses, search results, counts/facets where sensitive, exports, notifications, and rendered screens. A hidden column is not sufficient.
2. **Auditor read-only:** Only explicit shared resources, audit events and approved downloads are visible. No create/edit/delete, approval, assignment, tenant switching, or broad discovery. Grant expiry/revocation clears cached evidence.
3. **Organization Admin:** Membership/settings visibility does not grant financial read or approval by implication. Export capability is explicit, scoped and auditable.
4. **Owner:** Does not bypass tenant isolation, source immutability, SoD, approval requirements, or current state validation.
5. **Approval:** A user must be eligible for that approval slot at decision time; requester/editor conflicts and concurrent decisions are rechecked server-side.
6. **Create/edit:** Capability is per action and resource. Ability to view a source does not imply permission to correct extraction, resolve discrepancy, allocate payment or change membership.
7. **Platform staff:** Separate identity and app; no standing customer financial access. Support access requires a reason/ticket-bound, time-limited, tenant-scoped grant and audit.
8. **Public pages:** Pricing, security claims, legal text and lead/contact collection remain disabled until product/legal approval.
9. **Future screens:** Customer/AR pages, multi-entity switching, accounting connectors, advanced workflow builder, live bank feeds, payment execution and unsupported partial allocation remain absent from V1.

## 5. Roles to screen coverage

| Role | Primary screens | Restricted screens/fields |
|---|---|---|
| Owner | Overview, Purchasing, Reconciliation, Exceptions, Tasks, Reports & Audit, Settings | Cannot override SoD or access cross-tenant data; financial actions still capability/state gated |
| Organization Admin | Overview (admin-safe), Members, authorized Settings | No default financial read, approval or export |
| Finance Manager | Overview, Payments, Reconciliation, Exceptions, Tasks/Approvals, Reports & Audit | Decisions depend on policy, assignment, target version and SoD |
| Bookkeeper | Documents, extraction review, Purchasing, Payments/import, Reconciliation, Exceptions, Tasks, audit/export if granted | Data correction does not imply approval or payment execution |
| Accountant/CA | Scoped Documents, Purchasing, Reconciliation, Reports & Audit, permitted exports | Multiple-entity practice switcher is V1.5; access to each tenant independently granted |
| Procurement | Suppliers, POs, Deliveries, related Exceptions/Tasks | No bank balances or broad financial approval by default |
| Receiver | Assigned capture, safe delivery status | No pricing, invoice totals or bank data; no approval/financial action |
| Auditor | External audit evidence/timeline/download | Time-bound, read-only, explicit resource scope; no tenant administration |
| Platform Administrator | Separate operational console and support-grant workflow | No default tenant data; no customer financial approval |

## 6. Related documents

- [Screen Inventory](./screen-inventory.md)
- [Screen Specifications](./screen-specifications.md)
- [Page Inventory](./page-inventory.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Frontend Routing Specification](../architecture/frontend-routing-specification.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)

