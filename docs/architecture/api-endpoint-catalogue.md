# InvoiceTruth API Endpoint Catalogue

**Phase:** 01 - System Architecture  
**Prompt:** P01-017 - API Architecture & Contract Design  
**Status:** Proposed contract catalogue; current implementation status is recorded below
**Date:** 2026-11-30

## 1. Conventions

All paths below are relative to `/api/v1`. Organization-owned resources are scoped under `/organizations/{organizationId}`. The path value is only an organization selector; every endpoint independently checks active membership, resource ownership, entity/branch scope, capability, current business state and field visibility. All endpoint request/response DTOs are JSON unless a row explicitly describes a binary transfer.

`{id}` denotes an opaque UUID. Collection GETs use cursor pagination. Mutating commands require an `Idempotency-Key` when retryable and `If-Match`/expected version when updating an existing mutable resource. Exact contract schemas and OpenAPI operation IDs are to be generated during implementation.

## 2. Identity, organizations, and membership

| Method | Path | Request | Response / status | Contract notes |
|---|---|---|---|---|
| POST | `/auth/oidc/authorizations` | `OidcAuthorizationRequest` | `OidcAuthorizationResponse` / 200 | Start OIDC authorization-code + PKCE; state, nonce and redirect are server-validated. |
| GET | `/auth/oidc/callback` | Provider query parameters | Redirect / session | One-time state/nonce validation; never expose tokens in redirect URL. |
| GET | `/auth/session` | Session cookie | `SessionResponse` / 200 | Current user and eligible organization selectors; no authoritative role claim is accepted from client. |
| POST | `/auth/logout` | `LogoutRequest` | 204 | Revoke server session and clear cookie; idempotent. |
| POST | `/auth/verification-requests` | `VerificationRequest` | `OperationReceipt` / 202 | Rate-limited email/phone verification; generic response prevents account enumeration. |
| POST | `/auth/recovery-requests` | `RecoveryRequest` | `OperationReceipt` / 202 | Provider-backed recovery flow; no account existence disclosure. |
| POST | `/auth/recovery-confirmations` | `RecoveryConfirmation` | `SessionResponse` / 200 | Verify recovery proof, rotate credentials/session and revoke affected sessions. |
| GET | `/users/me` | — | `UserProfileResponse` / 200 | Global profile for the authenticated actor. |
| GET | `/organizations` | Cursor/filter query | `OrganizationPage` / 200 | Only organizations with active membership. |
| POST | `/organizations` | `CreateOrganizationRequest` | `OrganizationResponse` / 201 | Verified actor becomes initial Owner; slug uniqueness and provisioning are atomic/idempotent. |
| GET | `/organizations/{organizationId}` | — | `OrganizationResponse` / 200 | Active membership and organization-read capability required. |
| PATCH | `/organizations/{organizationId}` | `UpdateOrganizationRequest` + `If-Match` | `OrganizationResponse` / 200 | Explicit non-financial profile/settings fields only; versioned and audited. |
| GET | `/organizations/{organizationId}/members` | Cursor/filter query | `MembershipPage` / 200 | Member-read capability; sensitive identity fields minimized. |
| POST | `/organizations/{organizationId}/invitations` | `CreateInvitationRequest` | `InvitationResponse` / 201 | Bind recipient, exact role/scope and tenant; single use, expires after 72 hours. |
| POST | `/organizations/{organizationId}/invitations/{invitationId}/acceptance` | `AcceptInvitationRequest` | `MembershipResponse` / 201 | Authenticated verified contact must match invite; atomic single use. |
| POST | `/organizations/{organizationId}/invitations/{invitationId}/resends` | `ResendInvitationRequest` | `InvitationResponse` / 200 | Revoke previous token, issue new 72-hour token and audit. |
| GET | `/organizations/{organizationId}/roles` | Cursor/filter query | `RolePage` / 200 | Lists tenant-assignable templates/capabilities; never treats client-provided permissions as authority. |
| PATCH | `/organizations/{organizationId}/members/{membershipId}` | `ChangeMembershipRequest` + `If-Match` | `MembershipResponse` / 200 | Change status/scope within actor's ceiling; session revocation and last-Owner guard apply. |
| POST | `/organizations/{organizationId}/members/{membershipId}/role-assignments` | `AssignRoleRequest` | `MembershipResponse` / 200 | Assign only within grant ceiling; sensitive role changes require step-up and audit. |
| POST | `/organizations/{organizationId}/members/{membershipId}/session-revocations` | `RevocationRequest` | 202 operation or 204 | Revoke sessions; P00 target for deactivated users is under 60 seconds. |
| POST | `/organizations/{organizationId}/ownership-transfers` | `TransferOwnershipRequest` + `Idempotency-Key` | `OrganizationResponse` / 200 | Verify current/new owner, prevent last-owner loss and append audit atomically. |

## 2.1 Implemented identity endpoints (2026-12-03)

The generic endpoint catalog above remains the proposed full contract. Current implemented routes include `GET /auth/oidc/login`, `GET /auth/oidc/callback`, `GET /auth/register`, `GET /auth/recovery`, `GET /auth/mfa`, `GET /auth/session`, `POST /auth/logout`, `POST /auth/organizations/switch`, `GET /users/me`, `GET /organizations/users/me/memberships`, `POST /organizations`, `POST /organizations/{organizationId}/invitations`, `POST /organizations/invitations/accept`, and `DELETE /organizations/{organizationId}/invitations/{invitationId}`. Provider portal routes fail closed until configured. Organization bootstrap assigns the authenticated verified creator a limited Owner role and audits the operation. Invitation URLs carry the one-time secret in the URL fragment; email delivery, distributed rate limiting, PostgreSQL integration tests and remaining member/ownership administration are not implemented. See [Phase 04 implementation status](../identity/phase-04-implementation-status.md) for evidence and gates.

The exact endpoint prefixes/DTOs differ from some proposed rows above and should be reconciled before declaring the full architecture contract implemented.

## 3. Partners and procurement

| Method | Path | Request | Response / status | Contract notes |
|---|---|---|---|---|
| GET, POST | `/organizations/{organizationId}/suppliers` | Filter/page query; `CreateSupplierRequest` | `SupplierPage`; `SupplierResponse` / 200, 201 | Supplier view over `Party` + supplier `BusinessPartnerRole`; never create a second canonical party. |
| GET, PATCH | `/organizations/{organizationId}/suppliers/{supplierId}` | `UpdateSupplierRequest` + `If-Match` | `SupplierResponse` / 200 | Tenant/entity scope, masked identifiers and field authorization. |
| GET, POST | `/organizations/{organizationId}/customers` | Filter/page query; `CreateCustomerRequest` | `CustomerPage`; `CustomerResponse` / 200, 201 | Customer view over `Party` + customer `BusinessPartnerRole`. |
| GET, PATCH | `/organizations/{organizationId}/customers/{customerId}` | `UpdateCustomerRequest` + `If-Match` | `CustomerResponse` / 200 | Authorized fields only; audited changes where consequential. |
| GET, POST | `/organizations/{organizationId}/purchase-orders` | Filter/page query; `CreatePurchaseOrderRequest` | `PurchaseOrderPage`; `PurchaseOrderResponse` / 200, 201 | Exact-decimal amounts and currency; validate supplier belongs to tenant. |
| GET, PATCH | `/organizations/{organizationId}/purchase-orders/{purchaseOrderId}` | `UpdatePurchaseOrderRequest` + `If-Match` | `PurchaseOrderResponse` / 200 | Only editable order fields; state changes use explicit commands. |
| POST | `/organizations/{organizationId}/purchase-orders/{purchaseOrderId}/submissions` | `SubmitPurchaseOrderRequest` | `PurchaseOrderResponse` / 202 | Explicit submit/review action; no generic status patch. |
| GET, POST | `/organizations/{organizationId}/invoices` | Filter/page query; `CreateInvoiceRequest` | `InvoicePage`; `InvoiceResponse` / 200, 201 | API facade for `PurchaseInvoice`; source values and extraction provenance preserved. |
| GET | `/organizations/{organizationId}/invoices/{invoiceId}` | — | `InvoiceResponse` / 200 | Uses document verification, reconciliation and settlement as separate fields/states. |
| GET | `/organizations/{organizationId}/invoices/{invoiceId}/payment-readiness` | — | `PaymentReadinessResponse` / 200 | Derived readiness, not payment execution or settlement; reports blocking reasons and required approvals. |
| POST | `/organizations/{organizationId}/invoices/{invoiceId}/adjustments` | `CreateInvoiceAdjustmentRequest` | `AdjustmentResponse` / 201 or 202 | Separate immutable application; approval and financial rules enforced by Procurement. |

## 4. Documents, processing, delivery, and evidence

| Method | Path | Request | Response / status | Contract notes |
|---|---|---|---|---|
| POST | `/organizations/{organizationId}/documents/upload-sessions` | `CreateUploadSessionRequest` | `UploadSessionResponse` / 201 | Preflight authorization/type/size/quota; short-lived scoped upload URL. |
| PUT | Signed object-storage URL | Binary bytes and signed headers | Storage acknowledgement | Direct private-object upload; not an application API credential. |
| POST | `/organizations/{organizationId}/documents/upload-sessions/{uploadSessionId}/completion` | `CompleteUploadRequest` | `DocumentResponse` / 202 | Verify object, checksum and signature; create immutable version in quarantine and durably queue safety scanning. `202` does not mean file safety/OCR succeeded. |
| GET | `/organizations/{organizationId}/documents` | Filter/page query | `DocumentPage` / 200 | Apply field/row authorization before filtering and counts. |
| GET | `/organizations/{organizationId}/documents/{documentId}` | — | `DocumentResponse` / 200 | Logical document and current processing status, not file bytes. |
| GET | `/organizations/{organizationId}/documents/{documentId}/versions` | Cursor query | `DocumentVersionPage` / 200 | Immutable source and derived version metadata with provenance. |
| POST | `/organizations/{organizationId}/documents/{documentId}/reprocessing-requests` | `ReprocessDocumentRequest` | `OperationReceipt` / 202 | New extraction attempt; idempotent and authorized; never overwrites prior result. |
| POST | `/organizations/{organizationId}/documents/{documentId}/extractions/{extractionResultId}/corrections` | `ExtractionCorrectionRequest` + expected version | `ExtractionResultResponse` / 201 | Creates attributed correction/version through Document/Procurement ownership. |
| POST | `/organizations/{organizationId}/documents/{documentId}/attachments` | Discriminated typed `CreateAttachmentRequest` | `EvidenceLinkResponse` / 201 | Link to permitted target type through an owning module; no arbitrary target ID access. |
| GET | `/organizations/{organizationId}/documents/{documentId}/download-authorizations` | Version and purpose query | `DownloadAuthorizationResponse` / 200 | Fresh short-lived, object/version-scoped URL after read authorization. |
| GET, POST | `/organizations/{organizationId}/deliveries` | Filter/page query; `CreateDeliveryRequest` | `DeliveryPage`; `DeliveryResponse` / 200, 201 | Delivery observation and evidence; does not assert accepted receipt or invoice match. |
| POST | `/organizations/{organizationId}/deliveries/{deliveryId}/goods-receipts` | `CreateGoodsReceiptRequest` | `GoodsReceiptResponse` / 201 | Separate acceptance posting; supports partial receipts and branch scope. |
| POST | `/organizations/{organizationId}/deliveries/{deliveryId}/returns` | `CreateReturnRequest` | `ReturnResponse` / 201 | New return event; never rewrites original delivery/receipt facts. |

## 5. Payments, transactions, reconciliation, discrepancies, workflows

| Method | Path | Request | Response / status | Contract notes |
|---|---|---|---|---|
| GET, POST | `/organizations/{organizationId}/payments` | Filter/page query; `CreatePaymentRequest` | `PaymentPage`; `PaymentResponse` / 200, 201 | `Payment` represents a normalized event; exact-decimal amount and currency. |
| POST | `/organizations/{organizationId}/payments/{paymentId}/allocations` | `CreateAllocationRequest` + `Idempotency-Key` | `PaymentAllocationResponse` / 201 | Atomic balance/authorization/audit checks; partial allocations allowed. |
| POST | `/organizations/{organizationId}/payments/{paymentId}/allocation-reversals` | `ReverseAllocationRequest` | `PaymentAllocationResponse` / 201 | Append-only reversal; no deletion/editing of posted allocation. |
| POST | `/organizations/{organizationId}/bank-transaction-imports` | `CreateBankImportRequest` | `ImportResponse` / 202 | Durable import parsing and duplicate checks; source rows remain immutable. |
| GET | `/organizations/{organizationId}/bank-transactions` | Filter/page query | `BankTransactionPage` / 200 | Separate from normalized Payment; sensitive bank fields restricted. |
| POST | `/organizations/{organizationId}/supplier-statement-imports` | `CreateSupplierStatementImportRequest` | `ImportResponse` / 202 | Durable parsing; source statement and normalized lines retain provenance. |
| GET | `/organizations/{organizationId}/supplier-statements` | Filter/page query | `SupplierStatementPage` / 200 | Tenant-scoped supplier and currency records. |
| GET | `/organizations/{organizationId}/supplier-statements/{statementId}/lines` | Filter/page query | `SupplierStatementLinePage` / 200 | Immutable normalized source rows; not payment allocations. |
| POST | `/organizations/{organizationId}/reconciliations` | `StartReconciliationRequest` | `ReconciliationSessionResponse` / 202 | Creates a versioned run pinned to policy/evidence inputs; idempotent. |
| GET | `/organizations/{organizationId}/reconciliations/{sessionId}` | — | `ReconciliationSessionResponse` / 200 | Run status and policy version; does not imply payment or delivery. |
| GET | `/organizations/{organizationId}/reconciliations/{sessionId}/candidates` | Filter/page query | `ReconciliationCandidatePage` / 200 | Explainable evidence candidates, confidence components and distinct outcomes. |
| POST | `/organizations/{organizationId}/reconciliations/{sessionId}/candidates/{candidateId}/decisions` | `CreateMatchingDecisionRequest` + expected version | `MatchingDecisionResponse` / 201 | Explicit decision and reason; current target/evidence version rechecked. |
| GET | `/organizations/{organizationId}/discrepancies` | Filter/page query | `DiscrepancyPage` / 200 | Tenant/entity and role-scoped case list. |
| POST | `/organizations/{organizationId}/discrepancies/{discrepancyId}/investigations` | `CreateInvestigationEntryRequest` | `InvestigationResponse` / 201 | Append-only evidence/note/state action with actor provenance. |
| POST | `/organizations/{organizationId}/discrepancies/{discrepancyId}/resolution-proposals` | `ResolutionProposalRequest` | `ApprovalRequestResponse` or `ResolutionResponse` / 201, 202 | Reason/disposition and approval policy required; cannot force close. |
| GET, POST | `/organizations/{organizationId}/workflows` | Filter query; `CreateWorkflowRequest` | `WorkflowPage`; `WorkflowResponse` / 200, 201 | Tenant admin capability; draft definitions only. |
| POST | `/organizations/{organizationId}/workflows/{workflowId}/publications` | `PublishWorkflowRequest` + expected version | `WorkflowResponse` / 200 | Publishes immutable definition version; validates roles, transitions and commands. |
| GET | `/organizations/{organizationId}/workflow-tasks` | Filter/page query | `WorkflowTaskPage` / 200 | Current actor's eligible tasks, role queue and assigned entity scope. |
| POST | `/organizations/{organizationId}/workflow-tasks/{taskId}/completions` | `CompleteWorkflowTaskRequest` + expected version | `WorkflowTaskResponse` / 200 or 202 | Authorized transition; command effects remain owned by target module. |
| POST | `/organizations/{organizationId}/approval-requests/{approvalId}/decisions` | `ApprovalDecisionRequest` + `Idempotency-Key` | `ApprovalResponse` / 200 | Validate SoD, role, stage, target version, quorum and reason; atomic decision. |

## 6. Reports, integrations, and audit

| Method | Path | Request | Response / status | Contract notes |
|---|---|---|---|---|
| GET | `/organizations/{organizationId}/reports/{reportName}` | Allowlisted filters/cursor | Typed report DTO / 200 | Role-scoped aggregates and masked fields; no arbitrary report SQL. |
| POST | `/organizations/{organizationId}/exports` | `CreateExportRequest` + `Idempotency-Key` | `ExportResponse` / 202 | Authorized export type, scope and fields; asynchronous; audit manifest. |
| GET | `/organizations/{organizationId}/exports/{exportId}` | — | `ExportResponse` / 200 | Recheck membership/authorization before returning status or download access. |
| GET, POST | `/organizations/{organizationId}/integrations` | Filter query; `CreateIntegrationRequest` | `IntegrationPage`; `IntegrationResponse` / 200, 201 | Secret material is entered through a secure flow and stored by a secret manager; API returns no raw secret. |
| POST | `/organizations/{organizationId}/integrations/{integrationId}/sync-requests` | `StartIntegrationSyncRequest` | `OperationReceipt` / 202 | Idempotent, tenant-scoped background job. |
| GET | `/organizations/{organizationId}/audit-events` | Filter/cursor query | `AuditEventPage` / 200 | Append-only read, scope limited by membership and evidence share. |
| POST | `/organizations/{organizationId}/webhook-subscriptions` | `CreateWebhookSubscriptionRequest` | `WebhookSubscriptionResponse` / 201 | Proposed outbound-webhook capability; HTTPS endpoint and allowlisted events; secret returned once. |
| GET | `/organizations/{organizationId}/webhook-deliveries` | Filter/cursor query | `WebhookDeliveryPage` / 200 | Delivery attempts/status only; no secret exposure. |
| POST | Provider-specific callback path | Provider-signed event | `WebhookAcknowledgement` / 202 | Validate signature/timestamp/replay and durable enqueue before acknowledgment; no generic public callback. |

## 7. Shared headers and status conventions

| Header | Use |
|---|---|
| `Authorization` | Bearer token only for a supported scoped client; browser uses secure session cookie. |
| `X-Request-ID` | Optional client correlation value; validate/replace unsafe values and return the effective ID. |
| `Idempotency-Key` | Unique retry key for supported create/command operations. |
| `If-Match` | Optimistic concurrency precondition for mutable resources. |
| `Retry-After` | Backoff duration on `429` and selected temporary `503` responses. |
| `Location` | Status/resource URL for `201` creation or `202` asynchronous acceptance where applicable. |

Common statuses include `200`, `201`, `202`, `204`, `400`, `401`, `403`, `404`, `409`, `412`, `413`, `415`, `422`, `429`, `500` and `503`. All error responses use [API Error Standard](./api-error-standard.md).

## 8. Related documents

- [API Architecture](./api-architecture.md)
- [API Error Standard](./api-error-standard.md)
- [API Versioning Policy](./api-versioning-policy.md)
- [Entity Catalogue](./entity-catalogue.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Document Ingestion Workflow](./document-ingestion-workflow.md)
- [Reconciliation Engine Architecture](./reconciliation-engine-architecture.md)
- [Authorization Matrix](./authorization-matrix.md)
