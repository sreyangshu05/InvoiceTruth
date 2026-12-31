# InvoiceTruth Entity Relationship Model

**Phase:** 01 - System Architecture  
**Prompt:** P01-008 - Complete Entity Relationship Design  
**Status:** Proposed logical model for review  
**Date:** 2026-11-30

## 1. Purpose and design decisions

This document defines the proposed logical PostgreSQL model for tenant identity, business partners, documents, procurement, delivery, payments, reconciliation, and governance. It extends the database, financial-data, backend-boundary, and multi-tenancy decisions; it is a design proposal, not a description of implemented tables.

The model uses UUID primary keys and tenant-scoped foreign-key relationships. Canonical finance and lifecycle data is relational; monetary amounts use exact `NUMERIC` values and explicit currency codes. The [ER diagram](./diagrams/er-diagram.mmd) shows the core domain entities; the [entity catalogue](./entity-catalogue.md) also records supporting line-level financial detail and relationship tables.

Key choices that prevent redundant records:

- **Tenant and organization:** In V1 one customer organization is one tenant. `Organization.id` is also the tenant identifier; no duplicate one-to-one `Tenant` table is created. Tenant remains the security concept, while Organization owns the tenant profile and lifecycle. If one organization later contains multiple independently isolated workspaces, introduce a separate tenant entity then.
- **Business profile:** Profile attributes live on `Organization` in V1. A separate `BusinessProfile` table is only justified if it needs an independent lifecycle or version history.
- **Supplier and customer:** A `BusinessPartnerRole` row classifies a canonical `Party` as a supplier, customer, or both. This avoids duplicate party/contact/address/tax records. Role-specific profile attributes can be added to this row or a dedicated extension if requirements justify it.
- **Document type and processing status:** These are controlled values on `Document` and `ExtractionResult`, not lookup tables. They have no independent lifecycle or ownership.
- **Delivery evidence:** A delivery evidence item is a `Document` linked to a `DeliveryRecord`. A tenant-scoped `DeliveryEvidence` junction stores relationship metadata; it is a relationship table, not a second file/document entity.
- **Delivery record and goods receipt:** `DeliveryRecord` records the supplier/carrier delivery event and delivered quantities. `GoodsReceipt` records the business's accepted receipt after inspection. Partial acceptance, multiple receipts, and returns make these distinct facts.

## 2. Keys, tenancy, and ownership conventions

### Keys and tenant enforcement

- Each domain entity uses an immutable UUID primary key. Natural identifiers are tenant-scoped unique constraints, not primary keys.
- Every tenant-owned row has a non-null `tenant_id` referencing `Organization.id`. `Organization.id` is itself the tenant key; the Organization row is the root and does not have a redundant `tenant_id`.
- User accounts and the permission catalogue are global identity/access records. `Membership` connects a global user to one organization and is the authorization boundary for tenant work.
- Tenant-owned parent rows expose a unique `(tenant_id, id)` key. Child foreign keys use `(tenant_id, parent_id)` where practical so a row cannot reference a parent in another tenant.
- Every API and background operation must resolve an authorized membership before querying tenant data. RLS, tenant-aware repositories, and composite foreign keys are complementary controls; a tenant ID alone is not authorization.
- Business-entity/branch restrictions are additional to tenant scope. Rows with entity-specific ownership carry `business_entity_id`; membership role assignments may be limited to one or more such entities.
- Immutable document versions, extraction results, matching decisions, approval records, and audit events are retained as history. Corrections create new versions or events rather than rewriting the original evidence.

### Ownership

Each table has one logical owning module, even though V1 modules share one PostgreSQL database:

| Owning module | Primary records |
|---|---|
| Organization | Organization, BusinessEntity |
| User Management | UserAccount, Membership, Role; Permission is a platform-wide catalogue |
| Entity Resolution | Party |
| Supplier / Customer | BusinessPartnerRole, Contact, BusinessAddress, TaxIdentifier |
| Document Management | Document, DocumentVersion |
| OCR Processing | ExtractionResult, ExtractedField |
| Procurement | PurchaseOrder, PurchaseOrderItem, PurchaseInvoice, PurchaseInvoiceItem, GoodsReceipt, GoodsReceiptItem |
| Delivery | DeliveryRecord, DeliveryItem, ReturnRecord, DeliveryEvidence relationship |
| Payment | Payment, BankTransaction, SupplierStatement, SupplierStatementLine, PaymentReference |
| Reconciliation | PaymentAllocation, ReconciliationSession, ReconciliationCandidate, MatchingDecision |
| Discrepancy | Discrepancy, Investigation |
| Workflow | Approval, Workflow, WorkflowExecution, Notification |
| Integration | IntegrationConnection |
| Audit | AuditEvent |

Other modules access these records through the owning module's public application contracts, not by importing its ORM models or querying its private repository.

## 3. Relationship and cardinality catalogue

Cardinality reads from left to right. “Optional” means the child may be created before or without the related record only where stated; the owning service enforces valid lifecycle transitions.

| Parent / relationship | Child | Cardinality | Foreign-key and lifecycle rule |
|---|---|---|---|
| Organization | BusinessEntity | 1 to 0..many | Each business entity belongs to exactly one organization; branch/entity access is still checked within that tenant. |
| Organization | Membership | 1 to 0..many | Each membership belongs to one organization and one global user; `(tenant_id, user_id)` is unique. |
| UserAccount | Membership | 1 to 0..many | A user may serve multiple organizations only through separate active memberships. |
| Organization | Role | 1 to 0..many | Roles are tenant-scoped. A seeded role template may be copied into a tenant; it is not an implicit authorization grant. |
| Membership | Role | many to many | `MembershipRole` junction includes tenant, grantor, timestamps, and optional business-entity scope. |
| Role | Permission | many to many | `RolePermission` joins tenant role to a global permission code; only the role owner can grant it. |
| Organization | Party | 1 to 0..many | Canonical party records and aliases are tenant-isolated. |
| Party | BusinessPartnerRole | 1 to 0..many | Role kind is `supplier` or `customer`; one party may have both, with one row per kind. |
| Party | Contact | 1 to 0..many | Contacts are party-scoped; contact may optionally point to a party address. |
| Party / Organization | BusinessAddress | 1 to 0..many | An address belongs to exactly one party, organization, or business entity; a check constraint enforces exactly one owner. |
| Party / Organization / BusinessEntity | TaxIdentifier | 1 to 0..many | Each identifier belongs to exactly one supported owner; uniqueness is scoped by tenant, jurisdiction, identifier type, and normalized value. |
| Organization | Document | 1 to 0..many | Logical documents and object references are tenant-scoped; original bytes remain in private object storage. |
| Document | DocumentVersion | 1 to 1..many | Every version belongs to one logical document; versions are immutable and uniquely sequenced per document. |
| DocumentVersion | ExtractionResult | 1 to 0..many | Each extraction result identifies its input version, provider/model, schema version, attempt, and processing status. |
| ExtractionResult | ExtractedField | 1 to 0..many | Candidate fields and confidence/provenance belong to exactly one extraction result. |
| Organization | PurchaseOrder | 1 to 0..many | Purchase orders are tenant-owned and may reference a supplier role and business entity. |
| PurchaseOrder | PurchaseOrderItem | 1 to 1..many | Items belong to one order; item sequence is unique within the order. |
| Organization | PurchaseInvoice | 1 to 0..many | The invoice is the canonical financial record; its source file remains a linked Document. |
| PurchaseInvoice | PurchaseInvoiceItem | 1 to 1..many | Invoice lines are relational and use exact decimal quantities, rates, and amounts. |
| PurchaseInvoice / PurchaseInvoiceItem | InvoiceTaxComponent | 1 to 0..many / 0..1 to 0..many | Each component belongs to one invoice and may optionally belong to one line; this supports header- and line-level tax breakdowns without embedding canonical tax data in JSON. |
| PurchaseInvoice / PurchaseInvoiceItem | InvoiceAdjustment | 1 to 0..many / 0..1 to 0..many | Each application targets one invoice and optionally one line. A source credit/debit note is a PurchaseInvoice record and may be applied through multiple rows. |
| BusinessPartnerRole | PurchaseOrder / PurchaseInvoice | 1 to 0..many | The referenced role must be of kind `supplier` and belong to the same tenant. |
| Organization | GoodsReceipt | 1 to 0..many | A receipt is the accepted-quantity posting; it may reference one delivery event and one purchase order. |
| GoodsReceipt | GoodsReceiptItem | 1 to 1..many | Accepted quantities are separate from ordered and delivered quantities. |
| PurchaseOrderItem / DeliveryItem | GoodsReceiptItem | 0..1 to 0..many | Each accepted line may reference at most one originating order line and delivery line; either reference can be absent for manual/exception intake. |
| Organization | DeliveryRecord | 1 to 0..many | A delivery event may cover one or more purchase-order lines and precede zero or more goods receipts. |
| DeliveryRecord | DeliveryItem | 1 to 1..many | A delivery line records delivered quantity and unit, not accepted quantity. |
| DeliveryRecord | Document | many to many | Typed `DeliveryEvidence` junction links source evidence to the delivery event and stores evidence role, capture time, and actor. |
| DeliveryRecord | ReturnRecord | 1 to 0..many | A return references its originating delivery; it may also reference affected receipt/items through typed return-line associations. |
| Organization | Payment | 1 to 0..many | Payment records are normalized tenant-scoped financial events; each amount has a currency. |
| Payment | BankTransaction | 0..1 to 0..many | A bank transaction may be unmatched or link to one normalized payment; a payment may aggregate multiple bank rows or have no bank row. |
| Payment | PaymentReference | 1 to 0..many | Repeated remittance/reference tokens are preserved with source and normalized value. |
| Payment | Payment | 0..1 to 0..many | A refund or reversal is a new payment-kind record with an optional self-reference to the original; it never rewrites the original amount. |
| Payment | PaymentAllocation | 1 to 0..many | Each allocation belongs to exactly one payment and is a separate immutable financial fact. |
| PurchaseInvoice | PaymentAllocation | 1 to 0..many | Each allocation applies to exactly one invoice; cross-currency allocation is rejected unless an approved conversion record exists. |
| Organization / BusinessPartnerRole / Document | SupplierStatement | 1 to 0..many | A normalized statement belongs to one tenant and supplier role and preserves its uploaded source Document. |
| SupplierStatement | SupplierStatementLine | 1 to 0..many | Each line belongs to one statement, preserves the source row key, and uses the statement's currency and supplier-ledger sign convention. |
| SupplierStatementLine | ReconciliationCandidate | 1 to 0..many | A statement line can participate in candidates; candidate references are typed and do not themselves create allocations or adjustments. |
| Organization | ReconciliationSession | 1 to 0..many | A session records tenant, creator, scope, policy/version, and lifecycle status. |
| ReconciliationSession | ReconciliationCandidate | 1 to 0..many | Each candidate belongs to exactly one session and carries typed optional references to the artifacts/lines being compared. |
| PurchaseOrder, PurchaseOrderItem, PurchaseInvoice, PurchaseInvoiceItem, GoodsReceipt, GoodsReceiptItem, DeliveryRecord, DeliveryItem, Payment, BankTransaction | ReconciliationCandidate | 0..1 to 0..many | Each candidate may include zero or one of each typed reference; a constraint requires at least two participating references. All present references must be tenant-consistent. |
| ReconciliationCandidate | MatchingDecision | 1 to 0..many | Decisions are append-only revisions; the latest effective decision is identified without deleting earlier outcomes. |
| ReconciliationCandidate / MatchingDecision | Discrepancy | 0..1 to 0..many | A discrepancy references the candidate and, where available, the decision that raised it. |
| Discrepancy | Investigation | 1 to 0..many | Investigation entries preserve actor, note/reference, timestamp, and status history. |
| Discrepancy / MatchingDecision | Approval | 0..1 to 0..many | An approval targets exactly one discrepancy or decision, enforced by a check constraint; decisions and reasons are immutable. |
| Organization | Workflow | 1 to 0..many | A tenant may enable versioned workflow definitions; global defaults are copied/instantiated under tenant ownership. |
| Workflow | WorkflowExecution | 1 to 0..many | Each execution pins the definition version and records status, inputs, and timestamps. |
| WorkflowExecution / Membership | Notification | 0..1 to 0..many | A notification may reference an execution and/or intended membership; delivery attempts do not change the business decision. |
| Organization | IntegrationConnection | 1 to 0..many | Credentials are held in a secret manager; only a secret reference and non-secret configuration are stored here. |
| Organization | AuditEvent | 1 to 0..many | Append-only tenant trail; runtime business roles cannot update or delete records. |
| UserAccount | AuditEvent | 0..1 to 0..many | Actor may be null for system actions or retained as an actor snapshot after account removal. |

## 4. Important logical records and lifecycle

### Documents and extraction

`Document` is the stable logical document identity, not the file bytes. `DocumentVersion` records each immutable upload/replacement with an object key, checksum, media metadata, and uploader. Attachment/evidence junctions link documents to typed business records; the owning module validates the target and tenant before writing the link. `Document.document_type` is a controlled value such as invoice, purchase order, delivery evidence, statement, or return evidence.

An `ExtractionResult` represents one OCR/extraction attempt, including queued/running/succeeded/failed/review-required status, provider/model/version, input `DocumentVersion`, and completion metadata. This avoids a separate processing-status entity. `ExtractedField` rows preserve field key, raw and normalized values, confidence, source location, and review state. Accepted canonical values are copied through the owning business module's command and remain traceable to the extraction result; candidates do not silently overwrite finance records.

### Procurement, delivery, and returns

`PurchaseOrderItem`, `PurchaseInvoiceItem`, `DeliveryItem`, and `GoodsReceiptItem` are distinct because ordered, billed, delivered, and accepted quantities are different facts. Their units and quantities use exact decimal types. Reconciliation candidates connect the relevant records/lines without duplicating source facts.

`InvoiceTaxComponent` stores normalized tax code/jurisdiction, taxable base, exact rate and amount, currency, and policy version. It belongs to one invoice and may optionally reference one invoice line; an invoice line can therefore retain multiple tax components without losing auditability or line-level reporting.

`DeliveryRecord` and its `DeliveryItem` rows capture an external delivery event. `GoodsReceipt` and its items capture inspected/accepted quantities and may be partial. A `ReturnRecord` is a separate lifecycle event linked to the originating delivery and, where applicable, the affected receipt/lines; it does not rewrite received quantities.

### Payments and reconciliation

`BankTransaction` preserves imported statement facts and provenance. `Payment` is the normalized, reconcilable financial event and may exist without a bank transaction. `PaymentAllocation` is the auditable join/fact between one payment and one purchase invoice; multiple allocations support partial settlement. All amount fields use PostgreSQL `NUMERIC` and carry currency.

Candidates contain only typed nullable foreign keys to supported business records/lines, never an unconstrained `entity_type/entity_id` pair. A database check requires at least two participants; same-tenant composite foreign keys prevent cross-tenant candidate construction. `MatchingDecision` records each decision version. `Discrepancy`, `Investigation`, and `Approval` preserve exception handling without mutating source documents or old match decisions.

### Governance and integrations

`Workflow` is a versioned tenant configuration; `WorkflowExecution` is an individual run. `Notification` is an owned delivery intent/status, not the business state itself. `IntegrationConnection` stores provider identity, scopes, status, and a secret-manager reference; never persist raw integration credentials in the database.

`AuditEvent` uses a target type and target ID rather than a foreign key to every module's table. This deliberate polymorphic reference lets audit survive target archival/deletion and avoids cross-module ownership violations. At insertion, the owning module validates target existence and tenant. Actor ID and a privacy-safe actor snapshot preserve attribution. Audit payloads must not contain credentials or unnecessary sensitive fields.

## 5. Relational integrity and security requirements

- Define composite foreign keys or equivalent database constraints for tenant-owned parent-child links. Do not rely only on application validation to prevent cross-tenant references.
- Apply RLS to tenant-owned tables with transaction-local, server-verified tenant context. The runtime role is not the table owner and has no `BYPASSRLS`.
- Enforce tenant-scoped uniqueness for organization slugs, membership, partner role, document sequence, invoice/order numbers where applicable, and provider IDs.
- Keep independent line, tax, address, identifier, and reference records relational. Use versioned JSONB only for variable raw provider/OCR payloads, not canonical amounts, roles, permissions, or relationships.
- Use exact decimal data types and explicit ISO currency codes for amounts. Never store authoritative amounts as floating point.
- Deletion is a lifecycle operation, not a cascading purge across immutable evidence, payment allocations, reconciliation decisions, or audit. Apply legal holds and approved retention policy before erasure/anonymization.
- Validate uniqueness and upper bounds in a transaction for payment allocations; lock relevant rows deterministically and append audit state in the same transaction.
- Store source files in private object storage, tenant-scoped and checksum-verified. A database reference is not authorization to retrieve an object.
- Add integration tests for RLS, composite-key tenant isolation, branch-level membership scope, concurrent payment allocation, audit append-only grants, and tenant deletion/export boundaries.

## 6. Related decisions

- [Database Architecture](./database-architecture.md)
- [Database Technology Decision](./database-technology-decision.md)
- [Financial Data Strategy](./financial-data-strategy.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [Tenant Isolation Strategy](./tenant-isolation-strategy.md)
- [Entity Catalogue](./entity-catalogue.md)
- [Financial Data Model](./financial-data-model.md)
- [Financial Business Rules](./financial-business-rules.md)
- [ER Diagram](./diagrams/er-diagram.mmd)
