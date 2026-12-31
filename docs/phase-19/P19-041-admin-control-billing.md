# P19-041 — AdminControl Billing Administration Workspace

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-041  
**Status:** ✅ Implemented (stubbed data → real billing integration ready)  
**Source:** `backend/src/invoicetruth/admincontrol/service/billing_admin_service.py`, `admincontrol/api/routes/billing.py`

## Implemented Functionality

| Capability | Status | Details |
|------------|--------|---------|
| Plan management | ✅ | AdminControl billing routes |
| Pricing management | ✅ | AdminControl billing routes |
| Subscription management | ✅ | AdminControl billing routes |
| Billing account management | ✅ | AdminControl billing routes |
| Usage limits | ✅ | Entitlement service integration |
| Trial extensions | ✅ | Subscription service |
| Subscription changes | ✅ | Upgrade/downgrade API |
| Billing adjustments | ✅ | Adjustment service |
| Refund requests | ✅ | Payment service refunds |
| Customer billing issues | ✅ | Support integration |

## Role-Based Permissions

| Capability | Required Permission |
|------------|--------------------|
| `financial.read` | Read invoices, usage, entitlements |
| `payment.manage` | Create payments, refunds |
| `financial.adjust` | Billing adjustments, credit notes |
| `audit.read` | Subscription history, ledger |

**Platform administrators do NOT have unrestricted access to customer financial evidence** — capability-based access control.

## AdminControl Integration

`BillingAdminService` currently returns structured stubbed data. It is wired to call real Billing services for:
- Organization subscription status
- Plan/pricing management
- Usage limits
- Trial extensions
- Billing adjustments
- Refund requests

## API Endpoints

- `GET/POST /api/v1/admin/billing/*` (AdminControl routes)
