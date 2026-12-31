# P02-016 — Application Shell & Global Navigation

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-016  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Application Shell & Global Navigation Overview

P02-016 combines the application shell design with global navigation, defining the persistent UI frame and navigation system for InvoiceTruth.

---

## 2. Shell Structure

```
┌─────────────────────────────────────────────────────────────────┐
│ [Logo] [Org] [Nav Items]  [Search] [Notifications] [User Prof] │ ← Navbar
├─────────────────────────────────────────────────────────────────┤
│ [Sidebar Nav]          │  [Page Header] [Actions]              │
│                        │  [Page Content Area]                  │
│                        │                                       │
│                        │                                       │
├────────────────────────┴────────────────────────────────────────┤
│ [Footer: Version, Links, Status]                                │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Navbar Components

| Component | Position | Visibility | Behavior |
|-----------|----------|------------|----------|
| Logo | Left | Always | Link to home |
| Organization switcher | Left | When multiple orgs | Dropdown selector |
| Navigation items | Center | Always | Highlight active section |
| Search | Center-right | Optional | Global search |
| Notifications | Right | Always | Bell with badge |
| User profile | Right | Always | Dropdown menu |

---

## 4. Sidebar Navigation

| Section | Items | Icon | Capability |
|---------|-------|------|------------|
| Dashboard | Home, Overview | Layout | None |
| Billing | Subscriptions, Invoices, Payments | Credit-card | financial.read |
| Documents | Upload, Library | File-text | None |
| Reconciliation | Match, Review | Shuffle | None |
| Reports | Analytics, Exports | Bar-chart | audit.read |
| Settings | Organization, Users, Billing | Settings | organization.write |
| Admin | Users, Roles, Audit | Shield | policy.configure |

---

## 5. Page Header

| Element | Description | Required |
|---------|-------------|----------|
| Page title | Current page name | Yes |
| Breadcrumb | Navigation path | Yes (secondary pages) |
| Actions | Primary action buttons | Optional |
| Filters | Search and filter controls | Optional |

---

## 6. User Profile Menu

| Item | Icon | Action | Capability |
|------|------|--------|------------|
| My Profile | User | View/edit profile | None |
| Account Settings | Settings | Account preferences | None |
| Notifications | Bell | Notification preferences | None |
| Billing | Credit-card | Billing information | financial.read |
| Sign out | Log-out | Log out | None |

---

## 7. Organization Switcher

| State | Visual | Behavior |
|-------|--------|----------|
| Single org | Org name only | No switcher |
| Multiple orgs | Org name + dropdown | Switch organization |
| Loading | Spinner | Loading state |
| Error | Error message | Retry option |

---

## 8. Database Implementation Plan

No database changes required for shell and navigation.

---

## 9. API Implementation Plan

No API changes required for shell and navigation.

---

## 10. Non-negotiable constraints

1. Shell must be persistent across all authenticated pages
2. All navigation respects tenant isolation
3. All navigation respects RBAC capabilities
4. Shell keyboard navigable
5. Shell responsive across all breakpoints

---

## 11. Immediate Next Steps

1. Implement shell component
2. Implement navigation component
3. Add organization switcher
4. Add user profile menu
5. Add breadcrumb component
6. Obtain design sign-off on shell and navigation