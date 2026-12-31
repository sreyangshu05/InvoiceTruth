# P19-025 to P19-030 — Customer Billing & Invoicing

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompts:** P19-025 to P19-030  
**Status:** ✅ Implemented  
**Source:** `backend/src/invoicetruth/billing/service/invoice_service.py`, `tax_service.py`

## P19-025 — Billing Account Management

| Capability | Status | Details |
|------------|--------|---------|
| Legal business name | ✅ | `BillingAccount.legal_name` |
| Billing address | ✅ | `BillingAccount.billing_address` JSONB |
| Country | ✅ | In billing address |
| Tax registration | ✅ | `BillingAccount.tax_id` (GSTIN/VAT/EIN) |
| Billing contact | ✅ | Via billing address |
| Invoice email | ✅ | Via billing address |
| Currency | ✅ | `BillingAccount.default_currency` |
| Tax configuration | ✅ | `BillingAccount.tax_config` JSONB |
| Billing preferences | ✅ | Via billing account |

## P19-026 — Invoice Generation Engine

| Capability | Status | Details |
|------------|--------|---------|
| Subscription invoices | ✅ | `generate_subscription_invoice()` |
| Renewal invoices | ✅ | Via renewal process |
| Usage invoices | ✅ | Usage aggregates → invoice lines |
| Proration invoices | ✅ | Via subscription changes |
| One-time charges | ✅ | Via invoice line items |
| Credits | ✅ | Credit notes |
| Adjustments | ✅ | Billing adjustments |
| Discounts | ✅ | Discount entity applied |
| Taxes | ✅ | Tax calculation service |
| Deterministic invoice numbers | ✅ | `INV-{year}-{seq:06d}` |
| Invoice snapshots | ✅ | Immutable after issuance |

## P19-027 — Invoice Line Item & Financial Calculation

| Capability | Status | Details |
|------------|--------|---------|
| Quantity | ✅ | `InvoiceLine.quantity` (Decimal) |
| Unit price | ✅ | `InvoiceLine.unit_price` |
| Discounts | ✅ | `InvoiceLine.discount_amount` / `discount_rate` |
| Taxable amount | ✅ | `InvoiceTax.taxable_amount` |
| Tax rate | ✅ | `InvoiceLine.tax_rate` |
| Tax amount | ✅ | `InvoiceLine.tax_amount` |
| Subtotal | ✅ | `Invoice.subtotal` |
| Credits | ✅ | Credit note applications |
| Total | ✅ | `Invoice.total_amount` |
| Amount paid | ✅ | `Invoice.amount_paid` |
| Outstanding balance | ✅ | `Invoice.amount_due` |
| Decimal-safe arithmetic | ✅ | `Numeric(19, 4)` + `ROUND_HALF_UP` |
| Rounding policy | ✅ | `ROUND_HALF_UP`, 4 decimal places |

## P19-028 — Tax Calculation & Jurisdiction

| Capability | Status | Details |
|------------|--------|---------|
| Seller jurisdiction | ✅ | `TaxConfiguration.tax_jurisdiction` |
| Customer jurisdiction | ✅ | `TaxConfiguration.place_of_supply` |
| Customer type | ✅ | `TaxConfiguration.tax_exempt` |
| Product classification | ✅ | `Price.tax_code` / GST supply type |
| Tax registration | ✅ | `TaxConfiguration.gstin` |
| Place-of-supply rules | ✅ | CGST/SGST/IGST split by state |
| GSTIN collection & validation | ✅ | Format regex validation |
| CGST/SGST/IGST treatment | ✅ | `TaxService.get_gst_rate()` |
| HSN/SAC classification | ✅ | `TaxRate.hsn_code` / `sac_code` |
| Tax invoice requirements | ✅ | PDF includes tax breakdown |
| Credit/debit note handling | ✅ | CreditNote entity |

**India GST:** Intra-state → CGST + SGST; Inter-state → IGST; Exports/SEZ → 0%.

**Disclaimer:** Tax configuration requires appropriate professional review before production use.

## P19-029 — Invoice PDF Generation

| Capability | Status | Details |
|------------|--------|---------|
| InvoiceTruth branding | ✅ | Logo, tagline, colors |
| Seller details | ✅ | InvoiceTruth info |
| Customer billing details | ✅ | From billing account |
| Invoice number | ✅ | Displayed |
| Issue date | ✅ | Displayed |
| Due date | ✅ | Displayed |
| Billing period | ✅ | Displayed |
| Line items | ✅ | Table with qty, price, amount |
| Tax breakdown | ✅ | CGST/SGST/IGST breakdown |
| Total amount | ✅ | Displayed |
| Payment status | ✅ | Displayed |
| Legal information | ✅ | Footer disclaimer |
| Secure downloads | ✅ | Authenticated endpoint |
| No public permanent URLs | ✅ | Requires auth |

## P19-030 — Invoice Delivery & Reminders

| Capability | Status | Details |
|------------|--------|---------|
| Invoice issuance notification | ⚠️ | Service ready, Phase 18 integration pending |
| Payment confirmation | ⚠️ | Service ready, Phase 18 integration pending |
| Upcoming renewal reminder | ✅ | `send_upcoming_renewal_notice()` |
| Overdue invoice reminder | ✅ | `send_payment_reminder()` |
| Failed payment notification | ⚠️ | Via dunning service |
| Credit note notification | ⚠️ | Service ready |
| Billing adjustment notification | ⚠️ | Service ready |
| Customer billing history | ✅ | `list_invoices()` / `get_invoice_detail()` |

## API Endpoints

- `POST/GET /api/v1/billing/invoices`
- `GET /api/v1/billing/invoices/{id}`
- `GET /api/v1/billing/invoices/{id}/detail`
- `GET /api/v1/billing/invoices/{id}/pdf`
- `POST /api/v1/billing/invoices/{id}/mark-paid`
- `POST /api/v1/billing/invoices/{id}/void`
- `POST /api/v1/billing/invoices/{id}/credit-note`
- `POST /api/v1/billing/tax/config`
- `POST /api/v1/billing/tax/calculate`
- `POST /api/v1/billing/tax/calculate-gst`
- `POST /api/v1/billing/tax/gstin/verify`
