# InvoiceTruth Navigation Interaction Specification

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-016 - Application Shell & Global Navigation  
**Status:** Proposed interaction specification  
**Date:** 2026-12-01

## 1. Shared navigation state

The shell tracks current user/session, active organization, current route, active primary destination, sidebar mode, open overlay, search query/scope and notification presentation state. Business data and authorization remain server-owned.

| State | Behavior |
|---|---|
| Session resolving | Show neutral shell/loading; render no cached tenant content until session and membership resolve |
| Active organization | Show current name; every workspace link keeps tenant context |
| Current destination | Mark the canonical primary parent and current page; do not mark multiple unrelated destinations selected |
| Sidebar expanded/collapsed | Explicit, keyboard operable preference; not permission state |
| Overlay/menu open | One primary global overlay at a time; opening another safely dismisses/closes the prior one |
| Permission changed | Refresh capability state, clear now-protected cached data, re-resolve route and open overlays |
| Route loading/error | Keep orientation and show a non-sensitive loading/error state; do not flash previous route data |

## 2. Sidebar interactions

- **Expand/collapse:** Button announces action and exposes expanded state. Focus remains on the control after toggling; labels are visible in expanded mode. Collapsed icons have accessible names and hover/focus help.
- **Navigation activation:** Enter/Space activates a link/button using native semantics. The selected destination updates after route resolution; do not show a false active state for a failed route.
- **Parent/child navigation:** Parent menu opens/closes with accessible expanded state; children are links to canonical pages. Current child and parent remain visible as active context.
- **Keyboard:** Tab reaches nav links in logical order; arrow-key roving is optional only if the sidebar implements a recognized navigation pattern consistently. Escape closes a mobile drawer.
- **Focus transition:** After route change, update page title and move focus to the main heading or main landmark once. Avoid duplicate announcements.
- **Unauthorized route:** Hide unavailable destinations where useful; direct access resolves to a safe forbidden/not-found page. Never rely on menu visibility to deny access.

## 3. Organization switcher

1. Render as static organization context if only one active membership exists.
2. With multiple memberships, button opens a labeled list/dialog showing only authorized organizations and safe display names.
3. Keyboard opens, navigates, selects, and dismisses predictably; selection is exposed in the list.
4. On selection, show a pending state and resolve the new membership before replacing the current workspace.
5. Clear previous tenant's query cache, selections, local document previews, search suggestions, notifications and open overlays before rendering the new tenant.
6. If membership is revoked or switch fails, retain no stale protected data; provide a safe retry/return destination.
7. Organization selection changes context only. It never grants access, merges organizations or changes permissions.

## 4. Top-navigation menus

### Search

- Focus opens the search entry and identifies the allowed scope.
- Debounce suggestions; pressing Enter submits; Escape closes suggestions without discarding the typed query.
- Arrow keys move through suggestions; selection opens the canonical result only after access recheck.
- No results, loading, errors and permission-filtered results have distinct text.
- Clear action resets query and results. Do not put sensitive terms in analytics or logs.

### Quick actions

- Open from a labeled trigger. List only actions both shipped and authorized for the current context.
- Before starting, confirm active organization and any object/amount/context required by the action.
- Choosing an action creates intent or navigates to its form; it is not success.
- If an asynchronous operation starts, show durable status and safe retry semantics in its canonical page/notification.

### Notifications

- Button exposes unread count in accessible name when meaningful. Opening marks the list viewed only if policy says so; item-level read status is separate from business state.
- Items are grouped by actionable category and sorted by defined event time. No sensitive details appear in preview beyond the user's permission.
- Activation rechecks target permission; stale/revoked items resolve safely and can be marked handled without revealing protected existence.
- Do not make a transient toast the only notice of consequential work or operation outcome.

### Help and profile menus

- Help opens current-module guidance in a lightweight panel or route; it does not interrupt a consequential flow.
- Profile menu contains own profile/security, session actions and sign out; organization settings remain separate.
- Escape/outside click closes menus when safe and restores focus to trigger.
- Sign out clears session-derived client data, search state, previews and private cache.

## 5. Breadcrumb and return behavior

- Breadcrumb links are keyboard-operable, with current item marked as current text.
- The first breadcrumb returns to the workspace overview only where this matches the actual hierarchy; otherwise use the correct canonical parent.
- Record detail includes an explicit “Back to [queue]” action that restores safe filter/sort/page context.
- Browser Back remains functional. If the underlying queue state has expired or authorization changed, rebuild the queue safely and explain the result.
- Mobile uses a concise parent/back link and page title rather than a wrapping breadcrumb chain.

## 6. Mobile navigation and overlays

- A named Menu button opens a modal navigation drawer; expose `aria-expanded` and dialog/nav labeling.
- On open, focus moves into the drawer; Tab remains inside while modal; Escape or explicit close dismisses; focus returns to the trigger.
- Drawer shows active organization and current page, visible destination labels, and authorized links. Avoid icon-only destinations.
- Search, notifications and profile remain reachable from the header or a clearly labeled utility panel.
- Opening one drawer/menu dismisses another; tap-outside only closes when it cannot discard unsaved data.
- After destination selection, close drawer, navigate, and focus the destination heading.
- Respect safe-area insets, 200% zoom and screen-reader order; no critical destination/action is swipe-only.

## 7. Permission and failure transitions

- **No membership:** route to onboarding/workspace selection only if the session has the corresponding capability; otherwise show a safe access/help state.
- **Permission revoked:** clear sensitive view state before showing the safe route outcome.
- **Invalid/deleted target:** do not confirm a resource's existence to an unauthorized user; provide a safe return path.
- **Network failure:** preserve non-sensitive navigation intent, display an error, and provide retry; never turn failure into a blank/empty result.
- **Session expiry:** stop protected queries/actions, clear protected client state and route through reauthentication; return only to a validated safe path.
- **Stale async action:** show “Checking status” and query durable operation state before offering retry.

## 8. Testable acceptance checklist

- Every tenant module uses the same header, navigation, active-organization context, page-title/focus transition and utility entry points.
- Sidebar expanded/collapsed and mobile drawer work with keyboard, screen reader and touch.
- A single-membership user does not receive a dead organization-switch control.
- Permission changes remove protected data and never rely on hidden menu links for enforcement.
- Search, notification and quick-action destinations are permission-checked on activation.
- Current queue filters/return path are preserved safely across detail navigation.
- No sensitive data is exposed in URLs, menu previews, analytics, tooltips or cached data across tenant switches.
- Auditor and platform-staff routes remain outside the general customer navigation shell.

## 9. Related specifications

- [Application Shell](./application-shell.md)
- [Global Navigation](./global-navigation.md)
- [Navigation Hierarchy](./navigation-hierarchy.md)
- [Route Hierarchy](./route-hierarchy.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Usability Strategy](./usability-strategy.md)

