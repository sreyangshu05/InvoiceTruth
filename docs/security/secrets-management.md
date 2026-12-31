# InvoiceTruth Secrets Management

**Prompt:** P03-006 — Environment Configuration & Secrets Management Foundation  
**Assessment date:** 2026-12-01  
**Status:** Security requirements documented; no application secret integration or provider configured

## 1. Scope and approval status

InvoiceTruth is intended to process financial documents, tenant records and third-party integration credentials. The Phase 01 security architecture proposes a cloud secret manager/KMS pattern, but no cloud, region, identity provider, secret service, application runtime or production environment is approved or implemented. P00-018 continues to block coding and infrastructure provisioning pending its decision and pilot gates.

This document defines minimum handling requirements; it does not select a vendor, create credentials, configure a vault or claim compliance.

## 2. Secret classification

Treat the following as secrets or bearer capabilities:

- Passwords, password-reset/verification material, OTPs, MFA/recovery codes and invitation tokens.
- OIDC client secrets, API keys, access/refresh tokens, session signing/encryption keys and webhook signing secrets.
- Database credentials, private certificates/keys, encryption/decryption keys and service-account credentials.
- Object-storage, queue, OCR, email, accounting and telemetry credentials.
- Signed upload/download URLs and any URL/token that grants temporary data access.

Customer document contents, bank/financial records, personal identifiers and unredacted provider payloads are **sensitive data**, even when they are not credentials. Apply least privilege, access restrictions, residency, retention and logging controls to both classes.

## 3. Storage and access requirements

1. Prefer short-lived workload identity or provider-native managed identity over static credentials.
2. Store unavoidable secret material in an approved, regionally compliant secret manager backed by managed KMS/HSM-equivalent protection. Exact provider and region remain undecided.
3. Grant retrieval to a named workload and purpose only. Separate secret administration, production operations and application runtime permissions; require MFA, audited access and time-bounded elevation for operators.
4. Store only a secret-manager reference and non-secret metadata in application records. Never store raw provider credentials in tenant rows, application configuration tables, source, images, logs or queue messages.
5. Do not put secret values in `.env.example`, `.env` committed to Git, Docker build args, container layers, command-line arguments, shell history, issue trackers, pull requests or screenshots.
6. Local development uses synthetic data and separate developer/test credentials in an approved local secret mechanism. Production credentials must never be copied into development, test or staging.
7. CI uses the host's approved secret store or short-lived federated credentials with least privilege. Do not echo secrets in commands; mask behavior is defense in depth, not permission to print values.
8. Restrict CI/deployment identities by environment and operation. Test jobs must not have production secret access.

Until an application and provider are approved, no concrete vault name, environment key, credential format or rotation interval is defined.

## 4. Browser and API boundaries

- No secret, signing key, provider token or database credential may be included in JavaScript, CSS, source maps, HTML, static assets or browser-readable runtime configuration.
- Browser authentication follows the proposed server-managed session model; provider tokens remain server-side.
- Public configuration may contain only values explicitly classified as safe to disclose (for example, a public API base URL). It must not be used to pass credentials.
- Every API, worker, integration and storage operation must authenticate using a workload/user identity and re-authorize tenant scope. Possession of an ID, object key or signed URL is not permanent authorization.
- Secret access is limited to the adapter/workload that needs it. Never propagate secrets through queue envelopes, traces, audit events or user-facing errors.

## 5. Rotation, revocation and incident response

For each secret type, the approved service owner must document:

- Purpose, owner, consuming workload, privilege/scope, secret-manager reference and provider.
- Creation/expiry/rotation metadata, last successful rotation and emergency revocation method.
- Whether overlapping old/new versions are supported and how consumers reload/refresh safely.
- Impact of expiration/revocation, alerting, recovery and customer notification where required.

Rotation cadence is based on provider capabilities, credential lifetime, data sensitivity and security policy; it is not prescribed here without the provider decision.

On suspected exposure:

1. Revoke/disable the credential or capability immediately using the provider control plane.
2. Contain affected workloads and investigate access/use; preserve safe audit evidence.
3. Rotate dependent credentials and invalidate sessions/tokens or signed capabilities as applicable.
4. Review source, Git history, CI logs, shell history, telemetry, artifacts, tickets and backups for exposure; restrict access and follow approved retention/legal steps.
5. Notify Security/Privacy/Legal and affected provider/customer parties under the approved incident plan.
6. Add regression prevention (secret scan, permission reduction, redaction, test) and document closure.

Deleting a leaked value from the working tree is insufficient: if it may have reached Git history or logs, treat it as compromised until revoked.

## 6. Logging and telemetry

Follow [Logging Policy](../architecture/logging-policy.md): use allowlisted structured fields and never log secrets, auth headers, cookies, signed URLs, environment dumps, database connection strings, private documents, OCR content or raw provider errors.

- Sanitize exceptions and provider errors before they enter logs, traces, error monitoring or support tools.
- Do not attach configuration objects, environment maps, HTTP headers, request bodies, SQL parameter values or exception locals by default.
- Keep security audit events separate from operational telemetry; audit records must not contain secret values.
- Restrict telemetry search/export access and enforce approved region, retention and deletion.
- Add automated redaction tests using synthetic sentinel credentials and assert those strings never appear in captured logs/traces/error responses.

## 7. Repository and developer controls

- `.gitignore` excludes common environment files, private keys, certificates, local databases, backups and credential files. It does not detect secrets or protect files already tracked.
- `.env.example` is intentionally absent until approved application settings exist. Any future example must contain non-secret safe values and documented placeholders only.
- Before staging, inspect `git status --short` and the staged diff; use secret scanning when CI becomes available.
- If a secret is staged or committed, stop, revoke/rotate it, assess the entire repository/CI/telemetry exposure and follow the incident process. Do not rely on a follow-up deletion commit.
- Keep lockfiles and non-secret environment templates under version control where appropriate; do not ignore reproducibility artifacts merely because they are generated.

## 8. Required controls before production

- Approved provider, geography, residency and processor/subprocessor terms.
- Workload identity and secret-manager integration with least-privilege IAM.
- Key ownership, rotation, backup/recovery and emergency revocation procedures.
- Separate dev/test/staging/production credentials and accounts; verified CI isolation from production secrets.
- Automated secret scanning of commits and build artifacts; documented findings/exception workflow.
- Log/trace/error redaction tests, access controls and retention validation.
- Credential inventory, expiry alerts, rotation rehearsal and incident tabletop.
- Evidence that secrets never enter browser bundles, images, Git, queue payloads or telemetry.

## 9. Current implementation status

| Control | Status |
|---|---|
| Secret categories and handling rules | **Documented** |
| Secret provider/KMS selected | **No** |
| Application workload identity | **No application exists** |
| Secret manager integration | **Not implemented** |
| Secret inventory/rotation automation | **Not implemented** |
| CI secret scanning / telemetry redaction tests | **Not configured** |
| Production credentials created or stored | **No** |

## Related documents

- [Environment Configuration](../engineering/environment-configuration.md)
- [Git Workflow](../engineering/git-workflow.md)
- [Security Architecture](../architecture/security-architecture.md)
- [Logging Policy](../architecture/logging-policy.md)
- [Foundation Readiness](../engineering/foundation-readiness.md)
- [Decision Gaps](../engineering/decision-gaps.md)

## Reference

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
