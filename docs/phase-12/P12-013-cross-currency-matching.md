# P12-013 — Cross-Currency Matching

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-013  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Cross-Currency Assessment

InvoiceTruth foundation layer supports:

- Currency codes (ISO 4217, String(3)) on all monetary fields
- Monetary fields use `Numeric(19,4)` for decimal safety
- Reconciliation matching engine (from P12-003)
- Multi-entity reconciliation (from P12-012)

**Gap:** No cross-currency matching exists. Phase 12-013 must define currency conversion and matching across different currencies.

---

## 2. Cross-Currency Matching Overview

Cross-currency matching allows reconciling documents and transactions in different currencies using configurable exchange rates.

---

## 3. Currency Model

| Field | Type | Constraints |
|-------|------|-------------|
| `code` | String(3) | Primary key, ISO 4217 |
| `name` | String(100) | Currency name |
| `symbol` | String(10) | Currency symbol |
| `decimal_places` | Integer | Default 2 |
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

## 6. Cross-Currency Match Tolerance

| Tolerance Type | Default Value | Configurable |
|----------------|---------------|--------------|
| Amount tolerance (after conversion) | 2% | Yes |
| Rate tolerance | 0.5% | Yes |
| Date tolerance for rate | 30 days | Yes |

---

## 7. Matching Across Currencies

| Scenario | Match Logic |
|----------|-------------|
| PO in INR → Invoice in USD | Convert invoice to INR using rate on invoice date, compare |
| Bank credit in USD → Invoice in INR | Convert bank credit to INR using rate on transaction date, compare |
| Delivery in EUR → Invoice in GBP | Convert delivery to GBP using rate on delivery date, compare |
| Multi-currency bank account | Convert all transactions to organization's base currency |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_currencies` | Currency definitions |
| `reconciliation_exchange_rates` | Exchange rate history |
| `reconciliation_currency_conversions` | Conversion history for audit |

### 8.2 Indexes / Constraints

- Index on `(from_currency, to_currency, effective_date)` for rate lookups
- Index on `is_active` for active currency queries
- Foreign key: `from_currency` → `reconciliation_currencies.code`
- Foreign key: `to_currency` → `reconciliation_currencies.code`
- Unique constraint on `(from_currency, to_currency, effective_date, rate_type)`
- Check constraint on rate (> 0)
- Check constraint on currency format (^[A-Z]{3}$)

---

## 9. API Implementation Plan

### 9.1 Endpoint Groups

- `GET/POST /api/v1/reconciliation/currencies` — Currency CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/currencies/{code}` — Currency detail
- `GET/POST /api/v1/reconciliation/exchange-rates` — Exchange rate CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/exchange-rates/{id}` — Exchange rate detail
- `POST /api/v1/reconciliation/exchange-rates/convert` — Convert amount
- `GET /api/v1/reconciliation/exchange-rates/history` — Rate history
- `POST /api/v1/reconciliation/matches/cross-currency` — Cross-currency matching

### 9.2 Authorization

All endpoints require authenticated session + organization context + `reconciliation.read` or `reconciliation.manage` capability.

---

## 10. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| P12-003 | 3-way matching | Matching logic implemented |
| P12-004 | Bank reconciliation | Bank matching implemented |
| P12-005 | Duplicate detection | Duplicate detection working |
| P12-006 | Confidence scoring | Confidence scores calculated |
| P12-007 | Auto-matching rules | Rules engine implemented |
| P12-008 | Manual review | Review UI implemented |
| P12-009 | Match override | Override functionality |
| P12-010 | State machine | State machine tested |
| P12-011 | Audit trail | Audit logging |
| P12-012 | Multi-entity | Cross-org support |
| **P12-013** | Cross-currency matching | Currency conversion implemented; cross-currency matching |
| P12-014 | Partial payments | Partial payments |
| P12-015 | Installments | Installment support |
| P12-016 | Credit notes | Credit notes |
| P12-017 | Refunds | Refunds |
| P12-018 | Reporting | Reports generated |
| P12-019 | Performance | Performance optimized |
| P12-020 | Security | Security hardened |
| P12-021 | Testing | Full test suite |
| P12-022 | PayMatch integration | Integration verified |
| P12-023 | API design | APIs documented |
| P12-024 | Database schema | Schema migrated |
| P12-025 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,6)` for rates, `Numeric(19,4)` for amounts
2. All currency codes must be ISO 4217 (String(3))
3. Exchange rates must be configurable — never hardcoded
4. Currency conversion must be auditable with rate, date, source
5. Reconciliation and PayMatch records must never be conflated
6. Tenant isolation on all currency queries
7. Rate staleness must be tracked and flagged

---

## 9. Immediate Next Steps

1. Review currency model with stakeholders
2. Implement currency and exchange rate CRUD
3. Create currency conversion service
4. Add cross-currency matching logic
5. Implement rate staleness monitoring
6. Create currency conversion audit trail
7. Obtain sign-off on cross-currency design