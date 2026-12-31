# P02-011 — Application Shell

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-011  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Application Shell Overview

P02-011 defines the application shell for InvoiceTruth — the persistent UI frame that surrounds all page content, including navigation, headers, footers, and global UI elements.

---

## 2. Shell Anatomy

```
┌─────────────────────────────────────────────────────────────┐
│ [Logo] [Org Switcher]  [Nav]           [Notifications] [User]│  ← Top Navbar
├──────────────┬──────────────────────────────────────────────┤
│ [Sidebar]    │                                              │
│              │           [Page Content Area]                │
│ [Nav Items]  │                                              │
│              │                                              │
│              │                                              │
├──────────────┴──────────────────────────────────────────────┤
│ [Footer]                                                   │  ← Footer
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Shell Components

### 3.1 Top Navbar

| Element | Visibility | Behavior |
|---------|------------|----------|
| Logo | Always visible | Click → Home |
| Organization switcher | When multiple orgs | Dropdown selector |
| Main navigation | Always visible | Highlights active section |
| Notifications | Always visible | Bell icon with unread badge |
| User profile | Always visible | Dropdown menu |

### 3.2 Sidebar

| State | Width | Behavior |
|-------|-------|----------|
| Expanded | 260px | Full navigation visible |
| Collapsed | 80px | Icons only, tooltips on hover |
| Hidden | 0px | Mobile drawer overlay |

### 3.3 Page Content Area

| Property | Value |
|----------|-------|
| Padding | --space-6 (24px) on all sides |
| Max-width | None (full width within sidebar) |
| Background | --color-background (#FFFFFF) |
| Scroll | Vertical scroll when content exceeds viewport |

### 3.4 Footer

| Element | Content |
|---------|---------|
| Left | InvoiceTruth version, copyright |
| Center | Links: Terms, Privacy, Help |
| Right | Status indicator, environment badge (dev/staging/prod) |

---

## 4. Shell States

| State | Trigger | Behavior |
|-------|---------|----------|
| Loading | App initialization | Show loading skeleton, hide shell |
| Authenticated | Valid session | Show full shell with navigation |
| Unauthenticated | No session | Hide shell, show login page |
| Organization switched | Org change | Reload shell with new org context |
| Error | Application error | Show error boundary, retain shell |

---

## 5. Responsive Shell Behavior

| Breakpoint | Navbar | Sidebar | Content |
|------------|--------|---------|---------|
| Mobile | Full, sticky | Hidden (drawer) | Full width |
| Tablet | Full, sticky | Collapsible | Adjusted width |
| Desktop | Full, sticky | Fixed or collapsible | Adjusted width |
| Wide | Full, sticky | Fixed | Adjusted width |

---

## 6. Global UI Elements

| Element | Placement | Trigger | Behavior |
|---------|-----------|---------|----------|
| Notifications toast | Top-right | System events | Auto-dismiss after 5s |
| Confirmation dialog | Center overlay | Destructive actions | Requires confirmation |
| Loading spinner | Center page | Page transitions | Blocks interaction |
| Error banner | Top of page | API errors | Dismissible |
| Offline indicator | Top bar | Network lost | Shows retry option |

---

## 7. Database Implementation Plan

No database changes required for application shell.

---

## 8. API Implementation Plan

No API changes required for application shell.

---

## 9. Non-negotiable constraints

1. Shell must be persistent across all authenticated pages
2. Shell must respect tenant isolation (organization context)
3. Shell must be keyboard navigable
4. Shell must work on all breakpoint ranges
5. Shell must show environment badge in non-production

---

## 10. Immediate Next Steps

1. Implement application shell component
2. Add navigation state management
3. Implement global notification system
4. Create error boundary component
5. Add offline/online detection
6. Obtain design sign-off on shell