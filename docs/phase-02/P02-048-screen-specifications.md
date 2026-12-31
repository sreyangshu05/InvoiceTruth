# P02-048 — Screen Specifications

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-048  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Screen Specifications Overview

P02-048 defines the detailed specifications for all screens in InvoiceTruth — layouts, components, states, and interactions.

---

## 2. Screen Inventory

| Screen | Route | Components | Role Visibility |
|--------|-------|------------|-----------------|
| Home | / | Shell, Hero, Features | All roles |
| Login | /login | Auth form, OIDC buttons | All (unauthenticated) |
| Register | /register | Auth form | All (unauthenticated) |
| Dashboard | /dashboard | Stat cards, Activity feed, Quick actions | All roles |
| Billing | /billing | Overview cards, Invoice list | Owner, Admin, Billing Manager, Auditor |
| Subscriptions | /billing/subscriptions | Subscription list, Plan comparison | Owner, Admin, Billing Manager |
| Invoices | /billing/invoices | Invoice list, Invoice detail | Owner, Admin, Member, Viewer, Billing Manager, Auditor |
| Payments | /billing/payments | Payment list, Payment methods | Owner, Admin, Billing Manager |
| Documents | /documents | Upload zone, Document list | All roles |
| Upload | /documents/upload | Drop zone, File list | All roles |
| Library | /documents/library | Document grid, Filters | All roles |
| Reconciliation | /reconciliation | Match list, Comparison view | Owner, Admin, Member, Billing Manager |
| Reports | /reports | Analytics charts, Export options | Owner, Admin, Billing Manager, Auditor |
| Settings | /settings | Settings tabs | Owner, Admin, Billing Manager |
| Organization | /settings/organization | Org settings form | Owner, Admin |
| Users | /settings/users | User list, Role assignments | Owner, Admin |
| Billing Settings | /settings/billing | Billing config, Tax settings | Owner, Admin, Billing Manager |
| Admin | /admin | Admin dashboard | Owner, Admin |
| User Management | /admin/users | User list, Invite form | Owner, Admin |
| Role Management | /admin/roles | Role list, Permission matrix | Owner, Admin |
| Audit Log | /admin/audit | Audit event list | Owner, Admin, Auditor |
| Profile | /settings/profile | Profile settings | All roles |
| Password Reset | /reset-password | Reset form | All (unauthenticated) |

---

## 3. Screen Layout Template

| Section | Position | Components |
|---------|----------|------------|
| Header | Top | Page title, Breadcrumb, Actions |
| Main | Center | Primary content |
| Sidebar | Right | Secondary actions, Related info |
| Footer | Bottom | Pagination, Summary |

---

## 4. Screen States

| State | Description | UI Treatment |
|-------|-------------|--------------|
| Loading | Data being fetched | Skeleton loaders |
| Empty | No data available | Empty state illustration + action |
| Error | Data fetch failed | Error banner + retry |
| Success | Action completed | Toast notification |
| Partial | Some data missing | Warning banner |

---

## 5. Responsive Adaptations

| Screen | Mobile | Tablet | Desktop |
|--------|--------|--------|---------|
| Dashboard | Stacked cards | 2-column grid | 4-column grid |
| Invoice list | Scrollable table | Scrollable table | Full table |
| Invoice detail | Single column | Single column | Two-column |
| Reconciliation | Stacked panels | Side-by-side | Side-by-side |
| Settings | Stacked sections | Stacked sections | Tabbed sections |

---

## 6. Screen-Level Accessibility

| Screen | Keyboard Nav | Screen Reader | Focus Management | Color Contrast |
|--------|-------------|---------------|------------------|----------------|
| All screens | Tab order logical | ARIA labels | Focus traps in modals | WCAG 2.2 AA |

---

## 7. Database Implementation Plan

No database changes required for screen specifications.

---

## 8. API Implementation Plan

No API changes required for screen specifications.

---

## 9. Non-negotiable constraints

1. All screens must be accessible (WCAG 2.2 AA)
2. All screens must be responsive across breakpoints
3. All screens must respect RBAC capabilities
4. All screens must handle loading, error, and empty states
5. All screens must respect tenant isolation

---

## 10. Immediate Next Steps

1. Implement all screens per specifications
2. Add role-based visibility to all screens
3. Implement responsive adaptations
4. Add accessibility testing for all screens
5. Obtain design sign-off on screen specifications