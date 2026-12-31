# InvoiceTruth Privacy Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-022 - Complete Security Architecture  
**Status:** Proposed privacy controls; jurisdictional applicability requires legal review  
**Date:** 2026-11-30

## 1. Privacy objectives and limits

Collect and process only the personal and financial data necessary for the approved InvoiceTruth use case; bind it to a clear purpose, tenant, region, retention period and authorized recipient. Privacy controls apply across first-party processing, logs/traces, customer support, subprocessors, backups, exports and deletion.

This is an architecture baseline, **not legal advice or a compliance determination**. Launch geography (`D-01`), data residency (`D-07`), document retention (`D-10`), external access (`D-13`) and notification choices (`D-14`) are unresolved. Privacy counsel must determine the controller/processor roles, legal bases, notices, rights, cross-border transfers, statutory retention and incident duties for each launch market and integration.

Do not infer that a single law applies to all tenants or that choosing an India region alone establishes DPDP compliance. Data localization and cross-border transfer restrictions must be assessed from the current law/rules, regulator directions, customer contract and data class.

## 2. Data inventory and classification

| Data class | Examples | Purpose / minimization | Access and handling |
|---|---|---|---|
| Identity and account data | User ID, verified email/phone, OIDC subject, session state, MFA/recovery and invitation metadata | Sign-in, account recovery, membership and security; avoid collecting identity attributes not used by the product | Identity module, restricted support/security access, encrypted at rest; credentials/tokens never in logs |
| Business contact and entity data | Organization names, supplier/customer contacts, business addresses, tax identifiers, branch/ledger references | Tenant setup, supplier resolution, invoice evidence; only fields needed for matching, operations and legal obligations | Tenant-scoped; field masking and role access; tax/contact data treated as sensitive |
| Financial and transaction data | Invoice totals/lines/tax, payment allocations, bank statement rows/narration, currency, supplier statements | AP reconciliation and evidence; no raw bank credentials or card security data | High sensitivity; exact decimal fields, tenant/entity authorization, no plain logs/metrics, no broad analytics reuse |
| Document and derivative data | Original PDFs/images, delivery evidence, email attachments, previews, OCR text/bounding boxes | Evidence processing and audit; preserve originals; send to external processors only on approved purpose and terms | Private object storage, immutable version/checksum, quarantine, approved region, scoped access, no general telemetry capture |
| Workflow and audit data | Approval reasons, discrepancy notes, actors, timestamps, state changes | Accountability, investigation and required audit | Append-only or versioned, restricted, tenant-scoped; redact unnecessary personal/financial content in free text |
| Integration data | OAuth scopes, external IDs, sync cursors, webhook references, imported source records | Authorized synchronization and provenance | Secret manager for credentials; connection-to-tenant mapping; purpose-limited fields, region and deletion review |
| Operational/security telemetry | Correlation/trace IDs, safe error class, route/job type, tenant reference where authorized | Service reliability and security monitoring | Redacted, restricted, low-cardinality metrics, regional backend and bounded retention; never raw document/amount/token |
| Backups and exports | Encrypted database/object snapshots, tenant export archives, integrity manifests | Recovery, portability, statutory/contractual retention | Separate privilege, encryption, immutable controls, audited access, retention/legal-hold/deletion coordination |

## 3. Privacy-by-design controls

- **Purpose and notice:** Explain each use (ingestion, OCR/extraction, matching, reconciliation, audit, integrations, security telemetry) and any external processor to users/admins. Do not reuse financial/document data for advertising, unrelated profiling or model training without a separately valid basis and explicit approval.
- **Minimization:** Request only provider fields/scopes needed for the documented integration. Prefer user-uploaded CSV/OFX and dedicated forwarding over broad bank/mailbox access. Do not collect bank passwords, OTPs, full card data or unrelated private messages.
- **Tenant separation:** Tenant is the data-access boundary; entity scope and role/field masking further restrict access. No cross-tenant matching, analytics, support browsing or telemetry drill-down by default.
- **Human review and provenance:** OCR/model outputs are candidate data with source/page/model/version provenance. Human correction appends a version; source documents and historical financial values are not silently overwritten.
- **Processor management:** Maintain a subprocessor/service register with data categories, purpose, region, access, retention/deletion, no-training terms where relevant, DPA/contract, incident terms and assessment owner. No provider receives real customer documents before approval.
- **Data subject and tenant rights:** Provide an authenticated intake for access/correction/export/deletion requests. Verify identity and authority without over-collecting proofs; preserve audit attribution; coordinate legal holds, statutory record retention, tenant exports, processors, indexes, caches, active jobs and backups.
- **Retention:** Assign retention per data class/jurisdiction/contract. `D-10` is unresolved; never assume one global 7–8 year rule. Stop new processing on offboarding, revoke links/credentials, tombstone queued work, delete eligible active data and document backup/object-lock exceptions.
- **Regional handling:** Keep database, object storage, OCR, queue, telemetry, secrets and backups within approved regions or approved transfer mechanisms. Region choice must include subprocessor/support access and disaster recovery, not just primary storage.
- **Privacy incidents:** Preserve evidence, restrict access, assess affected data subjects/tenants, processor involvement, notification obligations and deadlines with counsel; do not promise a universal notification period before jurisdiction mapping.

## 4. Candidate regulatory and assurance requirements

Applicability depends on where InvoiceTruth is established, markets served, data subjects, customer role, data flows and any regulated integration. Legal counsel must produce a launch-market applicability matrix and confirm the current text/rules before production.

| Framework / law | Potential trigger | Architecture impact / current position |
|---|---|---|
| **India Digital Personal Data Protection Act, 2023 and rules/commencement instruments** | Processing digital personal data in the Act's scope; applicability and operative provisions depend on current commencement/rules and role. | Privacy notices, purpose/consent or other applicable basis, security safeguards, processor terms, rights/grievance and breach handling require legal mapping. Do not assert blanket localization from the Act alone; evaluate current transfer restrictions and sector obligations. |
| **India CERT-In Directions under IT Act section 70B (2022)** | Potentially applicable to covered entities/service providers and incident types. | Counsel to determine applicability, reporting timelines, log retention/location and points of contact; design preserves security event evidence and region-controlled logs without committing a legal deadline here. |
| **EU GDPR** | EU establishment or offering services to/monitoring people in the EU under territorial-scope rules. | Determine controller/processor roles, legal basis, transparency, data-subject rights, processor contracts, DPIA where required, breach process, retention and international-transfer mechanism. |
| **UK GDPR / Data Protection Act 2018** | UK establishment or in-scope offering/monitoring in the UK. | Separate UK applicability/transfer assessment and contractual terms; do not assume EU transfer mechanism automatically covers UK. |
| **US state privacy laws (including California CCPA/CPRA where thresholds and scope apply)** | State-specific territorial, business, data and threshold tests. | Map consumer/business-contact data definitions, notice/rights/processor contract and opt-out requirements per state; do not assume all B2B financial records are exempt. |
| **PCI DSS** | Only if InvoiceTruth stores, processes, transmits cardholder data/sensitive authentication data or can impact the cardholder data environment. | Product boundary is no payment execution and no card PAN/CVV storage. Reassess before accepting card data or expanding payment integrations; use a payment provider-hosted flow where appropriate. |
| **RBI Account Aggregator framework/directions** | If InvoiceTruth or its partner participates in regulated AA data sharing or acts in a covered role. | Legal/eligibility and provider review before any live AA feed; explicit consent/purpose, permitted use, retention and withdrawal. A generic financial-document SaaS is not assumed to be eligible as an FIU. |
| **Customer/industry financial-record obligations** | Customer jurisdiction, industry, tax/accounting rules, contract and record class. | Tenant retention/export/legal-hold configuration must be reviewed; the SaaS does not claim to satisfy every customer's statutory accounting retention by default. |
| **ISO/IEC 27001, NIST CSF 2.0, OWASP ASVS** | Voluntary risk-management, security verification or customer assurance requirements; contract may make them relevant. | Use as implementation/assessment baselines; certification or attestation requires a separate scoped program and independent evidence. These are not substitutes for privacy-law compliance. |

## 5. Data rights and lifecycle

1. Authenticate requester and verify tenant authority and applicable data-subject identity/authority.
2. Scope records by tenant, entity, source, processor and purpose; do not expose another contact's or tenant's data.
3. Apply masking and legally required exclusions; document legal hold, security investigation or statutory-retention exceptions with reason and reviewer.
4. Export or correct through owning domain modules with provenance and audit; corrections preserve source evidence and historic values.
5. For deletion, block new access/jobs, revoke integrations/links, cancel eligible work, purge active copies/caches/indexes/processor data when permitted, retain required audit/tombstone records, and track backup expiry.
6. Verify completion with tenant-scoped inventory, object checksum/reference checks and processor confirmations where applicable; communicate any immutable backup/legal exception accurately.

## 6. Open privacy decisions before production

- Resolve launch geography, data-residency and transfer/DR region (`D-01`, `D-07`).
- Resolve statutory, customer-contract and product retention/deletion model (`D-10`) including audit, backups and immutable object versions.
- Approve OCR/email/accounting/bank/payment and telemetry processors, data categories, locations, retention and model-training terms.
- Determine controller/processor roles and notices for tenant/user, suppliers, customers, employees, auditors and email senders.
- Determine whether any live bank-data/AA integration meets regulatory and contractual eligibility and consent requirements.
- Approve data-subject request, breach-response, regulator/customer notification and subprocessors processes for each launch jurisdiction.

## 7. Official references

- [India Code: Digital Personal Data Protection Act, 2023](https://www.indiacode.nic.in/handle/123456789/22051) — confirm the current consolidated law, rules and commencement with counsel.
- [MeitY Data Protection Framework](https://www.meity.gov.in/data-protection-framework) — government portal/reference; availability may vary.
- [CERT-In Directions under section 70B](https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf) — applicability and current amendments require legal confirmation.
- [EU GDPR, Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj).
- [PCI Security Standards Council: PCI DSS](https://www.pcisecuritystandards.org/standards/pci-dss/).
- [RBI NBFC Account Aggregator Master Directions](https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=10598).
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework).
- [OWASP ASVS](https://asvs.owasp.org/).

## 8. Related documents

- [Security Architecture](./security-architecture.md)
- [Threat Model](./threat-model.md)
- [Security Control Matrix](./security-control-matrix.md)
- [Document Security Model](./document-security-model.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Observability Architecture](./observability-architecture.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
