# P01-021 — Quota Enforcement

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-021  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Quota Enforcement Assessment

InvoiceTruth foundation layer supports quota enforcement through:

- Background job infrastructure for quota check workers
- Database foundation for tenant-scoped entitlement tables
- Audit logging for quota check audit trail

---

## 2. Quota Enforcement Requirements

| ID | Requirement |
|----|-------------|
| QE-01 | Real-time quota check before allowing operations |
| QE-02 | Row-level locking (`SELECT ... FOR UPDATE`) on quota consumption |
| QE-03 | Hard limits — reject operations exceeding quota |
| QE-04 | Soft limits — warn when approaching quota |
| QE-05 | Overage tracking for usage beyond included units |
| QE-06 | Tenant isolation on all quota queries |
| QE-07 | Quota reset at billing period boundary |
| QE-08 | Quota check audit logging |

---

## 3. Quota Types

| Quota Type | Description | Enforcement |
|------------|-------------|-------------|
| Document limit | Max documents per period | Hard reject |
| OCR page limit | Max OCR pages per period | Hard reject |
| API request limit | Max API calls per period | Rate limit |
| Storage limit | Max storage bytes per period | Hard reject |
| User seat limit | Max active users per period | Hard reject |
| Custom quota | Configurable per plan | Configurable |

---

## 4. Quota Enforcement Flow

```
1. Receive operation request with organization_id
2. Lock quota row with SELECT ... FOR UPDATE
3. Check current usage against quota limit
4. If within quota: allow operation, increment usage
5. If over hard quota: reject with 403/429
6. If approaching soft quota: allow with warning header
7. Commit transaction and release lock
8. Log quota check in audit trail
```

---

## 5. Quota Check Schema

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant organization |
| `feature` | String | Feature being checked |
| `limit` | Decimal | Quota limit |
| `consumed` | Decimal | Amount consumed |
| `reset_at` | DateTime(timezone=True) | Quota reset timestamp |
| `created_at` | DateTime(timezone=True) | Creation timestamp |
| `updated_at` | DateTime(timezone=True) | Last update timestamp |

---

## 6. Overage Handling

| Scenario | Handling |
|----------|----------|
| Within quota | Allow operation normally |
| At soft limit | Allow with warning response header |
| At hard limit | Reject with 403 Insufficient Quota |
| Overage enabled | Allow with overage charge tracking |
| Overage disabled | Reject with 403 Insufficient Quota |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for quota enforcement.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `entitlements` | Tenant entitlements and quotas |
| `entitlement_checks` | Quota check audit log |
| `quota_overages` | Overage tracking records |

### 7.3 Indexes / constraints

- Index on `(organization_id, feature)` for quota lookups
- Index on `reset_at` for identifying expired quotas
- Unique constraint on `(organization_id, feature)` for active quota
- Foreign key: `organization_id` → `organizations.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/entitlements/{org_id}/{feature}` — Check entitlement
- `GET /api/v1/entitlements/{org_id}` — List all entitlements
- `POST /api/v1/entitlements/{org_id}/{feature}/consume` — Consume quota
- `GET /api/v1/quota/overages` — Get overage records

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 | Usage metering foundation | Usage events flowing; aggregation working |
| P01-020 | Usage aggregation & forecasting | Aggregation workers running; forecasts generated |
| **P01-021** | Quota enforcement | Real-time quota checks enforced |
| P01-022 to P01-026 | Usage metering continued | Corrections; alerts; forecasting |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Backend quota enforcement with row-level locking.
5. Do not trust frontend-submitted usage values.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Implement quota check middleware for all billable operations
2. Add row-level locking on quota consumption
3. Create overage tracking records
4. Add warning headers for soft limit approach
5. Add integration tests for quota enforcement under concurrency