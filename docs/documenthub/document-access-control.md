# DocumentHub Access Control Matrix

**Status:** Server checks implemented; role grants and database-backed tenant isolation not verified  
**Assessment date:** 2026-12-03

| Action | Backend capability | Server-side control |
|---|---|---|
| Upload | `document.upload` | Session, active membership, capability, CSRF; tenant taken from session; object key server generated |
| List/search | `document.read` | Active membership/capability; SQL filters organization and excludes soft-deleted rows |
| Metadata/detail/audit | `document.read` | Repository requires document ID plus organization ID; audit query also filters both |
| Download | `document.read` | Same tenant checks plus `security_scan_status=clean`; otherwise denied |
| Edit category | `document.manage` | Only category accepted; category allowlist; mutation and audit share transaction |
| Archive | `document.manage` | Scoped lookup; CSRF; mutation and audit share transaction |
| Delete/restore/version/bulk | Not exposed | Retention and version policy is not approved; these operations are not implied by UI permissions |

The frontend `documents.read` role mapping is for navigation usability only. Backend capability names use singular `document.*`. Existing onboarding grants only foundation permissions; this work does not silently add document privileges to any role. Until an authorized administrator explicitly assigns the capabilities through an approved role-management process, the API safely denies document operations.

The repository has tests asserting organization filters are mandatory and a route test asserting a cross-tenant identifier resolves to the same 404. These are not a substitute for the required PostgreSQL integration suite under production-like roles, membership revocation/stale-session cases, object-store isolation, and end-to-end tests. Phase 03/04/05 readiness remains blocked.
