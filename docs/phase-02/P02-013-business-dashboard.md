# P02-013 — Business Dashboard Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-013  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Business Dashboard Overview

P02-013 defines the business dashboard design for InvoiceTruth — the primary landing page after authentication, showing key metrics, recent activity, and quick actions.

---

## 2. Dashboard Layout

| Section | Position | Size | Description |
|---------|----------|------|-------------|
| Stat cards | Top row | Full width | Key metrics (MRR, invoices, payments) |
| Recent activity | Middle-left | 2/3 width | Recent transactions and actions |
| Quick actions | Middle-right | 1/3 width | Common actions and shortcuts |
| Alerts & notifications | Bottom | Full width | Important alerts requiring attention |

---

## 3. Stat Cards

| Card | Metric | Format | Trend | Action |
|------|--------|--------|-------|--------|
| Monthly Recurring Revenue | Currency | $1,250.00 | Up 5% | View details |
| Active Invoices | Count | 24 | Down 2% | View invoices |
| Overdue Amount | Currency | $350.00 | Up 10% | Collect payments |
| Pending Payments | Count | 3 | Stable | Process payments |
| Documents Processed | Count | 142 | Up 15% | View documents |
| Reconciliation Rate | Percentage | 94% | Stable | Review exceptions |

---

## 4. Recent Activity Feed

| Item Type | Icon | Title | Timestamp | Action |
|-----------|------|-------|-----------|--------|
| Invoice created | Document | INV-2026-001 | 2 hours ago | View |
| Payment received | Payment | $500.00 | 5 hours ago | View |
| Document uploaded | Upload | supplier-invoice.pdf | 1 day ago | View |
| Reconciliation match | Match | PO-2026-045 | 2 days ago | Review |
| Subscription renewed | Renewal | Starter Plan | 5 days ago | View |

---

## 5. Quick Actions

| Action | Icon | Description | Shortcut |
|--------|------|-------------|----------|
| Upload document | Upload | Upload a new document | Ctrl+U |
| Create invoice | Document | Create a new invoice | Ctrl+I |
| Record payment | Payment | Record a payment received | Ctrl+P |
| Match transactions | Match | Reconcile transactions | Ctrl+M |
| Invite team member | User | Invite a new user | Ctrl+T |

---

## 6. Alerts & Notifications

| Alert Type | Icon | Severity | Auto-dismiss |
|------------|------|----------|--------------|
| Payment failed | Error icon | High | No |
| Invoice overdue | Warning icon | Medium | Yes |
| Subscription expiring | Info icon | Low | Yes |
| New feature available | Info icon | Low | Yes |
| System maintenance | Warning icon | Medium | No |

---

## 7. Role Variations

| Role | Visible Sections | Default View |
|------|-----------------|--------------|
| Owner | All sections | Full dashboard |
| Admin | All except billing settings | Full dashboard |
| Member | Stat cards, activity, quick actions | Activity feed |
| Viewer | Stat cards (read-only), activity | Stat cards |
| Billing Manager | Stat cards, invoices, payments | Billing view |
| Auditor | Activity, alerts, reports | Activity feed |

---

## 8. Database Implementation Plan

No database changes required for business dashboard design.

---

## 9. API Implementation Plan

No API changes required for business dashboard design.

---

## 10. Non-negotiable constraints

1. All financial data uses decimal-safe formatting
2. All currency values use ISO 4217 codes
3. All data scoped to current organization (tenant isolation)
4. All actions respect RBAC capabilities
5. Dashboard accessible via keyboard

---

## 11. Immediate Next Steps

1. Implement dashboard layout component
2. Create stat card components
3. Implement activity feed component
4. Add quick actions component
5. Implement alerts and notifications
6. Add role-based visibility
7. Obtain design sign-off on business dashboard