# InvoiceTruth Initial Security Control Matrix

**Phase:** 01 - System Architecture  
**Prompt:** P01-022 - Complete Security Architecture  
**Status:** Proposed design controls; implementation evidence required before release  
**Date:** 2026-11-30

## 1. Control matrix

Owners are accountable roles/teams, not assigned individuals. Verification describes the evidence required before production. Risk severity is provisional and may change after the threat model and deployment choices are validated.

| ID | Control objective / major threat | Required control | Owner | Verification evidence |
|---|---|---|---|---|
| SC-01 | Protect account identity and sessions from spoofing/theft (T-03) | OIDC state/nonce/PKCE and strict issuer/audience/redirect checks; secure server-side opaque sessions; CSRF; MFA/step-up; rotation, expiry and revocation | Identity Team | OIDC negative/replay tests; session fixation/CSRF tests; MFA and <60s revocation tests; auth penetration-test evidence |
| SC-02 | Prevent unauthorized access and privilege escalation (T-01/T-02) | Deny-by-default RBAC/capabilities; resource/field-level checks; current membership, entity scope and state validation; SoD for approvals; reauthorize async access | Application Security + Domain Owners | Full authorization matrix test for every protected API/action; masking tests; SoD/concurrency tests; independent access-control pen test |
| SC-03 | Enforce tenant and entity isolation (T-01/T-05) | Tenant-aware repositories; `tenant_id` and composite keys; PostgreSQL RLS/forced RLS; non-owner/non-BYPASSRLS app role; scoped object/search/queue access | DBA + Application Security | Production-role cross-tenant tests for API, DB, search, jobs, objects, exports and caches; RLS/grant inventory; pooled-connection context tests |
| SC-04 | Protect network traffic (T-07/T-09/T-15) | TLS 1.2+ minimum, TLS 1.3 preferred, modern cipher profile, certificate validation/rotation, HSTS, secure cookies, mTLS/workload identity where supported | Platform/SRE + Security | External TLS scan; internal service config review; certificate renewal/expiry drill; confirm no plaintext service routes |
| SC-05 | Protect persistent data and keys (T-07/T-08/T-12) | KMS-backed encryption for database, storage, queue, telemetry and backups; least-privilege key grants; key separation and rotation; regional placement | Cloud Security + DBA/SRE | Cloud configuration/compliance evidence; key-policy review; access-denial test; rotation and recovery drill |
| SC-06 | Prevent credential leakage/abuse (T-03/T-09/T-14) | Central secret manager; workload identities; no secrets in source/config/logs/queue; OAuth least scope, rotation, revocation and audit | Security + Integration Owner | Secret scanning in CI; repository/image scans; OAuth scope inventory; credential rotation/revocation exercise |
| SC-07 | Prevent API injection, BOLA, CSRF, SSRF and abuse (T-01/T-02/T-13/T-17) | Strict schema validation, parameterized queries, safe output encoding, origin/CSRF/CORS policy, egress controls, safe errors and configurable rate/concurrency limits | API Owner + Application Security | ASVS/API checklist; automated security tests; SSRF/CORS/CSRF cases; abuse/load test; API penetration test |
| SC-08 | Secure evidence upload and retrieval (T-06/T-07) | File allowlist/signature/size checks; quarantine; immutable originals; private storage; exact-version auth; short-lived scoped links; safe previews | Evidence/Document Owner | File corpus tests, cross-tenant object tests, overwrite/URL expiry tests, original checksum and preview isolation evidence |
| SC-09 | Detect malware and isolate parsers (T-06) | AV/sandbox scanning before preview/OCR; fail closed on scanner outage; parser isolation, resource limits, no general egress; archive/XXE protections | Evidence/OCR Owner + Platform Security | EICAR/synthetic malware test, scanner outage test, malformed/zip-bomb corpus, sandbox egress and resource-limit proof |
| SC-10 | Protect async effects from replay/double execution (T-04/T-13) | Transactional outbox/inbox; unique idempotency/effect keys; atomic business+audit+outbox transaction; version checks; unknown external outcome reconciliation | Queue Owner + Domain Owners | Duplicate/out-of-order delivery, worker crash, retry exhaustion, concurrent financial mutation and provider-timeout recovery tests |
| SC-11 | Constrain integration authorization and webhook input (T-08/T-09) | Per-tenant connection mapping; minimum OAuth scope; state/nonce; signed timestamped webhook, replay protection, durable inbox; consent and disconnect lifecycle | Integration Owner + Security | Tenant mismatch/signature/replay test; provider scope/terms review; revoke/disconnect test; checkpoint/idempotency recovery |
| SC-12 | Preserve audit integrity and attribution (T-11) | Append-only business audit records; same transaction as consequential action; separate platform/security audit; integrity checks and externally protected checkpoints | Audit Owner + DBA + Security | Attempted update/delete denied; failure rollback test; digest/checkpoint verification; privileged action audit review |
| SC-13 | Prevent sensitive telemetry exposure (T-10) | Structured allowlisted logs; redact secrets, PII, document/OCR content, narration and amounts; no raw payload capture; restricted region/access/retention | Observability Owner + Privacy/Security | Automated synthetic secret/document scrubbing tests; trace/error-monitor review; collector egress and retention audit |
| SC-14 | Ensure backup confidentiality and recoverability (T-12/T-16) | Encrypted/immutable backups; separate MFA-protected restore role; regional/retention controls; restore isolation, tombstone/legal-hold replay and hash verification | SRE/Backup Owner + Security | Isolated restore/DR evidence; backup access review; restore after tenant deletion/legal hold test; recovery RPO/RTO measurement |
| SC-15 | Constrain OCR/LLM processing and third-party data (T-08) | Approved processor/DPA/region/retention/no-training terms; minimum data disclosure; adapter; human review; no silent provider switch | Privacy/Legal + OCR Product Owner | Provider risk assessment, contract/region verification, test egress route, retention/deletion confirmation, extraction provenance test |
| SC-16 | Prevent insider/support misuse (T-11/T-15) | Separate staff IdP; MFA; least privilege; time-bound reason/ticket-bound JIT access; no default impersonation; immutable platform audit | Platform Security + Operations | Quarterly access review; JIT expiry exercise; break-glass tabletop; platform audit completeness |
| SC-17 | Maintain availability under abuse/outage (T-13) | Edge and tenant rate limits; upload quotas; queue fairness/backpressure; circuit breakers; bounded retries; safe manual fallback; cost guardrails | SRE + API/Queue Owners | Load/noisy-neighbor test; OCR/provider outage; retry-storm/queue recovery; upload remains available |
| SC-18 | Secure build/deploy and dependencies (T-14) | Protected branches/review; least-privilege CI/CD; dependency, secret, container and IaC scans; patch/SBOM process; verified release artifact | Engineering Platform + Security | CI policy test; scan reports with remediations; artifact provenance; restore/revoke deployment identity drill |
| SC-19 | Meet privacy/data governance obligations (T-16) | Data inventory/purpose/roles; minimization; processor agreements; retention/legal hold; access/correction/export/deletion workflows; regional transfer review | Privacy/Legal + Product/Data Owners | Processing inventory and data map; jurisdiction assessment; DSAR/tenant export/offboarding tests; processor register and retention audit |
| SC-20 | Detect and respond to security events | Security monitoring, incident response, escalation, evidence preservation, incident reporting assessment and post-incident review | Security Incident Owner + SRE | Tabletop and alert exercise; incident runbook; reporting-time assessment; corrective-action tracking |
| SC-21 | Validate control effectiveness before release | OWASP ASVS Level 2 mapping; threat-model review; SAST/SCA/DAST and manual penetration testing; remediation and risk acceptance | Product Security + Engineering | Signed assessment with findings, fix evidence, residual-risk owner and release approval |

## 2. Release gates

The following are release blockers unless formally risk-accepted by the designated security/legal owner:

- Confirmed cross-tenant access, unscoped query/object/job access or RLS bypass.
- Secret/token/password exposure or unredacted private document/financial content in telemetry.
- Missing audit event or repeated financial effect after retry/replay.
- File scanner fail-open, parser escape or unsafe file promoted to preview/OCR.
- Required audit append failure that does not fail/rollback the associated consequential command.
- Unencrypted production/backup data, unapproved processor/region, or restore that exposes deleted/legal-held tenant data.
- Critical/high unresolved internet-facing or authorization findings without an explicit mitigation and risk acceptance.

## 3. Evidence and ownership

Control owners maintain versioned evidence (test reports, cloud policy snapshots, access reviews, processor assessments, restore records and remediation tickets) in approved internal systems. Evidence must not contain raw production customer data or secrets. Any exception records scope, business justification, compensating control, approver, expiry and retest date.

## 4. Related documents

- [Security Architecture](./security-architecture.md)
- [Threat Model](./threat-model.md)
- [Privacy Architecture](./privacy-architecture.md)
- [Authorization Matrix](./authorization-matrix.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Document Security Model](./document-security-model.md)
- [Observability Architecture](./observability-architecture.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
