# P02-034 — Design Tokens Implementation

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-032 — IntegrationHub, Administration & Settings Design  
**Prompt:** P02-033 — Responsive, Accessible & Interaction Design  
**Prompt:** P02-034  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Design Tokens Implementation Overview

P02-034 defines the implementation of design tokens for InvoiceTruth — CSS custom properties, JavaScript tokens, and token consumption patterns across the frontend.

---

## 2. Token Categories

| Category | Prefix | Examples |
|----------|--------|----------|
| Color | --color- | --color-primary, --color-success |
| Typography | --font-, --text-, --leading- | --font-sans, --text-m, --leading-normal |
| Spacing | --space- | --space-4, --space-8 |
| Border | --border- | --border-radius-md, --border-width |
| Shadow | --shadow- | --shadow-md, --shadow-lg |
| Breakpoint | --bp- | --bp-mobile, --bp-desktop |
| Transition | --transition- | --transition-fast, --transition-normal |
| Z-index | --z- | --z-dropdown, --z-modal |

---

## 3. Color Token Implementation

```css
:root {
  /* Base colors */
  --color-slate-50: #f8fafc;
  --color-slate-100: #f1f5f9;
  --color-slate-200: #e2e8f0;
  --color-slate-300: #cbd5e1;
  --color-slate-400: #94a3b8;
  --color-slate-500: #64748b;
  --color-slate-600: #475569;
  --color-slate-700: #334155;
  --color-slate-800: #1e293b;
  --color-slate-900: #0f172a;
  
  /* Semantic colors */
  --color-success: #10b981;
  --color-warning: #f59e0b;
  --color-error: #ef4444;
  --color-info: #3b82f6;
  
  /* Accent */
  --color-accent: #06b6d4;
  
  /* Component colors (semantic aliases) */
  --color-background: #ffffff;
  --color-surface: #f8fafc;
  --color-border: #e2e8f0;
  --color-text-primary: #0f172a;
  --color-text-secondary: #475569;
  --color-text-muted: #94a3b8;
  --color-primary: #0f172a;
  --color-secondary: #64748b;
}
```

---

## 4. Typography Token Implementation

```css
:root {
  /* Font families */
  --font-sans: 'Inter', system-ui, -apple-system, sans-serif;
  --font-mono: 'JetBrains Mono', monospace;
  
  /* Font sizes */
  --text-xs: 0.75rem;
  --text-s: 0.875rem;
  --text-m: 1rem;
  --text-l: 1.125rem;
  --text-xl: 1.25rem;
  --text-2xl: 1.5rem;
  --text-3xl: 1.875rem;
  --text-4xl: 2.25rem;
  
  /* Line heights */
  --leading-tight: 1.25;
  --leading-normal: 1.5;
  --leading-relaxed: 1.75;
  
  /* Font weights */
  --font-normal: 400;
  --font-medium: 500;
  --font-semibold: 600;
  --font-bold: 700;
}
```

---

## 5. Spacing Token Implementation

```css
:root {
  --space-0: 0;
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-5: 1.25rem;
  --space-6: 1.5rem;
  --space-8: 2rem;
  --space-10: 2.5rem;
  --space-12: 3rem;
  --space-16: 4rem;
}
```

---

## 6. Component Token Aliases

```css
:root {
  /* Button tokens */
  --button-primary-bg: var(--color-primary);
  --button-primary-text: #ffffff;
  --button-primary-hover-bg: var(--color-slate-800);
  --button-secondary-bg: transparent;
  --button-secondary-text: var(--color-secondary);
  --button-secondary-border: var(--color-border);
  
  /* Input tokens */
  --input-border: var(--color-border);
  --input-focus-border: var(--color-accent);
  --input-error-border: var(--color-error);
  --input-bg: #ffffff;
  
  /* Card tokens */
  --card-bg: var(--color-surface);
  --card-border: var(--color-border);
  --card-shadow: var(--shadow-md);
}
```

---

## 7. JavaScript Token Consumption

```javascript
// Design tokens accessible via JavaScript
const tokens = {
  color: {
    primary: '#0f172a',
    success: '#10b981',
    warning: '#f59e0b',
    error: '#ef4444',
    info: '#3b82f6',
  },
  spacing: {
    4: '1rem',
    6: '1.5rem',
    8: '2rem',
  },
  breakpoint: {
    mobile: '640px',
    tablet: '1024px',
    desktop: '1280px',
  },
};
```

---

## 8. Dark Mode Preparation

```css
@media (prefers-color-scheme: dark) {
  :root {
    --color-background: #0f172a;
    --color-surface: #1e293b;
    --color-border: #334155;
    --color-text-primary: #f8fafc;
    --color-text-secondary: #cbd5e1;
    --color-text-muted: #94a3b8;
  }
}
```

---

## 9. Database Implementation Plan

No database changes required for design tokens implementation.

---

## 10. API Implementation Plan

No API changes required for design tokens implementation.

---

## 11. Non-negotiable constraints

1. All colors defined as design tokens (no hardcoded hex values in components)
2. All spacing values defined as design tokens
3. All typography values defined as design tokens
4. Tokens consumed via CSS custom properties
5. Dark mode color tokens prepared for future phase

---

## 12. Immediate Next Steps

1. Implement design tokens in `styles/tokens.css`
2. Create token documentation for developers
3. Add token testing to CI/CD
4. Implement dark mode preparation
5. Obtain design sign-off on token implementation