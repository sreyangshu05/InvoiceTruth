# InvoiceTruth Application Sitemap

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-004 - Complete Application Sitemap  
**Status:** Proposed sitemap; release and stakeholder approval pending  
**Date:** 2026-12-01

## 1. Scope and route conventions

This sitemap identifies screen and interaction entry points for the product capabilities in the PRD and architecture. It distinguishes V1 screens from deferred or unapproved experiences; a listed future page is not a commitment to ship it.

The current frontend routing specification defines `/` as an application session resolver, not a marketing home page. To avoid a route collision, the public marketing site below is a **separate-origin proposal** (domain and ownership TBD). Customer application routes remain on the application origin and use the proposed `/t/:tenantSlug` organization workspace prefix. Route names are proposals; server authorization, not the URL or menu, determines access.

**Release labels**

- **V1** — required or supported by the current MVP definition.
- **V1 conditional** — only expose when the relevant capability/channel is implemented and approved.
- **V1.5** — explicitly deferred capability.
- **TBD** — requested sitemap surface with no approved product requirement or implementation commitment.
- **Staff-only** — separate platform identity/application boundary; not customer organization navigation.

`DocumentHub`, `TruthOCR`, and `EvidenceVault` are treated as conceptual capability names, not separate products or top-level navigation destinations. They map to Documents, extraction review, and evidence/audit views respectively.

## 2. Sitemap

```text
PUBLIC MARKETING SITE (separate origin; TBD)
├── Home
├── Product overview
├── Features
├── Industry solutions
├── Pricing (commercial approval required)
├── Integrations (verified availability only)
├── Security (security/legal approval required)
├── About (verified company details only)
├── Contact (operational contact path required)
├── FAQ
├── Sign in -> application origin
├── Registration -> application origin, only if approved
└── Legal
    ├── Privacy notice
    └── Terms of service

CUSTOMER APPLICATION (application origin)
├── Public identity and access
│   ├── Sign in
│   ├── Registration (policy/route TBD; may be invitation-only)
│   ├── Authentication callback
│   ├── Account recovery
│   ├── Email verification
│   └── Accept organization invitation
├── First-run onboarding
│   ├── Create organization
│   ├── Organization profile
│   ├── Invite members
│   └── Setup checklist / first document
├── Workspace chooser (only for multiple authorized memberships)
└── Organization workspace /t/:tenantSlug
    ├── Overview
    ├── Documents (DocumentHub)
    │   ├── Inbox and search
    │   ├── Upload
    │   ├── Document detail / source and evidence
    │   └── Extraction review (TruthOCR)
    ├── Purchasing
    │   ├── Suppliers
    │   ├── Purchase orders
    │   └── Supplier invoices
    ├── Deliveries
    │   ├── Assigned capture
    │   ├── Delivery evidence list
    │   └── Delivery / goods receipt detail
    ├── Payments
    │   ├── Bank import history
    │   ├── CSV/OFX import and mapping
    │   └── Imported transaction detail
    ├── Reconciliation
    │   ├── Match overview / queue
    │   └── Match detail and evidence chain
    ├── Exceptions
    │   ├── Exception queue
    │   └── Investigation detail
    ├── Tasks
    │   ├── My assigned tasks
    │   └── Approval queue and decision detail
    ├── Reports & Audit (EvidenceVault)
    │   ├── Core reconciliation report
    │   ├── Audit timeline
    │   └── Export requests, status and authorized download
    ├── Notifications (global center / list)
    ├── User profile (global profile menu)
    └── Organization settings
        ├── Organization profile
        ├── Members and invitations
        ├── Roles and permissions (capability-gated)
        ├── Supported workflow preferences (if shipped)
        └── Enabled integrations (conditional)

RESTRICTED EXTERNAL AUDITOR EXPERIENCE (separate route group)
├── Grant exchange
└── Shared evidence and audit view
    ├── Explicitly shared records
    ├── Timeline
    └── Permitted export/download

FUTURE CUSTOMER EXPERIENCES (not active V1 routes)
├── Customer directory and customer detail (V1.5 AR/O2C)
├── Accounting connector management (V1.5)
├── Multi-entity accountant/practice switcher (V1.5)
├── Expanded partial fulfillment/returns (V1.5)
└── Live bank feed management (V2 target)

SEPARATE PLATFORM STAFF EXPERIENCE (staff-only; separate application)
├── Platform operations
├── Tenant lifecycle / quotas
└── Time-bound support grant administration
```

## 3. Requested feature coverage

| Requested area | Sitemap entry point | Release / treatment |
|---|---|---|
| Public marketing website | Separate-origin public site tree | TBD; the PRD/frontend architecture does not approve a V1 marketing site |
| Authentication | Sign in, callback, recovery, verification, invitation acceptance | V1 |
| Business onboarding | Organization creation/profile, invitations, setup checklist | V1 |
| Organization management | Workspace context; organization settings; membership and role pages | V1, capability-gated; multi-entity practice management deferred |
| Main dashboard | Workspace Overview | V1 |
| DocumentHub | Documents inbox/search, upload, document detail | V1; branded name is not a separate route/module |
| TruthOCR | Extraction review and correction within document detail | V1; not a separate top-level module |
| Supplier management | Purchasing / Suppliers and supplier detail | V1 |
| Customer management | Customer directory/detail | V1.5 AR/O2C; not active in V1 |
| Procurement | Purchasing / PO and supplier invoice work | V1 |
| Delivery verification | Deliveries / capture, evidence and goods-receipt detail | V1, with extended partial fulfillment in V1.5 |
| Payments | CSV/OFX imports, imported bank rows, focused AP matching | V1; no payment execution or live feed |
| Reconciliation | Queue/overview and match detail | V1 |
| Discrepancies | Exceptions queue and investigation | V1 |
| EvidenceVault | Audit timeline, evidence links and export flow | V1; remains a set of evidence views, not a second file store UI |
| Reports | Core reconciliation health and CSV export | V1 minimal |
| Integrations | Enabled integration configuration/status in Settings | Conditional; accounting OAuth connectors V1.5, no unrestricted third-party access |
| Notifications | Global in-app notification center and task links | V1; persistent in-app notifications only unless separately approved |
| User profile | Global profile menu and own account/security pages | V1 / authentication scope |
| Organization settings | Settings index and authorized subsections | V1, limited to approved configuration |
| Administration | Organization admin pages plus separate platform staff app | Customer settings V1; platform administration staff-only, outside tenant shell |

## 4. Access and route detail

The full page-level parent, route, access requirement, purpose, navigation placement and child-page inventory is in [Page Inventory](./page-inventory.md). The canonical route proposal and groupings are in [Route Hierarchy](./route-hierarchy.md).

Access is expressed through effective capabilities, tenant/resource scope, state policy and field authorization. Hiding a route is a clarity measure only. In particular:

- Receiver responses and views must omit unit prices, invoice totals and bank balances at the server/API boundary.
- Auditor access is time-bound, revocable and read-only; it cannot switch tenants or browse beyond its explicit grant.
- Organization administration does not imply financial approval or broad financial read.
- Platform staff have no default customer financial access.

See [Authorization Matrix](../architecture/authorization-matrix.md) and [Role and Permission Model](../architecture/role-permission-model.md).

## 5. Related documents

- [Page Inventory](./page-inventory.md)
- [Route Hierarchy](./route-hierarchy.md)
- [Information Architecture](./information-architecture.md)
- [Navigation Hierarchy](./navigation-hierarchy.md)
- [Frontend Routing Specification](../architecture/frontend-routing-specification.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)
- [InvoiceTruth PRD](../InvoiceTruth_PRD_v1.0.md)

