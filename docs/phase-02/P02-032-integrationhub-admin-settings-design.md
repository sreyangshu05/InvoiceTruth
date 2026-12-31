# P02-032 — IntegrationHub, Administration & Settings Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-032  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. IntegrationHub, Administration & Settings Overview

P02-032 defines the IntegrationHub, administration, and settings interface design for InvoiceTruth — the interface for managing integrations, organization settings, user management, and administrative functions.

---

## 2. IntegrationHub Layout

| Section | Position | Size | Description |
|---------|----------|------|-------------|
| Integration list | Main | Full width | Configured integrations with status |
| Add integration | Button | Top-right | Add new integration |
| Integration detail | Sidebar/Modal | 30% width | Configuration and credentials |

---

## 3. Integration Types

| Type | Icon | Description | Providers |
|------|------|-------------|-----------|
| Payment | Credit-card | Payment gateway | Razorpay, Stripe, Cashfree, PayPal |
| OCR | File-text | Document OCR | TruthOCR (internal) |
| Storage | Cloud | File storage | AWS S3, Google Cloud Storage |
| Notification | Mail | Email/SMS/WhatsApp | SendGrid, Twilio, WhatsApp Business |
| Accounting | Calculator | Accounting software | TallyPrime, Zoho Books, QuickBooks |
| Identity | Shield | SSO/OIDC | Google Workspace, Microsoft, Okta |

---

## 4. Integration Configuration

| Field | Type | Description |
|-------|------|-------------|
| Provider | Dropdown | Select provider |
| Environment | Toggle | Test / Live |
| API key | Password input | Provider API key |
| API secret | Password input | Provider API secret |
| Webhook URL | Text input | Auto-generated |
| Webhook secret | Text input | For signature verification |
| Test connection | Button | Verify connectivity |
| Save | Button | Save configuration |

---

## 5. Integration Status Badges

| Status | Color | Icon | Description |
|--------|-------|------|-------------|
| Connected | Green | Check icon | Integration active |
| Disconnected | Gray | X icon | Integration not configured |
| Error | Red | Alert icon | Configuration error |
| Syncing | Blue | Clock icon | Data sync in progress |
| Warning | Yellow | Alert icon | Configuration warning |

---

## 6. Organization Settings Layout

| Section | Fields | Capability |
|---------|--------|------------|
| Profile | Name, slug, billing email, address | organization.write |
| Billing | Currency, interval, tax ID, GSTIN | financial.adjust |
| Security | Password policy, session timeout, 2FA | policy.configure |
| Notifications | Email, SMS, push preferences | None |
| Integrations | Payment, OCR, storage, notification | None |
| Users | Add, remove, change roles | membership.write |
| Plans | View current plan, change plan | financial.adjust |

---

## 7. User Management Layout

| Column | Format | Example |
|--------|--------|---------|
| User | Avatar + Name | John Doe |
| Email | Text | john@acme.com |
| Role | Badge | Owner / Admin / Member |
| Status | Badge | Active / Invited / Deactivated |
| Last active | Date | Dec 15, 2026 |
| Actions | Button group | Edit role / Deactivate / Reactivate |

---

## 8. Role Management Layout

| Field | Format | Example |
|-------|--------|---------|
| Role name | Text | Billing Manager |
| Description | Text | Manages billing and invoices |
| Permissions | Checkbox list | financial.read, payment.manage |
| Assigned users | Count | 2 |
| Actions | Button group | Edit / Delete |

---

## 9. Audit Settings

| Setting | Type | Options |
|---------|------|---------|
| Audit log retention | Dropdown | 1 year, 2 years, 7 years |
| Security alerts | Toggle | On/Off |
| Failed login alerts | Toggle | On/Off |
| Permission change alerts | Toggle | On/Off |
| Export audit log | Button | CSV, JSON |

---

## 10. Database Implementation Plan

No database changes required for settings design.

---

## 11. API Implementation Plan

No API changes required for settings design.

---

## 12. Non-negotiable constraints

1. All settings scoped to current organization
2. All settings changes respect RBAC capabilities
3. No secrets displayed in plain text
4. All integration credentials encrypted at rest
5. All settings changes auditable

---

## 13. Immediate Next Steps

1. Implement integration list component
2. Create integration configuration form
3. Add organization settings pages
4. Implement user management UI
5. Add role management UI
6. Add audit settings
7. Obtain design sign-off on settings design