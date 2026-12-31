# InvoiceTruth Screen Inventory

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-006 - Complete Screen Inventory & Design Specification  
**Status:** Proposed screen inventory; PRD and architecture approval gates remain open  
**Date:** 2026-12-01

## 1. Scope and conventions

This inventory identifies screens and interaction entry points for the documented InvoiceTruth product. It derives from the [P02-004 page inventory](./page-inventory.md), the [V1 MVP boundary](../P00-014-MVP-Definition-Feature-Prioritization.md), and the [frontend architecture](../architecture/frontend-architecture.md). It does not imply implementation exists or expand the approved product scope.

- **V1:** MVP screen/interaction.
- **V1 conditional:** Only show if the channel/capability is implemented and approved.
- **V1.5 / TBD / Staff:** Future, unapproved, or separate staff experience; not active V1 customer UI.
- Roles are capability profiles, not authorization proofs. Effective server-side permissions, tenant/entity/resource scope, state policy, and field masking apply to every read/action.
- Screen interaction and state behavior are specified in [Screen Specifications](./screen-specifications.md); the role map is in [Screen Role Matrix](./screen-role-matrix.md).
- Shared pages with tabs, drawers, or dialogs are identified as templates to avoid designing near-duplicate screens independently.

## 2. Public, identity, and onboarding screens

| Screen ID | Screen name | Route proposal | Release | User roles / audience | Main objective | Required data | Primary actions | Secondary actions | Template |
|---|---|---|---|---|---|---|---|---|---|
| PUB-01 | Marketing home | `www.<domain>/` | TBD | Public visitor | Explain product and direct visitor to approved information or sign-in | Approved product claims, navigation, contact/legal links | Navigate to product/sign-in | Pricing/contact if approved | T-Public |
| PUB-02 | Product overview | `/product` | TBD | Public visitor | Explain the AP evidence workflow | Approved feature/scope content | Explore workflow | Sign in/contact | T-Public |
| PUB-03 | AP evidence overview | `/product/ap-evidence` | TBD | Public visitor | Explain source-to-evidence chain without promising unsupported outcomes | Approved illustrative workflow | Navigate to product/sign-in | Read security/legal info | T-Public |
| PUB-04 | Public security summary | `/security` | TBD | Public visitor | Present approved security/privacy summary | Legal/security-approved claims | Navigate to privacy/contact | Read product info | T-Public |
| PUB-05 | Pricing | `/pricing` | TBD | Public visitor | Present approved plans | Approved plans, prices, terms | Contact/start signup if approved | Compare plan details | T-Public |
| PUB-06 | Legal pages | `/legal/privacy`, `/legal/terms` | TBD | Public visitor | Present approved privacy notice and terms | Legal-approved documents and effective dates | Open linked legal document | Return to marketing home | T-Public |
| PUB-07 | Contact / request information | `/contact` | TBD | Public visitor | Offer an approved inquiry route | Approved contact form fields and privacy notice | Submit inquiry | Return to product pages | T-Public |
| AUTH-01 | Sign in | `/login` | V1 | Unauthenticated user | Authenticate through approved identity flow | Approved identity options; safe return path | Continue sign-in | Recovery, help, invite acceptance | T-Auth |
| AUTH-02 | Identity callback | `/auth/callback` | V1 | System/provider callback | Validate callback and establish session | OIDC state/nonce result; no provider token exposed | Complete callback | Restart sign-in | T-System |
| AUTH-03 | Account recovery request | `/recover` | V1 if local login enabled | Unauthenticated user | Start generic account recovery | Contact identifier; rate-limit result | Request recovery | Return to sign-in | T-Auth |
| AUTH-04 | Recovery confirmation | `/recover/confirm` | V1 if local login enabled | User with valid single-use proof | Complete provider-owned recovery | One-time proof state; recovery outcome | Confirm recovery | Restart recovery | T-Auth |
| AUTH-05 | Contact verification | `/verify` | V1 | Authenticated unverified user | Verify required contact | Challenge status, masked destination, expiry | Verify/resend within policy | Sign out/help | T-Auth |
| AUTH-06 | Invitation acceptance | `/invite/:inviteCode` | V1 | Invitee with valid one-time link | Verify recipient and accept exact tenant/role scope | Invitation status, recipient hint, role/scope summary safe to reveal | Authenticate/accept | Decline or contact inviter | T-Auth |
| ONB-01 | Create organization | `/setup/organization` | V1 | Verified user with create capability | Create isolated organization and initial Owner membership | Organization display/legal name, slug candidate, provisioning status | Create organization | Cancel/sign out | T-Form |
| ONB-02 | Organization profile setup | `/setup/organization/profile` | V1 | Initial Owner / authorized admin | Configure supported business profile and base currency | Legal/trade name, jurisdiction, base currency, supported preset | Save and continue | Back, help | T-Form |
| ONB-03 | Invite initial team | `/setup/organization/members` | V1 | Initial Owner / membership administrator | Invite team with allowed role/scope | Contact, allowed role/scope, invite status | Send invite | Add another, skip, back | T-Form |
| ONB-04 | Setup completion | `/setup/complete` | V1 | Active organization member | Confirm setup and guide next supported action | Setup checklist, intake address if approved, membership state | Open Overview/upload | Invite or review setup | T-Confirmation |
| ORG-01 | Workspace chooser | `/workspaces` | Conditional V1 | Authenticated user with multiple memberships | Select an authorized organization | Eligible organization names/status only | Open workspace | Sign out | T-List |

## 3. Customer workspace screens

| Screen ID | Screen name | Route proposal | Release | User roles / audience | Main objective | Required data | Primary actions | Secondary actions | Template |
|---|---|---|---|---|---|---|---|---|---|
| DASH-01 | Overview dashboard | `/t/:tenantSlug/dashboard` | V1 | Owner, Finance, Bookkeeper, Procurement; Receiver only if useful/authorized | Summarize authorized work and route to next task | Role-filtered summaries, aging, task counts, freshness timestamps | Open actionable queue | Upload/import/continue task if allowed | T-Dashboard |
| DOC-01 | Document inbox and search | `/t/:tenantSlug/documents` | V1 | Document-read-capable members; Receiver only for assigned safe evidence | Find uploaded/source records by status and safe filters | Document reference/type/status/date/source, authorized search results | Open document, upload | Filter/sort, select safe batch action | T-List |
| DOC-02 | Upload documents | `/t/:tenantSlug/documents/upload` | V1 | Owner, Bookkeeper, Accountant, Procurement, Receiver per capability | Submit evidence to the correct tenant/entity | File metadata, destination, policy limits, upload/job status | Select/capture and upload | Remove/retake, cancel, retry safe failed item | T-Upload |
| DOC-03 | Document detail and source | `/t/:tenantSlug/documents/:documentId` | V1 | Resource-scoped Document, Finance, Procurement, Auditor | Inspect source, versions, processing, and linked evidence | Authorized original/preview, metadata, versions, processing status, links | Review extraction/open linked record | Download, reprocess, attach evidence if permitted | T-Record |
| DOC-04 | Extraction review (TruthOCR) | `/t/:tenantSlug/documents/:documentId/review` | V1 | Bookkeeper, Accountant, authorized Finance/Procurement | Compare source with extracted fields and save corrections | Source page/region, extracted fields, confidence/reasons, version | Save append-only correction / confirm reviewed values | Reclassify, leave unresolved, request evidence | T-Review |
| PUR-01 | Purchasing landing | `/t/:tenantSlug/purchasing` | V1 | Procurement, Bookkeeper, Accountant, Owner per capability | Provide shallow entry to suppliers, POs, invoices | Authorized counts and recently accessed purchasing work | Open supplier/PO/invoice list | Search or import supported record | T-ModuleLanding |
| SUP-01 | Supplier directory | `/t/:tenantSlug/suppliers` | V1 | Supplier-read-capable users | Find canonical supplier and aliases | Tenant-scoped supplier identity, aliases, safe status | Open/create supplier if granted | Search/filter, resolve suggestion | T-List |
| SUP-02 | Supplier detail / resolution | `/t/:tenantSlug/suppliers/:supplierId` | V1 | Supplier-read/manage capability | Inspect identity, aliases, and linked purchase evidence | Supplier identifiers within field scope; linked records/history | Edit allowed profile or resolve alias | Open related PO/invoice/document | T-Record |
| CUS-01 | Customer directory | `/t/:tenantSlug/customers` | V1.5 | Future AR/customer-read role | Browse customer records for AR | Customer identities and scoped receivable summaries | Search/open/create customer | Filter/export if approved | T-List |
| CUS-02 | Customer detail | `/t/:tenantSlug/customers/:customerId` | V1.5 | Future AR/customer-manage role | Review customer and receivable evidence | Customer profile, invoices, payments/PODs as approved | Create/update supported customer record | Open related evidence | T-Record |
| PUR-02 | Purchase order list/import | `/t/:tenantSlug/purchase-orders` | V1 | Procurement, Bookkeeper, Finance per capability | Find or import PO and revisions | PO reference, supplier, status, date, linked evidence | Import/create supported PO | Search/filter, open detail | T-List |
| PUR-03 | Supplier invoice list | `/t/:tenantSlug/invoices` | V1 | Finance-read, Bookkeeper, Accountant, Owner per scope | Find invoice and identify processing/reconciliation state | Invoice ref, supplier, status, date, authorized amounts | Open invoice/detail/review | Filter, open exception/reconciliation | T-List |
| PUR-04 | PO or invoice detail | `/t/:tenantSlug/purchase-orders/:purchaseOrderId`, `/t/:tenantSlug/invoices/:invoiceId` | V1 | Resource-scoped Procurement/Finance | Inspect business record and related evidence | Source, lines, history, linked delivery/payment/reconciliation; masked by role | Review/update supported record state | Open source, related exception or match | T-Record |
| DEL-01 | Delivery evidence list | `/t/:tenantSlug/deliveries` | V1 | Receiver, Procurement, Bookkeeper, Finance by scope | Find assigned/submitted delivery evidence | Safe delivery references, status, PO links, assigned work | Open/capture delivery | Filter/scan assigned task | T-List |
| DEL-02 | Delivery capture | `/t/:tenantSlug/deliveries/capture` | V1 | Receiver or `delivery.capture` capability | Capture evidence and permitted quantity/receipt data | Assigned PO/task context; receiver-safe fields; upload state | Capture/select photo and submit | Retake, add permitted note, cancel | T-Capture |
| DEL-03 | Delivery / receipt detail | `/t/:tenantSlug/deliveries/:deliveryId` | V1 | Scoped Receiver/Procurement/Finance | Inspect uploaded evidence separately from receipt and invoice states | Source, reported/accepted quantity, UOM, history; no receiver price fields | Record permitted receipt/review | Open PO/invoice/evidence | T-Record |
| PAY-01 | Bank import history | `/t/:tenantSlug/bank-imports` | V1 | Finance/Bookkeeper/Owner with import-read capability | Review import jobs and unmatched items | Import date/source/status, row counts, safe errors | Start import/open batch | Filter/retry safe failed batch | T-List |
| PAY-02 | Bank CSV/OFX import and mapping | `/t/:tenantSlug/bank-imports/new` | V1 | `financial.read` plus import capability | Map and submit supported bank statement file | File, detected columns, preview rows, currency, validation results | Confirm import | Change mapping/download template/cancel | T-Import |
| PAY-03 | Import results | `/t/:tenantSlug/bank-imports/:importId` | V1 | Finance/import-read capability | Inspect accepted, duplicate, rejected and review rows | Batch status, row outcomes, continuity checks | Open transaction/review rejected row | Safe retry failed rows/export error summary | T-List |
| PAY-04 | Bank transaction detail | `/t/:tenantSlug/bank-transactions/:transactionId` | V1 | Sensitive financial-read capability | Inspect imported source row and links | Raw/source fields, normalized payment link, audit history | Confirm eligible evidence relationship if authorized | Open invoice/exception/import | T-Record |
| REC-01 | Reconciliation queue | `/t/:tenantSlug/reconciliation` | V1 | Reconciliation-read roles | Find candidate, unmatched, discrepant, or verified comparisons | State, evidence refs, reason, safe sortable summary | Open candidate/detail | Filter, request authorized run | T-List |
| REC-02 | Reconciliation detail | `/t/:tenantSlug/reconciliation/:matchId` | V1 | Resource-scoped Finance/Bookkeeper/Procurement | Compare evidence and record an explainable decision | Candidate reasons, exact evidence, policy/source versions, histories | Confirm/reject/defer candidate where permitted | Open evidence, exception, invoice, payment | T-Comparison |
| EXC-01 | Exception queue | `/t/:tenantSlug/exceptions` | V1 | Exception-read roles | Triage duplicates, variances, missing/conflicting evidence | Category, severity, state, assignment, safe impact summary | Open/assign case | Filter/sort/reassign if permitted | T-List |
| EXC-02 | Investigation detail | `/t/:tenantSlug/exceptions/:exceptionId` | V1 | Bookkeeper, Procurement, Finance, Owner per capability | Investigate evidence and propose reasoned disposition | Sources, comparison, rule, state, assignment, append-only notes/history | Add investigation/update/resolve proposal | Request evidence, correct source, reassign | T-Investigation |
| TASK-01 | My tasks / workflow queue | `/t/:tenantSlug/workflow-tasks` | V1 | Eligible task assignees | Find work assigned or available to current actor | Task, deadline if configured, safe target, status | Open task/continue | Filter, acknowledge where supported | T-List |
| TASK-02 | Approval decision | `/t/:tenantSlug/approvals/:approvalId` | V1 basic policies | Eligible distinct approver | Inspect target, evidence, requested action and policy before decision | Requester/target version, evidence, exact effect, SoD/policy status | Approve/reject with reason if allowed | Reassign/request evidence if permitted | T-Approval |
| RPT-01 | Reports and reconciliation summary | `/t/:tenantSlug/reports` | V1 core | Owner, Finance, Accountant, Bookkeeper by capability | View approved operational reporting | Authorized report metrics, filters, freshness and definitions | View report/request supported export | Filter/date range | T-Report |
| RPT-02 | Audit timeline | `/t/:tenantSlug/audit` | V1 | Audit/Finance/Owner/Accountant per scope | Trace immutable events and evidence | Actor/time/action/target/version and permitted evidence references | Open event/evidence | Filter, export if authorized | T-Audit |
| EV-01 | Evidence viewer | `/t/:tenantSlug/evidence/:evidenceId` or embedded panel | V1 contextual | Authorized record users; auditor only within explicit grant | Inspect exact source/version and provenance | Authorized preview/download, source location, hash/version, links | View/open authorized source | Return to originating record/download | T-Evidence |
| EV-02 | Export request/list | `/t/:tenantSlug/exports` | V1 | `export.create` / `export.read` users | Request/view evidence ZIP or CSV export | Allowed types, scoped filters, jobs, expiry | Request export | Inspect status/cancel if allowed | T-Export |
| EV-03 | Export status/download | `/t/:tenantSlug/exports/:exportId` | V1 | Export owner/authorized recipient; permission rechecked | Retrieve a currently authorized completed package | Job status, scope, expiry, manifest/checksum | Download if ready and authorized | Refresh status/request help | T-Export |

## 4. Global, personal, organization, auditor, system and staff screens

| Screen ID | Screen name | Route proposal | Release | User roles / audience | Main objective | Required data | Primary actions | Secondary actions | Template |
|---|---|---|---|---|---|---|---|---|---|
| NOT-01 | Notification center | Shell overlay or `/t/:tenantSlug/notifications` | V1 | Authenticated member; each target reauthorized | Find durable task/processing updates | Safe event summary, timestamp, read state, authorized link | Open linked task | Mark read/filter | T-List |
| PROF-01 | Personal profile | `/profile` | V1 | Authenticated user (self only) | Review/update own supported profile data | User profile, verified contact summary | Save supported changes | Open security/sign out | T-Form |
| PROF-02 | Personal security/session settings | `/profile/security` | V1 | Authenticated user (self only; step-up as required) | Review sessions and supported own security controls | Session list/status, MFA/security policy summary | Revoke session/change supported factor | Recovery/help | T-Settings |
| SET-01 | Organization settings index | `/t/:tenantSlug/settings` | V1 | Members with relevant settings capability | Find settings available to this actor | Capability-filtered section list and current configuration summary | Open setting section | Help/audit history | T-Settings |
| SET-02 | Organization profile settings | `/t/:tenantSlug/settings/profile` | V1 | `organization.configure` | Update supported organization profile | Current profile and version | Save permitted profile changes | Cancel/back | T-Form |
| SET-03 | Member/invitation management | `/t/:tenantSlug/settings/members` | V1 | `membership.read/invite/manage` individually | Review members and manage invitations within grant ceiling | Members, invites, scopes, status and version | Invite/resend/revoke/change allowed membership | Search/filter/view history | T-List |
| SET-04 | Role/scope assignment | `/t/:tenantSlug/settings/roles` | V1 conditional | Membership role-admin capability | Assign only permitted templates/scope | Role templates, effective grants, grant ceiling | Assign/revoke eligible role | Compare permissions/help | T-Settings |
| SET-05 | Workflow preferences | `/t/:tenantSlug/settings/workflows` | Conditional V1 | `workflow.configure` for explicitly shipped settings | Configure limited approved workflow/approval parameters | Supported policy/version and effective date | Save/publish supported version | View history | T-Settings |
| SET-06 | Integration settings | `/t/:tenantSlug/settings/integrations` | Conditional V1 | `integration.manage` plus provider enabled | View/manage only approved, shipped connections/channels | Provider, scopes, status, consent expiry, sync health (no secrets) | Connect/test/revoke supported provider | Retry/status/help | T-Settings |
| AUD-01 | Auditor grant exchange | `/external/audit/:grant` then clean redirect | V1 | Valid, unexpired, unrevoked grant | Exchange link for restricted read-only session | Grant validation status only | Continue to evidence view | Safe expired-access help | T-System |
| AUD-02 | Restricted auditor evidence view | `/external/audit/view` | V1 | Time-bound auditor grant | View explicitly shared evidence and audit trail | Grant scope, permitted records, versions/history | Open evidence/download if allowed | Request renewed access | T-Audit |
| AUD-03 | Auditor export download | `/external/audit/exports/:exportId` | V1 | Grant-authorized auditor | Retrieve permitted evidence package | Export status/scope/expiry and manifest | Download while authorized | Return to evidence | T-Export |
| SYS-01 | Not-found page | `*` | V1 | Any visitor; safe presentation | Explain route/resource is unavailable without leaking existence | Safe route context | Return to authorized workspace/home | Sign-in/help | T-System |
| SYS-02 | Forbidden/no-access page | Route boundary | V1 | Authenticated but unauthorized user | Explain access boundary and safe next step | Generic permission outcome; no protected record data | Return to authorized destination/request access | Sign out/help | T-System |
| SYS-03 | Service/error boundary | Route/component boundary | V1 | Any user of affected screen | Explain load/action failure and recovery state | Error class, correlation ID, persistence/operation state | Retry safe operation/refresh status | Return to list/contact support | T-System |
| ADM-01 | Platform operations console | Separate staff app; route TBD | Staff-only | Platform staff identity/capability | Operate approved platform health/tenant lifecycle functions | Operational health, quota metadata, staff audit | Execute allowed operational action | Inspect health/history | T-Admin |
| ADM-02 | Support grant workflow | Separate staff app; route TBD | Staff-only, elevated/time-bound | `platform.support.grant`; justification/dual control as policy | Request/approve narrow customer support access | Ticket/reason, tenant scope, duration, grant status | Request/approve/revoke grant | Audit grant history | T-Admin |

## 5. Reusable templates

The template identifiers are a design-system and interaction reuse guide. They do not imply that all instances should have identical content or permission logic.

| Template | Reusable purpose | Typical instances |
|---|---|---|
| T-Public | Public informational content with approved public navigation | PUB-01–PUB-07 |
| T-Auth | Focused identity form with generic failures, rate-limit and recovery states | AUTH-01, AUTH-03–AUTH-06 |
| T-System | Callback, route resolver, forbidden/not-found/service failure | AUTH-02, AUD-01, SYS-01–SYS-03 |
| T-Form | Accessible validated form with field/summary errors and save/cancel | ONB-01/02, PROF-01, SET-02 |
| T-Confirmation | Durable outcome and next step | ONB-04 |
| T-List | Searchable/filterable/sortable queue or directory with row permissions | ORG-01, DOC-01, SUP-01, PUR-02/03, DEL-01, PAY-01/03, REC-01, EXC-01, TASK-01, NOT-01, SET-03 |
| T-Upload | File selection/capture, upload lifecycle, per-item validation/result | DOC-02 |
| T-Record | Canonical business-record detail with sections for summary, source, relations and history | DOC-03, SUP-02, PUR-04, DEL-03, PAY-04 |
| T-Review | Source-adjacent field review and append-only correction | DOC-04 |
| T-ModuleLanding | Capability-filtered shallow navigation to module-owned lists | PUR-01 |
| T-Capture | Mobile-first camera/file capture with receiver-safe data | DEL-02 |
| T-Import | File/column mapping, preview, validation and explicit asynchronous submit | PAY-02 |
| T-Comparison | Evidence comparison with candidate reasons, alternatives and explicit decision | REC-02 |
| T-Investigation | Exception facts/evidence, assignment, append-only notes, reasoned disposition | EXC-02 |
| T-Approval | Target/policy/evidence review, SoD explanation and decision confirmation | TASK-02 |
| T-Dashboard | Scoped metrics plus direct links to actionable records | DASH-01 |
| T-Report | Report filters, definitions/freshness and accessible data visualization/table | RPT-01 |
| T-Audit | Chronological read-only provenance and authorized evidence links | RPT-02, AUD-02 |
| T-Evidence | Exact source/version viewer and contextual provenance | EV-01 |
| T-Export | Request/job status, expiry, permission recheck and safe download | EV-02/03, AUD-03 |
| T-Settings | Capability-filtered configuration sections with versioned changes/history | PROF-02, SET-01/04/05/06 |
| T-Admin | Separate staff-only operations with explicit elevated-action review | ADM-01/02 |

## 6. Related documents

- [Screen Specifications](./screen-specifications.md)
- [Screen Role Matrix](./screen-role-matrix.md)
- [Page Inventory](./page-inventory.md)
- [Application Sitemap](./sitemap.md)
- [Frontend Routing Specification](../architecture/frontend-routing-specification.md)
- [Frontend Architecture](../architecture/frontend-architecture.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)

