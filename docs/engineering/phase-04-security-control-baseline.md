# Phase 04 Security Control Baseline

**Assessment date:** 2026-12-29  
**Scope:** tenant authorization, audit integrity, authentication abuse limits, trusted proxy handling, retention/legal holds, and platform staff access.

## Tenant isolation

Migration `0048` enables and forces PostgreSQL row-level security on every current-schema table with a direct `organization_id` or `tenant_id`, except the listed identity and platform-control tables. Its tenant predicate uses the transaction-local `app.tenant_id` value. Authorization sets that value only after a successful tenant capability check.

The opt-in PostgreSQL validator applies migrations through `0052` in a fresh schema owned by the non-superuser, non-`BYPASSRLS` application role. The all-table test discovers every direct tenant-key table, checks forced RLS and the tenant policy, and exercises tenant A/B inserts, reads, updates, and a rejected cross-tenant insert. It uses temporary constraint changes and synthetic rows only inside that disposable schema, then drops the schema. Never point this test at a shared or production schema.

This catalog-based guarantee is specifically for tables that carry a direct tenant key. Identity/session/control tables are handled by their own authorization paths, and the validator does not claim that a business table lacking both tenant-key columns has database-level RLS. If a future module adds such a table, its tenancy ownership and policy must be reviewed before release.

## Tenant business roles

Migration `0049` seeds fixed V1 role templates for `organization_admin`, `finance_manager`, `bookkeeper`, `accountant`, `procurement`, and `receiver`, and backfills existing Owner roles. Migration `0052` backfills evidence-governance capabilities to Owner and read-only retention/legal-hold capabilities to finance and accounting roles. New organizations use the current application templates. Owner receives all tenant capabilities except `organization.create`; no tenant role receives platform-staff permissions. `membership.transfer_owner` remains out of all templates and is reserved to Owner.

Template grants are least-privilege defaults and can be narrowed through tenant role administration. Custom grants remain limited to the actor's effective authority. Any later permission addition needs a template review and a migration or explicit assignment policy.

## Audit and retention

Identity, administrative, and module audit tables (including the EvidenceVault audit chain) reject UPDATE and DELETE in PostgreSQL. Authentication rate-limit denial events are also append-only. Audit reads are guarded by tenant or platform capabilities and the relevant route session boundary. Evidence retention policies are tenant-configured and versioned. Policy edits create a new version; no policy means no expiry and the expired-evidence endpoint is a review list. There is no automatic evidence purge.

Legal holds require a non-empty validated scope and valid time bounds. A different authorized user must approve a pending request; only pending scopes can be edited; an active hold overrides every evidence retention policy; and release is an explicit, audited operation. Hold lifecycle changes and retention policy changes are recorded in the EvidenceVault audit table in the same database transaction.

No jurisdiction-specific retention schedule has been approved in the repository. Audit records currently remain append-only indefinitely, and there is no archive or hold-aware audit purge job. This preserves records but is not a legal retention approval. Product/Security and each tenant's records owner must decide applicable periods and archive/disposal processes before finite audit retention can be claimed. See [retention, legal-hold, and alerting policy](./phase-04-retention-alerting-policy.md).

## Authentication abuse limits and alerts

Migration `0051` adds atomic PostgreSQL fixed-window buckets shared by API instances. HMAC digests hide the route/IP bucket key at rest. Current limits are 12 OIDC callbacks per 5 minutes, 8 recovery/email-consume/staff-login requests per 5 minutes, and 90 other auth-route requests per minute, keyed by route and observed client IP. Production returns `503` when the shared store cannot enforce a limit; it does not fall back to a process-local counter.

One durable denial event and one SMTP alert are attempted per denied route/client bucket/window. Delivery failures are logged, and the `429` response is still returned. The local loopback mailbox received a synthetic alert. Production settings require the SMTP host, sender, and destination to be present; this is not a substitute for an independently monitored incident channel.

`INVOICETRUTH_TRUSTED_PROXY_IPS` accepts an explicit comma-separated list of IP addresses or CIDRs and rejects wildcard trust. When empty, forwarded address headers are not trusted. The local API is reached directly, so its allowlist remains empty. A production proxy CIDR cannot be inferred from this workstation and must be configured by the deployment operator.

## Platform staff boundary

Platform staff login uses a distinct OIDC issuer/client, separate opaque session and CSRF cookies, shorter session limits, an explicit MFA AMR requirement, and a pre-provisioned exact issuer/subject mapping in `platform_staff_identities`. Admin routes reject tenant-only sessions. Each request rechecks the active staff mapping, user, role assignment, MFA state, expiry, and CSRF token for mutations. The application does not link staff identities by email or self-enroll staff.

The local Keycloak now has a separate `invoicetruth-staff-local` realm and confidential API client. Its AMR mapper derives claims from completed authenticators, and local platform sign-in requires `otp`. Realm self-registration is disabled. The staff realm's password-reset SMTP is pointed to the local loopback mailbox. No staff user or database mapping was created, so staff login remains fail-closed until a named staff identity and its least-privilege role are provisioned. Production still requires a separate HTTPS issuer/client and approved staff roles. [Keycloak AMR mapper behavior](https://www.keycloak.org/docs/26.8.0/server_admin/)

## Validation evidence

- `python backend/validate_phase04_postgres.py`: full migration chain through `0052`; **7 passed**, 3 warnings, in a disposable PostgreSQL schema.
- Targeted backend tests: **56 passed** across configuration, rate-limit, EvidenceVault governance, and EvidenceVault behavior suites.
- Targeted Ruff checks pass for the changed backend, migration, tests, and local provider setup script.
- The local PostgreSQL application database reports Alembic revision `0052`.
- The synthetic security alert appeared in the self-hosted loopback mailbox.
- The separate local staff realm publishes matching OIDC discovery metadata; no staff-user login or browser journey was claimed.

Local passes do not establish hosted database, production proxy, external mail, production IdP, legal retention, or Phase 03 deployment readiness.
