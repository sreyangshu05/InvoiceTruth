# InvoiceTruth Database Lifecycle

**Prompt:** P03-012 / P06-004 — Database Migration, Seeding & Reset Infrastructure  
**Assessment date:** 2026-12-03  
**Status:** **IMPLEMENTED** — migration tooling, seed scripts, and reset scripts are configured  

## 1. Scope and approval status

The Phase 01 database architecture proposes PostgreSQL as the transactional database. The database decision [ADR-P01-007](../architecture/database-technology-decision.md) and Phase 03 foundation approval have established PostgreSQL 18 via Docker Compose as the local development database target.

Alembic is the migration tool. Migration files exist under `backend/alembic/versions/` with revision history from `0001_foundation` through `0008_documents` (head).

## 2. Migration revisions and status

| Revision | Description | Module |
|---|---|---|
| `0001_foundation_jobs` | Foundation jobs tables (jobs, outbox_messages, inbox_messages, dead_letter_jobs) | Jobs/Workers |
| `0002_users` | Users table (user identity) | Identity |
| `0003_org_memberships_roles` | Organizations, memberships, roles, role_permissions | Identity/Multi-tenant |
| `0004_non_unique_contact_email` | Non-unique contact email | Identity |
| `0005_identity_workflows` | Identity workflows (email verification, invitations) | Identity |
| `0006_browser_sessions_oidc` | Browser sessions, OIDC login transactions | Identity/Authentication |
| `0007_identity_bootstrap_audit` | Identity bootstrap audit | Identity |
| `0008_documents` | Documents table (document identity, metadata, lifecycle) | DocumentHub |

## 3. Migration scripts

| Script | Location | Purpose |
|---|---|---|
| `db-migrate.py` | `scripts/` | Run Alembic migrations to head |
| `db-reset.py` | `scripts/` | Safe database reset (downgrade to base, upgrade to head) |
| `db-seed.py` | `scripts/` | Seed synthetic foundation data and document records |

### Migration commands

```bash
# Apply all migrations to head
python scripts/db-migrate.py

# Check current migration status
python -m alembic -c backend/alembic.ini current

# Show migration history
python -m alembic -c backend/alembic.ini history
```

## 4. Seed scripts

The seed script populates synthetic data for development and testing:

```bash
# Seed synthetic foundation job and document records
python scripts/db-seed.py
```

Seed data includes:
- Foundation ping job (idempotent)
- Synthetic document records with realistic file names, sizes, checksums, and categories

No production data, real credentials, or customer information is ever seeded.

## 5. Reset procedures

Database reset is destructive and only permitted against explicitly named local/test databases:

```bash
# Reset database (downgrade to base, then upgrade to head)
python scripts/db-reset.py
```

Safety controls:
- Requires explicit `RESET` confirmation
- Refuses production, staging, shared, or unknown environments
- Validates target database identity before proceeding
- Never uses production credentials or targets

## 6. Local development environment

### Prerequisites

- Docker Desktop or Docker Engine with Compose
- Python 3.14
- Git

### Setup

```bash
# Copy environment template (never commit .env)
cp .env.example .env

# Edit .env with local development values (INVOICETRUTH_DATABASE_URL, etc.)

# Start infrastructure services
docker compose up -d postgres

# Apply migrations
python scripts/db-migrate.py

# Seed synthetic data
python scripts/db-seed.py
```

### Environment variables

| Variable | Purpose | Example |
|---|---|---|
| `INVOICETRUTH_DATABASE_URL` | PostgreSQL connection URL | `postgresql+psycopg://user:pass@localhost:5432/db` |
| `INVOICETRUTH_DATABASE_POOL_SIZE` | Connection pool size | `5` |
| `INVOICETRUTH_ENVIRONMENT` | Environment name | `development` or `test` |

## 7. Security and developer practices

- Use synthetic data exclusively unless Legal/Security explicitly approves a controlled, sanitized dataset.
- Never commit database credentials, connection strings, private keys, data dumps, logs containing customer data or backup files.
- Do not expose the database listener publicly or grant broad host access.
- Use separate least-privilege identities for application runtime, migration, tests and administration.
- Parameterize queries; apply authorization and tenant scope in the application and RLS as defense in depth.
- Do not treat RLS as protection against arbitrary SQL under a compromised application credential.
- Never log passwords, connection strings, SQL parameter values, document text or financial payloads.
- Keep schema-changing permissions out of the normal application runtime identity.

## 8. Validation status

| Requirement | Status |
|---|---|
| Approved database confirmed | **Yes** — PostgreSQL 18 via Docker Compose |
| Local database starts | **Configured** — Docker Compose service definition present |
| Application connects | **Configured** — SQLAlchemy engine with PostgreSQL driver |
| Pool configuration | **Configured** — `INVOICETRUTH_DATABASE_POOL_SIZE` and `INVOICETRUTH_DATABASE_POOL_TIMEOUT_SECONDS` |
| Migration tooling works | **Configured** — Alembic with 8 migration revisions |
| Database health check succeeds | **Configured** — `/readyz` endpoint checks database connectivity |
| Safe initialization/reset/backup procedures | **Implemented** — `db-reset.py` with safety guards |

## Related documents

- [Migration Strategy](./migration-strategy.md)
- [Database Architecture](../architecture/database-architecture.md)
- [Database Technology Decision](../architecture/database-technology-decision.md)
- [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md)
- [Disaster Recovery Plan](../architecture/disaster-recovery-plan.md)
- [Backend Foundation](../engineering/backend-foundation.md)
- [Foundation Readiness](../engineering/foundation-readiness.md)
- [Decision Gaps](../engineering/decision-gaps.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
