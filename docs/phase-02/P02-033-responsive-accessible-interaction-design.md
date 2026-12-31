# P02-033 — Responsive, Accessible & Interaction Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-033  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Responsive, Accessible & Interaction Design Overview

P02-033 defines the responsive, accessibility, and interaction design specifications for InvoiceTruth — ensuring the product works across all devices, meets WCAG 2.2 AA standards, and provides smooth user interactions.

---

## 2. Responsive Breakpoints

| Token | Value | Device Category |
|-------|-------|-----------------|
| --bp-mobile | < 640px | Mobile phones |
| --bp-tablet | 640px – 1023px | Tablets |
| --bp-desktop | ≥ 1024px | Desktops and laptops |
| --bp-wide | ≥ 1280px | Large desktops |

---

## 3. Responsive Layout Rules

| Component | Mobile | Tablet | Desktop |
|-----------|--------|--------|---------|
| Navigation | Hamburger drawer | Collapsible sidebar | Fixed sidebar |
| Cards | Single column | 2-column grid | 3–4 column grid |
| Tables | Horizontal scroll | Scroll or stacked | Full table |
| Forms | Single column | Single column | 2-column grid |
| Modals | Full screen | 90% width | Fixed width |
| Dashboards | Stacked widgets | 2-column grid | 3–4 column grid |

---

## 4. Accessibility (WCAG 2.2 AA)

### 4.1 Contrast Requirements

| Element Pair | Minimum Ratio | Example |
|--------------|---------------|---------|
| Normal text on background | 4.5:1 | #0F172A on #FFFFFF |
| Large text on background | 3:1 | #1E293B on #FFFFFF |
| UI components | 3:1 | #E2E8F0 border on #FFFFFF |

### 4.2 Keyboard Navigation

| Element | Key | Action |
|---------|-----|--------|
| All interactive | Tab | Move focus forward |
| All interactive | Shift+Tab | Move focus backward |
| Buttons, links | Enter, Space | Activate |
| Dropdowns | Arrow keys | Navigate options |
| Modals | Escape | Close |
| All elements | Tab | Visible focus indicator |

### 4.3 Touch Targets

| Element | Minimum Size | Spacing |
|---------|-------------|---------|
| Touch target | 44×44 CSS px | 8px between targets |
| Icon button | 44×44 CSS px | 8px between targets |
| Text link | 24px height | 8px between targets |

---

## 5. Interaction Design

### 5.1 Micro-interactions

| Interaction | Duration | Easing | Trigger |
|-------------|----------|--------|---------|
| Button press | 150ms | ease-out | Click/tap |
| Dropdown open | 200ms | ease-out | Click/tap |
| Modal open | 300ms | ease-out | Click/tap |
| Toast appear | 300ms | ease-out | System event |
| Page transition | 500ms | ease-in-out | Route change |

### 5.2 Feedback Patterns

| Scenario | Feedback Type | Example |
|----------|---------------|---------|
| Form success | Toast + checkmark | "Invoice saved successfully" |
| Form error | Inline error + focus | "Please fix the errors above" |
| Loading | Spinner + skeleton | "Processing payment..." |
| Empty state | Illustration + action | "No invoices found. Create your first invoice." |
| Confirmation | Modal + primary action | "Are you sure you want to delete this?" |

### 5.3 Loading States

| State | Visual | Usage |
|-------|--------|-------|
| Skeleton | Gray shimmer | Page content loading |
| Spinner | Animated spinner | Action processing |
| Button loader | Spinner inside button | Form submission |
| Progress bar | Filled bar | Multi-step process |
| Empty state | Illustration + text | No data available |

---

## 6. Error States

| Type | Visual | Message Tone |
|------|--------|--------------|
| Validation error | Red border, error icon | Instructional, helpful |
| Network error | Error banner, retry button | Informative |
| Permission error | Error banner, support info | Neutral |
| Not found | Empty state, search option | Helpful |
| Server error | Error banner, contact support | Apologetic |

---

## 7. Empty States

| Scenario | Illustration | Primary Action |
|----------|-------------|----------------|
| No invoices | Empty document icon | "Create invoice" |
| No documents | Empty folder icon | "Upload document" |
| No payments | Empty wallet icon | "Record payment" |
| No matches | Empty handshake icon | "Upload documents" |
| No results | Empty search icon | "Try different filters" |

---

## 8. Database Implementation Plan

No database changes required for interaction design.

---

## 9. API Implementation Plan

No API changes required for interaction design.

---

## 10. Non-negotiable constraints

1. WCAG 2.2 AA conformance (PRD cites WCAG 2.1 AA — change approval required)
2. All interactive elements keyboard accessible
3. All touch targets minimum 44×44 CSS pixels
4. All loading states provide user feedback
5. All error states include recovery guidance
6. All empty states include actionable next steps

---

## 11. Immediate Next Steps

1. Implement responsive breakpoints
2. Add keyboard navigation to all components
3. Create loading state components
4. Implement error state patterns
5. Add empty state components
6. Test on actual devices
7. Obtain design sign-off on interaction design