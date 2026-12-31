# InvoiceTruth Database Migration Strategy

**Prompt:** P03-011 — Database Development Environment Foundation  
**Assessment date:** 2026-12-01  
**Status:** **Proposed strategy — migration infrastructure not configured**

## 1. Scope and approval

The Phase 01 database architecture proposes PostgreSQL and **Alembic** for migrations owned by backend modules. The database decision [ADR-P01-007](../architecture/database-technology-decision.md) is still **Proposed for approval**. Python/FastAPI, the ORM/driver, package manager, migration-tool version and runtime are not approved project choices.

[P00-018](../P00-018-Risk-Feasibility-Assessment.md) prohibits coding and infrastructure provisioning until its six blocking decisions and two pilot validation gates are resolved. Consequently, this document specifies a conditional strategy only. There is no migration tool, configuration, migration directory, baseline, database schema or migration execution evidence.

The final InvoiceTruth business schema is explicitly out of scope. Do not infer approval of a schema, tenant table, authentication table or domain migration from this strategy.

## 2. Proposed ownership and source of truth

- Use one version-controlled, ordered migration history per approved database/schema target.
- Organize migration ownership around backend module boundaries: a module changes only the schema it owns, through reviewed migrations. Cross-module constraints or changes require coordination/review by each affected owner.
- Keep migrations as the authoritative schema evolution record. Do not rely on manual production edits or ORM auto-create/synchronize behavior.
- If Alembic is approved with the Python stack, use reviewed Alembic revisions; do not generate or apply migrations automatically at application startup.
- Keep migration files and schema tests with the approved backend source. No migration artifact is created by this prompt.
- Use a distinct migration identity with schema-change privileges. Runtime API/worker credentials should have only required application privileges and must not own tables, be superuser or bypass RLS.

Exact migration package, revision naming, directory layout, supported database versions and CI command remain undecided until the stack is approved.

## 3. Migration authoring conventions

Each proposed migration should:

- Have a stable unique revision identifier, explicit predecessor, concise purpose and owner/module.
- Keep revision identifiers at or below 32 characters while the default Alembic `alembic_version.version_num` column is used; verify this before merging a revision so PostgreSQL can record it.
- Be deterministic, reviewed and safe to run once in order on a clean database.
- Define upgrade and downgrade behavior. Downgrade should be safe and data-preserving; if not safely reversible, document the reason and recovery/forward-fix plan rather than offering a destructive fake downgrade.
- Use explicit database types and constraints. Authoritative money/quantity columns use exact numeric/decimal types, never floating point.
- Apply tenant consistency, foreign keys, tenant-scoped uniqueness and access-control implications intentionally.
- Avoid storing canonical financial relationships/state solely in JSONB. JSONB is limited to versioned variable payloads as described in [Database Architecture](../architecture/database-architecture.md).
- Avoid sensitive values, live data, credentials and provider secrets in migration source, fixtures, logs and examples.
- Include focused tests for invariants and RLS/tenant behavior affected by the change.

Migration history is not a substitute for review of query plans, locks, data volume, tenant distribution, operational duration or rollback compatibility.

## 4. Deployment and compatibility model

Use the proposed expand-and-contract sequence:

1. **Expand:** Add backward-compatible nullable columns, tables, indexes or constraints. For large tables, use an online/concurrent operation only where supported and tested with the chosen PostgreSQL version/tooling.
2. **Deploy compatible code:** Ensure old and new application/worker versions can coexist with the expanded schema. Avoid requiring a field before all writers populate it.
3. **Backfill:** Run a bounded, observable, resumable, tenant-aware backfill. Use checkpoints/idempotency and respect database load; do not keep a long transaction open.
4. **Switch:** Deploy code to read/write the new representation and verify data correctness and operational metrics.
5. **Contract:** Remove old fields/indexes/tables only after all application and worker versions are compatible, data is verified and the rollback window is approved.

Run schema changes as an explicit deployment/release step with a single migration owner/lock so concurrent app instances do not race. The migration process must have bounded timeouts and an incident/stop procedure. Do not make each API or worker instance run migrations at boot.

For changes that cannot be made backward-compatible, coordinate a maintenance window or an explicitly approved multi-release transition. Production rollback should normally roll back application artifacts while keeping a compatible expanded schema; do not assume a reverse migration can restore deleted or transformed data.

## 5. Tenant safety and data integrity

- Every tenant-owned table must have mandatory tenant identity and appropriate tenant-inclusive relationships/uniqueness, consistent with the approved model.
- RLS policies must be introduced and tested with the actual restricted runtime role. Missing tenant context must fail closed; connection-pool reuse must not leak context.
- Separate migration role from application role and verify RLS behavior for both roles. Do not disable RLS broadly to simplify a migration.
- Use bounded tenant-aware batches for large updates, with progress and safe resume. Preserve audit/provenance where data is transformed.
- Never bulk-update or delete tenant data based solely on a client-supplied tenant ID.
- Use constraints for local invariants. Cross-row financial invariants require explicit transaction/locking or other approved logic; do not assume a simple `CHECK` enforces aggregate totals.
- Preserve exact amounts/quantities and currency semantics. Migration conversions require reconciled before/after totals and precision-loss checks.
- Do not seed real tenants, users, invoices, bank rows, documents or credentials.

## 6. Migration testing and release gates

Once the database/runtime/toolchain are approved, CI and release validation should cover:

- Build a clean disposable database at the pinned PostgreSQL version and apply every migration from base to head.
- Upgrade a prior supported schema to head; verify revision continuity and no missing dependency.
- Test safe downgrade only where it is genuinely supported; test the documented forward-recovery path for irreversible changes.
- Assert generated schema, indexes, constraints, foreign keys and exact numeric precision.
- Exercise RLS as the production-like runtime role: missing context, tenant A/B read/write separation, entity scope, role/table ownership and connection reuse.
- Test application compatibility with both pre-expand and post-expand schema where deployments overlap.
- Test backfill idempotency, interruption/resume, tenant fairness, bounded transaction size and correctness on representative synthetic tenant distributions.
- Measure lock duration and query plans for large/high-traffic tables before production rollout.
- Run integrity checks for financial totals, audit/event provenance and object references when a migration affects them.
- Verify the migration job fails clearly and safely on invalid state; never print connection secrets in logs.

Production approval requires an owner-reviewed migration plan, backup/recovery readiness, a tested pre-production rehearsal and an explicit rollback/forward-fix path. No migration can bypass product/security/legal retention decisions.

## 7. Local initialization and reset relationship

The local database must be reproducible from the approved version-pinned service configuration plus migration history and synthetic fixtures. See [Development Setup](./development-setup.md).

After approval, a clean initialization should:

1. Verify the target is an explicitly named disposable local/test database.
2. Create the required roles/schema with least privilege.
3. Apply the full migration history once using the migration identity.
4. Verify expected head revision and run schema/RLS smoke checks.
5. Load only synthetic fixtures.

Do not silently migrate a shared database as part of normal application startup. Database reset must target only the specific disposable local/test instance and must never delete an unresolved data directory or shared environment.

## 8. Current repository status and decisions pending

Inspection found no database migration source, migration tooling configuration, SQL files, database test suite, application manifest, or container definition. No initialization migration or business schema was created.

Before implementing this strategy, owners must approve:

- PostgreSQL decision, supported version, local/test distribution and connection policy.
- Backend runtime, driver/ORM, Alembic or alternative, package version and lockfile.
- Schema ownership and baseline creation policy.
- RLS deployment/testing model and runtime/migration roles.
- Migration CI/release owner, lock mechanism, timeouts, maintenance/rollback policy.
- Data retention, geography/residency, backup and recovery obligations.

## 9. Validation status

| Validation | Status |
|---|---|
| Migration tooling installed/configured | **No** — stack and tool remain proposals; no project dependencies. |
| Initial infrastructure migration created | **No** — blocked pending approvals. |
| Clean database migration run | **Not run** — no database service or migration directory. |
| Upgrade/downgrade tested | **Not run** — no schema or migration history. |
| Tenant/RLS migration tests | **Not run** — no database or application runtime role. |
| CI migration gate | **Not configured** — no CI workflow or approved toolchain. |

These are unresolved implementation requirements, not passing test results.

## Related documents

- [Development Setup](./development-setup.md)
- [Database Architecture](../architecture/database-architecture.md)
- [Database Technology Decision](../architecture/database-technology-decision.md)
- [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md)
- [Backend Module Boundaries](../architecture/backend-module-boundaries.md)
- [Disaster Recovery Plan](../architecture/disaster-recovery-plan.md)
- [Foundation Readiness](../engineering/foundation-readiness.md)
- [Decision Gaps](../engineering/decision-gaps.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
