# P02-007 — Component State Matrix

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-007  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Component State Matrix Overview

P02-007 defines the complete state matrix for all InvoiceTruth components, documenting every possible state, transition, and visual treatment.

---

## 2. Button State Matrix

| State | Background | Border | Text | Cursor | Icon | Usage |
|-------|------------|--------|------|--------|------|-------|
| Default | Primary | None | White | Pointer | Normal | Standard action |
| Hover | Primary darken 10% | None | White | Pointer | Normal | Mouse over |
| Active | Primary darken 20% | None | White | Pointer | Normal | Click/press |
| Focus | Primary | Ring (accent) | White | Auto | Normal | Keyboard navigation |
| Disabled | Gray-200 | None | Gray-400 | Not-allowed | Normal | Unavailable |
| Loading | Primary | None | Transparent | Not-allowed | Spinner | Async operation |

---

## 3. Input State Matrix

| State | Border | Background | Text | Placeholder | Icon | Usage |
|-------|--------|------------|------|-------------|------|-------|
| Default | Border (#E2E8F0) | White | Text primary | Text muted | Normal | Standard input |
| Focus | Border (accent) | White | Text primary | Text muted | Normal | Active input |
| Error | Border (error) | White | Text primary | Text muted | Error icon | Validation error |
| Disabled | Border (gray-200) | Gray-50 | Gray-400 | Gray-400 | Normal | Unavailable |
| Success | Border (success) | White | Text primary | Text muted | Success icon | Valid input |

---

## 4. Card State Matrix

| State | Border | Shadow | Background | Cursor | Usage |
|-------|--------|--------|------------|--------|-------|
| Default | Border (#E2E8F0) | None | Surface | Auto | Standard card |
| Hover | Border (accent) | Shadow MD | Surface | Pointer | Interactive card |
| Active | Border (accent) | Shadow LG | Surface | Auto | Selected card |
| Disabled | Border (gray-200) | None | Gray-50 | Not-allowed | Unavailable card |

---

## 5. Badge State Matrix

| Variant | Background | Text | Border | Usage |
|---------|------------|------|--------|-------|
| Success | Success-100 | Success-700 | None | Successful states |
| Warning | Warning-100 | Warning-700 | None | Warning states |
| Error | Error-100 | Error-700 | None | Error states |
| Info | Info-100 | Info-700 | None | Informational states |
| Neutral | Gray-100 | Gray-700 | None | Neutral states |

---

## 6. Alert State Matrix

| Variant | Background | Border | Icon | Usage |
|---------|------------|--------|------|-------|
| Info | Info-50 | Info-200 | Info icon | Informational messages |
| Success | Success-50 | Success-200 | Success icon | Success confirmations |
| Warning | Warning-50 | Warning-200 | Warning icon | Warning notifications |
| Error | Error-50 | Error-200 | Error icon | Error notifications |

---

## 7. Modal State Matrix

| State | Backdrop | Content | Animation | Usage |
|-------|----------|---------|-----------|-------|
| Closed | Hidden | Hidden | None | Initial state |
| Opening | Fade in (200ms) | Slide up (200ms) | Ease-out | Modal appearing |
| Open | Visible | Visible | None | Modal active |
| Closing | Fade out (150ms) | Slide down (150ms) | Ease-in | Modal dismissing |

---

## 8. Toast State Matrix

| State | Position | Animation | Duration | Usage |
|-------|----------|-----------|----------|-------|
| Default | Top-right | Slide in (300ms) | 5000ms | Standard notification |
| Hover | Top-right | Pause timer | — | User interacting |
| Dismissing | Top-right | Slide out (200ms) | — | User dismissing |

---

## 9. Navigation State Matrix

| Component | Default | Active | Hover | Disabled |
|-----------|---------|--------|-------|----------|
| Nav link | Text secondary | Text primary | Text primary | Gray-400 |
| Sidebar item | Surface | Accent-50 | Surface hover | Gray-100 |
| Tab | Text secondary | Text primary + border | Text primary | Gray-400 |
| Breadcrumb | Text muted | Text primary | Text muted | Gray-400 |

---

## 10. Animation & Transition Specifications

| Property | Duration | Easing | Usage |
|----------|----------|--------|-------|
| Fast | 150ms | ease-out | Tooltips, dropdowns |
| Normal | 200ms | ease-out | Modals, drawers |
| Slow | 300ms | ease-out | Toasts, page transitions |
| Very slow | 500ms | ease-in-out | Page loads, major transitions |

---

## 11. Database Implementation Plan

No database changes required for component state matrix.

---

## 12. API Implementation Plan

No API changes required for component state matrix.

---

## 13. Non-negotiable constraints

1. All component states documented with visual specifications
2. All interactive states support keyboard navigation
3. All loading states provide user feedback
4. All error states include recovery guidance
5. All disabled states are visually distinct from active states

---

## 14. Immediate Next Steps

1. Implement state variants in component library
2. Add state testing to component test suite
3. Create state matrix documentation for designers
4. Implement animation tokens in CSS
5. Obtain design sign-off on state matrix