# P02-030 — EvidenceVault & Audit History Interface Design

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-030  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. EvidenceVault & Audit History Overview

P02-030 defines the EvidenceVault and audit history interface design for InvoiceTruth — the interface for viewing audit trails, compliance records, and evidence documentation.

---

## 2. Audit History Layout

| Section | Position | Size | Description |
|---------|----------|------|-------------|
| Filter bar | Top | Full width | Filter by actor, action, entity, date |
| Audit list | Main | Full width | Chronological list of audit events |
| Event detail | Sidebar/Modal | 30% width | Event details and evidence |

---

## 3. Audit Event List Columns

| Column | Format | Example |
|--------|--------|---------|
| Timestamp | DateTime | Dec 15, 2026, 2:30 PM |
| Actor | Text + Avatar | John Doe |
| Action | Badge | Created / Updated / Deleted |
| Entity type | Badge | Invoice / Payment / User |
| Entity ID | Text | INV-2026-001 |
| Changes | JSON diff | {status: "draft" → "issued"} |
| Correlation ID | Text | uuid-v4 |

---

## 4. Audit Event Types

| Type | Icon | Description | Retention |
|------|------|-------------|-----------|
| Authentication | Log-in | Login, logout, session | 2 years |
| Authorization | Shield | Role change, permission change | 2 years |
| Financial | Credit-card | Invoice, payment, refund | 7 years |
| Organization | Building | Org settings, membership | 7 years |
| Security | Alert-triangle | Failed login, policy violation | 2 years |
| Billing | File-text | Subscription, cancellation | 7 years |

---

## 5. Event Detail View

| Field | Format | Example |
|-------|--------|---------|
| Event ID | Text | uuid-v4 |
| Timestamp | DateTime | Dec 15, 2026, 2:30 PM |
| Actor | Text + Avatar | John Doe |
| Organization | Text | Acme Corp |
| Action | Badge | Updated |
| Entity type | Badge | Invoice |
| Entity ID | Text | INV-2026-001 |
| Old values | JSON | {status: "draft", total: 1000} |
| New values | JSON | {status: "issued", total: 1200} |
| IP address | Text | 192.168.1.100 |
| User agent | Text | Mozilla/5.0... |
| Correlation ID | Text | uuid-v4 |

---

## 6. EvidenceVault Layout

| Section | Position | Size | Description |
|---------|----------|------|-------------|
| Evidence categories | Left | 20% width | Invoices, payments, contracts, etc. |
| Evidence list | Main | 60% width | Evidence items with metadata |
| Evidence detail | Right | 20% width | Document preview and compliance info |

---

## 7. Evidence Categories

| Category | Icon | Description | Retention |
|----------|------|-------------|-----------|
| Invoices | File-text | All issued invoices | 7 years |
| Payments | Credit-card | All payment records | 7 years |
| Contracts | File | Signed contracts | 7 years |
| Tax documents | File | GST returns, tax filings | 7 years |
| Audit reports | File | Compliance audit reports | 7 years |
| Communication | Mail | Customer communications | 3 years |

---

## 8. Evidence Item Detail

| Field | Format | Example |
|-------|--------|---------|
| Evidence ID | Text | uuid-v4 |
| Category | Badge | Invoice |
| Document | File link | INV-2026-001.pdf |
| Uploaded at | DateTime | Dec 15, 2026 |
| Uploaded by | Text | John Doe |
| Compliance status | Badge | Compliant / Non-compliant |
| Retention until | Date | Dec 15, 2033 |
| Access log | List | Who accessed and when |

---

## 9. Compliance Dashboard

| Metric | Format | Example |
|--------|--------|---------|
| Compliance score | Percentage | 98% |
| Overdue retention | Count | 0 |
| Missing documents | Count | 2 |
| Pending audits | Count | 1 |
| Last audit date | Date | Nov 1, 2026 |

---

## 10. Export Options

| Format | Use Case | Frequency |
|--------|----------|-----------|
| PDF | Compliance reports | On-demand |
| CSV | Data analysis | On-demand |
| JSON | System integration | On-demand |
| ZIP | Full evidence package | On-demand |

---

## 11. Database Implementation Plan

No database changes required for EvidenceVault design.

---

## 12. API Implementation Plan

No API changes required for EvidenceVault design.

---

## 13. Non-negotiable constraints

1. All audit data scoped to current organization
2. Audit log append-only (no edits/deletes)
3. All audit events include correlation IDs
4. Evidence retention periods configurable
5. Access to audit data restricted to authorized roles

---

## 14. Immediate Next Steps

1. Implement audit event list component
2. Create event detail modal
3. Implement EvidenceVault category navigation
4. Add compliance dashboard
5. Implement export functionality
6. Obtain design sign-off on EvidenceVault interface