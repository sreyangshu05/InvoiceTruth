# InvoiceTruth Route Hierarchy

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-004 - Complete Application Sitemap  
**Status:** Proposed route hierarchy; frontend routing specification remains the canonical implementation input  
**Date:** 2026-12-01

## 1. Route and origin model

Use three clearly separated route spaces:

1. **Public marketing origin (TBD):** Public, informational pages only. This is not approved as a V1 product feature.
2. **Customer application origin:** Authentication, organization onboarding, and tenant workspace.
3. **Restricted/staff route spaces:** External auditor grant flow on a dedicated route group; platform staff operations in a separate application and identity boundary.

The existing route proposal uses `/` as a session-dependent application resolver. Therefore the proposed marketing home must not also claim the application origin's `/`. If a marketing site is approved, select a separate origin or revise the application route contract explicitly before implementation.

## 2. Route tree

```text
https://www.<domain>/                         [PUBLIC MARKETING - TBD]
├── /                                         Home
├── /product                                  Product overview
│   └── /ap-evidence                          AP evidence workflow
├── /security                                 Approved public security summary
├── /pricing                                  Pricing (approval required)
├── /resources                                Resources/help (TBD)
├── /contact                                  Contact/request information (TBD)
└── /legal
    ├── /privacy                              Approved privacy notice
    └── /terms                                Approved terms

https://app.<domain>/                         [CUSTOMER APPLICATION]
├── /                                         Resolve session / route
├── /login
├── /auth/callback
├── /recover
├── /recover/confirm
├── /verify
├── /invite/:inviteCode
├── /setup/organization
│   ├── /profile
│   ├── /members
│   └── /complete
├── /workspaces                               Only for multiple memberships
├── /t/:tenantSlug                            Tenant shell
│   ├── /dashboard                            Overview
│   ├── /documents
│   │   ├── /upload
│   │   └── /:documentId
│   │       └── /review
│   ├── /purchasing
│   ├── /suppliers
│   │   └── /:supplierId
│   ├── /purchase-orders
│   │   └── /:purchaseOrderId
│   ├── /invoices                              V1 invoice work; permission-scoped
│   │   └── /:invoiceId
│   ├── /deliveries
│   │   ├── /capture
│   │   └── /:deliveryId
│   ├── /bank-imports
│   │   ├── /new
│   │   └── /:importId
│   ├── /bank-transactions/:transactionId
│   ├── /reconciliation
│   │   └── /:matchId
│   ├── /exceptions
│   │   └── /:exceptionId
│   ├── /workflow-tasks
│   ├── /approvals
│   │   └── /:approvalId
│   ├── /reports
│   ├── /audit
│   ├── /exports
│   │   └── /:exportId
│   ├── /notifications                         Or global shell center
│   ├── /evidence/:evidenceId                  Contextual route; optional implementation
│   └── /settings
│       ├── /profile
│       ├── /members
│       ├── /roles
│       ├── /workflows                          Conditional on shipped settings
│       └── /integrations                       Conditional on enabled provider/channel
├── /profile
│   └── /security
└── *

https://app.<domain>/external/audit/:grant      [RESTRICTED AUDITOR EXCHANGE]
└── /external/audit/view
    └── /exports/:exportId

Future only (not active V1):
└── /t/:tenantSlug/customers[/:customerId]      AR/O2C, V1.5

Separate staff app (origin/path TBD):
├── /                                          Platform operations
└── /support-grants                            Staff-only, time-bound support workflow
```

The tree is a proposed URL hierarchy, not a requirement to create a route for every tab or interaction. Feature-local filters, tabs, dialogs and search states may be query parameters or local UI state when appropriate.

## 3. Route hierarchy and access inventory

For complete per-page parents, primary purposes, navigation placements and children, see [Page Inventory](./page-inventory.md). This compact map identifies the primary route groups and release boundary.

| Route group | Page family | Access model | Release |
|---|---|---|---|
| Public marketing origin | Home, product, security, pricing, legal, contact | Public content; claims/legal/pricing approved before release | TBD |
| `/login`, `/auth/*`, `/recover*`, `/verify` | Sign-in, identity callback, recovery and verification | Public-limited flows with rate limits, anti-enumeration, state/nonce validation | V1 |
| `/invite/:inviteCode` | Invitation acceptance | Single-use, expiring, tenant/role/scope-bound proof | V1 |
| `/setup/organization/*` | Organization onboarding | Authenticated verified user; create/setup/membership capability | V1 |
| `/workspaces` | Organization chooser | Active membership in each selectable organization | Conditional; only when multiple memberships exist |
| `/t/:tenantSlug/*` | Organization workspace | Active tenant membership plus current capability/resource/state/field checks on every operation | V1 except noted future routes |
| `/external/audit/*` | External auditor | Time-bound revocable explicit read-only grant; no tenant switch | V1 |
| Future `/customers*` | Customer/receivable UI | V1.5 AR/O2C permissions and scope | Not active V1 |
| Separate staff application | Platform administration | Staff identity and narrowly scoped staff capabilities | Staff-only; separate application |

## 4. Namespace and page-to-route mapping

| Sitemap concept | Route mapping | Implementation guidance |
|---|---|---|
| DocumentHub | `/t/:tenantSlug/documents*` | Use “Documents” in primary navigation; hub is the inbox/search/detail experience |
| TruthOCR | `/t/:tenantSlug/documents/:documentId/review` | Keep extraction review under the document; it is not a separate `/ocr` destination |
| EvidenceVault | `/t/:tenantSlug/audit`, `/exports*`, contextual evidence links | Evidence links and audit/export are distinct views; preserve source object identity and authorization |
| Supplier management | `/t/:tenantSlug/suppliers*` | Under Purchasing in navigation; canonical supplier detail can link into related documents |
| Customer management | `/t/:tenantSlug/customers*` | Route proposal only; hide until AR/O2C is approved and built |
| Procurement | `/t/:tenantSlug/purchase-orders*`, `/invoices*` | PO/invoice are related purchasing objects; extraction correction stays in Documents review |
| Delivery verification | `/t/:tenantSlug/deliveries*` | Separate capture, evidence and goods receipt states |
| Payments | `/t/:tenantSlug/bank-imports*`, `/bank-transactions*` | V1 CSV/OFX import; no payment execution or live bank-feed route |
| Reconciliation | `/t/:tenantSlug/reconciliation*` | Candidate, decision, allocation and settlement meanings stay distinct |
| Discrepancies | `/t/:tenantSlug/exceptions*` | Investigation is case-centric; approvals remain under workflow/approval routes |
| Integrations | `/t/:tenantSlug/settings/integrations` | Conditional settings view for actually enabled channels; accounting connectors are V1.5 |
| Notifications | `/t/:tenantSlug/notifications` or global overlay | Persistent work notifications; individual links reauthorize target |
| User profile | `/profile*` and profile menu | Own identity/security only; separate from tenant settings |
| Organization management | `/setup/organization*`, `/settings*`, `/workspaces` | Role/capability gated; single-organization V1, no practice consolidation |

## 5. URL state and safe identifiers

Bookmarkable, non-sensitive list state may use query parameters:

```text
/t/acme/documents?status=needs-review&cursor=...
/t/acme/exceptions?category=quantity-variance&assignee=me
/t/acme/reconciliation?state=unmatched&sort=updated-desc
```

These are illustrative only. Never place passwords, OIDC tokens, grant credentials, signed upload/download URLs, document text, email addresses, bank narration, financial amounts or other sensitive values in a route or query string. A workspace slug selects context but does not prove membership.

## 6. Authorization and route behavior requirements

- Resolve authenticated session and organization membership before rendering tenant content; do not flash data from a previously active user or tenant.
- Resolve effective capabilities from the server. Direct URL access to a hidden page must be denied by the API and handled by a safe forbidden/not-found state.
- Re-check tenant/resource authorization on detail pages, search, downloads, exports, notifications, and background results.
- Apply field masking before rendering and before search/count/export. Receiver pages must not receive restricted pricing, invoice totals or bank balances.
- For auditor grant exchange, validate grant, establish restricted session, remove grant from URL immediately, prevent third-party analytics on exchange, redact logs, and clear evidence cache at expiry/revocation.
- Give each route a page title, one main heading, accessible focus transition, loading/error/empty states and a safe return path.
- Use server-authoritative result for consequential actions; a route transition or button click is not proof of success.

## 7. Open route decisions

1. Whether marketing pages will be developed, their origin, owner and approved public claims.
2. Final public product naming: “DocumentHub,” “TruthOCR” and “EvidenceVault” remain conceptual labels until approved; preferred navigation labels remain Documents, Reconciliation, and Reports & Audit.
3. Whether a V1 invoice list/detail uses `/invoices` or remains nested under Purchasing; both must route into the canonical document extraction review rather than duplicate it.
4. Whether notifications have a dedicated page or only an accessible persistent center.
5. Whether the evidence object receives a dedicated route or remains an embedded panel/link within document, audit and reconciliation details.
6. Final platform staff application origin and routes; must remain separate from customer tenant navigation.

## 8. Related documents

- [Application Sitemap](./sitemap.md)
- [Page Inventory](./page-inventory.md)
- [Information Architecture](./information-architecture.md)
- [Navigation Hierarchy](./navigation-hierarchy.md)
- [Frontend Routing Specification](../architecture/frontend-routing-specification.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)
- [InvoiceTruth PRD](../InvoiceTruth_PRD_v1.0.md)

