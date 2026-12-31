# P02-014 — Dashboard Widget Specifications

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-014  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Dashboard Widget Overview

P02-014 defines the specifications for all dashboard widgets used in InvoiceTruth, including stat cards, charts, lists, and action widgets.

---

## 2. Widget Types

| Widget Type | Description | Data Source | Refresh |
|-------------|-------------|-------------|---------|
| Stat Card | Single metric with trend | Billing service | Real-time |
| Chart Widget | Line, bar, pie chart | Analytics service | Real-time |
| List Widget | List of recent items | Activity service | Real-time |
| Action Widget | Quick action buttons | N/A | Static |
| Alert Widget | Important notifications | Notification service | Real-time |
| Progress Widget | Progress toward goal | Usage service | Real-time |

---

## 3. Stat Card Specification

| Property | Value | Description |
|----------|-------|-------------|
| Width | 1 column (mobile), 1/4 grid (desktop) | Responsive |
| Height | 120px | Fixed |
| Title | Text muted, text-s | Metric label |
| Value | Text 2xl, font-semibold | Primary metric |
| Trend | Text xs, semantic color | Percentage change |
| Trend icon | Up/down arrow | Direction indicator |
| Action | Optional link button | View details |
| Sparkline | Optional mini chart | Historical trend |

---

## 4. Chart Widget Specification

| Property | Value | Description |
|----------|-------|-------------|
| Width | 2 columns (mobile), 1/2 grid (desktop) | Responsive |
| Height | 300px | Fixed |
| Chart types | Line, bar, pie, donut | Configurable |
| X-axis | Time series | Dates or categories |
| Y-axis | Numeric | Values or counts |
| Legend | Below chart | Series identification |
| Tooltip | On hover | Value details |
| Export | PNG, CSV | Download data |

---

## 5. List Widget Specification

| Property | Value | Description |
|----------|-------|-------------|
| Width | 1 column (mobile), 1/2 grid (desktop) | Responsive |
| Height | Auto | Content-dependent |
| Item height | 56px | Fixed per item |
| Avatar | Optional 32px circle | User or entity icon |
| Title | Text m, font-medium | Primary text |
| Subtitle | Text s, text secondary | Secondary text |
| Timestamp | Text xs, text muted | Time information |
| Action | Optional icon button | Quick action |

---

## 6. Action Widget Specification

| Property | Value | Description |
|----------|-------|-------------|
| Width | 1 column (mobile), 1/4 grid (desktop) | Responsive |
| Height | Auto | Content-dependent |
| Button count | 3–5 per widget | Configurable |
| Button size | Medium | Consistent sizing |
| Button variant | Primary, secondary, ghost | Configurable |
| Icons | Optional leading icon | Visual cue |

---

## 7. Alert Widget Specification

| Property | Value | Description |
|----------|-------|-------------|
| Width | 1 column (mobile), 1/4 grid (desktop) | Responsive |
| Height | Auto | Content-dependent |
| Severity | Info, warning, error, success | Color-coded |
| Icon | Severity-specific icon | Visual indicator |
| Title | Text s, font-medium | Alert headline |
| Message | Text xs, text secondary | Alert details |
| Dismissible | Optional X button | User can dismiss |
| Auto-dismiss | Configurable timeout | Automatic removal |

---

## 8. Progress Widget Specification

| Property | Value | Description |
|----------|-------|-------------|
| Width | 1 column (mobile), 1/4 grid (desktop) | Responsive |
| Height | 120px | Fixed |
| Progress bar | Height 8px, rounded | Visual progress |
| Label | Text s, font-medium | Progress label |
| Percentage | Text xs, text muted | Current percentage |
| Target | Text xs, text muted | Target value |
| Status | On track, at risk, off track | Status indicator |

---

## 9. Widget Configuration

| Setting | Type | Description |
|---------|------|-------------|
| Title | String | Widget title |
| Data source | String | API endpoint or service |
| Refresh interval | Integer | Seconds between refreshes |
| Visible roles | Array | Roles that can see widget |
| Customizable | Boolean | User can configure |
| Movable | Boolean | User can reposition |

---

## 10. Database Implementation Plan

No database changes required for widget specifications.

---

## 11. API Implementation Plan

No API changes required for widget specifications.

---

## 12. Non-negotiable constraints

1. All widgets respect tenant isolation (organization-scoped data)
2. All widgets respect RBAC capabilities
3. All widgets handle loading, error, and empty states
4. All widgets responsive across breakpoints
5. All widgets accessible (WCAG 2.2 AA)

---

## 13. Immediate Next Steps

1. Implement widget component library
2. Create widget configuration system
3. Add widget data fetching hooks
4. Implement widget customization UI
5. Add widget accessibility testing
6. Obtain design sign-off on widget specifications