# InvoiceTruth Security Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-022 - Complete Security Architecture  
**Status:** Proposed security baseline for review; not a compliance attestation  
**Date:** 2026-11-30

## 1. Security objectives and standards

Protect confidentiality, integrity and availability of tenant financial records, documents, identities, audit history and integration credentials. The primary security boundary is each tenant and, where configured, its business entity/branch. Authentication, API selectors, object paths, queue messages, cache keys and provider identifiers are never authorization by themselves.

Use the OWASP Application Security Verification Standard (ASVS) as the implementation and test checklist; target **ASVS Level 2** for the authenticated financial-document SaaS, with Level 3-style review for particularly sensitive controls where justified. Use the OWASP API Security Top 10 and relevant Cheat Sheets for API, session, authentication, file upload, secrets, TLS and logging controls. Apply NIST CSF 2.0 to organize risk governance and NIST SP 800-30 Rev. 1 as a risk-assessment reference. These are engineering baselines, not certifications or legal compliance claims.

The security posture remains conditional on unresolved launch geography (`D-01`), deployment model (`D-02`), data residency (`D-07`), retention (`D-10`), identity/MFA choices and integration roles. Privacy/legal owners must confirm laws, contractual obligations, retention and residency before production processing.

## 2. Security architecture and trust boundaries

| Boundary | Assets crossing it | Main threats | Required controls |
|---|---|---|---|
| Public client/counterparty → CDN/API | Sessions, tenant selectors, uploads, commands | Credential theft, CSRF, XSS, request tampering, enumeration, abuse | TLS, secure session, CSRF protection, strict input/schema validation, rate limits, secure headers, no tenant-authority from client selectors |
| API → identity/authorization | Identity assertions, membership and capability context | Forged identity, stale claims, privilege escalation | OIDC validation, server-managed session, current membership/capability checks, step-up for sensitive actions |
| API/domain → PostgreSQL | Tenant records, financial transitions, audit | SQL injection, missing tenant predicate, RLS misconfiguration, race/double-effect | Parameterized queries, tenant-aware repositories, RLS, least-privilege roles, constraints, transactions, concurrency/idempotency controls |
| API/evidence → object storage | Original documents, derivatives, exports | Public exposure, key guessing, overwrite, cross-tenant access | Private storage, server-generated tenant-scoped object references, immutable versions, least-privilege IAM, short-lived exact-object URLs, checksums |
| Queue/outbox → workers | Job/event references, tenant context, provider references | Forged/replayed message, duplicate financial action, tenant context confusion | Trusted publisher IAM, outbox/inbox, schema validation, persisted job ownership checks, idempotency, RLS and authorization on every read/write |
| Parser/scanner/OCR workers → files/providers | Untrusted files and extracted candidates | Parser exploit, malware, resource exhaustion, data leakage, false extraction | Quarantine, file signature and size limits, malware scan, sandboxing, egress restrictions, approved processors/region, human review |
| Integration adapter ↔ third party | OAuth credentials, webhooks, financial records | Token theft, excessive scope, replay, provider compromise, consent misuse | Secret manager, least scopes, state/nonce, signature/replay checks, connection-to-tenant binding, consent lifecycle and data minimization |
| Operations/control plane → production | Deployments, keys, backups, tenant support | Insider misuse, credential compromise, backup theft, hidden access | Separate staff identity, MFA, JIT grants, separation of duties, immutable platform audit, no standing tenant access |
| Telemetry → observability backend | Logs, traces, metrics, security events | Sensitive data leakage, overbroad access, region/retention mismatch | Allowlist/redaction, low-cardinality metrics, regional backend, least privilege, retention/deletion controls |

## 3. Core security controls

### Identity, sessions and authorization

- Use the managed OIDC/session pattern in [Authentication Architecture](./authentication-architecture.md): Authorization Code + PKCE, validated issuer/audience/state/nonce, opaque server-managed browser session, `Secure`, `HttpOnly`, suitable `SameSite` cookie, CSRF protection, session rotation/revocation, idle and absolute expiry, and MFA/step-up for privileged or consequential actions.
- Do not store provider access/refresh tokens in browser storage. Keep provider tokens server-side and rotate/revoke where supported.
- Separate user authentication from InvoiceTruth authorization. Resolve active tenant membership, entity scope, role/capability, record state, and field-masking rules server-side on every protected operation. Deny by default.
- Do not trust client-supplied tenant/entity IDs, OIDC group/role claims, object IDs, signed URLs, queue message fields, or hidden UI controls as grants.
- Apply authorization at API, owning domain module, data repository/RLS, object retrieval, exports, search/aggregates, webhooks and background workers. Recheck before asynchronous delivery and download.
- Protect sensitive actions (role changes, financial approvals, exports, integration credential changes and support access) with step-up/MFA, reason capture and audit.

### Tenant and entity isolation

- Shared PostgreSQL tables require `tenant_id NOT NULL`, tenant-inclusive relationships/uniqueness and RLS `USING`/`WITH CHECK`; use a non-owner runtime role without `BYPASSRLS`, transaction-local context and forced RLS where appropriate.
- Tenant-aware repository APIs require a verified `TenantContext`; no ordinary unscoped `findById(id)` path. Enforce entity/branch restrictions separately from tenant membership.
- Tenant context is re-resolved for each request/job. Workers validate persisted outbox/job ownership and current tenant status; cache and search isolation are disabled by default or tenant/entity/version scoped.
- Private object namespaces, queue payloads and provider mappings include tenant scope but do not grant access. Cross-tenant exact-hash, search, count, timing and existence leaks are prohibited.
- RLS does not protect against a fully compromised application process or a runtime role that can arbitrarily set tenant context. Evaluate dedicated database/cell or stronger credentials for higher-assurance customers.

### Transport, encryption and keys

- Require HTTPS/TLS 1.2 or newer for user, service, object-storage, queue, database and provider traffic; prefer TLS 1.3 and modern AEAD cipher suites, disable SSL/TLS 1.0/1.1 and insecure renegotiation. Use certificate validation and rotation; use mTLS/workload identity where supported for sensitive service-to-service boundaries.
- Apply HSTS and secure cookie/header policy at the web edge; prevent downgrade, mixed-content and plaintext internal connections. The exact TLS profile is reviewed against current OWASP guidance, NIST SP 800-52 updates and provider support.
- Encrypt PostgreSQL volumes, object originals/derivatives/exports, managed queues, telemetry, backups and secrets at rest using managed KMS-backed keys. Separate key administration from application data access; restrict decrypt grants by workload and purpose.
- Rotate keys and credentials under a documented lifecycle; use versioned keys and tested recovery. Per-tenant keys/dedicated key boundaries remain options subject to enterprise needs and `D-07`.
- Do not embed cryptographic keys in source, images, environment manifests or tenant rows. Key recovery and revocation are audited and tested.

### Secrets and integration credentials

- Use cloud secret manager/KMS or an approved equivalent. Database rows store only secret-manager references and non-secret connection metadata.
- Prefer short-lived workload identities to static credentials. For third parties, use OAuth Authorization Code + PKCE, exact redirect allowlists, state/nonce, minimum scopes, encrypted refresh tokens, rotation/revocation and tenant/connection binding.
- Restrict access to a named workload and operation. Never include secrets in logs, traces, queue payloads, URLs, exception text or support tickets.
- Verify webhook MAC/signature, timestamp/replay window, event ID and connection binding; acknowledge only after durable acceptance. Reconcile ambiguous provider side effects instead of blindly retrying.
- Never collect raw bank login credentials, OTPs, payment-card security codes, or unrestricted personal mailbox/WhatsApp content.

### API, rate limits and abuse prevention

- HTTPS-only REST API with strict typed request/response schemas, allowlisted methods/filters/sorts, safe problem responses and server-side authorization for every resource/action. Validate origin, CORS allowlist and content types; use CSRF defenses for cookie-authenticated state-changing requests.
- Use parameterized queries, output encoding, secure headers, dependency patching, and SSRF protections on URL-fetching or provider callback paths. Do not fetch client-supplied URLs from privileged networks without validation/egress controls.
- Require idempotency keys on retryable create/financial commands; bind them to tenant, principal, operation and normalized request hash. Enforce optimistic versioning or locks and database constraints for concurrent writes.
- Apply configurable rate/concurrency limits by IP, actor, tenant, provider connection and endpoint cost class; particularly protect authentication/recovery, invitations, uploads, OCR reprocessing, reconciliation, integrations and exports. Return safe `429`/`Retry-After`.
- Error responses never reveal stack traces, SQL, provider secrets, or protected cross-tenant existence. Security-relevant denials are measured without turning normal 4xx responses into server errors.

### Document intake and malware

- Accept only allowlisted formats and bounded sizes; validate extension, declared MIME, file signature and parser-detected type. Generate server-side object names and keep originals private/immutable.
- Upload into quarantine, scan every document and archive entry before preview, OCR, download or external processor submission. Scanner unavailable/timeout means remain quarantined (fail closed).
- Parse in isolated least-privilege workers with bounded CPU, memory, wall time, pages, archive expansion and no general network access. Defend against archive traversal/bombs, XXE, active content, malformed PDFs/images, polyglots and parser vulnerabilities.
- Malware-positive, corrupt, encrypted or unsupported files receive an explicit status; preserve permitted original evidence while blocking unsafe processing. Passwords supplied for supported encrypted PDFs are ephemeral and never logged/stored.
- Generate safe previews/derivatives in sandboxed converters. Authorize exact document version and tenant/entity before each view/download; use short-lived scoped links or authenticated gateway.
- Preserve SHA-256, object version, scanner/model version, actor/time and append-only correction/provenance history. Do not send customer content to unapproved OCR/LLM processors.

### Audit, backups and recovery

- Separate business audit from operational logs. Sensitive domain mutation and audit append occur atomically; failure of required audit append fails/rolls back the command.
- Audit events are append-only for runtime/tenant roles, tenant-scoped, actor/action/time/target/correlation attributed and protected from ordinary update/delete. Verify integrity periodically and emit a security alert on mismatch.
- Add tamper evidence through restricted write paths, immutable retention/backup controls and periodic externally protected integrity checkpoints (for example signed digest manifests); final cryptographic construction and key custody require security design review. No blockchain is required.
- Encrypt backups, snapshots, WAL/replicas and export archives; restrict backup/restore credentials to a separate operations role; require MFA/approval and audit. Test isolated restores, object checksums, tenant boundaries, legal holds and deletion tombstones before exposing restored data.
- RPO/RTO and retention remain proposed and depend on `D-02`, `D-07`, and `D-10`; do not promise recovery or deletion behavior that has not been tested.

## 4. Threat model and verification

The initial STRIDE-style threat register, attack paths, risk assumptions and ownership are in [Threat Model](./threat-model.md). The implementation control-to-owner-to-test mapping is in [Security Control Matrix](./security-control-matrix.md). Privacy roles, data inventory, jurisdiction gates and retention are in [Privacy Architecture](./privacy-architecture.md).

Security gates before external pilot/production:

1. Complete component/data-flow diagram and STRIDE review with Product, Engineering, Security, Operations and Privacy/Legal.
2. Resolve high-risk decisions affecting region, deployment, identity, data processors and retention.
3. Automated authorization/RLS/object/queue tenant-isolation suite; secure upload and malware-outage tests; duplicate/replay/financial idempotency tests.
4. ASVS Level 2 control review, API schema/security tests, dependency/image/IaC scanning, secret scanning and supported patch baseline.
5. Independent penetration test of internet-facing API, authorization/tenant isolation, session, upload/download, webhooks and admin boundary before production and after material architecture changes.
6. Tabletop and tested incident response, key rotation/revocation, backup/restore, tenant offboarding and security alert runbooks.

## 5. Standards and source references

Use current versions at design and release; standards provide guidance and do not by themselves establish regulatory compliance.

- [OWASP ASVS](https://asvs.owasp.org/) — ASVS 5.0.0 is a requirements and verification framework for web applications/services.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x00-header/) — API-specific risk taxonomy.
- [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html)
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP TLS Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html)
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework) — risk governance/outcomes framework, not a certification.
- [NIST SP 800-30 Rev. 1](https://csrc.nist.gov/pubs/sp/800/30/r1/final) — risk-assessment guidance.
- [NIST SP 800-63B, Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — authentication reference; its direct scope is federal information systems.
- [NIST SP 800-52 Rev. 2](https://csrc.nist.gov/pubs/sp/800/52/r2/final) — TLS selection/configuration guidance; NIST announced a revision plan on 2026-11-19, so re-check current status before production.
- [ISO/IEC 27001](https://www.iso.org/isoiec-27001-information-security.html) — optional ISMS framework/certification, not a product-specific legal requirement.
- [PCI DSS](https://www.pcisecuritystandards.org/standards/pci-dss/) — in scope only if InvoiceTruth stores/processes/transmits cardholder data or can impact the cardholder-data environment.

## 6. Related documents

- [Threat Model](./threat-model.md)
- [Security Control Matrix](./security-control-matrix.md)
- [Privacy Architecture](./privacy-architecture.md)
- [Authentication Architecture](./authentication-architecture.md)
- [Authorization Matrix](./authorization-matrix.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Document Security Model](./document-security-model.md)
- [Integration Architecture](./integration-architecture.md)
- [Logging Policy](./logging-policy.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
