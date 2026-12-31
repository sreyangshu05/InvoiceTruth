# InvoiceTruth Backend Module Boundaries

**Phase:** 01 - System Architecture  
**Prompt:** P01-005 - Backend Architecture Design  
**Status:** Proposed module contracts  
**Date:** 2026-11-30

## 1. Contract conventions

The boundaries below are logical in-process modules in the modular monolith, not separate network services. Each owns its data and exposes commands/queries/events through stable public contracts. API and worker adapters call application use cases; no consumer imports another module's ORM model, repository, or private table.

**Shared event envelope:** `event_id`, `event_type`, `schema_version`, `tenant_id` (when tenant-scoped), `aggregate_type`, `aggregate_id`, `occurred_at`, `correlation_id`, and minimal typed payload. Persist events/outbox rows in the initiating transaction where required. Messages are at-least-once; consumers must be idempotent.

**Shared error categories:** validation, not-found/forbidden, conflict, retryable infrastructure/provider failure, terminal processing failure, and unexpected defect. The owning module classifies errors; HTTP/queue adapters translate them without exposing secrets or cross-tenant existence.

**Shared security baseline:** trusted `ActorContext`/`TenantContext`, least privilege, application authorization plus RLS, tenant-scoped object access, sanitized telemetry, and explicit external-data controls. The security column below adds module-specific requirements.

## 2. Module contracts

### 2.1 Authentication

- **Business responsibility:** Verify user identity and provide an application session/principal context; delegate membership and product-role facts to User Management.
- **Service boundary / data ownership:** Own external identity-subject mappings, session metadata, login-state/nonce records. It does not own organization, membership, or product-role records.
- **Internal dependencies:** OIDC/identity-provider adapter and User Management's public membership/capability query.
- **Public interfaces:** `beginLogin`, `completeOidcCallback`, `createSession`, `validateSession`, `revokeSession`, `getPrincipalContext`.
- **Events produced:** `SessionCreated`, `SessionRevoked`, `IdentityLinked`.
- **Events consumed:** `IdentityProviderCallbackReceived`, `MemberRemoved` (invalidate or refresh affected sessions).
- **Error boundary:** Reject invalid issuer/audience/state/nonce, expired/replayed callback, revoked session, and unavailable IdP distinctly; no bypass on provider failure.
- **Security requirements:** OIDC authorization code + PKCE, state/nonce validation, secure cookie/session handling, CSRF protection for writes, rate limiting, MFA policy, and no tokens in logs or URLs.

### 2.2 Organization

- **Business responsibility:** Create and lifecycle-manage tenant organizations, business profile, industry/configuration settings and active/suspended state.
- **Service boundary / data ownership:** Own `Organization`, tenant ID, profile, tenant-level configuration and lifecycle version.
- **Internal dependencies:** Shared contracts and transactional audit append port; no dependency on User Management.
- **Public interfaces:** `createOrganization`, `getOrganization`, `updateProfile`, `updateSettings`, `suspendOrganization`, `activateOrganization`.
- **Events produced:** `OrganizationCreated`, `OrganizationUpdated`, `OrganizationSuspended`, `OrganizationActivated`.
- **Events consumed:** Explicit organization lifecycle commands from onboarding or Administration; no direct table reads from other modules.
- **Error boundary:** Duplicate slug, invalid profile/configuration, forbidden lifecycle transition, and already-suspended state are explicit validation/conflict errors.
- **Security requirements:** All operations tenant-scoped; provisioning authority checked separately from membership; platform suspension is privileged and audited.

### 2.3 User Management

- **Business responsibility:** Manage user profiles, tenant memberships, invitations, role assignments and effective capabilities.
- **Service boundary / data ownership:** Own `User`, `Membership`, `Invitation`, role/capability assignment and invitation lifecycle.
- **Internal dependencies:** Organization public lifecycle query; Authentication consumes membership facts but User Management does not call Authentication.
- **Public interfaces:** `inviteMember`, `acceptInvitation`, `listMembers`, `changeMembership`, `assignRole`, `removeMember`, `resolveCapabilities`.
- **Events produced:** `MemberInvited`, `MemberActivated`, `MembershipChanged`, `MemberRemoved`, `RoleAssignmentChanged`.
- **Events consumed:** `OrganizationCreated`, `OrganizationSuspended`, `OrganizationActivated`.
- **Error boundary:** Expired/used invitation, invalid role grant, inactive organization, last-owner removal, and SoD-sensitive role changes return explicit conflicts/denials.
- **Security requirements:** Single-use expiring invitations, least-privilege role assignment, tenant isolation, MFA policy metadata, and audit every membership/role change.

### 2.4 Supplier

- **Business responsibility:** Maintain procurement-specific supplier profile and references used by purchasing and invoice workflows.
- **Service boundary / data ownership:** Own `SupplierProfile`, supplier identifiers/terms and supplier-to-canonical `PartyId` association. Entity Resolution owns the canonical party and aliases.
- **Internal dependencies:** Organization and Entity Resolution public interfaces; no direct access to entity tables.
- **Public interfaces:** `createSupplierProfile`, `updateSupplierProfile`, `getSupplier`, `searchSuppliers`, `linkSupplierParty`.
- **Events produced:** `SupplierProfileCreated`, `SupplierProfileUpdated`, `SupplierArchived`.
- **Events consumed:** `EntityMergeCompleted`, `OrganizationSuspended`.
- **Error boundary:** Duplicate profile, unresolved canonical party, invalid terms, and referenced supplier archival conflicts are explicit.
- **Security requirements:** Tenant-scoped profile access; sensitive tax/financial identifiers masked by API policy; supplier has no platform account by default.

### 2.5 Customer

- **Business responsibility:** Maintain customer-specific profile and relationship data for customer-facing workflows and future AR/O2C.
- **Service boundary / data ownership:** Own `CustomerProfile` and customer-role association to canonical `PartyId`; it does not own canonical identity or invoices.
- **Internal dependencies:** Organization and Entity Resolution public interfaces; Reconciliation only through public application contracts when AR is enabled.
- **Public interfaces:** `createCustomerProfile`, `updateCustomerProfile`, `getCustomer`, `searchCustomers`, `linkCustomerParty`.
- **Events produced:** `CustomerProfileCreated`, `CustomerProfileUpdated`, `CustomerArchived`.
- **Events consumed:** `EntityMergeCompleted`, `OrganizationSuspended`.
- **Error boundary:** Duplicate profile, invalid relationship, unresolved party, and archival with active references are explicit conflicts.
- **Security requirements:** Tenant-scoped data and masked contact/payment identifiers. V1 customer support is limited to needed party references; AR/O2C is later scope.

### 2.6 Document Management

- **Business responsibility:** Manage logical document records, intake state, document classification/type, source channel and processing lifecycle.
- **Service boundary / data ownership:** Own `Document`, `DocumentStatus`, classification and references to Evidence IDs and extraction versions; it does not own original bytes or OCR provider runs.
- **Internal dependencies:** Evidence public interface; Application Processing Coordinator mediates OCR result updates.
- **Public interfaces:** `acceptDocument`, `getDocument`, `searchDocuments`, `classifyDocument`, `markProcessingState`, `recordExtractionReference`, `quarantineDocument`.
- **Events produced:** `DocumentAccepted`, `DocumentReadyForExtraction`, `DocumentClassified`, `DocumentQuarantined`, `DocumentNeedsReview`.
- **Events consumed:** `EvidenceStored`, `ExtractionCompleted`, `ExtractionFailed`, `FileScanCompleted`, `FileScanRejected`.
- **Error boundary:** Unsupported type, over-limit, duplicate/idempotent intake, invalid lifecycle transition, and unavailable evidence reference are explicit outcomes.
- **Security requirements:** Tenant-scoped metadata, strict file limits, server-side validation, upload malware/MIME checks and no direct user-controlled object key.

### 2.7 OCR Processing

- **Business responsibility:** Normalize supported files, extract embedded text, call OCR/document-AI adapters, validate output and record extraction provenance/confidence.
- **Service boundary / data ownership:** Own `ExtractionJob`, provider/model/version, attempt status and candidate `ExtractionVersion` payloads; never mutates Document or Evidence records.
- **Internal dependencies:** Evidence read interface, approved OCR provider adapter, shared job/event contracts; orchestration is through the Processing Coordinator.
- **Public interfaces:** `processExtractionJob`, `retryExtraction`, `getExtractionRun`, `getCandidateExtraction`.
- **Events produced:** `ExtractionCompleted`, `ExtractionNeedsReview`, `ExtractionFailed`, `OcrProviderCircuitOpened`.
- **Events consumed:** `DocumentReadyForExtraction`, `ExtractionRetryRequested`.
- **Error boundary:** Separate corrupt/unsupported/password-protected input, low-confidence result, provider timeout/429/5xx, and exhausted retries; provider failure is retryable, not successful extraction.
- **Security requirements:** Workers use least-privilege object reads; provider region and zero-retention/no-training terms must be approved; minimize payload and redact telemetry.

### 2.8 Entity Resolution

- **Business responsibility:** Maintain canonical tenant-scoped parties and aliases; resolve supplier, customer, and payment references to canonical entities.
- **Service boundary / data ownership:** Own `Party`, `EntityAlias`, resolution candidates, merge history and confidence/provenance.
- **Internal dependencies:** Organization and shared normalization contracts; other modules request resolution through public queries/commands.
- **Public interfaces:** `createParty`, `addAlias`, `findCandidates`, `resolveReference`, `confirmMatch`, `mergeParties`.
- **Events produced:** `EntityCreated`, `EntityAliasAdded`, `EntityResolutionCompleted`, `EntityResolutionAmbiguous`, `EntityMergeCompleted`.
- **Events consumed:** `EntityResolutionRequested`, `PartyReferenceObserved` from authorized module events.
- **Error boundary:** Ambiguity is a review state, not an automatic merge; conflicting identifiers, duplicate aliases and stale merge versions return explicit conflict.
- **Security requirements:** Tenant-isolated aliases (including GSTIN/UPI/narration tokens); audit merges; avoid exposing one tenant's aliases or candidate scores to another.

### 2.9 Procurement

- **Business responsibility:** Manage supplier purchase orders, supplier invoices, line items and procurement-side state needed for evidence matching.
- **Service boundary / data ownership:** Own `PurchaseOrder`, `SupplierInvoice`, lines, import provenance and procurement-specific terms. Supplier and Document IDs are references.
- **Internal dependencies:** Supplier, Document, Evidence and Entity Resolution public interfaces; Organization settings query.
- **Public interfaces:** `recordPurchaseOrder`, `importPurchaseData`, `recordSupplierInvoice`, `getPurchaseOrder`, `getInvoice`, `listOpenPurchaseOrders`.
- **Events produced:** `PurchaseOrderRecorded`, `SupplierInvoiceRecorded`, `PurchaseOrderUpdated`, `InvoiceVoided`.
- **Events consumed:** `DocumentClassified`, `EntityResolutionCompleted`, `SupplierProfileUpdated`.
- **Error boundary:** Invalid line totals, duplicate source import, unsupported currency/precision and invalid PO lifecycle are explicit; use decimal arithmetic.
- **Security requirements:** Tenant-scoped financial records, role-based import/edit, blind-receiving masking at response boundary, and audit material changes.

### 2.10 Delivery

- **Business responsibility:** Record delivery challans/GRNs, submitted photo evidence, accepted quantities, partial deliveries and quantity verification.
- **Service boundary / data ownership:** Own `DeliveryRecord`, delivered/accepted quantities, references to Document/Evidence and verification state.
- **Internal dependencies:** Procurement public PO-line query, Document and Evidence public interfaces.
- **Public interfaces:** `recordDelivery`, `captureDeliveryEvidence`, `verifyQuantity`, `getDelivery`, `listDeliveriesForOrder`.
- **Events produced:** `DeliveryRecorded`, `DeliveryQuantityVerified`, `DeliveryDiscrepancyDetected`.
- **Events consumed:** `DeliveryCaptureSubmitted`, `DocumentClassified`, `PurchaseOrderRecorded`.
- **Error boundary:** Unknown PO, over-delivery, invalid unit conversion, unsupported evidence and conflicting quantity edits are explicit outcomes.
- **Security requirements:** Receiver may submit/verify delivery without receiving price, invoice total or bank-balance fields; enforce masking server-side and retain evidence immutably.

### 2.11 Payment

- **Business responsibility:** Import statements and normalize payment/settlement transactions, references, dates, currency and running-balance checks.
- **Service boundary / data ownership:** Own `BankStatementImport`, normalized `PaymentTransaction`, import-row provenance and validation results. Reconciliation owns allocations to invoices.
- **Internal dependencies:** Document/Evidence, Entity Resolution and Organization public interfaces; bank feed adapters only in later scope.
- **Public interfaces:** `requestStatementImport`, `mapStatementColumns`, `recordPaymentTransaction`, `getImportStatus`, `listUnmatchedPayments`.
- **Events produced:** `BankImportCompleted`, `PaymentTransactionRecorded`, `StatementValidationFailed`, `PaymentReferenceUnresolved`.
- **Events consumed:** `BankImportRequested`, `StatementFileReady`, later consented `BankTransactionReceived`.
- **Error boundary:** Invalid encoding/schema, overlapping import, duplicate rows and balance discontinuity are explicit; partial import status is visible and resumable.
- **Security requirements:** No raw bank credentials; financial data tenant-scoped and encrypted; CSV content validated; no statement details in logs.

### 2.12 Reconciliation

- **Business responsibility:** Deterministically match PO, delivery, supplier invoice and payment evidence; manage confidence, tolerances, allocations and evidence-chain links.
- **Service boundary / data ownership:** Own `Match`, `EvidenceChainLink`, `PaymentAllocation`, tolerance snapshot and match decision provenance.
- **Internal dependencies:** Procurement, Delivery, Payment, Entity Resolution and Document public read interfaces; shared decimal/money types.
- **Public interfaces:** `requestReconciliation`, `matchPurchaseEvidence`, `allocatePayment`, `getMatch`, `listOpenMatches`, `recomputeMatch`.
- **Events produced:** `MatchCompleted`, `VarianceDetected`, `DuplicateCandidateDetected`, `ReconciliationNeedsReview`.
- **Events consumed:** `PurchaseOrderRecorded`, `SupplierInvoiceRecorded`, `DeliveryRecorded`, `PaymentTransactionRecorded`, `EntityResolutionCompleted`, `ReconciliationRequested`.
- **Error boundary:** Ambiguous evidence, stale input version, unmatched allocation and invariant violation remain reviewable; never silently force a match or drop a payment.
- **Security requirements:** Tenant and role checks, exact decimal arithmetic, idempotent command keys, approval/SoD gates, immutable decision trace.

### 2.13 Discrepancy

- **Business responsibility:** Represent duplicate, price/quantity variance, missing-evidence and reconciliation exception cases for investigation.
- **Service boundary / data ownership:** Own `DiscrepancyCase`, category, severity, explanation, linked evidence references and resolution state; does not own underlying PO/match facts.
- **Internal dependencies:** Reconciliation and Document/Evidence public read contracts; Workflow is invoked through an application use case, not private table access.
- **Public interfaces:** `openCase`, `getCase`, `listCases`, `addInvestigationNote`, `resolveCase`, `reopenCase`.
- **Events produced:** `DiscrepancyOpened`, `DiscrepancyUpdated`, `DiscrepancyResolved`, `DuplicateConfirmed`.
- **Events consumed:** `VarianceDetected`, `DuplicateCandidateDetected`, `ReconciliationNeedsReview`, `ApprovalDecisionRecorded`.
- **Error boundary:** Duplicate case, unsupported transition, stale match reference, and unresolved required evidence are explicit conflict/validation results.
- **Security requirements:** Tenant-scoped evidence; role-gated resolution; no raw sensitive payload in notes/events; audit reasons and changes.

### 2.14 Workflow

- **Business responsibility:** Create and advance review tasks, approval requests, assignments, segregation-of-duties checks, and recorded decisions.
- **Service boundary / data ownership:** Own `WorkflowInstance`, task, assignment, decision, policy snapshot and process state; business modules own the underlying invoice/match/discrepancy data.
- **Internal dependencies:** User Management capability query and shared event contracts; app orchestrators supply authorized subject references.
- **Public interfaces:** `openTask`, `assignTask`, `requestApproval`, `recordDecision`, `getTask`, `listMyTasks`.
- **Events produced:** `ReviewTaskCreated`, `ApprovalRequested`, `ApprovalDecisionRecorded`, `WorkflowCompleted`.
- **Events consumed:** `DocumentNeedsReview`, `DiscrepancyOpened`, `ExportReady`, `MemberRemoved`.
- **Error boundary:** Unauthorized actor, self-approval/SoD violation, expired task, duplicate decision and stale process version are explicit and non-retryable unless state changes.
- **Security requirements:** Server-side capabilities, independent approver checks, mandatory reasons for waivers, audit attribution, no client-only workflow transitions.

### 2.15 Evidence

- **Business responsibility:** Store and verify immutable original files and controlled derivatives; expose authorized references and retention state.
- **Service boundary / data ownership:** Own `EvidenceObject`, SHA-256, object key/version, content metadata, retention/legal-hold and integrity-check records. Document Management owns the logical document.
- **Internal dependencies:** Object storage/KMS adapter, Organization residency/retention query, shared tenant context.
- **Public interfaces:** `storeEvidence`, `getEvidenceMetadata`, `openScopedUpload`, `openScopedDownload`, `verifyIntegrity`, `applyRetentionPolicy`.
- **Events produced:** `EvidenceStored`, `EvidenceIntegrityFailure`, `EvidenceRetentionChanged`.
- **Events consumed:** `EvidenceStoreRequested`, `EvidenceIntegrityCheckRequested`, approved retention commands.
- **Error boundary:** Failed object durability, checksum mismatch, malware quarantine and retention conflict are explicit; never issue a usable reference before the write is verified.
- **Security requirements:** Private storage, encryption, immutable/versioned originals, tenant-scoped keys, short-lived URLs, no public ACL, audited access, legal retention review.

### 2.16 Reporting

- **Business responsibility:** Provide authorized dashboards, operational reports, audit summaries and export projections.
- **Service boundary / data ownership:** Own derived/read-only projections, report definitions and generation metadata; source financial state remains with domain owners.
- **Internal dependencies:** Versioned domain events/read-model contracts and Authorization query port; no writes to domain-owned tables.
- **Public interfaces:** `getDashboard`, `queryReport`, `requestReportExport`, `getReportStatus`.
- **Events produced:** `ReportGenerated`, `ExportRequested`.
- **Events consumed:** Published document, reconciliation, discrepancy, workflow, payment and audit events.
- **Error boundary:** Stale projection is identified with freshness metadata; unsupported report/filter and export-generation failure are visible and retryable only when safe.
- **Security requirements:** Tenant and capability filters applied before query/serialization; receiver-safe projections; exports re-authorized at request and download time.

### 2.17 Notification

- **Business responsibility:** Create in-app notices and manage notification preferences/delivery attempts for actionable workflow events.
- **Service boundary / data ownership:** Own `Notification`, recipient/preference state and channel delivery attempts; it does not own approval or extraction state.
- **Internal dependencies:** User Management recipient lookup, channel adapters, event contracts; no calls into domain internals.
- **Public interfaces:** `listNotifications`, `markRead`, `updatePreferences`, `dispatchNotification`.
- **Events produced:** `NotificationQueued`, `NotificationDelivered`, `NotificationDeliveryFailed`, `NotificationRead`.
- **Events consumed:** `ApprovalRequested`, `DocumentNeedsReview`, `ExportReady`, `WorkflowCompleted`.
- **Error boundary:** Channel timeout/rate limit is retried with bounded backoff; permanent address/provider failure is visible without blocking the originating business operation.
- **Security requirements:** Send minimum necessary information; no document contents or bank details in email/push; recipient authorized at delivery time; preference and read state tenant-scoped.

### 2.18 Integration

- **Business responsibility:** Encapsulate inbound email, OCR, accounting and consented bank/provider protocols, mappings, cursors and connection lifecycle.
- **Service boundary / data ownership:** Own connector configuration/state, external IDs, sync cursors and mapping metadata; provider secrets are references in secret management, not database values.
- **Internal dependencies:** Public module commands/queries via application orchestrators, OAuth/SMTP/webhook/provider adapters, shared event contracts.
- **Public interfaces:** `configureConnector`, `startSync`, `receiveWebhook`, `validateConnection`, `getSyncStatus`, `disconnectConnector`.
- **Events produced:** `ExternalRecordReceived`, `IntegrationSyncStarted`, `IntegrationSyncCompleted`, `IntegrationSyncFailed`.
- **Events consumed:** `IntegrationSyncRequested`, consent/connect/disconnect commands, provider webhook callbacks.
- **Error boundary:** Timeout, invalid signature, token expiry, schema drift, provider throttling and partial sync have distinct states; retries are idempotent and circuit-broken.
- **Security requirements:** OAuth least scopes, webhook signature/replay validation, secret manager, consent and data-processing checks, region controls, no private-account scraping.

### 2.19 Audit

- **Business responsibility:** Append and query tamper-evident actor/action/change records for sensitive business and administrative operations.
- **Service boundary / data ownership:** Own append-only `AuditRecord`, integrity metadata and retention/export query. Domain modules do not update/delete audit rows.
- **Internal dependencies:** Shared actor/tenant/event contracts and append port; no dependency on business modules. Application use cases invoke the append port in the same transaction as sensitive state changes.
- **Public interfaces:** `appendAuditRecord(transaction, record)`, `queryAudit`, `verifyAuditIntegrity`, `getAuditExportData`.
- **Events produced:** `AuditRecordAppended`, `AuditIntegrityCheckFailed`.
- **Events consumed:** No domain events for authoritative writes; it is called synchronously through the audit append port. Reporting may consume `AuditRecordAppended`.
- **Error boundary:** If required audit append fails, the sensitive command fails/rolls back; audit query or integrity-check failures are surfaced and alerted.
- **Security requirements:** Append-only, no update/delete paths, immutable retention controls, actor/time/correlation attribution, restricted query and export access, redacted operational logs.

### 2.20 Administration

- **Business responsibility:** Govern platform-level feature gates, quotas, service configuration, support grants and operational policy; tenant admins use Organization/User Management instead.
- **Service boundary / data ownership:** Own platform configuration, rollout flags, quota policy and time-bounded privileged support grants. Does not own tenant profile, users, or domain records.
- **Internal dependencies:** Authentication, Organization/User Management public queries, Integration status and Audit append/query ports.
- **Public interfaces:** `setFeatureGate`, `setQuota`, `issueSupportGrant`, `revokeSupportGrant`, `queryPlatformHealth`.
- **Events produced:** `PlatformPolicyChanged`, `SupportGrantIssued`, `SupportGrantRevoked`.
- **Events consumed:** `OrganizationSuspended`, `IntegrationSyncFailed`, platform health/usage events.
- **Error boundary:** Invalid policy, expired grant, unauthorized operator, or unavailable dependency fails closed; support access is not silently broadened.
- **Security requirements:** Separate staff identity, mandatory MFA, least privilege, just-in-time approved grant, short expiry, reason capture, immutable audit, no hidden impersonation or default cross-tenant access.

## 3. Event and ownership rules

1. Events communicate facts that have already committed; commands request an action. Do not represent an uncommitted intention as a completed event.
2. Event schema contracts live in a shared contract package, not in a producer's private module package.
3. Consumers own their retry/idempotency state and do not write into the producer's tables.
4. The Audit append port is invoked in the same transaction for sensitive mutations. `AuditRecordAppended` is a fact available to downstream read models, not the mechanism that makes the original state change auditable.
5. Reporting and Notification are event-driven consumers; their failure must not roll back committed domain state.
6. External provider callbacks enter through Integration adapters, are authenticated, normalized, and then invoke public application commands.
7. Event envelopes contain minimal references and metadata. Never include full documents, credentials, or unnecessary personal/financial data.

## 4. Related documents

- [Backend Architecture](./backend-architecture.md)
- [Backend Dependency Map](./backend-dependency-map.md)
- [High-Level System Architecture](./high-level-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)

