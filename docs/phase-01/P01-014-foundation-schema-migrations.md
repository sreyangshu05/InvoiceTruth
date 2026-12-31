# P01-014 — Foundation Schema & Migrations

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-014  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Migration Assessment

InvoiceTruth already carries migration scaffolding:

| Migration | Tables created | Status |
|-----------|---------------|--------|
| `0001_foundation_jobs.py` | Foundation jobs infrastructure | Pending review |
| `0002_users.py` | Users table | Pending review |
| `0003_organizations_memberships_roles.py` | Organizations, Memberships, Roles | Pending review |
| `0004_non_unique_contact_email.py` | Contact email uniqueness fix | Pending review |
| `0005_identity_workflows.py` | Identity workflows | Pending review |
| `0006_browser_sessions_oidc.py` | Browser sessions, OIDC configuration | Pending review |
| `0007_identity_bootstrap_audit.py` | Identity bootstrap, audit tables | Pending review |

---

## 2. Migration Requirements

| ID | Requirement |
|----|-------------|
| MG-01 | All migrations parse cleanly without syntax errors |
| MG-02 | Migrations apply in correct order without conflicts |
| MG-03 | No duplicate table creation across migrations |
| MG-04 | Proper foreign key constraints on all relationships |
| MG-05 | Indexes on frequently queried fields |
| MG-06 | Check constraints on enum/boolean fields |
| MG-07 | Downgrade paths for all migrations |
| MG-08 | Idempotent migration application |

---

## 3. Migration Defects to Fix

| Defect | Location | Fix |
|--------|----------|-----|
| Duplicate table creation | Multiple migrations | Remove duplicates, keep single definition |
| Duplicate ORM classes | `domain/models.py` | Remove duplicate class definitions |
| `metadata` column name | Multiple models | Rename to `meta_data` |
| Missing FK constraints | Various migrations | Add RESTRICT/CASCADE as appropriate |
| Missing indexes | Various migrations | Add on `organization_id`, `user_id`, `email` |

---

## 4. Migration Order & Dependencies

```
0001_foundation_jobs.py     → Foundation job tables
0002_users.py               → Users table
0003_organizations_memberships_roles.py → Organizations, memberships, roles
0004_non_unique_contact_email.py → Email uniqueness fix
0005_identity_workflows.py → Identity workflow tables
0006_browser_sessions_oidc.py → Session and OIDC tables
0007_identity_bootstrap_audit.py → Bootstrap and audit tables
```

---

## 5. Database Implementation Plan

### 5.1 Fix existing migrations (`0001` through `0007`)

1. Verify all migrations parse cleanly
2. Remove duplicate table creation
3. Remove duplicate ORM classes from models
4. Rename `metadata` to `meta_data`
5. Add missing foreign key constraints
6. Add indexes on frequently queried fields
7. Add check constraints on boolean/enum fields

### 5.2 New migrations needed

| Migration | Tables created |
|-----------|---------------|
| `0008_email_verification_tokens.py` | Email verification tokens |
| `0009_password_reset_tokens.py` | Password reset tokens |
| `0010_invitation_tokens.py` | Invitation tokens |

### 5.3 Indexes / constraints

- Tenant-scoped indexes on `organization_id`
- Unique constraints: email, username, invitation token
- Foreign keys with RESTRICT/CASCADE as appropriate
- Check constraints on boolean/enum fields

---

## 6. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-004 | Blueprint, domain model, auth schema | Schema migrates cleanly; auth APIs registered |
| P01-005 | Organization & tenant management | Multi-tenant isolation verified |
| P01-006 | RBAC & authorization | All endpoints protected; default deny verified |
| P01-007 | Background job infrastructure | Job queue operational; retry working |
| P01-008 | Audit logging & compliance trail | Audit events captured; immutable log verified |
| P01-009 | Security hardening | Security controls implemented and tested |
| P01-010 | Testing strategy | Test coverage meets threshold; CI gates pass |
| P01-011 | Integration contracts & API standards | API standards documented; OpenAPI generated |
| P01-012 | Foundation production readiness | All production readiness criteria met |
| P01-013 | Foundation domain models | Domain models complete and verified |
| **P01-014** | Foundation schema & migrations | All migrations parse cleanly; apply without errors |
| P01-015 to P01-018 | Integration contracts continued | All contracts defined; tests passing |
| P01-019 to P01-026 | Usage metering, quota enforcement | Usage events flowing; limits enforced |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. `metadata` renamed to `meta_data` in all models/migrations.
5. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Run `alembic upgrade head` and verify all migrations apply
2. Check all 7 migrations parse cleanly
3. Remove duplicate table definitions
4. Rename `metadata` to `meta_data`
5. Add missing indexes and foreign key constraints