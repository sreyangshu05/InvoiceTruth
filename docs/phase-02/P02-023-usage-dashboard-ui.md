# P02-023 — Usage Dashboard UI Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-023  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Usage Dashboard Overview

P02-023 defines the usage dashboard UI design for InvoiceTruth — the interface for monitoring usage metrics, quota consumption, and billing alerts.

---

## 2. Usage Metrics Cards

| Metric | Format | Example | Limit |
|--------|--------|---------|-------|
| Documents uploaded | Count | 245 / 500 | 500/month |
| OCR pages | Count | 1,230 / 2,500 | 2,500/month |
| API requests | Count | 8,450 / 10,000 | 10,000/month |
| Storage used | Size | 2.4 GB / 5 GB | 5 GB |
| Active users | Count | 4 / 5 | 5 users |
| Reconciliation ops | Count | 156 / 500 | 500/month |

---

## 3. Quota Progress Bars

| Component | Format | Example |
|-----------|--------|---------|
| Progress bar | Filled percentage | 49% used |
| Percentage text | Text | 49% |
| Remaining | Text | 255 remaining |
| Reset date | Date | Jan 1, 2027 |
| Status | Badge | On track / Approaching limit |

---

## 4. Usage Trend Chart

| Property | Value |
|----------|-------|
| Chart type | Line chart |
| X-axis | Last 30 days |
| Y-axis | Usage count |
| Series | Documents, OCR pages, API requests |
| Tooltip | Date + value per series |
| Export | PNG, CSV |

---

## 5. Usage Alerts

| Alert Type | Threshold | Severity | Action |
|------------|-----------|----------|--------|
| Usage warning | 80% of quota | Warning | Review usage |
| Usage critical | 90% of quota | Critical | Upgrade plan |
| Quota exceeded | 100% of quota | Critical | Upgrade required |
| Forecast breach | Predicted > 100% | Warning | Plan upgrade |

---

## 6. Usage by Feature Table

| Feature | Current | Limit | Usage % | Status |
|---------|---------|-------|---------|--------|
| Documents | 245 | 500 | 49% | On track |
| OCR pages | 1,230 | 2,500 | 49% | On track |
| API requests | 8,450 | 10,000 | 85% | Warning |
| Storage | 2.4 GB | 5 GB | 48% | On track |
| Users | 4 | 5 | 80% | Warning |
| Reconciliation | 156 | 500 | 31% | On track |

---

## 7. Quota Consumption Timeline

| Period | Documents | OCR Pages | API Requests | Status |
|--------|-----------|-----------|--------------|--------|
| Week 1 | 45 | 200 | 1,200 | On track |
| Week 2 | 62 | 310 | 2,100 | On track |
| Week 3 | 78 | 390 | 2,850 | Warning |
| Week 4 | 60 | 330 | 2,300 | On track |

---

## 8. Upgrade Prompt

| Element | Content |
|---------|---------|
| Headline | "You're approaching your limit" |
| Message | "You've used 85% of your API requests this month" |
| Primary action | "Upgrade to Professional" |
| Secondary action | "View usage details" |
| Dismissible | Yes |

---

## 9. Role-Based Visibility

| Section | Owner | Admin | Member | Viewer | Billing Manager | Auditor |
|---------|-------|-------|--------|--------|-----------------|---------|
| Usage metrics | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Quota progress | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Usage trends | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Usage alerts | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ |
| Upgrade prompts | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ |

---

## 10. Database Implementation Plan

No database changes required for usage dashboard UI design.

---

## 11. API Implementation Plan

No API changes required for usage dashboard UI design.

---

## 12. Non-negotiable constraints

1. All usage data uses decimal-safe formatting
2. All data scoped to current organization
3. All data respects RBAC capabilities
4. Quota progress reflects real-time backend enforcement
5. No frontend-submitted usage values trusted

---

## 13. Immediate Next Steps

1. Implement usage metrics cards
2. Create quota progress bar components
3. Implement usage trend chart
4. Add usage alerts component
5. Create usage by feature table
6. Implement upgrade prompt
7. Obtain design sign-off on usage dashboard UI