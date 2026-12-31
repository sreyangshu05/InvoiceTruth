# InvoiceTruth Integration Registry

**Phase:** 01 - System Architecture  
**Prompt:** P01-018 - Third-Party Integration Architecture  
**Status:** Candidate register; no vendor contract or production connector approved  
**Research date:** 2026-11-30

## 1. How to read this registry

This is a feasibility assessment, not a commitment to implement or a statement that InvoiceTruth is already authorized by any provider. **Verified** items are limited to the cited official documentation. **Validate before build** items require current provider confirmation, sandbox verification, legal/security review and product approval. Rate limits and plan availability can change; no numeric quota is assumed unless confirmed for the target tenant and plan.

Release terms:

- **V1:** User-driven CSV/PDF/OFX import, email forwarding, upload/export and manual fallback.
- **V1.5:** Candidate live accounting connectors; `OQ-01`, `D-06`, `OQ-06` remain open.
- **V2+:** Candidate consented bank/payment feeds and other syncs; requires use-case, eligibility and consent approval.
- **Conditional infrastructure:** Provider-neutral OCR, storage and email processing only after `D-02`, `D-05`, `D-07` and processor/privacy gates.

## 2. Accounting and ERP

| Candidate | Availability and authentication | Data, direction and permissions | Limits, webhooks and recovery | Credential/security and feasibility |
|---|---|---|---|---|
| **Zoho Books** | Official REST API; API roots vary by data center. Docs describe OAuth scopes and an organization ID sent with requests. **Verified.** | Potential read-only contacts, bills/invoices, purchase orders and payments. V1.5 candidate, not selected. Resolve each endpoint's exact scopes and supported object mapping before build. | Provider documents API call limits; exact applicable quota and webhook/event coverage must be verified for product, region and account. Use pagination, provider retry guidance, checkpoints and idempotent imports. | OAuth token in secret manager; bind selected Zoho organization to one InvoiceTruth tenant/entity. API and India data center are feasible candidates; market fit and `D-01`/`D-07` remain unresolved. |
| **QuickBooks Online (Intuit)** | Official developer portal documents QuickBooks Online APIs; OAuth 2.0 is the candidate authorization flow. Exact app review, sandbox and scope details require project-specific verification. | Candidate read-only import of suppliers, bills, purchase orders and payment records. Preserve source IDs and accounting status separately; no write-back assumption. | Verify per-app/company quotas, pagination, webhook coverage, retries, sandbox and data-access terms from current official docs before implementation. | Keep refresh/access credentials in secret manager, support revocation/reconnect and company binding. Feasible candidate, but current product scope and first-integration priority are open. |
| **Xero** | Official Accounting API documentation covers requests, responses and limits; use provider-approved OAuth authorization and tenant selection, verifying current consent scopes and app requirements. | Candidate read-only import of contacts, bills, purchase orders and payments where enabled. Do not equate an accounting payment record with bank settlement. | Limits are provider-defined and may vary. Verify current quotas and webhook event coverage; honor throttling and build cursor-based/idempotent recovery. | Store OAuth credentials outside tenant rows; restrict connection to the chosen Xero tenant and approved scopes. V1.5 candidate; validate availability by launch geography and customer cohort. |
| **TallyPrime** | Candidate is a local Tally bridge/XML integration, not assumed to be cloud OAuth. Tally deployment, version, company selection and local network reachability need a supported integration design and vendor documentation review. | Candidate local, user-authorized export/import for suppliers, POs, bills and payment references. Prefer explicit read-only export first. | A local bridge can be offline or unavailable; queue/checkpoint locally and reconcile delivery results. Do not expose a customer Tally port publicly. Confirm supported XML/API behavior, rate characteristics and error codes against target installations. | Use a narrowly permissioned local connector and mutually authenticated outbound channel if cloud synchronization is approved. V1 uses CSV/PDF fallback; V1.5 candidate given `T-06`. |
| **Odoo (ERP reference candidate)** | Odoo 18 docs describe external API access through XML-RPC and state external API availability depends on the Custom plan; API keys are equivalent to passwords. **Verified.** | Potential integration for customer deployments; map only scoped contacts, purchase orders, bills, goods receipts and payment references after modules/version are confirmed. | Verify deployment-specific API availability, supported methods, quotas, event/webhook options and recoverability; use bounded polling if allowed. | API key is highly sensitive and must be stored like a password; avoid administrator credentials. Conditional ERP option, not a V1 target. |

**Accounting decision:** Start with manual imports and a normalized adapter contract. Choose the first live connector only after `OQ-01` customer evidence. Compare Tally bridge feasibility against cloud OAuth providers; do not make a provider-specific schema the canonical model. Read-only import is the safe initial proposal, while `D-06` leaves sync depth unresolved.

## 3. Bank data and payment platforms

| Candidate | Availability and authentication | Data, direction and permissions | Limits, webhooks and recovery | Credential/security and feasibility |
|---|---|---|---|---|
| **Bank CSV/OFX** | User downloads and uploads supported statement formats. No bank API credential required. V1 mandatory fallback. | Import statement lines into `BankTransaction`; map date, amount, direction, currency, reference and account alias. This is a source record, not automatic proof of a `Payment` or settlement. | No provider webhook. Validate format, opening/closing balances where available, overlapping periods and duplicate rows. User can correct column mapping and re-import idempotently. | Keep files tenant-private and auditable. **Ready for V1** subject to the bank-format corpus in `OQ-02`; PDF bank-statement OCR is not V1. |
| **India Account Aggregator ecosystem / Setu AA Gateway** | RBI directions define the Indian NBFC-Account Aggregator framework. Setu describes its AA gateway as operating with licensed AA partners and consented data-sharing flows. **Verified.** | Potential future, consent-led financial-information access. Data flow and permissible use depend on InvoiceTruth's legal role/eligibility and provider contract; do not assume eligibility or treat consent for one purpose as broad access. | Consent may be approved, rejected or withdrawn. Confirm API version, data classes, consent lifecycle, notification/webhook mechanism, quota, refresh semantics and failure recovery with the selected licensed partner. | Do not collect bank passwords, OTPs or raw FIP credentials. Require Indian regulatory counsel, FIU eligibility determination, explicit informed consent, purpose limitation, provider agreement and residency review before V2. Not approved for V1/V1.5. |
| **Razorpay** | Official API documentation describes REST APIs using dashboard-generated API keys with Basic Auth; official webhook documentation distinguishes webhooks from checkout callbacks. **Verified.** | Future read-only merchant-owned payment/settlement evidence only. Keep payment capture, refund and settlement/payout as separate records; InvoiceTruth must not initiate transactions. | Validate webhook signature, event ID and replay; fetch the source record as needed. Verify current API-specific quotas, retries, event coverage and settlement lifecycle before build. | Merchant creates restricted credentials where available; store in secret manager. Require authorized merchant ownership and terms review. Candidate only if target customer use case is validated. |
| **Other payment providers (e.g., Cashfree, Stripe)** | Candidate class only; this research did not verify current official API/auth terms for each provider. | Potential read-only settlement/payment references, never payment initiation. | Exact limits, webhook semantics, retries and available data are **not verified** here. Research official documentation before any design commitment. | No connection until provider-specific security, terms, geography, merchant consent, costs and mapping pass selection gates. |
| **Bank-data providers outside AA** | No direct bank credential aggregator selected. For any future provider, establish its regulated status, licensed partner(s), coverage and official consent flow first. | Only user-authorized and explicitly scoped statement/transaction data. | Provider-specific support, quotas, update cadence, webhooks and corrections remain unverified. | Reject screen-scraping or collection of online-banking credentials. Candidate assessment is jurisdiction-specific and gated by `D-01`, `D-07`, and legal review. |

## 4. E-commerce, inventory and ERP platforms

| Candidate | Availability and authentication | Data, direction and permissions | Limits, webhooks and recovery | Credential/security and feasibility |
|---|---|---|---|---|
| **Shopify** | Official developer documentation describes API usage limits; exact behavior depends on API and plan. Use provider-approved app authorization and minimal scopes; verify current OAuth and app-review requirements. | Potential source for orders, refunds, fulfillment and settlement-related references, but V1 is AP-focused and does not implement full order-to-cash. Do not map sales orders to `PurchaseOrder`. | Respect API-specific throttling; use provider-supported webhooks where appropriate, verify signatures and deduplicate events. Confirm event coverage and replay/recovery features for selected API version. | Merchant-admin approval required. Feasibility is conditional on a validated need for sales/fulfillment evidence and domain extension. |
| **Zoho Inventory** | Official REST API uses organization-scoped requests, documents regional data-center domains and API call limits. **Verified.** | Potential item, vendor, purchase order and fulfillment reference data; no V1 live connector. Keep inventory SKU/unit source IDs as aliases; avoid implicit unit conversion. | Exact quota varies/needs account-specific verification. Verify webhook support for required objects; use documented pagination, throttling behavior and idempotent sync. | OAuth token and organization selection must be tenant/entity scoped. Conditional candidate if Zoho Books is selected or inventory-only customer demand is demonstrated. |
| **Odoo Inventory / ERP** | External API access and API-key handling as described above; feature availability is plan and installation dependent. **Verified.** | Candidate PO, receipt and return evidence. ERP status alone does not establish physical delivery or accepted goods. | Verify module/model access, event support, per-instance limits and recovery behavior. Use explicit mapping and source timestamps. | Key handling is password-equivalent. Conditional candidate only after deployment/version and customer access are confirmed. |
| **Other inventory/ERP systems** | Candidate category, no provider selected. API access, auth, licensing and sandbox availability vary by vendor. | Restrict to required master data and evidence records; no V1 ERP replacement or broad bidirectional sync. | Rate limits, webhooks, retries and data export vary; document them per selected vendor before estimates. | Validate demand and exact module boundary before adding an adapter. Use CSV/PDF fallback meanwhile. |

## 5. Email, identity, and notifications

| Candidate | Availability and authentication | Data, direction and permissions | Limits, webhooks and recovery | Credential/security and feasibility |
|---|---|---|---|---|
| **Dedicated email forwarding / inbound service** | V1 product choice: tenant-specific forwarding address, rather than user mailbox OAuth. Amazon SES documents inbound mail receiving with recipient-based receipt rules and delivery actions such as S3/SNS; receiving is region-dependent. **Verified for SES.** | Inbound-only document attachments and minimal message envelope metadata. Verify tenant route; retain only needed attachment/evidence metadata, not unrelated mailbox content. | Inbound provider events may arrive more than once. Verify authenticity, deduplicate message IDs, quarantine unsafe attachments, surface parse/bounce failures and provide direct upload fallback. Confirm region support, quotas, malware controls and retention for selected provider. | Workload identity for processing; no user mailbox password. SES is a candidate, not selected. Direct upload remains mandatory fallback. |
| **Gmail API** | OAuth scopes grant varying mailbox access; Google recommends the narrowest necessary scope and identifies restricted scopes such as `gmail.readonly`/`gmail.modify`, with verification obligations for public apps. **Verified.** | API may expose mailbox data beyond a single invoice. Do not use for default V1 ingestion; use forwarding. Only consider a narrowly scoped, explicitly consented integration after app verification and privacy review. | Validate Gmail quotas, push notification/watch lifecycle and renewal/recovery details against the selected workflow before build. Mailbox polling is not an acceptable silent fallback. | OAuth tokens in secret manager; user consent, app verification, retention controls, disconnect and data deletion policy required. Avoid restricted scopes unless essential. |
| **Microsoft Graph mail** | Graph provides delegated and application mail permissions; Microsoft advises least-privileged permissions. **Verified.** | Mail access can span message data; prefer forwarding or a dedicated shared mailbox with narrow delegated access. Do not default to tenant-wide application mailbox permissions. | Verify selected subscription/webhook lifecycle, throttling, retry and renewal requirements. Use direct upload when Microsoft connection is unavailable. | OAuth, tenant admin/user consent as required; mailbox scope must be constrained and audited. Explicit consent and privacy review required. |
| **Google/Microsoft OIDC identity** | Existing architecture candidate for sign-in; use OIDC and application-side tenant membership/RBAC. Identity federation is separate from permission to read mailbox content. | Authentication only; do not infer business data access from identity provider membership. | Follow issuer/JWKS/key rotation, session expiry and IdP outage policy in authentication design. | Validate issuer, audience, redirect, nonce/state, MFA and account-linking behavior. Vendor choice remains open. |
| **Email notifications** | Transactional provider is unselected; V1 may use approved email delivery and in-app notification. | Outbound notification intents, not a source of financial truth. Avoid sensitive invoice/bank detail in email bodies; link to authenticated app. | Track accepted/bounced/delivered where supported. Retry transient failures only; deduplicate notification intents and surface terminal failures. | Store provider credentials in secret manager. Select after deliverability, geography, DPA, pricing and retention review. |
| **SMS / WhatsApp Business Platform** | WhatsApp Cloud API official overview describes business messaging APIs and webhook notifications. This is a business platform, not permission to read personal WhatsApp messages. SMS vendor not selected. | Defer pending `D-14`, geography, template/content and consent decisions. Never scrape employee or supplier chats; no unsolicited financial data. | Verify template approval, delivery events, quotas, retries, regional pricing and opt-out semantics before selection. | Require explicit recipient consent, data-minimized content, platform policy review, secure webhook validation and opt-out handling. Not a V1 dependency. |

## 6. OCR, document AI and cloud storage

| Candidate | Availability and authentication | Data, direction and permissions | Limits, webhooks and recovery | Credential/security and feasibility |
|---|---|---|---|---|
| **AWS Textract** | Official docs describe OCR/layout/form/table extraction and asynchronous processing for multi-page documents. **Verified.** | Document bytes or controlled object references sent for extraction; return candidate text/layout/fields into versioned `ExtractionResult`. | Async job completion and quota/region details must be validated for selected document types and target region. Poll/consume completion safely, retry transient failures, and retain manual correction fallback. | Least-privilege workload role; confirm selected region supports required features. `Textract Insights` regional availability noted in prior analysis may conflict with `D-07`; benchmark and verify before selection. |
| **Azure AI Document Intelligence** | Official overview identifies Document Intelligence v4.0 as GA at time of research. **Verified.** | Candidate OCR/layout/document extraction through a provider adapter; use InvoiceTruth schema and preserve provider/model provenance. | Confirm model and region support, quotas, async operation polling, retry behavior, retention and current price before use. | Managed identity/least privilege; do not send customer documents until region, DPA and no-training/retention terms are approved under `D-05`/`D-07`. |
| **Google Document AI** | Official overview documents Document AI processors and document processing capabilities. **Verified.** | Candidate document OCR/extraction, converted into versioned extraction candidates. | Confirm processor availability, region, quotas, async semantics and pricing for target document types. | Workload identity; provider and geography remain unselected pending D-05/D-07. |
| **Private object storage (AWS S3 / Azure Blob / Google Cloud Storage)** | Cloud object storage is the proposed evidence store; no vendor selected. | Original uploads and controlled derivatives, private tenant namespace, version/checksum metadata. Storage is not an external domain system of record. | Verify region, request/throughput quotas, object versioning/retention, lifecycle, access logging, upload size, multipart handling, durability and recovery with the selected service. | Workload identity, encryption keys, private access, tenant-scoped object paths and short-lived scoped URLs. Require upload/download authorization and integrity verification. |

OCR/storage selection requires representative documents, measured extraction accuracy, confidence and human-review rates, p95 latency/cost, data retention and residency, no-training terms, deletion behavior, legal approval and a working outage fallback. A provider output never verifies a delivery or settles a payment.

## 7. Cross-cutting integration controls

| Area | Required baseline |
|---|---|
| Authorization | Bind each connection to an authenticated tenant and authorized organization/entity. Client-supplied tenant/provider account IDs are not authorization. |
| Secrets | Secret manager references only in application records; never log tokens, passwords, private keys, signed URLs, raw bank credentials or webhook secrets. Rotate/revoke and alert on credential expiry. |
| Webhooks | HTTPS, signature/MAC verification, timestamp/replay protection, event deduplication, bounded body size, connection binding, durable inbox before successful acknowledgment. |
| Retries | Follow provider retry guidance and `Retry-After`; bounded exponential backoff with jitter for transient failures; no retry on invalid scope, revoked consent or permanent schema/validation errors. Project baseline: up to three transient retries, then DLQ/visible operator action. |
| Idempotency | Use tenant-scoped external record and event IDs; retain mapping version and cursor. Safe replay must not duplicate documents, payments, allocations, approvals or audit facts. |
| Data handling | Minimize and redact raw payloads; enforce regional processing, retention and deletion commitments. Keep original source values and accepted normalized values separately. |
| Monitoring | Per-connection health, run duration, last successful cursor, lag, fetched/accepted/rejected/duplicate counts, throttle/error classes, retry/DLQ age, webhook failures and provider costs. No sensitive payload/amount labels. |
| Manual fallback | Each integration outage has a supported upload/export or manual workflow. Integration failure cannot produce false success or silently skip records. |

## 8. Official documentation and evidence

Pages consulted on 2026-11-30; provider documentation is subject to change.

### Accounting, inventory and ERP

- [Zoho Books API introduction](https://www.zoho.com/books/api/v3/introduction/) — REST API, organization ID, data-center domains and call-limit section.
- [Zoho Inventory API introduction](https://www.zoho.com/inventory/api/v1/introduction/) — REST API, organization ID, regional domains and call-limit section.
- [QuickBooks Online developer documentation](https://developer.intuit.com/app/developer/qbo/docs/get-started) — official entry point; dynamic portal contents require project-specific verification.
- [Xero Accounting API overview](https://developer.xero.com/documentation/api/accounting/overview) — requests, responses and limits.
- [Odoo 18 External API](https://www.odoo.com/documentation/18.0/developer/reference/external_api.html) — XML-RPC, Custom plan availability, API key handling.
- TallyPrime: verify the current official TallyPrime developer/integration reference for supported XML/bridge behavior and target installation version before design approval. No exact source URL or protocol claim is asserted here.

### Banking and payments

- [RBI NBFC Account Aggregator Master Directions](https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=10598) — regulatory framework and financial-information use constraints.
- [Setu Account Aggregator overview](https://docs.setu.co/data/account-aggregator/overview) — consent flow, licensed AA partners, FIU/FIP terms and API onboarding context.
- [Razorpay API documentation](https://razorpay.com/docs/api/) — REST API/authentication reference.
- [Razorpay webhooks](https://razorpay.com/docs/webhooks/) — webhook event integration reference.
- [Shopify API usage limits](https://shopify.dev/docs/api/usage/limits) — limits vary by API/plan and must be handled.

### Email, notifications, OCR and storage

- [Gmail API authorization scopes](https://developers.google.com/workspace/gmail/api/auth/scopes) — least-scope guidance, restricted scopes and app verification context.
- [Microsoft Graph permissions reference](https://learn.microsoft.com/en-us/graph/permissions-reference#mail-permissions) — delegated/application permissions and least-privilege guidance.
- [Amazon SES email receiving](https://docs.aws.amazon.com/ses/latest/dg/receiving-email.html) — inbound receiving, receipt rules, S3/SNS delivery and regional availability.
- [WhatsApp Business Platform overview](https://developers.facebook.com/documentation/business-messaging/whatsapp/about-the-platform) — business messaging APIs and webhook events.
- [AWS Textract overview](https://docs.aws.amazon.com/textract/latest/dg/what-is.html) — OCR/layout/forms/tables and asynchronous processing.
- [Azure AI Document Intelligence overview](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/overview) — service capabilities and current version reference.
- [Google Document AI overview](https://cloud.google.com/document-ai/docs/overview) — processor capabilities and service overview.

## 9. Related documents

- [Integration Architecture](./integration-architecture.md)
- [External Data Mapping](./external-data-mapping.md)
- [High-Level Architecture](./high-level-architecture.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)
