# P14-012 — Multi-Currency Reporting

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-012  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Multi-Currency Assessment

InvoiceTruth foundation layer supports:

- Currency codes (ISO 4217, String(3)) on all monetary fields
- Monetary fields use `Numeric(19,4)` for decimal safety
- Exchange rate models from Phase 12
- Currency conversion logic from Phase 12

**Gap:** No multi-currency reporting system exists. Phase 14-012 must define multi-currency reporting capabilities.

---

## 2. Multi-Currency Reporting Overview

Multi-currency reporting allows organizations to view financial data in multiple currencies, with automatic conversion using configurable exchange rates.

---

## 3. Currency Model

| Field | Type | Constraints |
|-------|------|-------------|
| `code` | String(3) | Primary key, ISO 4217 |
| `name` | String(100) | Currency name |
| `symbol` | String(10) | Currency symbol |
| `decimal_places` | Integer | Default 2 |
| `is_base_currency` | Boolean | Default false |
| `is_active` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 4. Exchange Rate Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `from_currency` | String(3) | FK to currencies.code |
| `to_currency` | String(3) | FK to currencies.code |
| `rate` | Numeric(19,6) | Exchange rate |
| `rate_type` | String(50) | spot, forward, average, custom |
| `effective_date` | DateTime(timezone=True) | Rate effective date |
| `expiry_date` | DateTime(timezone=True) | Rate expiry date |
| `source` | String(100) | Rate source (ECB, RBI, custom, etc.) |
| `is_active` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 5. Currency Conversion Logic

| Aspect | Rule |
|--------|------|
| Conversion formula | `amount_in_target = amount_in_source × exchange_rate` |
| Rounding | Round to currency's decimal places (default 2) |
| Rate selection | Use rate effective on transaction date |
| Fallback rate | Use most recent rate if no date-specific rate |
| Rate staleness | Flag rates older than configurable threshold |

---

## 6. Multi-Currency Reporting Views

| View | Description |
|------|-------------|
| Transaction currency | Report in original transaction currency |
| Reporting currency | Report in organization's reporting currency |
| Base currency | Report in organization's base currency |
| Multiple currencies | Show side-by-side in multiple currencies |

---

## 7. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_currencies` | Currency definitions |
| `financial_exchange_rates` | Exchange rate history |
| `financial_currency_conversions` | Conversion history for audit |

### 8.2 Indexes / Constraints

- Index on `(from_currency, to_currency, effective_date)` for rate lookups
- Index on `is_active` for active currency queries
- Foreign key: `from_currency` → `financial_currencies.code`
- Foreign key: `to_currency` → `financial_currencies.code`
- Unique constraint on `(from_currency, to_currency, effective_date, rate_type)`
- Check constraint on rate (> 0)
- Check constraint on currency format (^[A-Z]{3}$)

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/currencies` | Currency CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/currencies/{code}` | Currency detail | financial.read / financial.configure |
| GET/POST | `/api/v1/financial/exchange-rates` | Exchange rate CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/exchange-rates/{id}` | Exchange rate detail | financial.read / financial.configure |
| POST | `/api/v1/financial/exchange-rates/convert` | Convert amount | financial.read |
| GET | `/api/v1/financial/exchange-rates/history` | Rate history | financial.read |
| GET | `/api/v1/financial/reports/multi-currency` | Multi-currency report | financial.read |
| POST | `/api/v1/financial/reports/multi-currency/generate` | Generate multi-currency report | financial.read |

### 10.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` or `financial.configure` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P14-001 | Blueprint | Blueprint documented |
| P14-002 | Domain model | Domain models defined |
| P14-003 | Revenue analytics | Revenue analytics implemented |
| P14-004 | Cash flow visibility | Cash flow implemented |
| P14-005 | KPI dashboards | KPI dashboards implemented |
| P14-006 | Custom report builder | Report builder implemented |
| P14-007 | Scheduled reports | Scheduled reports implemented |
| P14-008 | Data export | Export implemented |
| P14-009 | Vendor/customer analytics | Analytics implemented |
| P14-010 | Tax reporting | Tax reports implemented |
| P14-011 | Compliance reporting | Compliance reports implemented |
| **P14-012** | Multi-currency reporting | Multi-currency reporting implemented |
| P14-013 | Real-time vs batch | Real-time + batch implemented |
| P14-014 | Data retention | Retention implemented |
| P14-015 | Financial security | Security hardened |
| P14-016 | Financial testing | Full test suite |
| P14-017 | Financial API | APIs documented |
| P14-018 | Financial schema | Schema migrated |
| P14-019 | Multi-tenant | Tenant isolation verified |
| P14-020 | Performance | Performance optimized |
| P14-021 | Integration | Integration with BusinessPulse verified |
| P14-022 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,6)` for rates, `Numeric(19,4)` for amounts
2. All currency codes must be ISO 4217 (String(3))
3. Exchange rates must be configurable — never hardcoded
4. Currency conversion must be auditable with rate, date, source
5. Reconciliation and PayMatch multi-currency data must never be conflated
6. Tenant isolation on all currency queries
7. Rate staleness must be tracked and flagged

---

## 9. Immediate Next Steps

1. Review currency model with stakeholders
2. Implement currency and exchange rate CRUD
3. Create currency conversion service
4. Add cross-currency reporting logic
5. Implement rate staleness monitoring
6. Create currency conversion audit trail
7. Obtain sign-off on multi-currency reporting design