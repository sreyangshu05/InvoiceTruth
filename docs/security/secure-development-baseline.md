# InvoiceTruth Secure Development Baseline

**Prompt:** P03-021 - Security Baseline & Secure Development Configuration
**Assessment date:** 2026-12-01
**Status:** **Proposed security checklist - no application security configuration implemented**

## 1. Purpose, authority and current gate

This baseline translates the Phase 01 security recommendations into controls that must be designed, implemented and verified when application work is authorized. It is not a security certification, penetration-test report or evidence that controls are active.

The [Security Architecture](../architecture/security-architecture.md), [Security Control Matrix](../architecture/security-control-matrix.md), [Threat Model](../architecture/threat-model.md) and [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md) all identify themselves as proposed design guidance. The repository has no application runtime, dependency manifests, lockfiles, CI pipeline, cloud configuration, database, object store or identity provider. [P00-018](../P00-018-Risk-Feasibility-Assessment.md) still prohibits coding and provisioning pending its six strategic decisions (`D-01`, `D-02`, `D-04`, `D-05`, `D-07`, `D-16`) and two pilot validation gates.

Accordingly, this task creates **documentation only**. It does not create framework security configuration, CORS allowlists, production headers, request limits, scanner configuration, dependencies or credentials. Do not infer approval of a vendor, cloud, region, browser origin, protocol, data limit or control exception from this checklist.

The proposed security target is OWASP ASVS Level 2 for the authenticated financial-document service, with deeper review for sensitive controls where justified. Confirm applicable law, jurisdiction, processor terms and retention with Privacy/Legal before production. This is a proposed engineering baseline, not a compliance claim.

## 2. Security ownership and secure-development responsibilities

Owners below are accountable roles, not assigned individuals. Assign named owners and escalation paths before implementation/release.

| Role | Responsibilities |
|---|---|
| Product and business owners | Approve use cases, data collection, user/client scope, launch geography, supported origins, workflows and business risk acceptance. Do not accept security exceptions on behalf of Security/Privacy. |
| Architecture and engineering leads | Maintain approved trust boundaries and threat model; select secure defaults consistent with approved decisions; prevent unreviewed security-boundary changes. |
| Application developers and domain owners | Enforce validation, output encoding, authorization, tenant scope, safe errors and audit requirements at every relevant boundary; add negative tests for each protected operation. |
| Application Security | Own threat modeling, security requirements, control review, security test strategy, vulnerability triage, exception approval and escalation of release blockers. |
| Platform/DevOps/SRE | Own TLS/edge policy, headers, CORS deployment configuration, rate/request limits, secrets, CI/CD identity, network egress, deployment hardening, monitoring and incident response. |
| Database owner | Own least-privilege roles, migrations, tenant-aware schema/constraints, RLS policy, backup security and production-role isolation tests. |
| Evidence/document-processing owner | Own upload allowlists/limits, quarantine/scanning, parser sandboxing, storage ACLs, exact-version access, derivative safety and processing-provider boundaries. |
| Identity/integration owners | Own IdP/session controls, OAuth scopes, webhook signature/replay protection, credential rotation and provider connection-to-tenant binding. |
| QA/release owner | Ensure security acceptance tests are in the canonical test pipeline, retain safe evidence, report all failures/skips, and block release for unaccepted critical/high findings. |
| Privacy/Legal | Approve data purpose/minimization, jurisdiction/residency, processor terms, retention/deletion, customer notice and applicable legal obligations. |

Security exceptions must name the affected control, exact scope, threat, justification, compensating control, accountable approver, expiry date and retest criteria. No exception may be used to silently bypass tenant isolation, credential secrecy, required audit integrity or fail-closed file safety.

## 3. Baseline checklist

### A. Secure defaults, transport and browser policy

- [ ] Production endpoints require HTTPS; use the approved TLS profile on browser, service, database, queue, storage and provider connections. Validate certificates; prohibit insecure downgrade and plaintext credentials.
- [ ] Production security headers are enforced at the approved edge/application boundary. At minimum evaluate HSTS after confirming HTTPS/domain readiness, `X-Content-Type-Options: nosniff`, an application-appropriate `Content-Security-Policy`, `frame-ancestors`, `Referrer-Policy` and a restrictive `Permissions-Policy`.
- [ ] Build CSP from the approved frontend/runtime and required integrations; prefer nonce/hash-based script policy and avoid broad `unsafe-inline`/`unsafe-eval` or wildcard sources. Do not invent allowed domains before the deployment and integration decisions are made.
- [ ] Sensitive authenticated HTML/API responses are not stored in shared caches; configure privacy-appropriate cache controls for rendered pages, exports and downloads.
- [ ] Disable unused methods, debug routes, directory listing, sample credentials, verbose production errors and development-only CORS/proxy behavior.
- [ ] Validate configuration at startup; unsafe/missing production settings fail startup rather than silently defaulting to permissive behavior. Errors identify setting names only and do not echo secret values.

**Verification evidence:** inspect deployed headers/TLS from an external client, test cache behavior for two users/tenants, test production configuration failure modes, and confirm development-only routes are unavailable in production.

### B. CORS, CSRF and browser-origin controls

- [ ] Configure CORS from an explicit, environment-specific allowlist of approved frontend origins. No wildcard origin with credentials; no origin reflection; reject unapproved, malformed and `null` origins.
- [ ] Allow only required methods and request headers. Return `Vary: Origin` where appropriate and constrain credential use to the approved browser session design.
- [ ] CORS is not authorization. Every operation independently authenticates and authorizes actor, tenant/entity, resource, field visibility and current business state.
- [ ] If browser authentication uses cookies, protect state-changing requests against CSRF using the approved token/origin strategy; validate `Origin`/`Referer` where appropriate and retain secure cookie settings from the approved identity design.
- [ ] Do not rely on CORS or hidden UI controls to prevent cross-tenant access or privileged actions.

**Approval gap:** no production frontend origin, identity/session implementation or integration origin is approved. Do not create a permissive placeholder allowlist.

**Verification evidence:** browser preflight/origin tests for allowed and denied origins, credentialed requests, malformed/`null` origins and state-changing CSRF attempts; confirm server-side authorization still denies unauthorized calls.

### C. Request size, rate and resource limits

- [ ] Set explicit, approved request/body limits at the edge and application for JSON, uploads, batch commands, archives and exports. Enforce while streaming where possible; do not rely only on declared `Content-Length`.
- [ ] Reject oversize requests with a safe documented response (proposed API code: `413 upload_too_large`); avoid buffering unbounded bodies in memory.
- [ ] Bound decompression/expanded archive size, nesting, file count, pages, parser CPU/memory, wall time, concurrency and worker queue depth.
- [ ] Apply configurable rate/concurrency limits by endpoint cost, IP/actor/tenant/provider connection where supported. Prioritize authentication/recovery, invitations, uploads, OCR/reprocess, reconciliation, integrations and exports.
- [ ] Apply backpressure and safe timeouts; do not use unbounded retries. Return safe `429`/`Retry-After` only when applicable.
- [ ] Document and approve numerical limits from product requirements, threat analysis, load tests and provider quotas. Do not invent global size or rate values in configuration.

**Verification evidence:** boundary-value tests at, below and above each approved limit; slow/streamed body and archive expansion tests; rate-limit isolation tests; confirm limits do not expose another tenant's quota or data.

### D. Input validation, injection and output encoding

- [ ] Parse requests using strict typed schemas and allowlists. Reject unknown command fields, invalid encodings, malformed identifiers, unsupported filters/sorts, unexpected content types and invalid state transitions.
- [ ] Validate all input on the server, including browser/API, webhooks, provider responses, queue messages, uploaded metadata and administrative commands. Client validation is for usability only.
- [ ] Use parameterized database queries and safe query builders. Never concatenate untrusted input into SQL, shell commands, templates, search DSLs, file paths or URLs.
- [ ] Encode output for its HTML/JavaScript/URL/CSS context using framework-safe mechanisms. Avoid unsafe HTML rendering; sanitize only where rich text is an approved feature.
- [ ] Protect against SQL/NoSQL/command/template injection, path traversal, archive traversal, LDAP/XML/entity expansion and unsafe deserialization where relevant to selected components.
- [ ] Treat provider errors, document metadata and extracted OCR values as untrusted. Do not use extracted text as executable templates, SQL, shell commands or trusted identity/authorization claims.
- [ ] Validate exact decimal/currency and date formats according to approved contracts; do not silently coerce or round financial values.

**Verification evidence:** schema negative tests, parameterization/static analysis, context-sensitive XSS tests, path/archive traversal tests and fuzz/property tests for parsers/serializers. Security testing must avoid real customer data.

### E. Authentication, authorization and tenant isolation

- [ ] Select and approve the authentication strategy before implementation. Authenticate identity separately from application authorization; sessions/tokens do not grant tenant access by themselves.
- [ ] Deny by default. Check active membership, organization state, capability, entity/branch scope, object ownership, field visibility and current workflow state on every protected operation.
- [ ] Treat tenant/entity IDs, email, role claims, object IDs, filenames, signed URLs, queue fields and client state as selectors/references, never authorization grants.
- [ ] Apply controls at API/use-case, repository/database, object-storage, search/aggregate, export, webhook, worker and notification boundaries; reauthorize before asynchronous processing and download.
- [ ] Use tenant-aware repository contracts and production-like least-privilege database roles. For shared tenant tables, validate tenant-inclusive constraints and approved PostgreSQL RLS policies; missing tenant context fails closed. Separate migration/admin roles from runtime roles.
- [ ] Never offer an ordinary unscoped `findById(id)` path for tenant-owned data. Use transaction-local tenant context and verify connection-pool reuse cannot leak context between requests.
- [ ] Apply authorization before filtering, counts, facets, aggregation, error details and serialization. Mask protected fields on the server.
- [ ] Require tests for tenant A/B ID substitution, missing/stale membership, revoked role, entity scope, RLS with runtime role, connection reuse, worker/job replay, object keys, search, cache, exports and audit access.
- [ ] Keep operational logs distinct from business audit. Consequential actions and required audit appends follow the approved atomic/fail-closed design.

**Release blocker:** any confirmed cross-tenant data access, RLS bypass under the runtime role, stale authorization grant or sensitive-field leak must block release pending remediation or a formally approved security risk disposition.

### F. XSS, CSRF and SSRF

- [ ] Prevent stored/reflected/DOM XSS with contextual output encoding, safe component/template APIs and restrictive CSP. Treat filenames, supplier names, OCR text, provider descriptions and errors as untrusted display data.
- [ ] Use CSRF defenses for cookie-authenticated state-changing requests; `SameSite` alone is not the complete control. Test sign-in, logout, organization switch and all consequential commands.
- [ ] Do not fetch arbitrary client-supplied URLs from privileged server networks. Prefer fixed provider endpoints/approved adapters.
- [ ] For an explicitly approved URL-fetching use case, constrain schemes, hostnames, DNS resolution and resolved IP ranges; reject loopback, link-local, private/metadata and disallowed ports; revalidate redirects; use egress controls and strict time/response-size limits.
- [ ] Authenticate and authorize webhooks independently; verify signatures/timestamps/replay IDs and bind each event to the server-side provider connection and tenant.
- [ ] Do not treat callback URLs or webhook-supplied tenant identifiers as trusted.

**Verification evidence:** browser XSS/CSRF tests, CSP checks, SSRF/DNS-rebinding/redirect tests in a controlled environment, and webhook signature/replay/tenant-binding tests.

### G. Secure file handling and document processing

- [ ] Accept only approved file types and approved maximum sizes. Validate extension, declared MIME type, file signature and parser-detected type; generate server-side object names and IDs.
- [ ] Upload into private quarantine. Do not preview, OCR, download, index or send to an external processor before required validation and malware scanning complete.
- [ ] Scanner unavailable, timed out or uncertain means remain quarantined (fail closed), not "clean." Record explicit status and safe recovery path.
- [ ] Parse/scan/convert in isolated least-privilege workers with bounded CPU, memory, wall time, page count, archive expansion and no general network egress.
- [ ] Defend against malware, polyglots, malformed PDFs/images, active content, archive/zip bombs, traversal, XXE and parser vulnerabilities. Do not execute macros/scripts or render active content.
- [ ] Keep originals private and immutable/versioned according to approved retention. Store checksums and safe provenance. Authorize exact document version and tenant/entity before every preview/download/export.
- [ ] Prevent object-key guessing, overwrite, cross-tenant access, public bucket access, shared-cache leakage and long-lived signed URLs. Signed URLs, if approved, are short-lived, exact-object/method scoped and treated as secrets.
- [ ] Serve untrusted content as attachment or through a sandboxed safe preview with appropriate content type/disposition and browser isolation.
- [ ] Do not send customer content to unapproved OCR/LLM/storage providers. Passwords for supported encrypted documents must be ephemeral and never logged or stored.

**Verification evidence:** safe/malicious synthetic corpus tests, scanner outage test, corrupt/encrypted file cases, archive/resource exhaustion tests, cross-tenant object tests, checksum/version tests, and exact-object link expiry/revocation tests.

### H. Credentials, sensitive data and secure logging

- [ ] Keep secrets out of source, Git history, browser bundles, images, build arguments, URLs, CLI arguments, logs, traces, queue payloads and test artifacts. Use approved secret references/workload identity; no secret provider is selected.
- [ ] Never log passwords, tokens, cookies, OTP/MFA/recovery codes, API secrets, private keys, payment credentials, full bank identifiers, unnecessary personal data, sensitive document contents or OCR text.
- [ ] Use structured field allowlists. Exclude request/response bodies, authorization/cookie headers, environment dumps, SQL parameters, exception locals, provider payloads and raw error text by default.
- [ ] Sanitize before application logs, collector export, traces, error monitoring, alerts and support tooling. Restrict tenant/actor/resource references and use low-cardinality metrics.
- [ ] Return generic safe errors without stack traces, SQL, credentials, provider internals or cross-tenant resource existence. Use the proposed RFC 9457 `application/problem+json` contract when API decisions are approved.
- [ ] Keep security/business audit events separate from operational logs; logging is not a substitute for an audit record.
- [ ] Add automated sentinel tests that inject synthetic credentials and document-like values into headers, nested payloads, errors and provider responses and assert they are absent from every output.

See [Secrets Management](./secrets-management.md) and the [Logging Policy](../architecture/logging-policy.md).

### I. Dependency and supply-chain security

- [ ] Use approved runtimes and exact reproducible dependency versions with committed lockfiles for each approved package manager. Reject unexpected lockfile changes in review.
- [ ] Run dependency vulnerability scanning in CI and on a defined update cadence; triage severity, exploitability, reachability, patch availability and transitive paths.
- [ ] Establish supported-version, end-of-life, license, provenance and update policies before adding packages. Generate an SBOM and retain release-scoped scan evidence when supported by the approved toolchain.
- [ ] Scan application/container/IaC artifacts when those assets exist. Build from trusted sources, pin base images by approved digest policy, use least-privilege CI/deploy identities and protect release artifacts.
- [ ] Do not suppress a finding without a named owner, rationale, compensating control, approval, expiry and retest plan. Critical/high issues follow the security release gate.
- [ ] Add secret scanning to commits/CI and generated artifacts; a finding is treated as exposed until revoked/rotated, not merely deleted from a file.

**Current constraint:** no application dependency manifests, lockfiles, container configuration, CI, or approved scanner exist. Dependency/image/IaC security checks cannot yet be run.

### J. Database and storage access

- [ ] Use separate least-privilege identities for application runtime, migrations, reporting, workers, backups and operations; no application superuser/table-owner or `BYPASSRLS` role.
- [ ] Use parameterized queries, explicit transactions, database constraints, tenant-inclusive foreign/unique keys and approved row-level policies; avoid unsafe dynamic SQL.
- [ ] Set tenant context only after server-side membership validation; use transaction-local database context and clear it automatically. Missing context fails closed.
- [ ] Enforce private storage, encryption in transit/at rest, least-privilege object permissions, exact-object access and approved key/retention lifecycle.
- [ ] Restrict object and database access from workers by workload/purpose. Queue messages and storage paths do not grant authorization.
- [ ] Use synthetic data in development/test. Do not copy production documents, credentials or customer data into local fixtures, logs, test reports or screenshots.

**Verification evidence:** runtime-role grants/RLS audit, tenant-context missing/reuse tests, parameterization checks, object-policy tests, backup/restore access review and cross-tenant read/write negatives.

## 4. Security testing and release checklist

Before any external pilot/production release, retain versioned, sanitized evidence for:

- [ ] Threat model and control matrix updated against actual architecture/data flows and named control owners.
- [ ] Security headers, HTTPS/TLS, CORS, CSRF and browser behavior verified against approved deployment origins.
- [ ] Input validation, injection, XSS, SSRF, unsafe deserialization and request/resource limits tested.
- [ ] Authentication/session and authorization matrix tests; tenant/entity isolation across API, DB, worker, object, search, cache, audit and export boundaries.
- [ ] File quarantine/scanner fail-closed/parser isolation and resource-exhaustion tests.
- [ ] Secret scanning, dependency/SBOM review, static analysis and applicable image/IaC scans with triaged findings.
- [ ] Error responses, logs/traces/metrics and alert payloads tested for sensitive-data redaction.
- [ ] Security incidents, credential revocation/rotation, restore, alert routing and failure/recovery runbooks exercised.
- [ ] Independent penetration test covers internet-facing API, tenant isolation, identity/session, file upload/download, webhooks and admin boundary before production and after material architecture changes.
- [ ] No unresolved critical/high findings without formal risk acceptance by the designated security/legal owner; exceptions include scope, compensating controls, expiry and retest.

Run security tests using synthetic identities/data and an isolated environment. Never place production secrets or customer content in test inputs or evidence. Record exact command, tool/version, target commit/build, exit code, findings by severity, false-positive rationale and remediation status.

## 5. Current findings and remediation status

| Finding | Severity/status | Evidence and remediation |
|---|---|---|
| P00-018 implementation gate is still conditional | **Blocking** | Six strategic decisions and two pilot validation gates remain prerequisites. No application or infrastructure configuration may be claimed. Resolve through the P00-018 decision workflow. |
| Security architecture and control matrix are proposed, not recorded as approved | **High / approval required** | Approve relevant identity, region, deployment, processors, CORS origins, retention and security controls before implementation. |
| No executable application, dependency manifests/lockfiles, CI or security toolchain | **Not assessable / unverified** | No code-level dependency, SAST, DAST, secret, container or IaC scan could be performed. Establish approved project and CI foundation after the gate closes. |
| No security headers, CORS, request limits, validation, error boundary, upload controls, DB roles/RLS or access-control implementation | **Not implemented** | This document records requirements only. Implement by the assigned owners and attach verification evidence before release. |
| No approved production origins, size/rate values, IdP/provider, secret manager, cloud region or telemetry backend | **Decision pending** | Do not fill settings with permissive placeholders. Obtain recorded owner approval, then define typed configuration and reject unsafe production values. |
| No security scanner configuration or scan report | **Not run** | Current repository contains documentation and root metadata only; no source/dependency/build target exists. Do not claim a clean security scan. |

This is a documentation review, not a code-level vulnerability audit. No source-level exploitable vulnerability findings are claimed.

## 6. Implementation status against prompt

| Prompt requirement | Current status |
|---|---|
| Inspect security architecture | **Done** - reviewed architecture, control matrix, threat model, tenant-isolation guidance and P00-018 gate. |
| Secure configuration, headers, CORS, request limits, validation/errors | **Documented as requirements; not configured.** |
| Dependency security and secret scanning | **Documented; not configured or run.** |
| File handling, logging, database and access-control requirements | **Documented as checklist controls; not implemented.** |
| Security responsibilities | **Documented by accountable role.** |
| Security checks and remediation report | **Repository-level constraints recorded; scanner checks unrun because no executable targets/tools are configured.** |
| Acceptance criterion | **Partially met as documented guidance only; not met as implemented/tested application baseline.** |

## 7. Conditions to proceed

1. Close the P00-018 strategic decisions and pilot validation gates; record Phase 01/02 approvers and scope.
2. Approve deployment/runtime, geography/residency, identity, data processors, retention, supported frontend origins and application/API contract.
3. Assign named Security, Platform, API, Database, Evidence, Identity, Privacy and QA owners.
4. Approve concrete security header/CSP profile, CORS allowlist, endpoint/file limits, authentication/session policy, secret handling and scanner/toolchain choices.
5. Implement controls as part of application/service foundations - not as placeholders - and add tests to the canonical test/build pipeline.
6. Collect release evidence for the checklist in Section 4, resolve findings and obtain explicit security/privacy release sign-off.

## Related documents

- [Security Architecture](../architecture/security-architecture.md)
- [Security Control Matrix](../architecture/security-control-matrix.md)
- [Threat Model](../architecture/threat-model.md)
- [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Document Security Model](../architecture/document-security-model.md)
- [Logging Policy](../architecture/logging-policy.md)
- [Secrets Management](./secrets-management.md)
- [Code Quality](../engineering/code-quality.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
- [Foundation Readiness](../engineering/foundation-readiness.md)
