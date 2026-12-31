# P01-030 — Invoice PDF Generation & Delivery

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-030  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Invoice PDF Assessment

InvoiceTruth foundation layer supports invoice PDF through:

- Invoice generation framework
- Document storage infrastructure
- Notification foundation (Phase 18)

---

## 2. Invoice PDF Requirements

| ID | Requirement |
|----|-------------|
| PDF-01 | Real PDF generation (not text placeholder) |
| PDF-02 | Invoice branding (logo, colors) |
| PDF-03 | Line item breakdown with tax |
| PDF-04 | Payment terms and due date |
| PDF-05 | Bank/payment details for remittance |
| PDF-06 | PDF download via API |
| PDF-07 | PDF delivery via email |
| PDF-08 | PDF storage in object storage |
| PDF-09 | Tenant isolation on all PDF data |

---

## 3. PDF Template Structure

| Section | Content |
|---------|---------|
| Header | Company logo, invoice title, invoice number |
| From | InvoiceTruth billing details |
| To | Customer billing details |
| Invoice Info | Invoice number, date, due date, currency |
| Line Items | Description, quantity, unit price, tax, total |
| Summary | Subtotal, tax, grand total |
| Payment | Bank details, payment instructions, terms |
| Footer | Terms and conditions, contact info |

---

## 4. PDF Delivery Methods

| Method | Description | Configuration |
|--------|-------------|---------------|
| Email | Send PDF as attachment | Configurable recipients |
| Download | API endpoint for PDF download | Always available |
| Object Storage | Store PDF in S3-compatible storage | Configurable bucket |
| Webhook | Notify external system of PDF ready | Configurable URL |

---

## 5. PDF Storage Schema

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `invoice_id` | UUID | FK to invoices.id |
| `storage_url` | String(500) | Object storage URL |
| `file_size` | Integer | PDF file size in bytes |
| `generated_at` | DateTime(timezone=True) | Generation timestamp |
| `download_count` | Integer | Number of downloads |

---

## 6. Database Implementation Plan

### 6.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for invoice PDF.

### 6.2 New tables needed

| Table | Purpose |
|-------|---------|
| `invoice_pdfs` | PDF generation tracking |

### 6.3 Indexes / constraints

- Index on `invoice_id` for PDF lookups
- Foreign key: `invoice_id` → `invoices.id`

---

## 7. API Implementation Plan

### 7.1 Endpoint groups

- `GET /api/v1/billing/invoices/{id}/pdf` — Download invoice PDF
- `POST /api/v1/billing/invoices/{id}/pdf/generate` — Generate PDF
- `POST /api/v1/billing/invoices/{id}/pdf/deliver` — Deliver PDF via email
- `GET /api/v1/billing/invoices/{id}/pdf/history` — PDF generation history

### 7.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` capability.

---

## 8. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 to P01-024 | Usage metering complete | Usage events flowing; dashboards working |
| P01-025 to P01-026 | Billing integration contracts | Provider abstraction; webhook processing |
| P01-027 | Billing accounts | Billing account per organization |
| P01-028 | Invoice generation | Invoices generated; PDFs real; tax configurable |
| P01-029 | Invoice tax configuration | GSTIN validation; CGST/SGST/IGST split |
| **P01-030** | Invoice PDF generation & delivery | Real PDF generation; email delivery |
| P01-031 to P01-036 | Billing continued | Payments, refunds, ledger, dunning |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Real PDF generation (not text placeholder).
5. PDF delivery via notifications (Phase 18 integration).
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Implement real PDF generation (reportlab or similar)
2. Create PDF template with branding support
3. Add PDF storage in object storage
4. Integrate with notification system for email delivery
5. Add PDF download endpoint with authorization