# InvoiceTruth Layout Architecture

**Prompt:** P05-002 — Application Layout Hierarchy & Page Composition Architecture  
**Phase:** 05 — Core Application Shell, Navigation & Dashboard Foundation  
**Status:** Proposed layout guidance; implementation partial and approvals unresolved  
**Date:** 2026-12-02

## 1. Layout Hierarchy

```
App (RouterProvider)
  └── ErrorBoundary
        └── AuthProvider
              └── OrganizationContextProvider
                    └── AppShell
                          ├── PublicLayout (/login)
                          │     └── Outlet (page content)
                          ├── AuthenticatedLayout (/t/:orgSlug/*)
                          │     ├── GlobalHeader
                          │     ├── SidebarRegion
                          │     │     └── SidebarNavigation
                          │     └── Main
                          │           ├── PageFrame
                          │           │     ├── Breadcrumb (when useful)
                          │           │     ├── PageHeader (H1, description)
                          │           │     └── PageActions (primary/secondary)
                          │           └── Outlet (module content)
                          └── NotFoundLayout (*)
```

## 2. Layout Types

### 2.1 PublicLayout

Used for unauthenticated routes (`/login`).

**Structure:**
- Centered card frame (max-width ~480px on desktop, full width on mobile)
- Brand only (no organization context)
- No sidebar, no header utilities
- Page title + form/content

**When to use:** Login, registration entry (when approved), public fallback.

### 2.2 AuthenticatedLayout

Used for all organization-scoped routes (`/t/:orgSlug/*`).

**Structure:**
- Full shell: GlobalHeader + SidebarRegion + Main content
- Requires active organization context
- Organization-specific navigation, search, notifications, profile

**When to use:** All authenticated workspace pages.

### 2.3 Dashboard Layout

A variant of AuthenticatedLayout for the Overview dashboard at `/t/:orgSlug/dashboard`.

**Structure:**
- AuthenticatedLayout shell
- Dashboard-specific content: KPI cards, reconciliation overview, attention queue, recent activity
- No page-specific sidebar (uses global sidebar)

### 2.4 Content Layout

Standard content page layout for module pages (Documents, Purchasing, etc.).

**Structure:**
- AuthenticatedLayout shell
- PageFrame with Breadcrumb + PageHeader + PageActions
- Content container with optional side panel

### 2.5 Full-Width Workspace Layout

For pages that need maximum width (reconciliation workspace, evidence review).

**Structure:**
- AuthenticatedLayout shell
- PageFrame without page gutter on main content
- Full-width content area

### 2.6 Detail-Page Layout

For record detail pages (document detail, invoice detail, etc.).

**Structure:**
- AuthenticatedLayout shell
- PageFrame with breadcrumb showing hierarchy (e.g., Workspace / Documents / INV-1042)
- PageHeader with record title and status
- Detail content with optional actions

### 2.7 Settings-Page Layout

For organization settings pages.

**Structure:**
- AuthenticatedLayout shell
- PageFrame with Settings-specific breadcrumb
- Settings content (organization profile, members, roles)

## 3. PageFrame Structure

Every authenticated page uses a consistent PageFrame:

```
PageFrame
├── Breadcrumb (when useful, nested routes only)
├── PageHeader
│   ├── Page title (H1)
│   ├── Page description (optional)
│   └── PageActions (primary + secondary actions)
└── Main content (Outlet or module component)
```

**Rules:**
- Single H1 per page
- Breadcrumb shown only on nested routes (not top-level)
- Page actions are primary action group, right-aligned
- Content sections use consistent spacing and borders
- Sticky header/sidebar elements must not cover focused content

## 4. Responsive Layout Rules

| Viewport | Header | Sidebar | Content gutter |
|---|---|---|---|
| Desktop >=1200px | 64px; all utilities visible | Expanded 248px sidebar | 24px |
| Tablet 768-1199px | 64px; search may be compact | Sidebar collapses to 72px or drawer | 20px |
| Narrow <768px | 56px; org/page visible | Off-canvas drawer with Menu button | 16px |

## 5. Layout Composition Conventions

- **Skip link**: First focusable element is a skip-to-main-content link.
- **Landmarks**: Semantic `<header>`, `<nav>`, `<main>`, `<footer>` with meaningful `aria-label`.
- **Page title**: Updates `<title>` and visible H1 on route change.
- **Focus management**: Route changes announce to screen readers; focus moves to page heading.
- **Breadcrumbs**: Current page uses `aria-current="page"`; intermediate items link to canonical destinations.
- **No data flash**: Organization switch clears tenant-scoped client data before rendering new context.
- **Hidden navigation is never the security boundary**: Backend reauthorizes every operation.

## 6. Layout Components to Build

| Component | File | Purpose |
|---|---|---|
| `PublicLayout` | `src/components/layout/PublicLayout.tsx` | Public/unauthenticated layout |
| `AuthenticatedLayout` | `src/components/layout/AuthenticatedLayout.tsx` | Authenticated layout wrapper |
| `PageFrame` | `src/components/layout/PageFrame.tsx` | Breadcrumb + header + content container |
| `PageHeader` | `src/components/layout/PageHeader.tsx` | H1, description, actions |
| `Breadcrumb` | `src/components/layout/Breadcrumb.tsx` | Breadcrumb trail |
| `PageActions` | `src/components/layout/PageActions.tsx` | Primary/secondary action group |

## 7. Acceptance Criteria

- [ ] Future modules can use consistent layouts without rebuilding page structure
- [ ] Public routes render without organization context
- [ ] Authenticated routes require organization context
- [ ] All layouts are responsive across breakpoints
- [ ] Skip link and landmarks are present for accessibility
- [ ] Page titles update on route change
- [ ] Production build succeeds
- [ ] Component tests pass

## 8. Related Documents

- [Application Shell Architecture](./application-shell-architecture.md)
- [Frontend Integration Audit](./frontend-integration-audit.md)
- [Shell Component Inventory](./shell-component-inventory.md)
- [Application Shell (Phase 02 design)](../design/application-shell.md)
- [Global Navigation (Phase 02 design)](../design/global-navigation.md)
