# P13-010 — Dispute Communication Management

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-010  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Current Communication Assessment

InvoiceTruth foundation layer supports:

- Notification infrastructure (from Phase 18)
- Email/SMS/WhatsApp notification providers
- Dispute case management (from P13-004)
- Audit logging for all changes

**Gap:** No dispute communication management system exists. Phase 13-010 must define communication tracking and templates for dispute cases.

---

## 2. Communication Management Overview

Communication management tracks all communications related to dispute cases — emails, phone calls, chat messages, and letters — sent to and from customers, vendors, and internal stakeholders.

---

## 3. Communication Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dispute_case_id` | UUID | FK to dispute_cases.id |
| `communication_type` | String(50) | Not nullable |
| `direction` | String(20) | Not nullable |
| `subject` | String(255) | Communication subject |
| `content` | Text | Communication content |
| `sent_by` | UUID | FK to users.id |
| `sent_to` | String(255) | Recipient |
| `sent_at` | DateTime(timezone=True) | Default now |
| `delivery_status` | String(50) | sent, delivered, read, failed |
| `template_id` | UUID | Reference to template |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 4. Communication Types

| Type | Description | Channels |
|------|-------------|----------|
| Dispute notification | Notify customer of dispute | Email, SMS |
| Investigation update | Update on investigation status | Email, Phone |
| Resolution notification | Notify of resolution | Email, SMS |
| Escalation notification | Notify of escalation | Email, SMS, Phone |
| Information request | Request additional information | Email, Phone |
| Settlement offer | Offer settlement to customer | Email, Letter |
| Closure notification | Notify of dispute closure | Email, SMS |

---

## 5. Communication Directions

| Direction | Description |
|-----------|-------------|
| Inbound | Communication received from customer/vendor |
| Outbound | Communication sent to customer/vendor |
| Internal | Communication between internal staff |

---

## 6. Communication Templates

| Template | Variables | Channels |
|----------|-----------|----------|
| Dispute opened | case_number, dispute_type, disputed_amount, due_date | Email, SMS |
| Investigation started | case_number, investigator_name, estimated_completion | Email |
| Resolution offered | case_number, resolution_type, resolution_amount, deadline | Email, SMS |
| Dispute resolved | case_number, resolution_type, resolved_amount | Email, SMS |
| Dispute rejected | case_number, rejection_reason | Email |
| Escalation notice | case_number, escalation_level, escalated_to | Email, SMS |
| Information request | case_number, requested_info, deadline | Email, SMS |

---

## 7. Communication Template Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `template_name` | String(255) | Not nullable |
| `template_type` | String(50) | Not nullable |
| `channel` | String(20) | email, sms, letter |
| `subject_template` | String(255) | Subject line template |
| `body_template` | Text | Body template with variables |
| `is_active` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_communications` | Communication logs |
| `dispute_communication_templates` | Communication templates |

### 8.2 Indexes / Constraints

- Index on `dispute_case_id` for case lookups
- Index on `communication_type` for type-based queries
- Index on `direction` for direction-based queries
- Index on `sent_at` for time-based queries
- Index on `template_id` for template lookups
- Foreign key: `dispute_case_id` → `dispute_cases.id`
- Foreign key: `sent_by` → `users.id`
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `template_id` → `dispute_communication_templates.id`

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET/POST /api/v1/disputes/communications` — Communication CRUD
- `GET/PUT/DELETE /api/v1/disputes/communications/{id}` — Communication detail
- `POST /api/v1/disputes/communications/{id}/send` — Send communication
- `GET /api/v1/disputes/communications/by-case/{case_id}` — Communications by case
- `GET /api/v1/disputes/communications/by-type/{type}` — Communications by type
- `GET/POST /api/v1/disputes/communication-templates` — Template CRUD
- `GET/PUT/DELETE /api/v1/disputes/communication-templates/{id}` — Template detail
- `POST /api/v1/disputes/communication-templates/{id}/render` — Render template with variables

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
| P13-008 | SLA tracking | SLA tracking implemented |
| P13-009 | Evidence management | Evidence management implemented |
| **P13-010** | Communication management | Communication implemented; templates working |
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
2. All communication actions must be auditable with actor, timestamp, direction
3. Communication content must not contain sensitive data (PII, card numbers, CVV)
4. Reconciliation and PayMatch communication records must never be conflated
5. Tenant isolation on all communication queries
6. Template variables must be sanitized to prevent injection
7. Delivery status must be tracked for all outbound communications

---

## 9. Immediate Next Steps

1. Review communication types with stakeholders
2. Implement communication CRUD
3. Add communication template management
4. Create template rendering engine
5. Implement notification provider integration (email, SMS)
6. Add delivery status tracking
7. Create communication dashboard
8. Obtain sign-off on communication design