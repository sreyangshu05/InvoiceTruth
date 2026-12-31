# P02-010 — Global Navigation

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-010  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Global Navigation Overview

P02-010 defines the global navigation system for InvoiceTruth, including top navigation, sidebar navigation, breadcrumbs, and route hierarchy.

---

## 2. Navigation Structure

### 2.1 Top Navigation (Navbar)

| Element | Placement | Description |
|---------|-----------|-------------|
| Logo | Top-left | Brand mark, links to home |
| Organization switcher | Top-left (after logo) | Switch between organizations |
| Main navigation | Center | Primary product sections |
| User profile | Top-right | Account settings, logout |
| Notifications | Top-right | Notification bell, unread count |
| Help/Support | Top-right | Help center, chat |

### 2.2 Sidebar Navigation

| Section | Items | Description |
|---------|-------|-------------|
| Dashboard | Home, Overview | Main dashboard views |
| Billing | Subscriptions, Invoices, Payments | Billing management |
| Documents | Upload, Library, Templates | Document management |
| Reconciliation | Match, Review, Exceptions | Transaction reconciliation |
| Reports | Analytics, Exports | Reporting and analytics |
| Settings | Organization, Users, Billing | Configuration settings |
| Admin | Users, Roles, Audit | Administrative functions |

---

## 3. Navigation States

| State | Visual Treatment | Usage |
|-------|-----------------|-------|
| Default | Text secondary, no accent | Unselected item |
| Active | Text primary, left accent bar | Current page |
| Hover | Background hover, text primary | Mouse over |
| Disabled | Text muted, cursor not-allowed | Unavailable item |

---

## 4. Route Hierarchy

| Route | Path | Navigation Level | Required Capability |
|-------|------|------------------|-------------------|
| Home | / | Top | None |
| Dashboard | /dashboard | Top | None |
| Billing | /billing | Top | financial.read |
| Subscriptions | /billing/subscriptions | Secondary | financial.read |
| Invoices | /billing/invoices | Secondary | financial.read |
| Payments | /billing/payments | Secondary | payment.manage |
| Documents | /documents | Top | None |
| Upload | /documents/upload | Secondary | None |
| Library | /documents/library | Secondary | None |
| Reconciliation | /reconciliation | Top | None |
| Match | /reconciliation/match | Secondary | None |
| Review | /reconciliation/review | Secondary | None |
| Reports | /reports | Top | audit.read |
| Analytics | /reports/analytics | Secondary | audit.read |
| Exports | /reports/exports | Secondary | audit.read |
| Settings | /settings | Top | None |
| Organization | /settings/organization | Secondary | organization.write |
| Users | /settings/users | Secondary | membership.write |
| Billing Settings | /settings/billing | Secondary | financial.adjust |
| Admin | /admin | Top | policy.configure |
| User Management | /admin/users | Secondary | membership.write |
| Role Management | /admin/roles | Secondary | membership.write |
| Audit Log | /admin/audit | Secondary | audit.read |

---

## 5. Breadcrumbs

| Context | Breadcrumb Example |
|---------|-------------------|
| Dashboard | Home > Dashboard |
| Subscription detail | Home > Billing > Subscriptions > Starter Plan |
| Invoice detail | Home > Billing > Invoices > INV-2026-001 |
| User settings | Home > Settings > Users > john@example.com |

---

## 6. Organization Switcher

| State | Behavior |
|-------|----------|
| Single organization | Display organization name, no switcher |
| Multiple organizations | Dropdown selector, organization logo + name |
| Switching | Reload page with new organization context |

---

## 7. User Profile Menu

| Item | Action | Required Capability |
|------|--------|-------------------|
| My Profile | View/edit profile | None |
| Account Settings | Change password, email | None |
| Notifications | Manage notification preferences | None |
| Billing | View billing information | financial.read |
| Sign out | Log out of application | None |

---

## 8. Database Implementation Plan

No database changes required for global navigation.

---

## 9. API Implementation Plan

No API changes required for global navigation.

---

## 10. Non-negotiable constraints

1. All navigation items respect tenant isolation (organization-scoped)
2. All navigation items respect RBAC capabilities
3. Active state clearly indicates current page
4. Breadcrumb navigation available on all secondary pages
5. Keyboard navigable (Tab, arrow keys, Enter, Escape)

---

## 11. Immediate Next Steps

1. Implement global navigation component
2. Add route guards for capability-based access
3. Create breadcrumb component
4. Implement organization switcher
5. Add user profile menu
6. Obtain design sign-off on navigation