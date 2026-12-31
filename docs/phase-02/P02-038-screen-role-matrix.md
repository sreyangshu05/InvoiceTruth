# P02-038 — Screen Role Matrix

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-038  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Screen Role Matrix Overview

P02-038 defines which screens are visible to each user role in InvoiceTruth, ensuring role-appropriate UI visibility.

---

## 2. Role Definitions

| Role | Description | Key Capabilities |
|------|-------------|------------------|
| Owner | Organization owner, full control | All permissions |
| Admin | Organization administrator | All except billing deletion |
| Member | Standard user, day-to-day operations | Read + limited write |
| Viewer | Read-only access | Read-only |
| Billing Manager | Billing and payments | financial.read, payment.manage |
| Auditor | Compliance and audit | audit.read |

---

## 3. Screen Visibility Matrix

| Screen | Route | Owner | Admin | Member | Viewer | Billing Manager | Auditor |
|--------|-------|-------|-------|--------|--------|-----------------|---------|
| Home | / | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Dashboard | /dashboard | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Billing overview | /billing | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Subscriptions | /billing/subscriptions | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ |
| Invoices | /billing/invoices | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Payments | /billing/payments | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ |
| Payment methods | /billing/payment-methods | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ |
| Documents | /documents | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Upload | /documents/upload | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ |
| Library | /documents/library | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Reconciliation | /reconciliation | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ |
| Match | /reconciliation/match | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ |
| Review | /reconciliation/review | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ |
| Reports | /reports | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Analytics | /reports/analytics | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Exports | /reports/exports | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Settings | /settings | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ |
| Organization | /settings/organization | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ |
| Users | /settings/users | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| Billing settings | /settings/billing | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ |
| Admin | /admin | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| User management | /admin/users | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| Role management | /admin/roles | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| Audit log | /admin/audit | ✅ | ✅ | ❌ | ❌ | ❌ | ✅ |
| Login | /login | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Register | /register | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Password reset | /reset-password | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Profile settings | /settings/profile | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

---

## 4. Screen-Level Capability Requirements

| Screen | Required Capability | Fallback |
|--------|-------------------|----------|
| Billing overview | financial.read | Show limited info |
| Subscriptions | financial.read | Hide section |
| Invoices | financial.read | Hide section |
| Payments | payment.manage | Hide section |
| Payment methods | payment.manage | Hide section |
| Documents | None | Show all |
| Upload | None | Show all |
| Library | None | Show all |
| Reconciliation | None | Show all |
| Reports | audit.read | Hide section |
| Analytics | audit.read | Hide section |
| Settings | None | Show limited |
| Organization | organization.write | Show read-only |
| Users | membership.write | Hide section |
| Billing settings | financial.adjust | Show read-only |
| Admin | policy.configure | Hide section |
| Audit log | audit.read | Hide section |

---

## 5. Navigation Visibility by Role

| Navigation Item | Owner | Admin | Member | Viewer | Billing Manager | Auditor |
|----------------|-------|-------|--------|--------|-----------------|---------|
| Dashboard | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Billing | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Documents | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Reconciliation | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ |
| Reports | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Settings | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ |
| Admin | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |

---

## 6. Widget Visibility by Role (Dashboard)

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

## 7. Database Implementation Plan

No database changes required for screen role matrix.

---

## 8. API Implementation Plan

No API changes required for screen role matrix.

---

## 9. Non-negotiable constraints

1. All screen visibility enforced server-side (not just frontend-hidden)
2. All role variations respect tenant isolation
3. No role can access screens outside their organization
4. All capability requirements validated on every request
5. Frontend role hiding is convenience only, not security

---

## 10. Immediate Next Steps

1. Implement role-based route guards
2. Create screen visibility configuration
3. Add server-side capability enforcement
4. Test all role variations
5. Obtain design sign-off on screen role matrix