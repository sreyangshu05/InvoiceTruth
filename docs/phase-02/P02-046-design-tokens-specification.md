# P02-046 — Design Tokens Specification

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-046  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Design Tokens Specification Overview

P02-046 defines the complete design token specification for InvoiceTruth — all CSS custom properties, their values, and usage guidelines.

---

## 2. Color Tokens

### 2.1 Base Colors

| Token | Value | Usage |
|-------|-------|-------|
| --color-slate-50 | #f8fafc | Light backgrounds |
| --color-slate-100 | #f1f5f9 | Card surfaces |
| --color-slate-200 | #e2e8f0 | Borders, dividers |
| --color-slate-300 | #cbd5e1 | Disabled states |
| --color-slate-400 | #94a3b8 | Placeholder text |
| --color-slate-500 | #64748b | Secondary text |
| --color-slate-600 | #475569 | Body text |
| --color-slate-700 | #334155 | Section headings |
| --color-slate-800 | #1e293b | Page headings |
| --color-slate-900 | #0f172a | Primary brand color |

### 2.2 Semantic Colors

| Token | Value | Usage |
|-------|-------|-------|
| --color-success | #10b981 | Success states |
| --color-warning | #f59e0b | Warning states |
| --color-error | #ef4444 | Error states |
| --color-info | #3b82f6 | Informational states |

### 2.3 Component Color Aliases

| Token | Value | Usage |
|-------|-------|-------|
| --color-background | #ffffff | Page background |
| --color-surface | #f8fafc | Card surfaces |
| --color-border | #e2e8f0 | Input borders |
| --color-text-primary | #0f172a | Primary text |
| --color-text-secondary | #475569 | Secondary text |
| --color-text-muted | #94a3b8 | Muted text |
| --color-primary | #0f172a | Primary actions |
| --color-secondary | #64748b | Secondary actions |

---

## 3. Typography Tokens

### 3.1 Font Families

| Token | Value | Usage |
|-------|-------|-------|
| --font-sans | 'Inter', system-ui, sans-serif | UI text |
| --font-mono | 'JetBrains Mono', monospace | Code, numbers |

### 3.2 Font Sizes

| Token | Value | Usage |
|-------|-------|-------|
| --text-xs | 0.75rem | Captions, labels |
| --text-s | 0.875rem | Body text |
| --text-m | 1rem | Default body |
| --text-l | 1.125rem | Lead paragraphs |
| --text-xl | 1.25rem | Section headings |
| --text-2xl | 1.5rem | Page headings |
| --text-3xl | 1.875rem | Hero headings |
| --text-4xl | 2.25rem | Marketing headlines |

### 3.3 Line Heights

| Token | Value | Usage |
|-------|-------|-------|
| --leading-tight | 1.25 | Headings |
| --leading-normal | 1.5 | Body text |
| --leading-relaxed | 1.75 | Long-form content |

### 3.4 Font Weights

| Token | Value | Usage |
|-------|-------|-------|
| --font-normal | 400 | Body text |
| --font-medium | 500 | Labels, navigation |
| --font-semibold | 600 | Headings, buttons |
| --font-bold | 700 | Page headings |

---

## 4. Spacing Tokens

| Token | Value | Usage |
|-------|-------|-------|
| --space-0 | 0 | No spacing |
| --space-1 | 0.25rem | Tight component spacing |
| --space-2 | 0.5rem | Small padding |
| --space-3 | 0.75rem | Component gaps |
| --space-4 | 1rem | Standard padding |
| --space-5 | 1.25rem | Larger padding |
| --space-6 | 1.5rem | Section gaps |
| --space-8 | 2rem | Page section padding |
| --space-10 | 2.5rem | Large gaps |
| --space-12 | 3rem | Major sections |
| --space-16 | 4rem | Hero sections |

---

## 5. Border Tokens

| Token | Value | Usage |
|-------|-------|-------|
| --border-width | 1px | Standard borders |
| --border-radius-none | 0 | Square corners |
| --border-radius-sm | 0.25rem | Small elements |
| --border-radius-md | 0.375rem | Buttons, inputs |
| --border-radius-lg | 0.5rem | Cards |
| --border-radius-xl | 0.75rem | Large cards |
| --border-radius-full | 9999px | Pills, avatars |

---

## 6. Shadow Tokens

| Token | Value | Usage |
|-------|-------|-------|
| --shadow-none | none | No shadow |
| --shadow-sm | 0 1px 2px 0 rgb(0 0 0 / 0.05) | Subtle elevation |
| --shadow-md | 0 4px 6px -1px rgb(0 0 0 / 0.1) | Card elevation |
| --shadow-lg | 0 10px 15px -3px rgb(0 0 0 / 0.1) | Modal elevation |
| --shadow-xl | 0 20px 25px -5px rgb(0 0 0 / 0.1) | Deep elevation |

---

## 7. Transition Tokens

| Token | Value | Usage |
|-------|-------|-------|
| --transition-fast | 150ms ease-out | Tooltips, dropdowns |
| --transition-normal | 200ms ease-out | Modals, drawers |
| --transition-slow | 300ms ease-out | Toasts, page transitions |
| --transition-slower | 500ms ease-in-out | Page loads |

---

## 8. Z-Index Tokens

| Token | Value | Usage |
|-------|-------|-------|
| --z-dropdown | 1000 | Dropdown menus |
| --z-sticky | 1100 | Sticky elements |
| --z-fixed | 1200 | Fixed elements |
| --z-modal-backdrop | 1300 | Modal backdrop |
| --z-modal | 1400 | Modal content |
| --z-popover | 1500 | Popovers |
| --z-tooltip | 1600 | Tooltips |
| --z-toast | 1700 | Toast notifications |

---

## 9. Breakpoint Tokens

| Token | Value | Usage |
|-------|-------|-------|
| --bp-mobile | 640px | Mobile landscape |
| --bp-tablet | 768px | Tablet portrait |
| --bp-lg | 1024px | Tablet landscape |
| --bp-xl | 1280px | Desktop |
| --bp-2xl | 1536px | Large desktop |

---

## 10. Database Implementation Plan

No database changes required for design tokens specification.

---

## 11. API Implementation Plan

No API changes required for design tokens specification.

---

## 12. Non-negotiable constraints

1. All tokens defined as CSS custom properties
2. No hardcoded values in components
3. Tokens follow consistent naming convention
4. Dark mode variants prepared for all color tokens
5. All tokens documented with usage examples

---

## 13. Immediate Next Steps

1. Implement tokens in `styles/tokens.css`
2. Create token documentation
3. Add token testing to CI/CD
4. Implement dark mode variants
5. Obtain design sign-off on token specification