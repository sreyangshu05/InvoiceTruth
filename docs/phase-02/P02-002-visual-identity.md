# P02-002 — Visual Identity & Brand System

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-002  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Visual Identity Overview

Phase 02-002 defines the visual identity system for InvoiceTruth, including logo, color system, typography, iconography, and illustration guidelines. This establishes the foundation for all UI design across the product.

---

## 2. Logo System

| Variant | Usage | File Format |
|---------|-------|-------------|
| Primary logo | Main brand mark on white backgrounds | SVG, PNG |
| Secondary logo | Reversed version on dark backgrounds | SVG, PNG |
| Icon mark | Favicon, app icon, small contexts | SVG, PNG |
| Wordmark | Text-only usage in headers/footers | SVG, PNG |

**Clear space:** Minimum clear space equal to the height of the letter "i" in the wordmark on all sides.

**Minimum size:** 24px height for digital, 12mm height for print.

---

## 3. Color System

### 3.1 Primary Colors

| Color Name | Hex | Usage |
|------------|-----|-------|
| Primary | #0F172A | Main brand color, primary buttons, headers |
| Secondary | #64748B | Secondary actions, supporting elements |
| Accent | #06B6D4 | Highlights, links, interactive elements |

### 3.2 Semantic Colors

| Color Name | Hex | Usage |
|------------|-----|-------|
| Success | #10B981 | Success states, confirmations, paid invoices |
| Warning | #F59E0B | Warning states, overdue items, drafts |
| Error | #EF4444 | Error states, failed payments, deletions |
| Info | #3B82F6 | Informational messages, neutral alerts |

### 3.3 Neutral Colors

| Color Name | Hex | Usage |
|------------|-----|-------|
| Background | #FFFFFF | Page backgrounds |
| Surface | #F8FAFC | Card surfaces, elevated containers |
| Border | #E2E8F0 | Dividers, input borders |
| Text Primary | #0F172A | Headings, primary text |
| Text Secondary | #475569 | Body text, descriptions |
| Text Muted | #94A3B8 | Captions, placeholder text |

---

## 4. Typography

### 4.1 Font Stack

| Font Family | Usage | Fallback |
|-------------|-------|----------|
| Inter (primary) | UI text, headings, body | system-ui, -apple-system, sans-serif |
| JetBrains Mono (code) | Code snippets, technical data | monospace |

### 4.2 Type Scale

| Size | Value | Usage |
|------|-------|-------|
| Text XS | 0.75rem (12px) | Captions, labels, small metadata |
| Text S | 0.875rem (14px) | Body text, form labels |
| Text M | 1rem (16px) | Default body, primary content |
| Text L | 1.125rem (18px) | Lead paragraphs, emphasis |
| Text XL | 1.25rem (20px) | Section headings |
| Text 2XL | 1.5rem (24px) | Page headings |
| Text 3XL | 1.875rem (30px) | Hero headings |
| Text 4XL | 2.25rem (36px) | Marketing headlines |

### 4.3 Font Weights

| Weight | Value | Usage |
|--------|-------|-------|
| Regular | 400 | Body text |
| Medium | 500 | Form labels, navigation items |
| Semibold | 600 | Section headings, buttons |
| Bold | 700 | Page headings, important emphasis |

---

## 5. Iconography

| Icon Set | Usage | License |
|----------|-------|---------|
| Lucide React | UI icons, navigation, actions | MIT |
| Custom icons | Brand-specific illustrations | Proprietary |

**Icon sizes:** 16px, 20px, 24px, 32px

**Stroke width:** 2px for all UI icons

---

## 6. Illustration Style

| Attribute | Specification |
|-----------|---------------|
| Style | Flat, minimal, brand-colored |
| Line weight | 2px |
| Color palette | Primary + neutral colors |
| Usage | Empty states, onboarding, error pages |

---

## 7. Database Implementation Plan

No database changes required for visual identity.

---

## 8. API Implementation Plan

No API changes required for visual identity.

---

## 9. Non-negotiable constraints

1. WCAG 2.2 AA contrast ratios minimum (4.5:1 for normal text, 3:1 for large text)
2. Color never used as sole means of conveying information
3. All colors defined as design tokens (CSS custom properties)
4. Dark mode support planned for future phase

---

## 10. Immediate Next Steps

1. Finalize logo files in SVG format
2. Implement design tokens in CSS custom properties
3. Create icon component library
4. Document illustration usage guidelines
5. Obtain brand sign-off from stakeholders