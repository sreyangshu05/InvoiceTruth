# InvoiceTruth User Data Model

**Prompt:** P04-002 â€” Identity Database Schema & User Entity  
**Status:** Proposed design only; schema and implementation are blocked pending approvals  
**Date:** 2026-12-01

## Decision and current state

This remains a logical user model and does not itself describe the current executable schema. User models, repositories, migrations, validation code and tests now exist; inspect the Phase 04 implementation status and live-migration validation before deployment.

| Prerequisite | Current status | Consequence |
|---|---|---|
| Phase 03 foundation | **BLOCKED** ([completion report](../engineering/phase-03-completion-report.md), [validation results](../engineering/phase-03-validation-results.md)) | Executable foundation exists; live Docker/PostgreSQL/worker/CI/security evidence remains incomplete |
| P00-018 governance gate | **CONDITIONAL GO; strategic gates remain open** | Coding has proceeded in the workspace; production enablement and readiness still require the documented strategic and pilot decisions |
| Database technology | PostgreSQL is implemented in models/migrations, but live service and production approval are unverified | Validate the selected deployment/database approval and live PostgreSQL behavior before deployment |
| Backend/ORM/migration stack | Python/FastAPI, SQLAlchemy and Alembic are implemented in the foundation | Live deployment and complete Phase 03 gate remain unverified |
| Identity provider | Managed OIDC is a logical proposal; no vendor selected | Store no provider token or raw provider payload; finalize external identity schema with provider review |

The implementation exists, while this document remains a logical model proposal rather than a complete account-data specification. Review the current implementation inventory and resolve the listed governance and runtime gates before production use.

## Model boundaries

The user is a global InvoiceTruth identity. Organizations are independent tenants. A user may belong to multiple organizations; membership, not the user row, grants access within a tenant. Authentication identifies a person, while InvoiceTruth authorization evaluates current membership, capabilities, resource and scope for each protected operation.

The model should separate:

- **User/account:** Stable internal principal, global lifecycle and minimal profile/contact references.
- **External identity:** Provider-specific `(issuer, subject)` link to a user. Email is mutable contact data and is not the identity key.
- **Verified contact:** Email/phone and its verification lifecycle, if product requirements require InvoiceTruth to retain them. Verification belongs to the specific contact, not a single boolean on the whole user.
- **Membership:** Separate tenant-scoped relationship and lifecycle. It must not be embedded in the global user record.
- **Audit history:** Append-only identity and lifecycle events, separate from mutable current-state fields.

See [Identity Architecture](./identity-architecture.md), [Identity Decision Register](./identity-decision-register.md), and [Authentication Foundation](../security/authentication-foundation.md).

## Proposed logical entity

The following is a field-level proposal, not a frozen SQL schema. Exact types, nullability, generated values, indexes and constraints require approval with the selected database and identity policy.

### `User`

| Attribute | Proposed meaning | Security and design notes |
|---|---|---|
| `id` | Stable internal user identifier | UUID is a candidate consistent with Phase 01 examples, but identifier strategy is not explicitly approved. Generate server-side; never accept it as an editable field. |
| `account_status` | Global lifecycle: `active`, `suspended`, `closed` | A proposed finite state set. Account suspension is distinct from membership suspension. State transitions require authorization and audit. |
| `created_at` | Server-recorded creation time | Immutable to clients. Store timestamps consistently (UTC instants if the selected DB supports this representation). |
| `updated_at` | Server-recorded change time | Server-managed; update semantics must be defined with the persistence technology. |
| `last_successful_login_at` | Optional operational timestamp | Update only after successful authentication/session establishment. Avoid exposing in public DTOs unless a reviewed use case needs it. |
| `closed_at` | Optional closure timestamp | Retain historical attribution. Define closure and retention/deletion behavior with privacy/legal owners before implementing. |

Do not add password/password-hash fields: the proposed managed OIDC pattern leaves credentials with the selected provider. Do not put provider tokens, session IDs, MFA secrets, recovery codes, raw claims or full provider responses on the user record.

### Related records (not implemented by this prompt)

**ExternalIdentity** should be a separate entity keyed by a unique normalized `(issuer, subject)` pair and reference `User.id`. This supports identity linking and avoids limiting a user to one provider identity. Do not use email as the unique provider identity key or auto-merge users on matching email. Linking/unlinking needs its own authorized, reauthenticated, audited flow.

**VerifiedContact** should hold the minimum contact data required by approved product flows, with contact type/value, verification state and timestamps as policy requires. Whether an email must be globally unique, can be shared, or is required at all is unresolved. Do not freeze `email_lower UNIQUE` as an identity constraint without Product/Security approval. If lookup normalization is approved, define Unicode/SMTP normalization semantics explicitly; naÃ¯ve lowercasing is not a universal email canonicalization rule.

Membership and organization records are separate tenant-domain entities, covered by the future membership schema decision. Their absence does not justify bypassing membership checks or putting an `organization_id` on the global user.

## Lifecycle and verification policy proposals

- `active` permits authentication to proceed, subject to provider proof and any required MFA. It grants no organization access by itself.
- `suspended` blocks authentication or session use according to the approved policy. Revoke relevant sessions and audit actor, reason and time.
- `closed` prevents future use while retaining only the records required for lawful audit/financial attribution. Define retention, anonymization and deletion obligations before implementation; â€œnever hard-deleteâ€ is not an approved universal privacy policy.
- A membership can be suspended/removed while the global user remains active in other organizations.
- Contact verification is a property of a particular contact. Accept only a provider assertion or completed approved challenge. A matching email string alone is not proof of identity or ownership.
- Changes to status, verified contact, external identity links and login metadata are performed by trusted domain/authentication code, not mass-assigned from public request bodies.

Exact lifecycle transitions, recovery rules, retention periods, deletion behavior and account enumeration responses require Product, Security and Privacy/Legal decisions.

## Candidate constraints and indexes

Subject to approval of the chosen relational database:

1. A primary key on the internal user identifier.
2. A database unique constraint for the canonical external identity key `(issuer, subject)` in the separate external-identity table.
3. Foreign keys from external identities and memberships to users, with deletion behavior that preserves required attribution and audit history.
4. Check/enum constraints for approved lifecycle values.
5. Indexes driven by measured lookup paths and privacy review; avoid duplicating a unique index with another index over the same key.
6. Contact uniqueness only if an approved registration/linking policy requires it; define verified vs unverified reservation and closed-account reuse behavior first.
7. Server-controlled timestamps and audit of security-sensitive state transitions.

If PostgreSQL is approved, apply the approved tenant-isolation model to tenant-owned membership data. A global user table is not itself an authorization grant and should not receive a fabricated tenant ID merely to fit RLS. Runtime access patterns for global identity lookup must be narrowly privileged and reviewed separately from tenant-scoped business repositories.

## Repository and validation contract (future implementation)

After the stack and schema are approved, the identity module should own writes to user, external-identity and contact records. Other modules should use a narrow application interface rather than updating identity tables directly. Repository methods should encode the caller's purpose and trusted security context; global sign-in lookup and tenant-scoped member listing are distinct operations with distinct authorization.

Public request schemas must reject unknown/protected fields. Callers must not set internal ID, status, verification state, provider issuer/subject, login timestamps, audit metadata, or lifecycle timestamps. Email/contact changes must enter a proof-and-verification workflow rather than being directly assigned. Public DTOs must omit provider references and internal security metadata.

The approved implementation must include schema/migration validation and negative cases, at minimum:

- Duplicate `(issuer, subject)` rejected; one user can have multiple distinct external identity links only through approved linking.
- Unverified contact cannot be treated as verified; matching email does not silently link identities.
- Invalid lifecycle values/transitions are rejected and audited; suspended/closed accounts cannot establish or continue sessions.
- Membership suspension in Organization A does not alter membership in Organization B; it does not imply global user suspension.
- Attempts to set protected identity/lifecycle fields through public schemas are rejected.
- No password, token, session secret, OTP, recovery code or raw provider response column is present.
- Tenant A cannot use a global user lookup or supplied organization selector to read Organization B resources; missing tenant context fails closed for tenant-owned resources.
- Migration upgrade from an empty approved test database succeeds; rollback/forward-fix behavior follows the approved migration policy without silently deleting identity history.
- Public responses and logs do not disclose provider references, credentials, security metadata or account existence through distinguishable responses.

These are required test cases, not test results. No tests can run in the present repository.

## Migration and code deliverables

No migration, ORM model, repository or validation schema is created because doing so would select unapproved technologies and create artifacts that cannot be run or tested. Once governance and foundation approval exist, implementation planning should select:

- User identifier representation and generator.
- Database, column types, collation/normalization and contact uniqueness policy.
- External identity and verified-contact table boundaries.
- Lifecycle, privacy retention and closure/deletion semantics.
- ORM/repository conventions and migration tool/version.
- Identity module access boundaries, transactional audit behavior and test database.

Migration requirements are described in [Database Migration Strategy](../database/migration-strategy.md), which itself states that migration infrastructure is not configured and the schema remains out of scope.

## Approval record

No approval record was found for the user identifier strategy, PostgreSQL, ORM/migration tooling, contact uniqueness, lifecycle/retention policy, or implementation authorization. The logical separation of user, external identity and tenant membership is proposed for review and aligns with the provider-neutral identity proposal; it does not override the active P00-018 gate.
