# P12-012 — Multi-Entity Reconciliation

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-012  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Multi-Entity Assessment

InvoiceTruth foundation layer supports:

- Multi-tenant architecture (organization_id on all tables)
- Organization model with memberships and roles
- Reconciliation matching engine (from P12-003)
- Tenant isolation on all data queries

**Gap:** No multi-entity reconciliation exists. Phase 12-012 must define reconciliation across multiple organizations/entities within a single tenant.

---

## 2. Multi-Entity Reconciliation Overview

Multi-entity reconciliation allows a single organization (e.g., a parent company with subsidiaries) to reconcile transactions across multiple legal entities while maintaining tenant isolation.

---

## 3. Entity Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `entity_name` | String(255) | Entity legal name |
| `entity_code` | String(50) | Internal entity code |
| `tax_id` | String(100) | GSTIN/VAT/etc. |
| `currency` | String(3) | Default currency |
| `is_active` | Boolean | Default true |
| `parent_entity_id` | UUID | Self-referential FK (for hierarchy) |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 4. Entity Hierarchy

```
Parent Organization (Org A)
├── Entity 1 (Subsidiary North)
│   ├── POs, Invoices, Deliveries for North
│   └── Bank transactions for North
├── Entity 2 (Subsidiary South)
│   ├── POs, Invoices, Deliveries for South
│   └── Bank transactions for South
└── Entity 3 (Subsidiary East)
    ├── POs, Invoices, Deliveries for East
    └── Bank transactions for East
```

---

## 5. Cross-Entity Matching

| Match Type | Description | Example |
|------------|-------------|---------|
| Intra-entity | Match within same entity | PO → Invoice → Delivery for Entity 1 |
| Inter-entity | Match across entities | PO from Entity 1 → Invoice from Entity 2 |
| Consolidated | Match across all entities | Bank transaction → Multiple invoices |

---

## 6. Entity Isolation

| Aspect | Rule |
|--------|------|
| Data access | Users can only access entities they are members of |
| Match visibility | Matches visible only within user's accessible entities |
| Cross-entity match | Requires access to both entities |
| Reporting | Consolidated reports require access to all entities |
| Audit | All cross-entity actions audited with entity context |

---

## 7. Entity Membership

| Role | Description | Capabilities |
|------|-------------|-------------|
| Entity Admin | Full control over entity | All reconciliation actions |
| Entity Member | Day-to-day operations | Create, view matches |
| Entity Viewer | Read-only access | View matches, reports |
| Cross-Entity Admin | Manage multiple entities | Cross-entity matching, consolidated reports |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_entities` | Entity definitions |
| `reconciliation_entity_memberships` | User-entity memberships |
| `reconciliation_entity_hierarchy` | Parent-child entity relationships |

### 8.2 Entity Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `entity_name` | String(255) | Not nullable |
| `entity_code` | String(50) | Unique per organization |
| `tax_id` | String(100) | Tax identification |
| `currency` | String(3) | ISO 4217, default INR |
| `parent_entity_id` | UUID | Self-referential FK |
| `is_active` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 8.3 Indexes / Constraints

- Index on `(organization_id, is_active)` for entity queries
- Index on `entity_code` for code lookups
- Index on `parent_entity_id` for hierarchy queries
- Unique constraint on `(organization_id, entity_code)`
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `parent_entity_id` → `reconciliation_entities.id`
- Check constraint on currency format (^[A-Z]{3}$)

---

## 9. API Implementation Plan

### 9.1 Endpoint Groups

- `GET/POST /api/v1/reconciliation/entities` — Entity CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/entities/{id}` — Entity detail
- `GET/POST /api/v1/reconciliation/entities/{id}/memberships` — Membership management
- `GET/POST /api/v1/reconciliation/entities/hierarchy` — Entity hierarchy
- `GET /api/v1/reconciliation/entities/{id}/matches` — Matches for entity
- `POST /api/v1/reconciliation/entities/cross-entity-match` — Cross-entity matching
- `GET /api/v1/reconciliation/entities/consolidated-report` — Consolidated report

### 9.2 Authorization

All endpoints require authenticated session + organization context + relevant capability (`reconciliation.read`, `reconciliation.manage`, `entity.manage`).

---

## 10. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| P12-003 | 3-way matching | Matching logic implemented |
| P12-004 | Bank reconciliation | Bank matching implemented |
| P12-005 | Duplicate detection | Duplicate detection working |
| P12-006 | Confidence scoring | Confidence scores calculated |
| P12-007 | Auto-matching rules | Rules engine implemented |
| P12-008 | Manual review | Review UI implemented |
| P12-009 | Match override | Override functionality |
| P12-010 | State machine | State machine tested |
| P12-011 | Audit trail | Audit logging |
| **P12-012** | Multi-entity reconciliation | Entity model implemented; cross-entity matching |
| P12-013 | Cross-currency | Multi-currency support |
| P12-014 | Partial payments | Partial payments |
| P12-015 | Installments | Installment support |
| P12-016 | Credit notes | Credit notes |
| P12-017 | Refunds | Refunds |
| P12-018 | Reporting | Reports generated |
| P12-019 | Performance | Performance optimized |
| P12-020 | Security | Security hardened |
| P12-021 | Testing | Full test suite |
| P12-022 | PayMatch integration | Integration verified |
| P12-023 | API design | APIs documented |
| P12-024 | Database schema | Schema migrated |
| P12-025 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. All currency codes must be ISO 4217 (String(3))
3. Entity isolation must be enforced server-side
4. Cross-entity matching requires access to both entities
5. Reconciliation and PayMatch records must never be conflated
6. All multi-entity actions must be auditable
7. Tenant isolation on all entity queries

---

## 9. Immediate Next Steps

1. Review multi-entity model with stakeholders
2. Implement entity CRUD APIs
3. Add entity membership management
4. Implement cross-entity matching logic
5. Add consolidated reporting
6. Create entity hierarchy visualization
7. Obtain sign-off on multi-entity design