# DocumentHub Tenant Isolation Validation

**Status:** PARTIAL; database-backed proof BLOCKED

Repository reads/lists/mutations require `organization_id`; API context is derived from the authenticated active organization; document capabilities are checked by the backend; tests cover scoped lookup behavior and non-enumerating 404 behavior.

PostgreSQL integration tests, row-level security validation, two-tenant end-to-end upload/list/detail/download/search tests, stale membership/revocation races, and live object-key authorization tests have not run. No production tenant-isolation assurance is claimed. Docker/PostgreSQL is unavailable in this environment.
