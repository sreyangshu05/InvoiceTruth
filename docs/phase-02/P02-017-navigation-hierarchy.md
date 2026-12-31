# P02-017 — Navigation Hierarchy

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-017  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Navigation Hierarchy Overview

P02-017 defines the navigation hierarchy for InvoiceTruth, including route structure, breadcrumb patterns, and navigation depth.

---

## 2. Route Hierarchy

### Level 1: Top-Level Routes

| Route | Path | Label | Capability |
|-------|------|-------|------------|
| Home | / | Home | None |
| Dashboard | /dashboard | Dashboard | None |
| Billing | /billing | Billing | financial.read |
| Documents | /documents | Documents | None |
| Reconciliation | /reconciliation | Reconciliation | None |
| Reports | /reports | Reports | audit.read |
| Settings | /settings | Settings | None |
| Admin | /admin | Admin | policy.configure |

### Level 2: Secondary Routes

| Route | Path | Label | Parent | Capability |
|-------|------|-------|--------|------------|
| Subscriptions | /billing/subscriptions | Subscriptions | Billing | financial.read |
| Invoices | /billing/invoices | Invoices | Billing | financial.read |
| Payments | /billing/payments | Payments | Billing | payment.manage |
| Upload | /documents/upload | Upload | Documents | None |
| Library | /documents/library | Library | Documents | None |
| Templates | /documents/templates | Templates | Documents | None |
| Match | /reconciliation/match | Match | Reconciliation | None |
| Review | /reconciliation/review | Review | Reconciliation | None |
| Exceptions | /reconciliation/exceptions | Exceptions | Reconciliation | None |
| Analytics | /reports/analytics | Analytics | Reports | audit.read |
| Exports | /reports/exports | Exports | Reports | audit.read |
| Organization | /settings/organization | Organization | Settings | organization.write |
| Users | /settings/users | Users | Settings | membership.write |
| Billing Settings | /settings/billing | Billing | Settings | financial.adjust |
| User Management | /admin/users | Users | Admin | membership.write |
| Role Management | /admin/roles | Roles | Admin | membership.write |
| Audit Log | /admin/audit | Audit | Admin | audit.read |

### Level 3: Tertiary Routes

| Route | Path | Label | Parent | Capability |
|-------|------|-------|--------|------------|
| Subscription detail | /billing/subscriptions/:id | Subscription | Subscriptions | financial.read |
| Invoice detail | /billing/invoices/:id | Invoice | Invoices | financial.read |
| Payment detail | /billing/payments/:id | Payment | Payments | payment.manage |
| Document detail | /documents/library/:id | Document | Library | None |
| User detail | /settings/users/:id | User | Users | membership.write |

---

## 3. Breadcrumb Patterns

| Context | Breadcrumb | Example |
|---------|------------|---------|
| Home | Home | Home |
| Dashboard | Home > Dashboard | Home > Dashboard |
| Billing index | Home > Billing | Home > Billing |
| Subscription list | Home > Billing > Subscriptions | Home > Billing > Subscriptions |
| Subscription detail | Home > Billing > Subscriptions > Starter | Home > Billing > Subscriptions > Starter Plan |
| Invoice detail | Home > Billing > Invoices > INV-001 | Home > Billing > Invoices > INV-2026-001 |
| User detail | Home > Settings > Users > john@example.com | Home > Settings > Users > john@example.com |

---

## 4. Navigation Depth Rules

| Rule | Description |
|------|-------------|
| Maximum depth | 3 levels (Home > Section > Subsection > Item) |
| Breadcrumb always shown | On level 2 and level 3 pages |
| Back navigation | Browser back or breadcrumb click |
| Direct access | All routes accessible via direct URL |

---

## 5. Navigation State Management

| State | Trigger | Behavior |
|-------|---------|----------|
| Active | Current route | Highlight in navigation |
| Parent active | Child route active | Highlight parent section |
| Disabled | No capability | Show but unclickable |
| Hidden | No capability | Completely hidden |

---

## 6. Search Integration

| Scope | Placeholder | Results |
|-------|-------------|---------|
| Global | "Search invoices, documents, users..." | All accessible entities |
| Contextual | "Search invoices..." | Current section entities |

---

## 7. Database Implementation Plan

No database changes required for navigation hierarchy.

---

## 8. API Implementation Plan

No API changes required for navigation hierarchy.

---

## 9. Non-negotiable constraints

1. All routes respect tenant isolation
2. All routes respect RBAC capabilities
3. Maximum navigation depth of 3 levels
4. Breadcrumbs on all level 2+ pages
5. Keyboard navigable hierarchy

---

## 10. Immediate Next Steps

1. Implement route configuration
2. Create breadcrumb component
3. Add navigation state management
4. Implement global search
5. Test navigation depth and accessibility
6. Obtain design sign-off on navigation hierarchy