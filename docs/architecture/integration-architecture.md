# InvoiceTruth Third-Party Integration Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-018 - Third-Party Integration Architecture  
**Status:** Proposed architecture for review  
**Research date:** 2026-11-30

## 1. Decision summary

Use the existing Integration module as a provider-neutral anti-corruption boundary. Each connector owns provider authentication, consent, API calls/webhooks, external IDs, sync cursors, mapping/version metadata and operational state; it invokes domain modules only through public commands and events. Provider payloads and credentials do not enter core domain logic.

The approved MVP fallback is file-based and user initiated: CSV/PDF documents and CSV/OFX bank statements. Live accounting synchronization is V1.5, consented bank feeds are V2, and no integration may execute payments, scrape online-banking credentials, read a personal mailbox without explicit narrow consent, or access WhatsApp/private third-party content without an approved channel and purpose.

No vendor is selected for accounting, banking-data, OCR, object storage, email processing or notifications. `D-01`, `D-02`, `D-05`, `D-06`, `D-07`, `D-13`, `D-14`, `OQ-01`, and `OQ-06` remain applicable. See the [Integration Registry](./integration-registry.md) for feasibility profiles and evidence.

## 2. Scope and phased ecosystem

| Capability | V1 baseline | Future candidate / gate |
|---|---|---|
| Identity and SSO | Managed OIDC; Google/Microsoft are identity options, not mailbox-reading integrations | Provider selection remains subject to deployment region, terms and federation review. |
| Email intake | Dedicated tenant forwarding address plus direct web/mobile upload | Use a transactional/inbound email provider; never silently connect or crawl a user's whole mailbox. |
| OCR and document AI | Asynchronous adapter with manual-review fallback | Select a vendor only after `D-05` benchmark, `D-07` region, retention/no-training terms, DPA and per-document cost review. |
| Object storage | Private, tenant-scoped, immutable/versioned evidence storage | Select cloud/provider with region and retention decisions (`D-02`, `D-07`, `D-10`); the provider is infrastructure, not an end-user integration. |
| Accounting | CSV/PDF import and portable export | V1.5 OAuth/local-bridge connectors; first provider and read-only vs write-back depend on `OQ-01` and `D-06`. |
| Bank data | User-uploaded CSV/OFX with mapping and balance validation | Consented live feeds no earlier than V2; Indian Account Aggregator feasibility requires regulatory, FIU eligibility, consent, provider and data-use review. |
| Payment platforms | Import settlement CSVs/vouchers where needed; InvoiceTruth does not initiate or settle payments | Read-only merchant-owned payment/settlement events only after use-case and terms validation. |
| E-commerce, inventory and ERP | No live connector required for V1; use approved CSV/PDF evidence | Prioritize only against a validated customer cohort and scoped integration economics; keep source IDs and mapping tenant-specific. |
| Notifications | In-app and email patterns; email is also used for intake/transactional notices | SMS/WhatsApp Business API are subject to `D-14`, consent, templates, geography, cost and platform terms; never scrape messages. |

This scope preserves the P00-014 MVP exclusions: no live bi-directional accounting sync, no bank-account login scraping, no PDF bank-statement OCR in V1, and no accounting GL, payment execution or tax filing.

## 3. Integration module and boundaries

The Integration module owns `IntegrationConnection`, provider configuration, external account IDs, authorization metadata, sync cursor/checkpoint, webhook subscription state, mapping version, run status, and secret-manager references. The Integration module does not own imported invoices, transactions, parties, delivery records or reconciliation decisions.

Every connector implements a bounded provider adapter for:

1. Capability/region discovery and connection validation.
2. Explicit authorization/consent and least-privilege permission request.
3. Paginated incremental fetch or provider event acceptance.
4. Schema normalization into versioned external DTOs.
5. Idempotent mapping to a domain command or staged review item.
6. Cursor/checkpoint update only after durable processing.
7. Disconnect, token revocation, credential rotation and data-retention handling.

Provider modules call public domain interfaces. Accounting and banking records are imported through an integration orchestrator; the connector cannot directly edit another module's persistence or turn an external status into a verified/paid/delivered fact.

## 4. Authentication, consent, and credential security

- **OAuth providers:** Authorization Code + PKCE, one-time `state`/`nonce`, exact redirect validation, explicit consent screen, minimal scopes, tenant/connection binding, refresh-token rotation/reuse detection where supported, revocation on disconnect and step-up for owner approval.
- **Merchant API keys:** Use only a merchant-generated restricted key where OAuth/partner authorization is unavailable; require merchant account ownership, read-only resource scopes if available, rotation and a secure setup flow. Never accept bank login passwords, OTPs, card numbers or CVVs.
- **Account Aggregator:** Use only a provider-mediated consent artefact after verifying InvoiceTruth's legal eligibility and permitted purpose/data classes. The customer approves and can revoke consent; do not capture FIP credentials or treat an AA connection as standing permission for unrelated use.
- **Email:** Dedicated forwarding address or explicitly configured shared mailbox with narrow controls; verify the recipient-to-tenant route and sender/message provenance. Gmail/Microsoft mailbox APIs require explicit OAuth scopes and may provide access to broad mailbox data, so do not enable them by default.
- **Cloud/OCR providers:** Use workload identity/managed roles and service-to-service credentials in a secret manager. Do not put keys in source, tenant configuration rows, queue messages, URLs or logs.
- **Credential records:** Database stores provider, secret-manager reference, scopes, connection owner, rotation/revocation metadata, consent purpose/expiry and health state, not the secret itself. Encrypt secret material; restrict retrieval to the connector workload.
- **Consent and terms:** Before enabling a provider, review API agreement, permitted use, commercial/app review, customer disclosure, data-processing/subprocessor terms, data location, retention/deletion, model-training use, breach notification and audit obligations. Reject or disable a connector if its terms do not support the stated purpose.

## 5. Synchronization and data authority

- V1 ingestion is user initiated. V1.5 accounting connectors should begin with a read-only import proposal; `D-06` is not decided and any write-back needs a separately approved field map, authorization policy and product scope.
- Each imported record keeps tenant, connector/connection, external tenant/account ID, external record ID, source type, source version/modified time, import time, mapping version, currency, checksum or stable deduplication key, and audit provenance.
- Stage and validate external data before domain acceptance. A provider payload is evidence/source input, not a trusted command. Corrections create new versions/events; they do not overwrite original documents, extracted values, bank rows, or audit history.
- Provider updates must not silently overwrite a tenant-corrected InvoiceTruth value. Use field ownership rules, explicit conflict cases, and human resolution where records disagree.
- Duplicate provider events and file imports are expected. Deduplicate using scoped external IDs and stable idempotency keys; match an accounting payment and a bank row without double-counting either.
- Deletions/disconnections create tombstones and stop future pulls. Preserve already accepted financial/evidence history under approved legal retention; do not erase audit attribution because the remote object disappeared.
- All financial amounts are exact decimals with currency. Do not infer FX conversion or translate provider-specific status directly to settlement, delivery verification or reconciliation.

Detailed field ownership and mappings are in [External Data Mapping](./external-data-mapping.md).

## 6. Webhooks, retries, and recovery

- Treat webhooks as notifications to fetch/reconcile a source record, not authoritative financial events by themselves.
- Verify provider signature/MAC, expected endpoint/connection, timestamp, replay window and payload size. Deduplicate event IDs. Enqueue only after durable acceptance; respond successfully only when the event is durably recorded.
- A webhook is a hint; perform an idempotent API fetch or reconciliation before applying changes. Poll with provider-supported cursors as a recovery path where terms permit.
- Respect provider `Retry-After`/rate-limit headers, per-connection quotas and concurrency limits. Apply bounded backoff with jitter; do not retry permanent authorization/schema/validation errors.
- Follow `NFR-REL-02`: up to three transient retries with exponential backoff, then a monitored dead-letter state and authorized replay after remediation. Circuit-break provider outages so API/upload/manual review paths remain available.
- Handle expired credentials by one safe refresh attempt where supported; otherwise stop sync, mark `reauthentication_required`, notify the tenant administrator, and preserve the last successful cursor.
- Use checkpointed pagination and small transactional batches. On partial failure retain completed batch state and resume from a durable cursor; never restart an import in a way that duplicates payments or skips rows.
- Provider schema drift, revoked consent, throttling, expired credentials, invalid webhook signatures, partial sync and permanent record rejection have distinct operator-visible statuses and recovery instructions.

## 7. Observability and operations

Measure by provider and tenant-safe connection reference:

- Connection health, authorization expiry, consent expiry/revocation and last successful validation.
- Sync run start/end, cursor age, records fetched/accepted/rejected, duplicate count and partial completion.
- API latency/error class, retry count, 429/5xx rate, circuit-breaker state and provider quota/backlog.
- Webhook acceptance/signature failure/deduplication/lag; dead-letter age and replay result.
- OCR cost, pages/documents, provider/model, processing latency and confidence/review rates.
- Storage upload/integrity errors, email-bounce/parse outcomes, and notification delivery states.

Do not log raw provider payloads, mailbox content, OCR text, bank narration, financial amounts, bearer URLs, tokens or secrets. Use opaque record IDs and correlation IDs; apply tenant-safe metric labels and redaction. Integration status must be visible to authorized tenant admins without leaking provider credentials.

## 8. Provider selection gates

Before any connector is enabled in production, require:

1. Named customer use case, product phase, owner and manual fallback.
2. Current official API documentation, sandbox access, supported product plan/region and verified rate-limit/webhook behavior.
3. OAuth/app approval or merchant/provider onboarding, requested scopes, customer consent flow and revocation path.
4. Legal review of provider and subprocessor terms, regulatory role, customer data-use purpose, DPA, retention and residency (`D-07`).
5. Canonical field map and direction, conflict/deletion semantics, deduplication and audited reconciliation.
6. Failure/retry/DLQ/credential-recovery runbook, observability, quota/cost telemetry and tenant isolation tests.
7. Security approval of secret storage, webhook validation, threat model and least privilege.

## 9. Related documents

- [Integration Registry](./integration-registry.md)
- [External Data Mapping](./external-data-mapping.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Document Security Model](./document-security-model.md)
- [OCR Architecture](./ocr-architecture.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
