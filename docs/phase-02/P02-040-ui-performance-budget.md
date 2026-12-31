# P02-040 — UI Performance Budget

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-040  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. UI Performance Budget Overview

P02-040 defines the performance budget for InvoiceTruth's user interface — page load times, Core Web Vitals, component render times, and resource limits.

---

## 2. Page Load Performance Targets

| Metric | Target | Measurement Tool |
|--------|--------|------------------|
| First Contentful Paint (FCP) | < 1.8s | Lighthouse |
| Largest Contentful Paint (LCP) | < 2.5s | Lighthouse |
| Cumulative Layout Shift (CLS) | < 0.1 | Lighthouse |
| First Input Delay (FID) | < 100ms | Lighthouse |
| Time to Interactive (TTI) | < 3.5s | Lighthouse |
| Total Blocking Time (TBT) | < 300ms | Lighthouse |
| Speed Index | < 3.0s | Lighthouse |

---

## 3. Resource Budgets

| Resource | Budget | Compression | Format |
|----------|--------|-------------|--------|
| HTML | < 50KB | Gzip/Brotli | HTML5 |
| CSS | < 50KB (gzip) | Gzip/Brotli | CSS |
| JavaScript | < 200KB (gzip) | Gzip/Brotli, Tree-shaking | ES6+ |
| Images | < 500KB per page | WebP, AVIF | WebP, AVIF |
| Fonts | < 100KB (subset) | WOFF2 | WOFF2 |
| Icons | < 20KB (inline SVG) | SVG optimization | SVG |

---

## 4. Component Render Budgets

| Component Type | Render Time Target | Measurement |
|----------------|-------------------|-------------|
| Simple component (button, input) | < 16ms (1 frame) | React DevTools Profiler |
| Complex component (table, chart) | < 100ms | React DevTools Profiler |
| Page load (all components) | < 500ms | React DevTools Profiler |
| List rendering (100 items) | < 200ms | React DevTools Profiler |
| Search/filter (debounced) | < 300ms | Performance API |

---

## 5. Image Optimization

| Use Case | Max Size | Format | Responsive |
|----------|----------|--------|------------|
| Hero image | 200KB | WebP | Yes (3 sizes) |
| Logo | 20KB | SVG | Yes (2x) |
| Avatar | 10KB | WebP | Yes (3 sizes) |
| Document thumbnail | 30KB | WebP | Yes (3 sizes) |
| Icon | 5KB | SVG | No |
| Illustration | 50KB | SVG/WebP | Yes (2 sizes) |

---

## 6. Code Splitting Strategy

| Bundle | Contents | Loading Strategy |
|--------|----------|------------------|
| Vendor | React, ReactDOM, Router | Preload |
| Core | Design system, utils | Preload |
| Auth | Login, register, session | Lazy load |
| Billing | Invoices, subscriptions, payments | Lazy load |
| Documents | Upload, library, viewer | Lazy load |
| Reconciliation | Match workspace | Lazy load |
| Reports | Analytics, exports | Lazy load |
| Admin | User management, settings | Lazy load |

---

## 7. Performance Monitoring

| Metric | Tool | Alert Threshold | Frequency |
|--------|------|-----------------|-----------|
| LCP | Real User Monitoring | > 4.0s | Continuous |
| CLS | Real User Monitoring | > 0.25 | Continuous |
| FID | Real User Monitoring | > 300ms | Continuous |
| TTI | Synthetic monitoring | > 5.0s | Hourly |
| Page load | Synthetic monitoring | > 5.0s | Hourly |
| JavaScript errors | Error tracking | Any | Continuous |

---

## 8. Database Implementation Plan

No database changes required for UI performance budget.

---

## 9. API Implementation Plan

No API changes required for UI performance budget.

---

## 10. Non-negotiable constraints

1. LCP must be under 2.5s on 4G mobile connections
2. CLS must be under 0.1 (no layout shifts)
3. JavaScript bundle under 200KB gzipped for initial load
4. All images use modern formats (WebP, AVIF)
5. Code splitting implemented for all route-based bundles

---

## 11. Immediate Next Steps

1. Set up Lighthouse CI in build pipeline
2. Implement code splitting for all routes
3. Optimize all images to WebP/AVIF
4. Add performance monitoring (Real User Monitoring)
5. Create performance regression alerts
6. Obtain performance sign-off