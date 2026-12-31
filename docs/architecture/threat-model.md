# InvoiceTruth Initial Threat Model

**Phase:** 01 - System Architecture  
**Prompt:** P01-022 - Complete Security Architecture  
**Status:** Initial design-time model; validate with implementation and deployment details  
**Date:** 2026-11-30

## 1. Method and assumptions

This is an initial threat model for the proposed modular-monolith SaaS, not a penetration-test result. It follows the OWASP threat-modeling process: define scope and data flows, identify assets/actors/trust boundaries, enumerate threats, select mitigations, and verify/revisit as the design changes. Use STRIDE categories with a qualitative impact/likelihood ranking. Ratings are provisional until provider, deployment, region, threat intelligence and customer contracts are known.

Assumptions:

- Multiple organizations share application services and PostgreSQL tables; each tenant and optionally each business entity is a security boundary.
- Customers submit private financial documents and bank-statement data. External OCR/accounting/bank connections are optional, consented and provider-specific.
- InvoiceTruth does not execute payments, store raw bank login credentials, scrape personal mailboxes/WhatsApp, or use client-supplied tenant identifiers as authorization.
- API and worker processes use a managed cloud identity/secret system; deployment/provider choices are unresolved.
- A compromised application process is more severe than a query-filter omission; PostgreSQL RLS does not claim containment of arbitrary malicious application code.

## 2. Assets and security objectives

| Asset | Security objective | Classification |
|---|---|---|
| Original invoices, purchase orders, bank statements, delivery evidence and exports | Confidentiality, integrity, provenance, availability, retention | Restricted financial/business evidence |
| Extracted fields, payment allocations, reconciliation decisions, discrepancies and approvals | Exactness, integrity, authorization, history and non-duplication | Restricted financial records |
| User identities, sessions, MFA state, invitations, memberships and permissions | Confidentiality, identity integrity, revocability and least privilege | Personal/security data |
| Tenant/entity metadata, settings, retention, integrations and quotas | Isolation, integrity and availability | Confidential customer configuration |
| OAuth/API/webhook credentials, KMS keys, database/service credentials | Confidentiality, least privilege, revocation and accountability | Secret / critical security material |
| Business audit events and security events | Append-only integrity, attribution, restricted access and exportability | Restricted audit record |
| Queue messages, outbox/inbox, job state and checkpoints | Authenticity, integrity, tenant binding, availability and idempotent effects | Sensitive operational metadata |
| Backups, logs, traces, metrics, deployment artifacts and source/dependency supply chain | Confidentiality, integrity, recoverability and operational availability | Restricted operational/security data |

## 3. Actors and trust boundaries

### Actors

- Legitimate tenant Owner/Admin, finance/procurement/bookkeeping users, auditors and capture-only users.
- Malicious or compromised tenant user attempting unauthorized access within or across organizations.
- Unauthenticated internet attacker, bot, credential stuffer, document uploader or webhook sender.
- Compromised identity provider, OAuth application, accounting/banking/OCR/email provider or provider credential.
- Malicious supplier/customer email sender or document author controlling untrusted file content.
- Insider, platform operator, developer, support person, CI/CD identity or compromised cloud account.
- Ransomware/data thief, stolen session/device, malicious dependency, and accidental configuration/migration error.

### Boundaries

1. Public browser/mobile/email sender ↔ CDN/API/email ingress.
2. API ↔ identity provider and tenant authorization services.
3. API/domain modules ↔ PostgreSQL/RLS.
4. Evidence service ↔ private object storage, scanner, parser, preview and OCR workers.
5. Outbox/managed queue ↔ workers and scheduled execution.
6. Integration adapter ↔ accounting, bank-data, payment, ERP, email and notification providers.
7. Production runtime ↔ cloud control plane, KMS, secret manager, CI/CD and backup systems.
8. Application events ↔ logs/metrics/traces/error monitoring.
9. Business Audit module ↔ tenant exports, compliance access and privileged platform operations.

The client tenant selector, object key, file name, trace ID and event envelope are untrusted inputs even when they are syntactically valid.

## 4. Threat register

| ID / STRIDE | Threat scenario and impact | Initial risk | Mitigation / residual concern | Owner | Verification method |
|---|---|---|---|---|---|
| T-01 / Elevation, Information disclosure | Broken object-level authorization lets a user read another tenant's invoice, search result, dashboard aggregate, export or signed URL. | Critical | Server derives active tenant/entity membership; deny by default; owning-module auth, RLS, composite tenant keys, field masking and exact-object authorization. Shared app compromise remains residual risk. | Application Security + Domain Owners + DBA | Cross-tenant API/object/search/export tests under production DB role; RLS tests; independent penetration test. |
| T-02 / Elevation, Tampering | Stale role/session, forged client role or unauthorized workflow action permits privilege escalation, self-approval or hidden-field access. | High | Current membership/capability on each operation; step-up MFA; SoD and workflow version checks; rotate/revoke sessions; field-mask server DTOs. | Identity + Authorization/Workflow Owners | Role matrix tests, session revocation tests, approval race/SoD tests and auth pen test. |
| T-03 / Spoofing, Information disclosure | Stolen session, CSRF, XSS, weak recovery, OIDC callback replay or account-linking confusion impersonates a finance user. | High | OIDC state/nonce/PKCE, secure cookie/CSRF, content security, MFA, rate limits, reauth for linking/recovery, session rotation and revocation. | Identity Team | OIDC negative tests, CSRF/XSS checks, session-fixation/replay test, auth abuse simulation. |
| T-04 / Tampering, Repudiation | Duplicate or replayed queue/webhook request creates repeated payment allocation, approval, adjustment, import or external action. | Critical | Transactional outbox/inbox, stable idempotency keys, unique constraints, expected versions/locks, atomic domain+audit transaction; unknown provider outcome reconciled before replay. | Domain Owners + Integration/Worker Owners | Duplicate/out-of-order delivery, crash-window, concurrency, retry and provider timeout tests; prove one financial effect. |
| T-05 / Tampering, Elevation | RLS bypass/misconfiguration, connection-pool tenant-context leakage or SQL injection crosses tenant data boundaries. | Critical | Runtime role non-owner/no BYPASSRLS, forced RLS where appropriate, parameterized SQL, transaction-local context, mandatory tenant-aware repositories; separate migration/backup identity. | DBA + Application Security | Policy/grant inventory; pool reuse/missing-context tests; SQLi testing; tests with actual runtime role. |
| T-06 / Denial of service, Tampering | Malicious PDF/image/ZIP/XML, parser exploit, malware, archive bomb or unsupported file causes code execution, data theft or resource exhaustion. | High | Allowlist and signature/size checks; quarantine and fail-closed AV scan; isolated parsers/no general egress; CPU/memory/time/page/expanded-size limits; immutable object version. | Evidence/OCR Team + Platform Security | Malformed/malware/zip-bomb/parser corpus; scanner outage; sandbox egress and resource-limit tests. |
| T-07 / Information disclosure | Private file, preview, export or signed URL leaks through public ACL, overly long capability, CDN/browser cache, referrer, logs or weak object-key authorization. | Critical | Private storage; no list/write URL; short-lived exact-object capability; auth recheck; no-store; isolated safe viewer; log/analytics redaction; gateway option for immediate revoke. | Evidence Team + Cloud Security | Storage policy audit; URL scope/expiry/revoke tests; CDN/cache/referrer tests; access log review. |
| T-08 / Information disclosure, Tampering | OCR/LLM or other third-party processor retains, trains on, misroutes or processes documents in an unapproved region. | High | Provider selection gate, DPA/terms/no-training/retention review, region pinning, minimum data disclosure, approved adapter and manual fallback. | Privacy/Legal + OCR Product Owner | Data-flow/region audit, provider contract review, egress test, deletion/retention test. |
| T-09 / Spoofing, Tampering | Forged/replayed webhook or compromised OAuth/API key injects records or changes a tenant's integration data. | High | Least scopes, state/nonce, connection-to-tenant binding, secret manager, signed timestamped webhook, replay/event dedup, idempotent pull/verify source, revocation. | Integration Owner + Security | Invalid signature/replay/tenant mismatch tests; OAuth scope review; key rotation/revocation exercise. |
| T-10 / Information disclosure, Elevation | Password, OTP, token, signed URL, bank narration, document text or financial data leaks through logs, traces, metrics, error monitor or support export. | High | Allowlist structured telemetry, redaction at source and collector, no payload capture, low-cardinality metrics, restricted access/retention and automated DLP tests. | Observability Owner + Security/Privacy | Synthetic secret/document injection; automated scrub tests; periodic trace/error-monitor review. |
| T-11 / Tampering, Repudiation | Insider or compromised DB credential modifies/deletes audit records or hides support access and financial corrections. | Critical | Append-only runtime grants, audit in same transaction as sensitive mutation, separate platform audit, integrity checks/checkpoints, immutable backups and JIT access. | Audit Owner + Security + DBA | Privilege tests; audit mutation attempt; hash/checkpoint validation and privileged-access tabletop. |
| T-12 / Denial, Information disclosure | Ransomware, cloud compromise, destructive operator or region loss corrupts backups or exposes restored deleted/held tenant data. | High | Separate backup identity/account, encryption, immutable retention, MFA/approval, restore isolation, deletion tombstones/legal holds and checksum verification. | SRE/Backup Owner + Security | Isolated restore/DR drill; backup access review; tenant tombstone/legal-hold replay test. |
| T-13 / Denial of service | API flood, credential stuffing, upload abuse, expensive OCR/export, noisy tenant or retry storm exhausts service/DB/provider quotas. | High | Edge/application rate limits, tenant/provider concurrency quotas, queue backpressure/fairness, file limits, circuit breakers, bounded retries and cost monitoring. | SRE + API/Queue Owners | Load/abuse tests, provider 429/5xx simulation, retry-storm and noisy-neighbor test. |
| T-14 / Spoofing, Tampering | Malicious dependency, compromised CI/CD identity, poisoned image or leaked deployment secret modifies production code or secret access. | High | Protected review/release, least-privilege CI identity, dependency/image/SBOM scanning, signed/attested artifacts where supported, secret scanning, patch process and separation of duties. | Engineering Platform + Security | CI policy tests, dependency/image scans, artifact provenance review, credential rotation exercise. |
| T-15 / Information disclosure | Unauthorized operator/support access or overbroad platform role exposes tenant records or production secrets. | High | Separate staff identity, mandatory MFA, no standing tenant access, time-limited reason-bound JIT grants, read-only by default and separate audited support path. | Platform Security + Operations | Access reviews, JIT grant expiry tests, support-access tabletop and audit-log review. |
| T-16 / Tampering, Denial | Privacy/deletion request or retention action races with queued processing, backup restore or legal hold, causing unlawful disclosure/deletion or resurrection. | High | Tenant lifecycle state blocks new jobs/links; workers recheck current state; durable tombstone/legal hold; data map and controlled purge across stores/providers/backups. | Privacy/Legal + Data/Evidence Owners | Offboarding race, restore after deletion, legal-hold, external processor deletion and residual-object inventory tests. |
| T-17 / Spoofing, Information disclosure | SSRF, unsafe URL callback or CORS/origin misconfiguration exposes internal metadata or permits cross-site authenticated actions. | High | Avoid arbitrary server URL fetch; strict allowlists/DNS/IP validation/egress controls, CSRF, exact CORS origins, safe redirects and security headers. | API/Platform Security | SSRF egress tests, DNS rebinding cases, CORS/CSRF browser tests and API penetration test. |
| T-18 / Tampering | Financial rounding, stale projection or incorrect dashboard/cache value misleads users into approving or allocating against incorrect balances. | High | Exact decimal arithmetic, authoritative primary reads for balances/reconciliation/approval, stale projection labeling, transaction invariants and no cache authority. | Finance Domain Owner + DBA | Property-based financial tests, concurrent allocation tests, projection freshness tests and immediate read-after-write checks. |

## 5. Residual risk and review triggers

Risks T-01, T-05 and T-11 remain significant if the shared application/database/control plane is fully compromised; RLS and application checks are defense in depth, not a full compromise boundary. Higher-assurance contracts may require tenant-specific database/key/deployment cells and independent audit storage.

Revisit this model after cloud/region choice, deployment topology, OAuth providers, OCR provider, public API/webhook scope, payment capability, customer portal, multi-entity access, a major dependency/runtime change, a security incident or a material regulatory change. Each review updates threat owners, evidence, likelihood/impact and accepted residual risk.

## 6. References

- [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html)
- [OWASP ASVS](https://asvs.owasp.org/)
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x00-header/)
- [NIST SP 800-30 Rev. 1](https://csrc.nist.gov/pubs/sp/800/30/r1/final)
- [Security Architecture](./security-architecture.md)
- [Security Control Matrix](./security-control-matrix.md)
