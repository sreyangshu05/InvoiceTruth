# P13-008 — Dispute SLA Tracking

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-008  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current SLA Tracking Assessment

InvoiceTruth foundation layer supports:

- Dispute case management (from P13-004)
- Investigation workflow (from P13-005)
- Resolution management (from P13-006)
- Escalation management (from P13-007)
- Background job infrastructure for SLA workers

**Gap:** No SLA tracking system exists. Phase 13-008 must define SLA configuration, tracking, and breach handling.

---

## 2. SLA Tracking Overview

SLA (Service Level Agreement) tracking monitors dispute resolution times against configurable targets and triggers escalation when SLAs are at risk or breached.

---

## 3. SLA Configuration Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `dispute_type` | String(50) | Type of dispute |
| `priority` | String(20) | Priority level |
| `sla_hours` | Integer | SLA resolution time in hours |
| `escalation_hours` | Integer | Escalation time in hours |
| `warning_hours` | Integer | Warning time before SLA breach |
| `is_active` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 4. Default SLA Configuration

| Priority | SLA Hours | Escalation Hours | Warning Hours |
|----------|-----------|------------------|---------------|
| Critical | 4 | 2 | 3 |
| High | 24 | 12 | 20 |
| Medium | 72 | 48 | 60 |
| Low | 168 | 120 | 144 |

**Rule:** All SLA values are configurable per organization — never hardcoded.

---

## 5. SLA States

| State | Description |
|-------|-------------|
| `on_track` | Dispute within SLA |
| `at_risk` | Dispute within warning period |
| `breached` | Dispute past SLA deadline |
| `resolved` | Dispute resolved within SLA |
| `breached_resolved` | Dispute resolved after SLA breach |

---

## 6. SLA Calculation

| Aspect | Rule |
|--------|------|
| SLA start | Dispute case creation time |
| SLA pause | When waiting for customer response |
| SLA resume | When customer responds |
| SLA stop | When dispute resolved |
| Business hours | Optional: calculate only during business hours |
| Holidays | Optional: exclude holidays from calculation |

---

## 7. SLA Monitoring Jobs

| Job | Frequency | Description |
|-----|-----------|-------------|
| SLA check | Every 15 minutes | Check all open disputes for SLA status |
| Warning notification | Every 15 minutes | Notify when dispute enters warning period |
| Breach notification | Every 15 minutes | Notify when SLA breached |
| Escalation trigger | Every 15 minutes | Trigger escalation for breached SLAs |
| SLA report | Daily | Generate daily SLA compliance report |

---

## 8. SLA Breach Handling

| Action | Description | Recipient |
|--------|-------------|-----------|
| Warning notification | Notify investigator of upcoming breach | Investigator, Manager |
| Breach notification | Notify of SLA breach | Investigator, Manager, Dispute Manager |
| Auto-escalation | Escalate to next level | Next level authority |
| Customer notification | Notify customer of delay | Customer |
| Management report | Daily SLA compliance report | Dispute Manager, Owner |

---

## 9. Database Implementation Plan

### 9.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_sla_configs` | SLA configuration per organization |
| `dispute_sla_events` | SLA event log |

### 9.2 Indexes / Constraints

- Index on `(organization_id, dispute_type, priority)` for config queries
- Index on `is_active` for active config queries
- Index on `(dispute_case_id, event_type)` for event queries
- Index on `created_at` for time-based queries
- Foreign key: `organization_id` → `organizations.id`
- Unique constraint on `(organization_id, dispute_type, priority)`

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET/POST /api/v1/disputes/sla-configs` — SLA config CRUD
- `GET/PUT/DELETE /api/v1/disputes/sla-configs/{id}` — SLA config detail
- `GET /api/v1/disputes/sla-status/{case_id}` — Get SLA status for case
- `GET /api/v1/disputes/sla/breached` — List breached SLAs
- `GET /api/v1/disputes/sla/at-risk` — List at-risk SLAs
- `GET /api/v1/disputes/sla/report` — SLA compliance report
- `POST /api/v1/disputes/sla/pause/{case_id}` — Pause SLA clock
- `POST /api/v1/disputes/sla/resume/{case_id}` — Resume SLA clock

### 10.2 Authorization

All endpoints require authenticated session + organization context + `dispute.read` or `dispute.manage` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P13-001 | Blueprint | Blueprint documented |
| P13-002 | Domain model | Domain models defined |
| P13-003 | Exception detection | Exception detection implemented |
| P13-004 | Dispute creation | Dispute creation implemented |
| P13-005 | Investigation workflow | Investigation workflow implemented |
| P13-006 | Resolution management | Resolution implemented |
| P13-007 | Escalation management | Escalation implemented |
| **P13-008** | SLA tracking | SLA tracking implemented; breach handling working |
| P13-009 | Evidence management | Evidence management implemented |
| P13-010 | Communication management | Communication implemented |
| P13-011 | Approval workflow | Approval workflow implemented |
| P13-012 | Dispute reporting | Reports generated |
| P13-013 | Dispute security | Security hardened |
| P13-014 | Dispute testing | Full test suite |
| P13-015 | Dispute API | APIs documented |
| P13-016 | Dispute schema | Schema migrated |
| P13-017 | Multi-tenant | Tenant isolation verified |
| P13-018 | Performance | Performance optimized |
| P13-019 | Integration | Integration with reconciliation verified |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. SLA values are configurable per organization — never hardcoded
3. SLA tracking is server-side enforced
4. Reconciliation and PayMatch SLA records must never be conflated
5. All SLA actions must be auditable with actor, timestamp, reason
6. Tenant isolation on all SLA queries
7. SLA clock can be paused/resumed for valid reasons only

---

## 9. Immediate Next Steps

1. Review SLA configuration with stakeholders
2. Implement SLA config CRUD
3. Add SLA calculation engine
4. Create SLA monitoring background jobs
5. Implement SLA breach notification system
6. Add SLA pause/resume functionality
7. Create SLA compliance dashboard
8. Obtain sign-off on SLA design