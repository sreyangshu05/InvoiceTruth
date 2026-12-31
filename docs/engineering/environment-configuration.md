# InvoiceTruth Environment Configuration

**Prompt:** P03-006 — Environment Configuration & Secrets Management Foundation  
**Assessment date:** 2026-12-03  
**Status:** **Configuration implemented for the local foundation; production providers remain undecided**

## 1. Decision and current state

The repository includes a typed backend configuration loader, `.env.example` and `.env.test.example`, startup validation, database/session/worker/storage settings, and optional provider-neutral OIDC settings. Phase 03 remains blocked for live infrastructure verification; production vendors/regions and the identity provider are not selected.

The local variable schema is implemented in `backend/src/invoicetruth/core/config.py` and example templates. Those templates use synthetic local values only and are not production deployment configuration.

The OIDC issuer, client ID and client secret are optional only as a complete set. They are blank in the template because no provider has been selected. Recovery/MFA portal URLs and accepted OIDC AMR values are also blank; production configuration requires the provider, HTTPS portal URLs and an explicit AMR policy. The API returns safe unavailable responses until configured. The session secret placeholder is deliberately rejected by startup validation; replace it with a unique random value. Never commit `.env` or real credentials.

## 2. Configuration categories and approval status

| Category | Current status | Requirements before introducing variables |
|---|---|---|
| Application identity/environment | Typed API/frontend services exist; environment allowlist is implemented | Validate release/version and deployment-specific behavior. |
| API/server | FastAPI is implemented | Define listener/bind behavior, trusted proxy boundaries, request limits, timeouts and API documentation exposure per environment. Never expose a development server publicly. |
| Database | PostgreSQL models/migrations and driver are implemented; live service/provider remains unavailable/unverified | Define non-secret connection reference or workload identity, TLS policy, pool/timeouts, migration behavior and tenant/RLS role. Do not silently fall back to a local or shared production database. |
| Cache | No application cache selected | Add only if approved. If later introduced, document whether optional or required, tenant scoping, TTL and behavior when unavailable. |
| Queue / worker | Managed queue and worker design proposed; provider undecided | Define queue/worker identity, queue names, retry/DLQ policy, concurrency and payload schema. Keep credentials in workload identity/secret manager, not queue variables committed to files. |
| Object storage | Private object storage proposed; provider/region undecided | Define approved region, bucket/container reference, encryption, immutable versioning, quarantine/original/derivative separation, access mode and retention policy. |
| Authentication | Generic OIDC, server sessions and provider portal redirects are implemented; provider undecided | Define issuer/client registration, recovery/MFA portal URLs, AMR assurance mapping, exact redirect/origin allowlists, cookie/session policy and secret storage. Client secrets are secret references, never web-bundle values. |
| OCR / document processing | No provider/model approved | Configure only after D-05/D-07 and benchmark approval. Record provider/model/region, timeout, limits and manual fallback. Credentials must not enter logs or job payloads. |
| External integrations | None selected for implementation | Add per-provider configuration only for approved scopes, tenant consent and data-processing terms. Keep connection secrets in a managed secret store. |
| Logging | Structured JSON/redaction policy proposed | Define log level and safe collector configuration; prohibit sensitive payload capture. Production verbosity and sink are policy-controlled. |
| Monitoring / tracing | OpenTelemetry proposed; backend/region undecided | Define only approved endpoint/exporter, sampling, resource attributes, credentials and redaction. Avoid secrets in endpoint URLs or telemetry attributes. |
| Feature/runtime behavior | No feature config implementation | Separate non-secret operational settings from secrets. Defaults must be explicit, bounded and consistent with approved requirements. |

This table is a configuration inventory, not an instruction to create all these variables or providers.

## 3. Naming and type conventions (for approval)

Once an application is authorized, use one documented schema per service and validate settings against typed configuration models:

- Uppercase environment variable names with a consistent service prefix where more than one process shares a deployment environment (for example `INVOICETRUTH_<SERVICE>_<SETTING>`). Approve the exact prefix/schema before adoption.
- Use explicit names and types: booleans accept only documented representations; integers and durations have units/ranges; URLs validate scheme/host; enum values use an allowlist; lists use one documented encoding.
- Distinguish secret **references** from secret values. Never name or expose raw secrets as ordinary application config if workload identity/secret-manager retrieval is available.
- Do not accept unknown keys silently. Reject misspelled/unrecognized configuration unless a specific compatibility requirement says otherwise.
- Keep names stable across development/test/production; only values and approved provider references vary by environment.
- Avoid printing a configuration object or its serialized representation. Error messages may identify the invalid key and expected format, but must not echo the supplied value when sensitive or attacker-controlled.

Exact variable names, defaults, required/optional status and ranges must be recorded in a checked-in schema and in each applicable template after approval.

## 4. Environment separation

| Environment | Data and credentials | Configuration requirement |
|---|---|---|
| Development | Synthetic-only data; developer-specific, least-privilege local credentials where required | Isolated local resources or approved emulators. Never point at production by default. Local secret values must stay outside Git and must be clearly separated per developer. |
| Test / CI | Synthetic fixtures and ephemeral isolated services/accounts | Deterministic values and disposable database/storage/queue resources. CI secrets come only from the authorized CI secret store or short-lived workload identity; tests must fail if they target production. |
| Staging / pilot | Explicitly approved test or consented pilot data; isolated accounts and restricted access | Must match production security boundaries as closely as practical without reusing production credentials. Enforce data residency, retention, redaction and egress rules. |
| Production | Customer data and production credentials | Use approved regional secret manager/KMS, workload identity, least privilege, audited access, backups and rotation. No `.env` file or plaintext secret manifest is deployed. |

Do not promote a development/test configuration file into staging or production. Promote reviewed code and configuration schema, then inject environment-specific non-secret settings and secret references via approved deployment controls.

## 5. Template requirements

When the application stack is approved:

1. Provide `.env.example` and any service-specific development/test examples containing every locally required **non-secret** key, safe sample values, comments, and links to setup instructions.
2. Use unmistakable placeholders for values that must be supplied, and ensure the runtime refuses to start while required placeholders remain.
3. Do not place real secrets, production endpoints, customer identifiers, personal data or production-like credentials in templates.
4. Do not include provider-specific keys until that provider is approved and used by a real application component.
5. Add environment files to `.gitignore`; allow only the explicitly reviewed `*.example` templates.
6. Document test-only fixtures and verify that tests cannot accidentally connect to production.

Until then, do not create a comment-only `.env.example` or a template with speculative database/OIDC/queue/storage settings.

## 6. Startup validation requirements

The future application configuration loader must validate settings **before opening listeners, consuming queue messages, connecting to external OCR/integration providers, or processing documents**:

1. Require mandatory settings for the selected process role and environment. API and worker processes may have different required configuration.
2. Validate types, allowed values, URL schemes, hostname/port, TLS requirements, timeouts, positive bounded limits, and cross-field constraints.
3. Reject missing, blank, placeholder, malformed, contradictory or unknown values; do not silently substitute production-like defaults.
4. Validate referenced secret availability and permission at startup (without printing or returning secret values); fail explicitly and safely if access is denied.
5. Ensure test/development processes cannot select production account/project/region identifiers through a typo or fallback.
6. Return a sanitized error naming the configuration key and expected format. Do not dump the full environment, configuration object, connection URL or secret.
7. Exit non-zero on invalid configuration. Do not start in a degraded success state when a mandatory security or financial dependency is missing.
8. Test valid/invalid boundary cases, missing keys, unknown keys, malformed URLs, rejected plaintext production secrets and cross-environment misconfiguration.

Optional dependencies may degrade only where an approved requirement explicitly defines safe behavior. For example, an OCR-provider outage must not make manual review appear complete; the actual fallback is governed by approved workflow design.

## 7. Secret loading, rotation and logging

Use the controls in [Secrets Management](../security/secrets-management.md) as the security design baseline. Prefer short-lived workload identity and an approved secret manager/KMS. Avoid placing secret values in command-line arguments, shell history, source files, images, CI logs, queue payloads or browser bundles.

The application must use an allowlist for log fields. Never log environment variables, secret-manager responses, passwords, API keys, database URLs with credentials, tokens, cookies, private keys, signed URLs, full request bodies or raw provider payloads. Redact at application and telemetry/export boundaries; test redaction with synthetic sentinel values. User-visible errors and health endpoints must not expose configuration or secret contents.

Rotate/revoke credentials according to provider and incident policy. Track owner, purpose, scope, version/creation date, expiry where supported, last rotation, and revocation path without recording the secret value. Rotation cadence is provider- and risk-dependent and must be approved; do not invent a universal duration. Test rotation and rollback before production use.

## 8. Production readiness requirements

Before any production environment is configured, record:

- Approved geography, deployment model, data residency and processors.
- An inventory of every setting, its owning service, type, requiredness, safe default (if any), allowed range, sensitivity, source and rotation/retention policy.
- Secret-manager/KMS and workload-identity choices; named operators and access audit.
- TLS, trusted proxy, CORS/redirect allowlists, secure session settings and database least-privilege/RLS context.
- Storage region/encryption/retention/immutability, queue delivery/DLQ, OCR provider/model/region, and approved integration scopes.
- Logging/telemetry backend, region, sampling, redaction, access and retention.
- Environment separation, backup/recovery, credential rotation and incident revocation runbooks.
- Automated startup/configuration tests, secret scanning and redaction tests in CI.

## 9. Implementation and acceptance status

| Acceptance item | Status |
|---|---|
| Configuration categories identified | **Documented**; provider-specific entries remain conditional. |
| Development/test/production separation | **Documented as requirements**; no environments exist. |
| Naming conventions | **Proposed**; no variable schema is approved. |
| Development/test templates | **Implemented** — `.env.example` and `.env.test.example`, synthetic values only. |
| Required-variable and format validation | **Implemented** — typed Pydantic settings, URL/enum/range and cross-field checks. |
| Missing config fails startup | **Implemented** — invalid/missing required configuration yields sanitized startup failure. |
| OIDC provider configuration | **Partial** — generic OIDC settings require all-or-none; provider values remain blank/unselected. |
| Logging/secret exposure controls | **Partial** — structured logging exists; full secret scanning/redaction verification remains. |
| Production storage/rotation | **Not configured** — providers and deployment are undecided. |

The local foundation configuration schema is implemented. Production readiness remains blocked on provider/deployment choices, secret-manager integration, a clean isolated dependency environment, and live service verification.

## Related documents

- [Secrets Management](../security/secrets-management.md)
- [Development Prerequisites](./development-prerequisites.md)
- [Toolchain](./toolchain.md)
- [Technology Stack Decision](./technology-stack.md)
- [Foundation Readiness](./foundation-readiness.md)
- [Decision Gaps](./decision-gaps.md)
- [Logging Policy](../architecture/logging-policy.md)
- [Security Architecture](../architecture/security-architecture.md)
