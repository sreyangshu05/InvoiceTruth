# InvoiceTruth External Data Mapping

**Phase:** 01 - System Architecture  
**Prompt:** P01-018 - Third-Party Integration Architecture  
**Status:** Proposed mapping and synchronization policy  
**Date:** 2026-11-30

## 1. Mapping principles

External records are versioned source inputs, not replacements for InvoiceTruth domain facts. Connectors normalize into typed DTOs, apply a versioned mapping, and call the owning module's command/query interface. Only the owning domain module may accept or reject a mapped record.

Persist a tenant-scoped cross-reference keyed by `(tenant_id, connection_id, external_resource_type, external_record_id)` with provider/account identity, last-seen source version/time, mapping version, sync cursor and audit provenance. Never use an external ID as authorization or as a global unique key. Imports are idempotent and preserve source evidence and the originating provider.

## 2. Canonical mapping catalogue

| External concept | InvoiceTruth target | Initial direction | Mapping and conflict policy |
|---|---|---|---|
| Organization, company, branch, ledger | `Organization`, `BusinessEntity` | Import only after explicit account/entity selection | Map source organization/ledger IDs to tenant/entity IDs. Do not create a tenant from a provider payload; entity scope and base currency are verified by an Owner. |
| Vendor/supplier, customer/contact | `Party`, `BusinessPartnerRole`, `Contact`, `BusinessAddress`, `TaxIdentifier` | Import/suggest; later write-back only by approved connector | Preserve provider IDs and raw identifiers; normalize tax IDs by jurisdiction. Resolve duplicates through Entity Resolution; never auto-merge on similar name alone. |
| Purchase order and order line | `PurchaseOrder`, `PurchaseOrderItem` | Read-only import in selected accounting connector phase | Preserve supplier reference, external number, line IDs, quantity/unit, exact-decimal price, tax, currency, dates and source version. PO state does not prove delivery or receipt. |
| Supplier bill / purchase invoice | `PurchaseInvoice`, `PurchaseInvoiceItem`, `InvoiceTaxComponent`, `Document`/evidence reference | Read-only import candidate | Keep supplier source values and internal document/evidence reference distinct. Match to an existing uploaded document only with explainable evidence; do not overwrite user-verified invoice fields. |
| Credit/debit note or vendor adjustment | `PurchaseInvoice` document-kind record and `InvoiceAdjustment` application | Import as separate source; application requires domain validation/approval | Preserve note issuer, direction, currency and source amount. Do not infer payable effect solely from a provider's debit/credit label. |
| Bank statement line, bank feed transaction | `BankTransaction` | V1 CSV/OFX; future consented feed | Preserve imported row/raw source, bank account alias, date, exact amount, direction, reference and external transaction ID. De-duplicate overlap; a bank row is not automatically a `Payment` or settlement. |
| Accounting payment, bill payment, transfer | `Payment` plus typed `PaymentReference`; optional link to bank transaction | Read-only import candidate | Normalize direction/date/currency/reference and preserve external ID. If the same movement appears in a bank statement, link evidence and avoid double-counting; never create allocation solely because provider says “paid.” |
| Payment gateway payment, refund, settlement, dispute | `Payment` or `BankTransaction` only for matching source facts; discrepancy if inconsistent | Future read-only merchant-owned integration | A captured customer payment is distinct from a later merchant settlement/payout. Keep gateway transaction, refund and settlement references separate; do not initiate/capture/refund funds. |
| Delivery note, fulfillment, goods receipt, return | `DeliveryRecord`, `DeliveryItem`, `GoodsReceipt`, `ReturnRecord`, typed `Document` evidence link | Import only if the connector exposes actual delivery/receipt events and scope is approved | An ERP status or e-commerce fulfillment event is a recorded source, not independent proof of physical receipt. Keep delivered quantity distinct from accepted quantity and returns. |
| Inventory item, SKU, unit, warehouse | Tenant-scoped external-ID/SKU alias in mapping metadata, referenced by mapped PO/invoice/delivery lines | Defer; CSV/API reference data only after user approval | Do not add a global product master or silently rewrite invoice/PO descriptions. Resolve unit conversions explicitly; no implicit quantity conversion. |
| E-commerce order, refund, marketplace settlement | Future sales/receivable/settlement extension; not a V1 AP entity | Defer | V1 does not implement full AR/O2C; keep as a candidate only after receivable domain and settlement semantics are approved. Do not shoehorn a sales order into `PurchaseOrder`. |
| Email attachment / inbound message | Immutable `Document` and `DocumentVersion`; source channel and minimal envelope metadata | V1 dedicated forwarding address | Verify tenant route and attachment safety; retain the attachment as evidence, not the whole mailbox. Do not scrape inboxes or use sender display name as authorization. |
| OCR/document-AI result | `ExtractionResult`, `ExtractedField`; accepted values flow through owning module | V1 conditional on provider approval | Store provider/model/schema, input document version, confidence and source location. OCR output is a candidate; corrections append versions and do not change original bytes. |
| Cloud object or derivative | `DocumentVersion` private object reference and checksum | Internal storage adapter | Store provider/object version reference, region, integrity hash and retention state. No user-provided bucket/key; never expose storage credentials. |
| Provider event / webhook | Integration event log/outbox reference and a subsequent typed domain import | Future by connector | Verify signature/timestamp/replay and connection ownership. Treat event as a notification to fetch authoritative source data; never treat webhook payload alone as a payment/approval fact. |
| Notification delivery | `Notification` intent/status plus provider message reference | Email/in-app in V1; other channels later | Store channel, recipient membership/reference, template/version, provider event ID and delivery status. Do not store unnecessary message body or treat delivered/read state as business approval. |

## 3. Source-of-truth and conflict policy

Define field ownership for each connector and effective mapping version before enabling sync:

- **InvoiceTruth-owned:** evidence links, upload hash, extraction correction history, reconciliation decisions, discrepancies, approvals, audit events and InvoiceTruth payment allocations. External sync cannot rewrite or delete them.
- **External-system-owned on import:** provider record ID, provider document number, provider last-modified metadata and source-native status. Preserve source values separately from normalized presentation.
- **Shared/master data:** party/contact names, tax IDs, addresses, SKUs and units may differ. Store source-specific aliases; present conflicts for authorized user resolution rather than last-write-wins.
- **Monetary data:** parse into exact decimals with explicit currency and tax components. Reject precision/currency ambiguity; never silently convert FX or round a provider amount.
- **Dates:** distinguish source date-only fields from timestamp instants; retain source timezone where supplied and normalize event timestamps to UTC without changing accounting date.
- **Deletes:** remote deletion/disconnection creates an integration tombstone and prevents future pulls. It does not erase accepted evidence or audit history; handle retention under `D-10`.
- **Partial sync:** commit each validated batch with cursor and mapping version. Rejected rows are visible with source reference and reason; checkpoint only after durable outcomes. Replays must be idempotent.

## 4. Synchronization direction and write-back boundary

V1 uses manual CSV/PDF/OFX imports and portable exports as the universal fallback. A V1.5 accounting integration is recommended to begin with read-only import, but `D-06` explicitly leaves read-only versus bi-directional write-back unresolved and `OQ-01` leaves the first connector open.

Before write-back is approved, document:

1. Exact writable object types/fields and authoritative source for each.
2. User permission/consent, confirmation UX, approval/SoD policy and idempotency key.
3. Conflict, retry, provider rejection, duplicate, remote deletion and rollback/compensation behavior.
4. Whether write-back can change tax, total, payment status, bank data, source document or reconciliation state.
5. A sandbox round-trip test and audit trail linking the InvoiceTruth command to the remote request/response.

Never write a bank transfer, payment instruction, credit/debit adjustment, tax filing or full accounting ledger as an implicit side effect of reconciliation.

## 5. Privacy and data minimization

Request only fields needed for the documented use case. Keep external authorization separate from InvoiceTruth membership; a connected accounting account does not authorize all members of that tenant to see every provider field. Apply tenant/entity scope and field masking before reports, search, exports and notifications. Keep tokens and raw payloads out of logs; store only the minimal redacted response needed for provenance, deduplication and recovery under the provider's retention terms.

For private email, bank and payment data, require clear user authorization and purpose. Do not request broad mailbox or account access when a forwarding/import flow suffices. Do not collect customer card data, bank passwords, OTPs, or unrelated personal messages.

## 6. Related documents

- [Integration Architecture](./integration-architecture.md)
- [Integration Registry](./integration-registry.md)
- [Entity Catalogue](./entity-catalogue.md)
- [Financial Data Model](./financial-data-model.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Document Security Model](./document-security-model.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
