# P02-004 — Typography System

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-004  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Typography Overview

P02-004 defines the complete typography system for InvoiceTruth, including font families, type scale, font weights, line heights, and usage guidelines.

---

## 2. Font Families

| Font Family | Usage | Weights | Source |
|-------------|-------|---------|--------|
| Inter | UI text, headings, body | 400, 500, 600, 700 | Google Fonts / self-hosted |
| JetBrains Mono | Code, technical data, numbers | 400, 500 | Google Fonts / self-hosted |

**Fallback stack:** `system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`

---

## 3. Type Scale

| Token | Size | Line Height | Usage |
|-------|------|-------------|-------|
| --text-xs | 0.75rem (12px) | 1rem (16px) | Captions, labels, small metadata |
| --text-s | 0.875rem (14px) | 1.25rem (20px) | Body text, form labels |
| --text-m | 1rem (16px) | 1.5rem (24px) | Default body, primary content |
| --text-l | 1.125rem (18px) | 1.75rem (28px) | Lead paragraphs, emphasis |
| --text-xl | 1.25rem (20px) | 1.75rem (28px) | Section headings |
| --text-2xl | 1.5rem (24px) | 2rem (32px) | Page headings |
| --text-3xl | 1.875rem (30px) | 2.25rem (36px) | Hero headings |
| --text-4xl | 2.25rem (36px) | 2.5rem (40px) | Marketing headlines |

---

## 4. Font Weights

| Token | Weight | Usage |
|-------|--------|-------|
| --font-normal | 400 | Body text |
| --font-medium | 500 | Form labels, navigation items |
| --font-semibold | 600 | Section headings, buttons |
| --font-bold | 700 | Page headings, important emphasis |

---

## 5. Line Heights

| Token | Value | Usage |
|-------|-------|-------|
| --leading-tight | 1.25 | Headings, compact text |
| --leading-normal | 1.5 | Body text, readable content |
| --leading-relaxed | 1.75 | Long-form content, documentation |

---

## 6. Letter Spacing

| Token | Value | Usage |
|-------|-------|-------|
| --tracking-tight | -0.025em | Headings, display text |
| --tracking-normal | 0em | Body text |
| --tracking-wide | 0.05em | Labels, captions, uppercase text |

---

## 7. Typography Usage Examples

| Element | Font Size | Font Weight | Line Height | Color |
|---------|-----------|-------------|-------------|-------|
| Page heading | 1.5rem (24px) | 600 | 2rem (32px) | #0F172A |
| Section heading | 1.25rem (20px) | 600 | 1.75rem (28px) | #0F172A |
| Body text | 1rem (16px) | 400 | 1.5rem (24px) | #475569 |
| Form label | 0.875rem (14px) | 500 | 1.25rem (20px) | #0F172A |
| Helper text | 0.75rem (12px) | 400 | 1rem (16px) | #94A3B8 |
| Currency amount | 1rem (16px) | 500 | 1.5rem (24px) | #0F172A |
| Small caption | 0.75rem (12px) | 400 | 1rem (16px) | #94A3B8 |

---

## 8. Responsive Typography

| Breakpoint | Adjustment |
|------------|------------|
| Mobile (<640px) | Reduce heading sizes by one step |
| Tablet (640px–1024px) | Standard type scale |
| Desktop (>1024px) | Standard type scale |

---

## 9. Database Implementation Plan

No database changes required for typography system.

---

## 10. API Implementation Plan

No API changes required for typography system.

---

## 11. Non-negotiable constraints

1. All font sizes defined as design tokens (no hardcoded pixel values in components)
2. Line height ensures readability at all sizes
3. Font scales up to 200% without loss of content or function (WCAG 1.4.4)
4. Currency amounts use JetBrains Mono for numeric alignment

---

## 12. Immediate Next Steps

1. Implement typography tokens in CSS custom properties
2. Create typography usage documentation
3. Test font loading performance
4. Verify readability at 200% zoom
5. Obtain design sign-off on typography system