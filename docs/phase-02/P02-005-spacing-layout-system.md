# P02-005 — Spacing & Layout System

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-005  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Spacing System Overview

P02-005 defines the spacing and layout system for InvoiceTruth, including spacing scales, grid system, breakpoints, and layout primitives.

---

## 2. Spacing Scale

| Token | Value | Usage |
|-------|-------|-------|
| --space-0 | 0 | No spacing |
| --space-1 | 0.25rem (4px) | Tight spacing inside components |
| --space-2 | 0.5rem (8px) | Small component padding |
| --space-3 | 0.75rem (12px) | Component gaps |
| --space-4 | 1rem (16px) | Standard section padding |
| --space-5 | 1.25rem (20px) | Larger component padding |
| --space-6 | 1.5rem (24px) | Section gaps |
| --space-8 | 2rem (32px) | Page section padding |
| --space-10 | 2.5rem (40px) | Large section gaps |
| --space-12 | 3rem (48px) | Major page sections |
| --space-16 | 4rem (64px) | Hero sections, major divisions |

---

## 3. Grid System

| Property | Value |
|----------|-------|
| Container max-width | 1200px |
| Columns | 12 |
| Gutter | 1.5rem (24px) |
| Margins | Auto (centered) |

### 3.1 Column Span Classes

| Span | Width | Usage |
|------|-------|-------|
| col-1 | 8.33% | Small badges, tags |
| col-2 | 16.67% | Avatars, small icons |
| col-3 | 25% | Sidebar widgets |
| col-4 | 33.33% | Cards in grid |
| col-6 | 50% | Two-column layouts |
| col-8 | 66.67% | Main content areas |
| col-12 | 100% | Full-width sections |

---

## 4. Breakpoints

| Token | Value | Usage |
|-------|-------|-------|
| --breakpoint-sm | 640px | Mobile landscape |
| --breakpoint-md | 768px | Tablet portrait |
| --breakpoint-lg | 1024px | Tablet landscape |
| --breakpoint-xl | 1280px | Desktop |
| --breakpoint-2xl | 1536px | Large desktop |

### 4.1 Responsive Behavior

| Component | Mobile (<640px) | Tablet (640–1024px) | Desktop (>1024px) |
|-----------|-----------------|---------------------|-------------------|
| Navigation | Hamburger menu | Sidebar or top nav | Full sidebar |
| Cards | Single column | 2-column grid | 3–4 column grid |
| Tables | Horizontal scroll | Scroll or stacked | Full table |
| Forms | Single column | Single column | 2-column grid |
| Dashboards | Stacked widgets | 2-column grid | 3–4 column grid |

---

## 5. Layout Primitives

| Component | Description |
|-----------|-------------|
| Container | Centered, max-width constrained |
| Stack | Vertical spacing between children |
| Inline | Horizontal spacing between children |
| Grid | Responsive column-based layout |
| Flex | Flexbox-based alignment |
| Split | Two-panel split layout |
| Sidebar | Fixed-width sidebar with scrollable content |

---

## 6. Section Padding Standards

| Section Type | Padding Top | Padding Bottom | Example |
|--------------|-------------|----------------|---------|
| Hero | --space-16 | --space-12 | Landing pages |
| Page header | --space-8 | --space-6 | Dashboard pages |
| Content section | --space-6 | --space-6 | Form pages |
| Card section | --space-4 | --space-4 | Settings pages |
| Footer | --space-8 | --space-8 | All pages |

---

## 7. Database Implementation Plan

No database changes required for spacing/layout system.

---

## 8. API Implementation Plan

No API changes required for spacing/layout system.

---

## 9. Non-negotiable constraints

1. All spacing values defined as design tokens (no hardcoded pixel values)
2. Grid system uses 12-column layout consistently
3. Breakpoints defined as design tokens
4. Responsive behavior tested on all breakpoint ranges

---

## 10. Immediate Next Steps

1. Implement spacing tokens in CSS custom properties
2. Create grid system CSS classes
3. Document layout primitive usage
4. Test responsive behavior across all breakpoints
5. Obtain design sign-off on spacing/layout system