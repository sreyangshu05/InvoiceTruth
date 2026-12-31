# P14-021 — BusinessPulse Integration

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-021  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current BusinessPulse Integration Assessment

InvoiceTruth foundation layer supports:

- Phase 15 (BusinessPulse) — Complete (business intelligence module)
- Phase 14 (Financial Intelligence & Reporting) — In progress
- IntegrationHub contracts (from Phase 01)
- Shared contracts infrastructure

**Gap:** No integration between Phase 14 financial intelligence and Phase 15 BusinessPulse exists. Phase 14-021 must define the integration contract.

---

## 2. Integration Overview

Phase 14 financial intelligence feeds data into Phase 15 BusinessPulse for advanced business intelligence, predictive analytics, and executive dashboards.

---

## 3. Data Exchange (Financial Intelligence → BusinessPulse)

| Data Element | Purpose | Direction | Frequency |
|--------------|---------|-----------|-----------|
| MRR/ARR metrics | Recurring revenue data | Outbound | Real-time webhook |
| Revenue by segment | Customer segment revenue | Outbound | Daily sync |
| Cash flow data | Cash position and flow | Outbound | Daily sync |
| Tax liability data | Tax liability information | Outbound | Monthly sync |
| Compliance data | Compliance status | Outbound | Monthly sync |
| Financial KPIs | Key financial indicators | Outbound | Real-time webhook |

---

## 4. Data Exchange (BusinessPulse → Financial Intelligence)

| Data Element | Purpose | Direction | Frequency |
|--------------|---------|-----------|-----------|
| Business forecasts | Revenue and cash flow forecasts | Inbound | Daily sync |
| Business alerts | Business intelligence alerts | Inbound | Real-time webhook |
| Business insights | AI-driven insights | Inbound | Daily sync |

---

## 5. Integration Architecture

```
InvoiceTruth Billing ←→ InvoiceTruth Financial Intelligence (Phase 14)
       │                              │
       │ (financial data feed)        │ (data integration)
       ▼                              ▼
BusinessPulse (Phase 15) ←→ Business Intelligence & Analytics
```

---

## 6. Webhook Events (Financial Intelligence → BusinessPulse)

| Event | Payload | Trigger |
|-------|---------|---------|
| `financial.mrr.updated` | mrr_value, period | MRR recalculated |
| `financial.revenue.updated` | revenue_data, period | Revenue updated |
| `financial.cash_flow.updated` | cash_flow_data, period | Cash flow updated |
| `financial.tax.liability` | tax_liability_data, period | Tax liability calculated |
| `financial.compliance.status` | compliance_status, period | Compliance status changed |
| `financial.kpi.updated` | kpi_data, period | KPI metrics updated |

---

## 7. Webhook Events (BusinessPulse → Financial Intelligence)

| Event | Payload | Trigger |
|-------|---------|---------|
| `businesspulse.forecast.updated` | forecast_data, period | Forecast updated |
| `businesspulse.alert.created` | alert_data, severity | Business alert created |
| `businesspulse.insight.created` | insight_data, type | Business insight created |

---

## 8. Webhook Security

| Control | Description |
|---------|-------------|
| HMAC-SHA256 signature | Verify webhook authenticity |
| Idempotency keys | Prevent duplicate processing |
| Replay protection | Reject already-processed events |
| Ordering | Process events in sequence |
| Dead letter queue | Failed webhooks retried |

---

## 9. Database Implementation Plan

### 9.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_businesspulse_sync` | BusinessPulse sync state |
| `financial_businesspulse_events` | BusinessPulse event log |

### 9.2 Sync State Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `entity_type` | String(50) | revenue, cash_flow, tax, compliance, kpi |
| `entity_id` | UUID | Entity ID |
| `last_synced_at` | DateTime(timezone=True) | Last sync timestamp |
| `sync_status` | String(20) | pending, synced, failed |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 9.3 Indexes / Constraints

- Index on `(organization_id, sync_status)` for sync queries
- Index on `entity_type`, `entity_id` for entity lookups
- Foreign key: `organization_id` → `organizations.id`
- Unique constraint on `(organization_id, entity_type, entity_id)`

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/financial/businesspulse/sync-status` | Get sync status | financial.read |
| POST | `/api/v1/financial/businesspulse/sync` | Trigger sync | financial.configure |
| GET | `/api/v1/financial/businesspulse/events` | List events | financial.read |
| POST | `/api/v1/webhooks/businesspulse` | BusinessPulse webhook (inbound) | HMAC-SHA256 |
| POST | `/api/v1/webhooks/invoice-truth-financial` | InvoiceTruth webhook (outbound) | HMAC-SHA256 |

### 10.2 Authorization

- Outbound webhooks: Server-to-server, signature verification
- Inbound webhooks: HMAC-SHA256 signature verification
- Sync status: `financial.read` capability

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
| P14-012 | Multi-currency reporting | Multi-currency implemented |
| P14-013 | Real-time vs batch | Real-time + batch implemented |
| P14-014 | Data retention | Retention implemented |
| P14-015 | Financial security | Security hardened |
| P14-016 | Financial testing | Full test suite |
| P14-017 | Financial API | APIs documented |
| P14-018 | Financial schema | Schema migrated |
| P14-019 | Multi-tenant | Tenant isolation verified |
| P14-020 | Performance | Performance optimized |
| **P14-021** | BusinessPulse integration | Integration contract defined; webhook security |
| P14-022 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. Reconciliation and PayMatch financial data must never be conflated
3. BusinessPulse and InvoiceTruth financial data must never be conflated
4. Webhook signature verification mandatory
5. Idempotency keys on all webhook processing
6. All integration actions must be auditable

---

## 9. Immediate Next Steps

1. Review BusinessPulse integration contract with stakeholders
2. Implement webhook endpoints (inbound and outbound)
3. Add HMAC-SHA256 signature verification
4. Create sync state tracking
5. Implement idempotency key processing
6. Add dead letter queue for failed webhooks
7. Obtain sign-off on BusinessPulse integration design