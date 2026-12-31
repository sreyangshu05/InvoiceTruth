# P18-001 — Repository Audit & Notification Infrastructure Implementation Blueprint

**Date:** December 17, 2026  
**Phase:** 18 - Notifications & Communication  
**Prompt:** P18-001

---

## 1. Current Architecture Assessment

### 1.1 Existing Modules Inventory

| Module | Status | Event Generation | Audit Trail | Queue Integration |
|--------|--------|------------------|-------------|-------------------|
| **DocumentHub** | ✅ Complete | `document.uploaded`, `document.scan.completed` | ✅ | ⚠️ Direct service calls |
| **TruthOCR** | ✅ Complete | `extraction.field.*`, `classification.*`, `document.review.*`, `ocr.job.reprocess_triggered` | ✅ | ✅ Job queue |
| **EntityLink** | ✅ Complete | `classification.*`, `document.review.*` | ✅ EntityAuditEvent | ⚠️ Direct service calls |
| **PurchaseVerify** | ✅ Complete | Various verification events | ✅ | ⚠️ Direct service calls |
| **DeliveryProof** | ✅ Complete | `picked_up`, `delivered`, `exception`, `returned`, `delayed` | ✅ DeliveryAuditEvent | ⚠️ Direct service calls |
| **PayMatch** | ✅ Complete | 30+ event types (accounts, payments, reconciliation, fees, chargebacks) | ✅ PaymentAuditEvent | ⚠️ Direct service calls |
| **DiscrepancyIQ** | ✅ Complete | Discrepancy events | ✅ DiscrepancyAuditEvent | ⚠️ Direct service calls |
| **WorkflowFlow** | ✅ Complete | `execution_started`, `task_created`, `approval_requested`, `escalation_triggered`, etc. | ✅ WorkflowAuditEvent | ✅ WorkflowEvent/EventService |
| **EvidenceVault** | ✅ Complete | Evidence operations | ✅ | ⚠️ Direct service calls |
| **BusinessPulse** | ✅ Complete | Analytics events | ✅ | ⚠️ Direct service calls |
| **IntegrationHub** | ✅ Complete | Sync, webhook, OAuth events | ✅ IntegrationAuditEvent | ✅ Job queue |
| **AdminControl** | ✅ Complete | Admin actions, security events | ✅ AdministrativeAuditEvent | ⚠️ Direct service calls |

### 1.2 Existing Infrastructure

#### Job Queue System (`invoicetruth/jobs/`)
- **Job Model**: `jobs` table with idempotency keys, correlation IDs, retry logic, dead-letter queue
- **Outbox Pattern**: `outbox_messages` table for reliable event publication
- **Inbox Pattern**: `inbox_messages` table for idempotent consumption
- **Worker**: Long-running process with `claim_next_job` using `FOR UPDATE SKIP LOCKED`
- **Handlers**: Registry-based dispatch (`HANDLERS` dict in `handlers.py`)

#### Event Infrastructure
- **WorkflowFlow EventService**: Publishes `WorkflowEvent` with idempotency support
- **Module-specific events**: Each module has its own event model (WorkflowEvent, PaymentAuditEvent, etc.)
- **No centralized event bus**: Events are module-specific, not cross-module

#### Email Infrastructure
- **Email Verification**: `EmailVerificationChallenge` model + `issue_email_verification` / `consume_email_verification` workflows
- **No actual email sending**: Challenges are created but not sent via SMTP/API
- **No email templates**: No template management system
- **No provider abstraction**: No email provider adapters

#### Audit Infrastructure
- **Per-module audit events**: Each module has its own audit model
- **AdminControl**: `AdministrativeAuditEvent` for platform-level actions
- **Common patterns**: correlation_id, actor_user_id, before/after state, outcome

#### Authentication & Authorization
- **AuthorizationService**: Capability-based (`has_capability`)
- **Tenant Context**: `set_database_tenant_context` for RLS
- **AdminControl RBAC**: Platform roles/permissions separate from tenant roles

#### Database
- **PostgreSQL**: UUID primary keys, JSONB for flexible payloads
- **RLS-ready**: Schema supports row-level security
- **Migrations**: 26 migrations (latest: 0026_admincontrol.py)

---

## 2. Existing Functionality Inventory

### 2.1 Notification-Relevant Capabilities

| Capability | Status | Location |
|------------|--------|----------|
| User email storage | ✅ | `users.email`, `users.email_lower` |
| Email verification challenges | ✅ | `email_verification_challenges` table |
| Organization invitations | ✅ | `invitations` table + workflows |
| Job queue with retries | ✅ | `jobs`, `outbox_messages`, `inbox_messages` |
| Idempotency keys | ✅ | `Job.idempotency_key`, `InboxMessage.idempotency_key` |
| Correlation IDs | ✅ | `Job.correlation_id`, `OutboxMessage` |
| Dead letter queue | ✅ | `dead_letter_jobs` table |
| Event publishing (workflow) | ✅ | `WorkflowEventRepository`, `EventService` |
| Audit logging | ✅ | Per-module audit models |
| Tenant isolation | ✅ | `organization_id` FKs, tenant context |
| User preferences | ❌ | Not implemented |
| Organization policies | ❌ | Not implemented |
| Template management | ❌ | Not implemented |
| In-app notifications | ❌ | Not implemented |
| Real-time delivery | ❌ | Not implemented |
| Digest/aggregation | ❌ | Not implemented |

### 2.2 Missing Notification Capabilities

1. **Centralized notification creation** - No single service for creating notifications from events
2. **Multi-channel delivery** - Only email verification exists (not sent)
3. **Notification lifecycle management** - No state machine for notifications
4. **User notification preferences** - No preference storage
5. **Organization notification policies** - No policy engine
6. **Template management** - No template system
7. **Email provider abstraction** - No provider adapters
8. **In-app notification center** - No UI or API
9. **Real-time push** - No WebSocket/SSE infrastructure
10. **Delivery tracking** - No provider webhook processing
11. **Bounce/suppression management** - Not implemented
12. **Digests and reminders** - Not implemented
13. **Analytics/metrics** - Not implemented

---

## 3. Integration Dependency Map

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         NOTIFICATION SYSTEM ARCHITECTURE                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  EVENT SOURCES (12 modules)                                                │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐  │
│  │Document │ │ TruthOCR│ │EntityLnk│ │Purchase │ │Delivery │ │ PayMatch│  │
│  │  Hub    │ │         │ │         │ │ Verify  │ │ Proof   │ │         │  │
│  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘  │
│       │           │           │           │           │           │        │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐  │
│  │Discrep- │ │Workflow │ │Evidence │ │Business │ │Integra- │ │ AdminCtl│  │
│  │ancyIQ   │ │ Flow    │ │ Vault   │ │ Pulse   │ │ tionHub │ │         │  │
│  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘  │
│       │           │           │           │           │           │        │
│       └───────────┴───────────┴───────────┴───────────┴───────────┘        │
│                              │                                              │
│                              ▼                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    NOTIFICATION ROUTING ENGINE                      │   │
│  │  • Event → Notification mapping                                    │   │
│  │  • Recipient resolution (user, role, org)                          │   │
│  │  • Channel selection (email, in-app, digest)                       │   │
│  │  • Preference/policy evaluation                                    │   │
│  │  • Priority classification                                         │   │
│  │  • Deduplication & grouping                                        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                              │
│                              ▼                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    NOTIFICATION CREATION SERVICE                    │   │
│  │  • Create Notification record                                      │   │
│  │  • Associate recipients                                            │   │
│  │  • Attach event references                                         │   │
│  │  • Generate deep links                                             │   │
│  │  • Apply policies                                                  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                              │
│              ┌───────────────┼───────────────┐                            │
│              ▼               ▼               ▼                            │
│  ┌──────────────────┐ ┌──────────────┐ ┌──────────────────┐              │
│  │  EMAIL CHANNEL   │ │ IN-APP CHANNEL│ │  DIGEST CHANNEL  │              │
│  │  • Provider      │ │  • API/WS    │ │  • Scheduler     │              │
│  │    adapters      │ │  • Read state│ │  • Aggregation   │              │
│  │  • Templates     │ │  • Deep links│ │  • Delivery      │              │
│  │  • Webhooks      │ │  • Grouping  │ │                  │              │
│  │  • Bounce/suppr  │ │              │ │                  │              │
│  └──────────────────┘ └──────────────┘ └──────────────────┘              │
│              │               │               │                            │
│              └───────────────┼───────────────┘                            │
│                              ▼                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    JOB QUEUE (existing)                             │   │
│  │  • notification.send.email                                          │   │
│  │  • notification.send.in_app                                         │   │
│  │  • notification.digest.generate                                     │   │
│  │  • notification.reminder.send                                       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                              │
│                              ▼                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    ADMINISTRATION & OBSERVABILITY                   │   │
│  │  • Delivery logs & failure investigation                           │   │
│  │  • Template/provider management                                    │   │
│  │  • Analytics & metrics                                             │   │
│  │  • Security & privacy controls                                     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Technical Implementation Blueprint

### 4.1 Database Schema (New Tables)

| Table | Purpose | Key Columns |
|-------|---------|-------------|
| `notifications` | Core notification record | id, event_type, payload, priority, status, correlation_id, idempotency_key, created_at |
| `notification_recipients` | Recipient mapping | notification_id, user_id, channel, status, read_at, delivered_at |
| `notification_channels` | Channel config | id, name (email/in_app/digest), provider_ref, config |
| `notification_templates` | Email/in-app templates | id, key, name, subject, html_body, text_body, version, is_active |
| `notification_template_versions` | Template versioning | template_id, version, subject, html_body, text_body, created_by |
| `notification_delivery_attempts` | Delivery tracking | notification_id, recipient_id, channel, provider, attempt, status, response, error |
| `user_notification_preferences` | User preferences | user_id, channel, category, enabled, frequency |
| `organization_notification_policies` | Org policies | organization_id, category, channel, required, default_enabled |
| `notification_subscriptions` | Event subscriptions | user_id, event_category, channel, is_active |
| `delivery_provider_configs` | Provider configs | id, name (ses/resend/postmark), config (encrypted), is_active |
| `email_suppressions` | Bounce/complaint tracking | email_lower, reason, source, suppressed_at |
| `notification_digests` | Digest scheduling | id, user_id, frequency, last_sent_at, next_send_at |
| `notification_events_processed` | Idempotency | event_id, idempotency_key, processed_at |

### 4.2 API Endpoints (New)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v1/notifications` | GET | List user notifications |
| `/api/v1/notifications` | POST | Create notification (internal) |
| `/api/v1/notifications/{id}` | GET | Get notification detail |
| `/api/v1/notifications/{id}/read` | POST | Mark as read |
| `/api/v1/notifications/{id}/unread` | POST | Mark as unread |
| `/api/v1/notifications/read-all` | POST | Mark all as read |
| `/api/v1/notifications/unread-count` | GET | Get unread count |
| `/api/v1/notifications/preferences` | GET/PUT | User preferences |
| `/api/v1/admin/notifications/templates` | GET/POST/PUT | Template management |
| `/api/v1/admin/notifications/providers` | GET/POST/PUT | Provider configs |
| `/api/v1/admin/notifications/delivery-logs` | GET | Delivery investigation |
| `/api/v1/admin/notifications/analytics` | GET | Operational metrics |

### 4.3 Job Types (New)

| Job Type | Purpose | Payload |
|----------|---------|---------|
| `notification.send.email` | Send email via provider | notification_id, recipient_id, template_key, variables |
| `notification.send.in_app` | Create in-app notification | notification_id, recipient_id |
| `notification.digest.generate` | Generate daily/weekly digest | user_id, frequency |
| `notification.reminder.send` | Send reminder for pending action | entity_type, entity_id, reminder_type |
| `notification.webhook.process` | Process provider webhook | provider, event_data |
| `notification.suppression.sync` | Sync suppressions from provider | provider |

### 4.4 Event Contracts (Standardized)

```json
{
  "event_id": "uuid",
  "event_type": "document.uploaded",
  "event_version": "1",
  "source_module": "documenthub",
  "organization_id": "uuid",
  "correlation_id": "string",
  "timestamp": "ISO8601",
  "payload": {},
  "idempotency_key": "string"
}
```

---

## 5. Security Considerations

| Concern | Mitigation |
|---------|------------|
| Tenant isolation | All notification tables have `organization_id` FK; RLS policies |
| Sensitive data in emails | Never include financial amounts, PII in email subjects/bodies; use deep links |
| Provider credentials | Encrypt with AES-256-GCM (reuse AdminControl pattern); store in `delivery_provider_configs` |
| Webhook verification | HMAC signature verification per provider; replay protection |
| Template injection | Jinja2 sandbox; auto-escape; no arbitrary code execution |
| Deep link authorization | Validate auth + tenant membership + permissions on link click |
| Rate limiting | Per-user, per-channel limits; provider-level rate awareness |
| Audit logging | All notification actions logged to `AdministrativeAuditEvent` |
| Token security | Cryptographically secure tokens for verification/reset; single-use; expiring |

---

## 6. Testing Strategy

### 6.1 Test Categories

| Category | Target Coverage |
|----------|-----------------|
| Unit tests | Services, routing engine, template rendering, preference evaluation |
| Integration tests | Event→Notification flow, job processing, provider adapters, webhooks |
| API tests | All notification endpoints, auth, tenant isolation |
| Queue tests | Retry logic, dead letter, idempotency, concurrency |
| Frontend tests | Notification center, preferences UI, real-time updates |
| E2E tests | Complete flows: event → notification → delivery → read |
| Failure tests | Provider timeout, invalid recipient, webhook replay, queue restart |
| Load tests | High-volume notification processing, concurrent users |

### 6.2 Key Test Scenarios (from P18-041)

- Duplicate events → single notification
- Provider timeout → retry with backoff
- Queue worker restart → no lost notifications
- Invalid recipient → suppression handling
- Expired invitation → cleanup
- Unauthorized deep link → 403
- Webhook replay → idempotent
- User preference conflicts → policy precedence
- Tenant boundary violations → isolation
- Partial delivery failures → per-recipient tracking

---

## 7. Database and API Change Requirements

### 7.1 Database Migrations

1. **0027_notifications_core.py** - Core notification tables
2. **0028_notification_templates.py** - Template tables
3. **0029_notification_preferences.py** - Preferences & policies
4. **0030_notification_delivery.py** - Delivery attempts, providers, suppressions
5. **0031_notification_digests.py** - Digests, subscriptions, event processing

### 7.2 API Changes

- New `/api/v1/notifications` router
- New `/api/v1/admin/notifications` router
- WebSocket/SSE endpoint for real-time (if approved)
- Provider webhook endpoints: `/api/v1/webhooks/email/{provider}`

---

## 8. Implementation Roadmap (42 Prompts)

### Section A: Discovery & Architecture (P18-001 to P18-005)
- ✅ P18-001: Repository Audit (this document)
- P18-002: Domain Model & Architecture
- P18-003: Database Schema & Migrations
- P18-004: Event-Driven Architecture
- P18-005: Routing Engine Architecture

### Section B: Core Engine (P18-006 to P18-010)
- P18-006: Lifecycle & State Transitions
- P18-007: Creation Service
- P18-008: Queue & Background Processing
- P18-009: Idempotency & Deduplication
- P18-010: Priority & Urgency Management

### Section C: Email Infrastructure (P18-011 to P18-020)
- P18-011: Provider Adapter Architecture
- P18-012: Email Delivery Engine
- P18-013: Template Management
- P18-014: Responsive Email Design
- P18-015: Dynamic Template Rendering
- P18-016: Verification & Security Emails
- P18-017: Invitation Emails
- P18-018: Delivery Tracking & Webhooks
- P18-019: Bounce/Complaint/Suppression
- P18-020: Provider Failover

### Section D: In-App Notifications (P18-021 to P18-027)
- P18-021: In-App API & Service
- P18-022: Notification Center UI
- P18-023: List, Filter, Search
- P18-024: Real-Time Delivery
- P18-025: Read State & Sync
- P18-026: Deep Links & Actions
- P18-027: Grouping & Aggregation

### Section E: Preferences & Policies (P18-028 to P18-031)
- P18-028: User Preferences
- P18-029: Organization Policies
- P18-030: Subscriptions
- P18-031: Quiet Hours & Scheduling

### Section F: Digests & Advanced (P18-032 to P18-035)
- P18-032: Digest Engine
- P18-033: Reminder Engine
- P18-034: Push Notification Assessment
- P18-035: SMS/External Channel Assessment

### Section G: Administration (P18-036 to P18-040)
- P18-036: Admin Dashboard
- P18-037: Template/Provider Workspace
- P18-038: Delivery Logs & Investigation
- P18-039: Analytics & Metrics
- P18-040: Security Hardening

### Section H: Integration & Completion (P18-041 to P18-042)
- P18-041: Complete Integration & Testing
- P18-042: Production Readiness & Documentation

---

## 9. Next Dependencies

**Immediate next step:** P18-002 — Design the complete notification domain model and communication architecture.

**Dependencies for P18-002:**
- This audit document (complete)
- Existing domain models reference (invoicetruth/db/models.py, admincontrol/domain/models.py)
- Event types catalog from all 12 modules
- AdminControl RBAC for permission model

---

## 10. Summary

The InvoiceTruth platform has a solid foundation for building a notification system:
- ✅ Robust job queue with outbox/inbox patterns
- ✅ Event generation across all 12 modules
- ✅ Audit infrastructure patterns established
- ✅ Tenant isolation at database and service layers
- ✅ AdminControl RBAC for administrative functions
- ✅ Email verification workflow (needs actual sending)
- ❌ No centralized notification creation
- ❌ No multi-channel delivery
- ❌ No template management
- ❌ No in-app notifications
- ❌ No user preferences
- ❌ No delivery tracking

The implementation will leverage existing patterns (job queue, audit, tenant context, RBAC) while building new notification-specific infrastructure.

---

*End of P18-001 Repository Audit & Blueprint*