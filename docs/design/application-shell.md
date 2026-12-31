# InvoiceTruth Application Shell

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-016 - Application Shell & Global Navigation  
**Status:** Proposed shell specification; stakeholder approval pending  
**Date:** 2026-12-01

## 1. Purpose and scope

The authenticated customer workspace uses one reusable shell across Overview, Documents, Purchasing, Deliveries, Payments, Reconciliation, Exceptions, Tasks, Reports & Audit, and authorized Settings. The shell keeps organization context, destination navigation, search and account utilities consistent without changing feature ownership or authorization.

The external auditor has a separate, restricted read-only shell. Platform staff operations use a separate application and identity boundary. Public identity/authentication screens are not tenant workspace pages. See the [Navigation Hierarchy](./navigation-hierarchy.md) and [Route Hierarchy](./route-hierarchy.md).

## 2. Desktop shell anatomy

```text
┌─────────────────────────────────────────────────────────────────────┐
│ Brand | Organization context | Global search | Quick action | Bell │
│                                             Help | Profile          │
├───────────────┬─────────────────────────────────────────────────────┤
│ Main sidebar  │ Breadcrumbs (when useful)                           │
│               │ Page title                           Page actions    │
│ Overview      │                                                     │
│ Documents     │ Module content                                      │
│ Purchasing    │                                                     │
│ Deliveries    │                                                     │
│ Payments      │                                                     │
│ Reconciliation│                                                     │
│ Exceptions    │                                                     │
│ Tasks         │                                                     │
│ Reports & Audit                                                     │
│ Settings*     │                                                     │
└───────────────┴─────────────────────────────────────────────────────┘
*Settings is shown only when at least one authorized, shipped section exists.
```

### Top navigation

- **Brand/home:** Returns to the role-appropriate Overview within the active organization; not a marketing route.
- **Organization switcher:** Shows the current organization and opens only when the user has multiple authorized memberships. Single-organization users see a non-interactive context label, not a dead switch control.
- **Global search:** Search entry point for authorized records; follows [Global Navigation](./global-navigation.md).
- **Quick action:** Opens only shipped and currently authorized actions. Label the primary action rather than relying on an icon.
- **Notifications:** Opens the persistent notification center; unread count is textually available.
- **Help:** Opens contextual, approved help without covering critical content.
- **Profile:** Own-profile/security, session actions and sign out; kept distinct from organization settings.

### Main sidebar

Use the shallow hierarchy defined in the navigation information architecture:

1. Overview
2. Documents
3. Purchasing (with Suppliers, Purchase orders and Invoices as local navigation)
4. Deliveries
5. Payments
6. Reconciliation
7. Exceptions
8. Tasks
9. Reports & Audit
10. Settings only when a permitted section exists

The current destination is identified with a visible label, selected surface/border and programmatic current-page state. Child navigation is shown within the relevant module rather than duplicating every sub-route as a global destination.

### Page frame

The shell reserves one main landmark. A page begins with a single H1 and may include a breadcrumb, short context description and one primary action group. Feature-local filters/tabs remain with the feature content. Sticky header/sidebar elements must not cover focused content, table headers, validation or in-page anchors.

## 3. Responsive shell

| Viewport | Header | Navigation | Content |
|---|---|---|---|
| Desktop >=1200px | 64px; organization, search and utilities visible | Expanded 248px sidebar by default | 24px page gutter; wide content may use remaining width |
| Tablet 768-1199px | 64px; search may reduce to icon/compact field while retaining a named entry | Sidebar may collapse to 72px or become a drawer; user preference/state is explicit | 20px gutter; modules stack when panels no longer fit |
| Narrow <768px | 56px; current organization/page remains visible | Off-canvas drawer with visible Menu control | 16px gutter; focus on current task and primary action |

Use breakpoints as content-driven starting points from [Responsive Breakpoints](./responsive-breakpoints.md). On narrow screens, keep persistent access to search, notifications and profile in the header or a clearly labeled utility surface. Do not hide critical actions in hover-only or swipe-only affordances.

## 4. Collapsible sidebar

- Expanded sidebar shows icon and text labels; collapsed mode retains the icon plus accessible name and an unambiguous tooltip on hover/focus.
- Collapse/expand is an explicit button exposing `aria-expanded` and a state label such as “Collapse navigation” / “Expand navigation.”
- The user's presentation preference may persist for that user/device; it does not change authorized destinations.
- At narrow widths the sidebar is a modal drawer, not a permanently collapsed icon rail.
- When a route is unavailable after a permission change, remove/disable the destination and resolve the current page safely; do not retain stale cached financial content.
- Selected parent destination stays clear when a child route is active.

## 5. Context and state preservation

- Keep active organization visible and retain it across internal navigation.
- Opening a record from a queue preserves a safe return destination, filters, sort and pagination state where feasible.
- Changing organization clears tenant-scoped client data, caches, selections, search results and open overlays before rendering the new context.
- Page changes update document title, one visible H1 and screen-reader focus/announcement appropriately.
- A route, menu item, notification or search result is not proof of authorization; the target and data are rechecked server-side.

## 6. Accessibility and visual behavior

- Provide a skip link to the main content, semantic header/nav/main landmarks and meaningful landmark names.
- Navigation items have visible text; icons are supplementary and follow the [Iconography System](./iconography-system.md).
- Support keyboard navigation, visible focus, logical order, 200% zoom, text resize, reduced motion and screen-reader announcements.
- Menus and drawers return focus to their trigger when dismissed. Escape closes only when it will not silently discard unsaved or consequential work.
- Maintain accessible contrast for selected/focused/disabled states; color is never the sole indicator.

## 7. Exceptions and boundaries

- **External auditor shell:** Show only the explicitly shared evidence, audit history and permitted downloads. Provide scope/expiry context and read-only labeling; no tenant switch, mutation, approvals or broad tenant discovery.
- **Platform staff application:** Separate from customer navigation and identity. Do not expose platform controls as tenant Settings.
- **Authentication/onboarding:** Use a focused public/setup frame. Do not render tenant content until session and membership are established.
- **Authorization:** Visibility improves clarity; every route, resource, action, field, search result and export is still authorized by the server.

## 8. Related specifications

- [Global Navigation](./global-navigation.md)
- [Navigation Interaction Specification](./navigation-interaction-spec.md)
- [Navigation Hierarchy](./navigation-hierarchy.md)
- [Information Architecture](./information-architecture.md)
- [Responsive Breakpoints](./responsive-breakpoints.md)
- [Route Hierarchy](./route-hierarchy.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)

