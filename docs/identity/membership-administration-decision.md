# Membership Administration Decision

**Recorded:** 2026-12-06  
**Status:** Constrained administration workflows implemented. Canonical business role templates remain unapproved.

## Rules implemented

- Every member read or mutation is authorized against the server-resolved active organization and current membership. Browser-supplied organization IDs alone confer no access.
- Member listing requires `membership.read` or `membership.manage`; mutations and assignable-role discovery require `membership.manage` and CSRF validation.
- An administrator may change another member only in the active tenant. Self-change, Owner mutation, Owner assignment, revoked-member edits, unknown roles, system roles and deleted roles are denied.
- Status changes are limited to active, suspended and revoked. Revocation is terminal in this API.
- A role may be created only in the active organization. Each selected capability must be in the actor's current effective grants and canonical `ORGANIZATION_PERMISSIONS`.
- The API returns the actor's current delegable permission choices; the frontend does not define or widen that list. The reserved `membership.transfer_owner` capability cannot be included in a custom role or invitation.
- Assignment requires an existing same-organization role; grants must remain within the actor's current permission ceiling. Owner roles cannot be assigned through generic role or invitation endpoints.
- Suspending, revoking or changing a member's role revokes that member's sessions scoped to the organization. Each successful mutation records a secret-free identity audit event.
- Ownership transfer is a separate `membership.transfer_owner` operation available only to the sole active Owner. It requires an active same-tenant target and explicit confirmation, changes both memberships atomically, assigns the recipient the existing limited Owner grant bundle, demotes the former Owner to the existing basic Member role, revokes both users' sessions in the tenant and records `organization.owner.transferred`.
- The organization row is locked before membership rows for transfer and member mutations to serialize these changes on PostgreSQL. SQLite tests verify behavior but do not prove production lock semantics.

## Scope limits

The canonical business role matrix, permission bundles beyond the existing limited Owner/basic Member foundation roles, email delivery and platform staff boundary still require decisions. No Finance/Procurement/business permissions are provisioned. Migrations `0013`–`0015` extend audit vocabulary and add the reserved Owner transfer grant to existing Owner roles; only offline SQL generation has been verified. The project remains gated on live PostgreSQL and IdP/email-provider decisions.

## Evidence

See `backend/src/invoicetruth/identity/workflows.py`, `backend/src/invoicetruth/api/routes/organizations.py`, `backend/alembic/versions/0013_membership_administration_audit.py`, `backend/alembic/versions/0014_tenant_role_creation_audit.py`, `backend/alembic/versions/0015_owner_transfer_permission.py`, and `backend/tests/test_authenticated_tenant_api.py`.
