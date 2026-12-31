# P12-002 — Reconciliation Domain Model & Matching Entities

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-002  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Domain Model Assessment

InvoiceTruth already carries foundational domain models:

| Model | Location | Purpose |
|-------|----------|---------|
| Organization | `db/models.py` | Tenant entity |
| User | `db/models.py` | User account |
| Membership | `db/models.py` | User-org membership |
| Role | `db/models.py` | Role definitions |
| Invoice | `billing/domain/models.py` | Customer invoice |
| Payment | `billing/domain/models.py` | Payment attempt |
| Subscription | `billing/domain/models.py` | Subscription record |

**Gap:** No reconciliation-specific domain models exist. Phase 12-002 must define them.

---

## 2. Matching Entity Definitions

### 2.1 Purchase Order (PO)

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `po_number` | String(100) | Unique per organization |
| `vendor_id` | UUID | FK to vendors table |
| `vendor_name` | String(255) | Vendor name |
| `order_date` | DateTime(timezone=True) | Order date |
| `expected_delivery_date` | DateTime(timezone=True) | Expected delivery |
| `total_amount` | Numeric(19,4) | PO total |
| `currency` | String(3) | ISO 4217 |
| `status` | String(20) | draft, sent, acknowledged, cancelled |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 2.2 Supplier Invoice

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `invoice_number` | String(100) | Unique per organization |
| `vendor_id` | UUID | FK to vendors table |
| `vendor_name` | String(255) | Vendor name |
| `invoice_date` | DateTime(timezone=True) | Invoice date |
| `due_date` | DateTime(timezone=True) | Payment due date |
| `subtotal` | Numeric(19,4) | Before tax |
| `tax_amount` | Numeric(19,4) | Tax amount |
| `total_amount` | Numeric(19,4) | Invoice total |
| `currency` | String(3) | ISO 4217 |
| `status` | String(20) | draft, sent, paid, overdue, void |
| `po_reference` | String(100) | Reference to PO number |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 2.3 Delivery Challan / Proof

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `challan_number` | String(100) | Unique per organization |
| `vendor_id` | UUID | FK to vendors table |
| `delivery_date` | DateTime(timezone=True) | Delivery date |
| `po_reference` | String(100) | Reference to PO number |
| `invoice_reference` | String(100) | Reference to invoice number |
| `total_amount` | Numeric(19,4) | Delivery total |
| `currency` | String(3) | ISO 4217 |
| `status` | String(20) | pending, delivered, partial, rejected |
| `delivery_proof_url` | String(500) | Object storage URL |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 2.4 Bank Transaction

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `transaction_id` | String(255) | Bank transaction ID |
| `transaction_date` | DateTime(timezone=True) | Transaction date |
| `counterparty_name` | String(255) | Counterparty name |
| `counterparty_account` | String(100) | Counterparty account |
| `amount` | Numeric(19,4) | Transaction amount |
| `currency` | String(3) | ISO 4217 |
| `transaction_type` | String(20) | credit, debit |
| `description` | String(500) | Bank description |
| `reference` | String(255) | Bank reference |
| `status` | String(20) | pending, cleared, reversed |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 3. Vendor / Supplier Master

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `vendor_name` | String(255) | Vendor name |
| `vendor_code` | String(50) | Internal vendor code |
| `tax_id` | String(100) | GSTIN/VAT/etc. |
| `email` | String(255) | Contact email |
| `phone` | String(50) | Contact phone |
| `address` | JSONB | Address details |
| `payment_terms` | String(100) | Payment terms |
| `is_active` | Boolean | Default true |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 4. Model Relationships

| Relationship | Type | Cascade |
|--------------|------|---------|
| Organization → POs | One-to-many | Cascade delete |
| Organization → Invoices | One-to-many | Cascade delete |
| Organization → Delivery Challans | One-to-many | Cascade delete |
| Organization → Bank Transactions | One-to-many | Cascade delete |
| Organization → Vendors | One-to-many | Cascade delete |
| Vendor → POs | One-to-many | No cascade |
| Vendor → Invoices | One-to-many | No cascade |
| Vendor → Delivery Challans | One-to-many | No cascade |

---

## 5. Database Implementation Plan

### 5.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `purchase_orders` | PO records |
| `supplier_invoices` | Supplier invoice records |
| `delivery_challans` | Delivery proof records |
| `bank_transactions` | Bank transaction records |
| `vendors` | Vendor master data |

### 5.2 Indexes / Constraints

- Unique constraint on `po_number` per organization
- Unique constraint on `invoice_number` per organization
- Unique constraint on `challan_number` per organization
- Unique constraint on `transaction_id` per organization
- Index on `vendor_id` for vendor lookups
- Index on `organization_id` for tenant-scoped queries
- Index on `status` for status-based filtering
- Index on `transaction_date` for date-range queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `vendor_id` → `vendors.id`
- Check constraint on monetary fields (>= 0)
- Check constraint on currency format (^[A-Z]{3}$)

---

## 6. API Implementation Plan

### 6.1 Endpoint Groups

- `GET/POST /api/v1/reconciliation/purchase-orders` — PO CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/purchase-orders/{id}` — PO detail
- `GET/POST /api/v1/reconciliation/supplier-invoices` — Invoice CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/supplier-invoices/{id}` — Invoice detail
- `GET/POST /api/v1/reconciliation/delivery-challans` — Delivery CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/delivery-challans/{id}` — Delivery detail
- `GET/POST /api/v1/reconciliation/bank-transactions` — Bank transaction CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/bank-transactions/{id}` — Bank transaction detail
- `GET/POST /api/v1/reconciliation/vendors` — Vendor CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/vendors/{id}` — Vendor detail

### 6.2 Authorization

All endpoints require authenticated session + organization context + relevant capability (`reconciliation.read`, `reconciliation.manage`).

---

## 7. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| **P12-002** | Domain model & matching entities | Domain models defined; schema planned |
| P12-003 | 3-way matching engine | Matching logic implemented |
| P12-004 | Bank statement reconciliation | Bank matching implemented |
| P12-005 | Duplicate detection | Duplicate detection working |
| P12-006 | Confidence scoring | Confidence scores calculated |
| P12-007 | Auto-matching rules | Rules engine implemented |
| P12-008 | Manual review interface | Review UI implemented |
| P12-009 | Match override & correction | Override functionality |
| P12-010 | Reconciliation state machine | State machine tested |
| P12-011 | Reconciliation audit trail | Audit logging |
| P12-012 | Multi-entity reconciliation | Cross-org support |
| P12-013 | Cross-currency matching | Multi-currency support |
| P12-014 | Partial payment matching | Partial payments |
| P12-015 | Installment matching | Installment support |
| P12-016 | Credit note matching | Credit notes |
| P12-017 | Refund matching | Refunds |
| P12-018 | Reconciliation reporting | Reports generated |
| P12-019 | Reconciliation performance | Performance optimized |
| P12-020 | Reconciliation security | Security hardened |
| P12-021 | Reconciliation testing | Full test suite |
| P12-022 | Reconciliation-PayMatch integration | Integration verified |
| P12-023 | Reconciliation API design | APIs documented |
| P12-024 | Reconciliation database schema | Schema migrated |
| P12-025 | Reconciliation production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. All currency codes must be ISO 4217 (String(3))
3. Tenant isolation on all reconciliation tables (`organization_id` FK)
4. Reconciliation and PayMatch records must never be conflated
5. All monetary fields use `Numeric(19,4)`
6. Timestamps are `DateTime(timezone=True)`
7. `metadata` renamed to `meta_data` (SQLAlchemy reserve)

---

## 9. Immediate Next Steps

1. Review domain model definitions with stakeholders
2. Implement database migrations for new tables
3. Create ORM models for matching entities
4. Add vendor master data management
5. Implement basic CRUD APIs for all entities
6. Obtain design sign-off on domain model