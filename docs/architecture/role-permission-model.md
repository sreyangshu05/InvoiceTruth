# InvoiceTruth Role and Permission Model

**Phase:** 01 - System Architecture  
**Prompt:** P01-016 - Authentication & Authorization Architecture  
**Status:** Proposed role model for review  
**Date:** 2026-11-30

## 1. Model

Use tenant-scoped RBAC for stable job responsibilities, combined with resource attributes and explicit domain policy for entity/branch scope, record state, financial thresholds, field masking and segregation of duties. Roles grant capability ceilings; the active resource, tenant membership and business policy determine whether a particular operation is allowed. No role, including Owner, bypasses tenant isolation, source-module validation, mandatory audit, or applicable SoD.

Represent authorization as:

`allow = active_identity AND active_membership AND capability(role) AND resource_scope AND state_policy AND field_policy AND SoD/policy_gates`

Default is deny. Do not store roles as long-lived identity-provider claims or rely on UI navigation to enforce them. Resolve current role/capability from User Management for each protected operation or use a short-lived, revocable authorization context with invalidation on membership changes.

## 2. V1 role recommendation

P00-012 `FR-ORG-06` calls for six least-privilege templates plus a time-bound Auditor. Preserve those named templates as the V1 default catalog. Map requested job labels to these capabilities rather than creating duplicate role hierarchies. `Organization Admin` is a separate administrative capability bundle; it is not a financial superuser. Platform Administrator is a separate staff role outside tenant RBAC.

| Role / bundle | Release position | Intended capabilities | Explicit limits |
|---|---|---|---|
| **Owner** | V1 default | Own organization configuration, memberships/roles, financial oversight, approved exports and policy decisions; transfer ownership through a guarded flow | Still subject to SoD and action-specific approval rules; cannot access another tenant or rewrite audit history. |
| **Organization Admin** | Narrow V1 admin bundle where required | Manage invitations, membership lifecycle, session revocation and non-financial organization settings; may receive explicit `FR-GOV-04` export capabilities for approved export types | No general financial-read or approval authority by virtue of admin status. Each export still authorizes source rows/fields; role grants are limited to an explicit grant ceiling; Owner-only actions remain protected. |
| **Finance Manager** | V1 default | Financial dashboards, payment/reconciliation/discrepancy work, approval decisions and financial configuration expressly granted by policy | Cannot approve own covered work under SoD; cannot change identity-provider authentication proofs or platform policy. |
| **Bookkeeper** | V1 default | Upload/process documents, maintain assigned invoice/extraction data, bank imports and reconciliation work | Creation/editing does not imply approval; maker-checker prevents covered self-approval; financial data scope remains assigned. |
| **Accountant/CA** | V1 default | Read/review financial evidence, reconciliations, audit history and permitted accounting exports; make assigned corrections | No mutation where read-only auditor scope is used; external practice/entity access remains separately scoped and subject to `FR-ORG-03` priority. |
| **Procurement** (requested Procurement Manager) | V1 default | Supplier/PO records, procurement review, delivery/quantity discrepancy work and assigned workflow tasks | No bank balances or broad financial approval by default; amount/rate visibility only when the explicit capability allows it. |
| **Receiver** (requested Operations Employee) | V1 default | Branch-scoped capture of delivery/return evidence and permitted receipt quantities | Cannot query bank transactions, unit prices, supplier rates or invoice totals (`BR-13`); no financial approvals or broad document access. |
| **Auditor (Read-Only)** | V1 time-bound access | View only explicitly shared evidence, audit timeline and approved reports during the grant period | No create/update/delete, approval, assignment, role management or tenant-wide discovery; grant is revocable and expires automatically. |
| **Platform Administrator** | Separate staff identity; not tenant role | Platform health, quotas, feature gates and operational lifecycle actions assigned to staff role | No default tenant data access, no customer-session impersonation, no financial approval. Sensitive support requires a separate time-limited grant. |

Do not assume the separately named `Operations Employee`, `Procurement Manager`, or `Accountant` requires an additional role template: map them to Receiver, Procurement, and Accountant/CA respectively, then assign narrow scope. Add specialized templates (e.g. AR Manager) only when product scope and a distinct permission set are approved.

## 3. Capability catalog

Capabilities are stable action names enforced by server-side use cases. This is a recommended initial vocabulary; changes are versioned and reviewed with the authorization matrix.

| Capability | Scope and action |
|---|---|
| `identity.manage_own` | Manage own verified contact, sessions, MFA and linked identities after required reauthentication. |
| `organization.read`, `organization.configure`, `organization.create` | Read/configure the active tenant or perform verified organization bootstrap. |
| `membership.read`, `membership.invite`, `membership.accept_invitation`, `membership.manage`, `membership.transfer_owner` | List/invite/accept/change/remove memberships, assign within grant ceiling, or transfer ownership. |
| `document.upload`, `document.read`, `document.manage`, `extraction.correct` | Ingest, view, manage document lifecycle, or create attributed extraction corrections. |
| `partner.read`, `partner.manage` | Read/maintain supplier and customer records within tenant/entity scope. |
| `procurement.manage`, `delivery.capture`, `delivery.manage` | Maintain purchase records or capture/manage delivery evidence within assigned branch/entity. |
| `financial.read`, `payment.read_sensitive` | Read financial data; sensitive bank/payment information requires the more restrictive capability. |
| `payment.manage`, `allocation.manage`, `financial.adjust` | Create/import payment records, allocate funds or apply approved financial adjustments through owning modules. |
| `reconciliation.run`, `reconciliation.decide`, `discrepancy.investigate`, `discrepancy.resolve`, `discrepancy.waive` | Evaluate evidence, investigate and resolve exceptions; waiver remains a separately guarded action. |
| `approval.request`, `approval.decide`, `approval.delegate` | Request or decide a specific action under a versioned approval policy; delegation is explicit and bounded. |
| `workflow.configure`, `policy.configure` | Configure supported tenant workflow/approval parameters, with publication and audit controls. |
| `report.read`, `export.create`, `export.read`, `audit.read` | Read scoped reports, create/retrieve allowed exports, or view permitted immutable audit history. |
| `integration.manage`, `retention.manage`, `tenant.offboard` | Manage tenant integrations, retention/legal-hold policy or an approved tenant offboarding workflow. |
| `platform.policy.manage`, `platform.tenant.manage`, `platform.support.grant` | Staff-only platform operations, tenant lifecycle controls and time-bound support-grant administration. |
| `service.<domain>.execute` | Workload identity action for a named module/worker; never granted to an interactive user role. |

Do not create a generic `admin.*` wildcard or infer capabilities from display names. Sensitive capabilities can require MFA, approval, SoD, reason codes, scope or a second actor even when the role has the capability.

## 4. Membership, scope, and change lifecycle

- A user may have independent memberships in multiple tenants; role assignments are tenant-specific and may be further limited to legal entity and branch.
- An invitation captures the exact role/capability bundle and scope that is granted on acceptance. Invitation tokens are single-use and expire after 72 hours.
- Role grants follow least privilege and a grant ceiling: an administrator cannot grant permissions they do not hold authority to delegate, grant themselves elevated capabilities, or create an unreviewed privilege path.
- Role change, suspension, membership removal and organization suspension take effect immediately in authorization decisions and revoke affected sessions within 60 seconds as required by `FR-ORG-05`.
- Membership removal, account suspension, role downgrade and ownership transfer do not delete the user's historical authorship, approvals, documents or audit records.
- Never remove/deactivate the last active Owner; use an explicit ownership transfer with confirmation, authorization and audit.
- Special Auditor links are separate, time-bound, revocable grants, not a persistent tenant role or a broad shareable bearer URL.

## 5. Segregation of duties and elevated access

- Enforce `BR-07`: when SoD is enabled, the user who ingested or manually edited an invoice cannot approve a discrepancy waiver or covered high-value authorization on that invoice.
- Evaluate SoD using stable actor identity and append-only creator/editor provenance, not current email or displayed user name.
- Requesting, creating, editing, approving and executing are separate capabilities. An approval does not grant permission to execute a domain command; the owning module rechecks the approved target/version and current actor authority.
- A configured approval policy may require a distinct checker, sequential stages, quorum, threshold, reason and step-up MFA. Owner status does not nullify those policy checks.
- Platform support access is JIT and distinct from customer roles; it does not confer approval authority. Emergency access is explicitly scoped, time-limited, justified and audited.

## 6. Data masking and tenant boundaries

- Tenant scope is mandatory for every capability; entity/branch scope is an additional intersection, not a substitute.
- `Receiver` must never receive unit prices, invoice totals, supplier rates or bank balances in UI payloads, APIs, search, exports, notifications or generated files.
- `Auditor (Read-Only)` can access only evidence explicitly shared for the grant and cannot mutate any record, as required by `FR-ORG-06` and `FR-GOV-03`.
- Organization Admin is an administrative bundle, not a role that bypasses these restrictions.
- Platform Administrator operates under separate staff identity and receives no tenant capability unless an explicit support grant is issued.
- Apply access policy in application/use-case code and at repository/database, object-storage, search, cache, worker and export boundaries. RLS and tenant-aware repositories are defense in depth, not replacements for authorization.

## 7. Related documents

- [Authentication Architecture](./authentication-architecture.md)
- [Authorization Matrix](./authorization-matrix.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Financial Business Rules](./financial-business-rules.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
