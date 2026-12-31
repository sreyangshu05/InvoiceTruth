# P02-003 — Color System & Design Tokens

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-003  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Color System Overview

P02-003 defines the complete color system and design tokens for InvoiceTruth. All colors are defined as CSS custom properties for consistent application across the UI.

---

## 2. Design Token Structure

```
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
```

---

## 3. Color Usage Matrix

| Context | Token | Example |
|---------|-------|---------|
| Page background | --color-background (#FFFFFF) | Main content area |
| Card surface | --color-surface (#F8FAFC) | Cards, modals, drawers |
| Border | --color-border (#E2E8F0) | Input borders, dividers |
| Text primary | --color-text-primary (#0F172A) | Headings, primary text |
| Text secondary | --color-text-secondary (#475569) | Body text, descriptions |
| Text muted | --color-text-muted (#94A3B8) | Captions, placeholders |
| Primary button | --color-primary (#0F172A) | CTAs, primary actions |
| Secondary button | --color-secondary (#64748B) | Supporting actions |
| Success state | --color-success (#10B981) | Paid invoices, confirmations |
| Warning state | --color-warning (#F59E0B) | Overdue items, drafts |
| Error state | --color-error (#EF4444) | Failed payments, validation errors |

---

## 4. Contrast Requirements (WCAG 2.2 AA)

| Text Size | Minimum Contrast | Example Pair |
|-----------|-----------------|--------------|
| Normal text (<18px) | 4.5:1 | #0F172A on #FFFFFF |
| Large text (≥18px or ≥14px bold) | 3:1 | #1E293B on #FFFFFF |
| UI components | 3:1 | #E2E8F0 border on #FFFFFF |
| Graphical objects | 3:1 | Chart segments, icons |

---

## 5. Color Blindness Considerations

| Issue | Mitigation |
|-------|------------|
| Red-green color blindness | Never use red/green alone for status; use icons + text |
| Blue-yellow color blindness | Test all critical info in grayscale |
| Low vision | Ensure text scales up to 200% without loss of function |

---

## 6. Database Implementation Plan

No database changes required for color system.

---

## 7. API Implementation Plan

No API changes required for color system.

---

## 8. Non-negotiable constraints

1. All colors defined as design tokens (no hardcoded hex values in components)
2. WCAG 2.2 AA contrast ratios minimum
3. Color never used as sole means of conveying information
4. Dark mode color tokens prepared for future phase

---

## 9. Immediate Next Steps

1. Implement color tokens in `styles/tokens.css`
2. Create color usage documentation for designers
3. Validate all color pairs meet WCAG 2.2 AA
4. Test designs in grayscale for color blindness
5. Obtain design sign-off on color system