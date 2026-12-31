# P02-015 — Dashboard Role Variations

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-015  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Dashboard Role Variations Overview

P02-015 defines the dashboard variations for each user role in InvoiceTruth, ensuring role-appropriate views and capabilities.

---

## 2. Role Matrix

| Role | Capabilities | Dashboard View | Primary Focus |
|------|-------------|----------------|---------------|
| Owner | All permissions | Full dashboard | Business oversight |
| Admin | All except billing deletion | Full dashboard | Operations management |
| Member | Read + limited write | Activity-focused | Day-to-day tasks |
| Viewer | Read-only | Stat cards only | Monitoring |
| Billing Manager | financial.read, payment.manage | Billing-focused | Invoices and payments |
| Auditor | audit.read | Audit-focused | Compliance and review |

---

## 3. Owner Dashboard

| Section | Widgets | Visible |
|---------|---------|---------|
| Stat cards | MRR, ARR, Active invoices, Overdue amount | ✅ |
| Recent activity | All activity types | ✅ |
| Quick actions | All actions | ✅ |
| Alerts | All severity levels | ✅ |
| Revenue chart | Monthly revenue trend | ✅ |
| Churn chart | Customer churn rate | ✅ |
| Team activity | Team member activity | ✅ |

---

## 4. Admin Dashboard

| Section | Widgets | Visible |
|---------|---------|---------|
| Stat cards | MRR, Active users, Support tickets | ✅ |
| Recent activity | System and user activity | ✅ |
| Quick actions | User management, system actions | ✅ |
| Alerts | System alerts, security alerts | ✅ |
| User chart | User growth trend | ✅ |
| Activity chart | System activity trend | ✅ |
| Team activity | Team member activity | ✅ |

---

## 5. Member Dashboard

| Section | Widgets | Visible |
|---------|---------|---------|
| Stat cards | My documents, My invoices, My payments | ✅ |
| Recent activity | My activity only | ✅ |
| Quick actions | Upload document, create invoice | ✅ |
| Alerts | My alerts only | ✅ |
| Task list | Assigned tasks | ✅ |
| Calendar | Upcoming deadlines | ✅ |

---

## 6. Viewer Dashboard

| Section | Widgets | Visible |
|---------|---------|---------|
| Stat cards | MRR, Active invoices (read-only) | ✅ |
| Recent activity | View-only activity feed | ✅ |
| Alerts | Read-only alerts | ✅ |
| Reports | View-only reports | ✅ |

---

## 7. Billing Manager Dashboard

| Section | Widgets | Visible |
|---------|---------|---------|
| Stat cards | MRR, Overdue amount, Pending payments | ✅ |
| Recent activity | Billing activity only | ✅ |
| Quick actions | Create invoice, record payment | ✅ |
| Alerts | Payment failures, overdue invoices | ✅ |
| Invoice list | Recent invoices with status | ✅ |
| Payment list | Recent payments with status | ✅ |
| Dunning list | Failed payment retries | ✅ |

---

## 8. Auditor Dashboard

| Section | Widgets | Visible |
|---------|---------|---------|
| Stat cards | Audit events, Compliance score | ✅ |
| Recent activity | All system activity (read-only) | ✅ |
| Alerts | Security alerts, compliance alerts | ✅ |
| Audit log | Recent audit entries | ✅ |
| Compliance chart | Compliance trend | ✅ |
| Access report | User access summary | ✅ |

---

## 9. Widget Visibility by Role

| Widget | Owner | Admin | Member | Viewer | Billing Manager | Auditor |
|--------|-------|-------|--------|--------|-----------------|---------|
| MRR | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| ARR | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Active invoices | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Overdue amount | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| My documents | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ |
| My invoices | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ |
| User management | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| Audit log | ✅ | ✅ | ❌ | ❌ | ❌ | ✅ |
| Support tickets | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |

---

## 10. Database Implementation Plan

No database changes required for role variations.

---

## 11. API Implementation Plan

No API changes required for role variations.

---

## 12. Non-negotiable constraints

1. All role variations respect tenant isolation
2. All role variations respect RBAC capabilities
3. No role can see data outside their organization
4. All role-based visibility enforced server-side
5. Frontend role hiding is convenience only, not security

---

## 13. Immediate Next Steps

1. Implement role-based dashboard configuration
2. Create role-specific widget sets
3. Add server-side role enforcement
4. Test all role variations
5. Obtain design sign-off on role variations