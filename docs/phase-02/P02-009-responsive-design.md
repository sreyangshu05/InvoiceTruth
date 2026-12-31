# P02-009 — Responsive Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-009  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Responsive Design Overview

P02-009 defines the responsive design specifications for InvoiceTruth, including breakpoints, layout adaptations, and component behavior across device sizes.

---

## 2. Breakpoint Definitions

| Token | Value | Device Category |
|-------|-------|-----------------|
| --bp-mobile | < 640px | Mobile phones |
| --bp-tablet | 640px – 1023px | Tablets |
| --bp-desktop | ≥ 1024px | Desktops and laptops |
| --bp-wide | ≥ 1280px | Large desktops |

---

## 3. Layout Adaptations by Breakpoint

### 3.1 Navigation

| Breakpoint | Behavior | Pattern |
|------------|----------|---------|
| Mobile | Hamburger menu, drawer from left | Mobile drawer |
| Tablet | Sidebar or top nav with collapsible | Collapsible sidebar |
| Desktop | Full sidebar with collapsible option | Fixed sidebar |
| Wide | Full sidebar with wider content area | Wide layout |

### 3.2 Content Grid

| Breakpoint | Columns | Usage |
|------------|---------|-------|
| Mobile | 1 column | Stacked content |
| Tablet | 2 columns | Side-by-side content |
| Desktop | 3–4 columns | Multi-column content |
| Wide | 4–6 columns | Maximum content density |

### 3.3 Tables

| Breakpoint | Behavior |
|------------|----------|
| Mobile | Horizontal scroll or stacked cards |
| Tablet | Horizontal scroll or column hiding |
| Desktop | Full table with all columns |
| Wide | Full table with additional columns |

### 3.4 Forms

| Breakpoint | Layout |
|------------|--------|
| Mobile | Single column, full-width inputs |
| Tablet | Single column, full-width inputs |
| Desktop | Up to 2-column grid for related fields |
| Wide | Up to 3-column grid for related fields |

---

## 4. Component Responsive Behavior

| Component | Mobile | Tablet | Desktop |
|-----------|--------|--------|---------|
| Cards | Full width, stacked | 2-column grid | 3–4 column grid |
| Stat cards | Full width, stacked | 2-column grid | 4-column grid |
| Tables | Scrollable or stacked | Scrollable or stacked | Full table |
| Modals | Full screen, bottom sheet | 90% width, centered | 600px, centered |
| Sidebars | Hidden, drawer overlay | Collapsible sidebar | Fixed sidebar |
| Dashboards | Stacked widgets | 2-column grid | 3–4 column grid |

---

## 5. Typography Responsive Scaling

| Element | Mobile | Tablet | Desktop |
|---------|--------|--------|---------|
| Page heading | 1.5rem (24px) | 1.75rem (28px) | 1.75rem (28px) |
| Section heading | 1.25rem (20px) | 1.375rem (22px) | 1.375rem (22px) |
| Body text | 0.9375rem (15px) | 1rem (16px) | 1rem (16px) |
| Form label | 0.8125rem (13px) | 0.875rem (14px) | 0.875rem (14px) |

---

## 6. Touch vs. Mouse Considerations

| Interaction | Mobile | Tablet | Desktop |
|-------------|--------|--------|---------|
| Primary action | Tap | Tap or click | Click |
| Secondary action | Long press | Tap or click | Hover + click |
| Navigation | Swipe gestures | Swipe or click | Click |
| Text selection | Tap to select | Tap to select | Click to select |

---

## 7. Orientation Support

| Orientation | Behavior |
|-------------|----------|
| Portrait | Standard layout, stacked content |
| Landscape | Side-by-side content where applicable |
| Auto-rotation | Layout adapts on orientation change |

---

## 8. Database Implementation Plan

No database changes required for responsive design.

---

## 9. API Implementation Plan

No API changes required for responsive design.

---

## 10. Non-negotiable constraints

1. All breakpoints defined as design tokens
2. Content reflows without loss of information at 320px minimum width
3. No horizontal scrolling at 320px–1280px range (except large tables)
4. All touch targets minimum 44×44 CSS pixels
5. All interactions work on both touch and mouse devices

---

## 11. Immediate Next Steps

1. Implement responsive breakpoints in CSS
2. Create responsive layout components
3. Test on actual devices across all breakpoints
4. Validate no content loss at 320px width
5. Obtain design sign-off on responsive design