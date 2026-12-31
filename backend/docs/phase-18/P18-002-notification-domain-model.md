# P18-002 — Notification Domain Model & Communication Architecture

**Date:** December 17, 2026  
**Phase:** 18 - Notifications & Communication  
**Prompt:** P18-002

---

## 1. Core Domain Concepts

### 1.1 Entity Definitions

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        NOTIFICATION DOMAIN MODEL                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   BUSINESS EVENT                                                            │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ event_id (PK)                                                      │   │
│   │ event_type: string                                                 │   │
│   │ event_version: string                                              │   │
│   │ source_module: string                                              │   │
│   │ organization_id (FK)                                               │   │
│   │ correlation_id: string                                             │   │
│   │ payload: JSONB                                                     │   │
│   │ idempotency_key: string (UK)                                       │   │
│   │ timestamp: datetime                                                │   │
│   │ processed: boolean                                                 │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    │ 1:N (routing)                          │
│                                    ▼                                        │
│   NOTIFICATION                                                               │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ notification_id (PK)                                               │   │
│   │ event_id (FK)                                                      │   │
│   │ event_type: string (denormalized)                                  │   │
│   │ organization_id (FK)                                               │   │
│   │ priority: enum (info/normal/important/urgent/critical)             │   │
│   │ category: string (security/approval/document/payment/...)          │   │
│   │ title: string                                                      │   │
│   │ body: string (safe preview)                                        │   │
│   │ deep_link: string (optional)                                       │   │
│   │ deep_link_target: string (document/investigation/approval/...)     │   │
│   │ idempotency_key: string (UK)                                       │   │
│   │ status: enum (created/pending/queued/processing/sent/delivered/    │   │
│   │                    read/failed/suppressed/cancelled/expired)       │   │
│   │ created_at, updated_at                                             │   │
│   │ expires_at (optional)                                              │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                    │                     │                   │               │
│                    │ 1:N                 │ 1:N               │ 1:N          │
│                    ▼                     ▼                   ▼               │
│   NOTIFICATION_RECIPIENT    NOTIFICATION_CHANNEL    DELIVERY_ATTEMPT       │
│   ┌─────────────────────┐    ┌──────────────────┐  ┌──────────────────┐   │
│   │ recipient_id (PK)   │    │ channel_id (PK)  │  │ attempt_id (PK)  │   │
│   │ notification_id     │    │ name: enum       │  │ notification_id  │   │
│   │ user_id (FK)        │    │ (email/in_app/   │  │ recipient_id     │   │
│   │ channel: enum       │    │  digest/push/sms)│  │ channel          │   │
│   │ status: enum        │    │ provider_ref:    │  │ provider         │   │
│   │ (pending/sent/      │    │ FK to            │  │ attempt_number   │   │
│   │  delivered/read/    │    │ delivery_provider│  │ status: enum     │   │
│   │  failed/suppressed) │    │ _configs)        │  │ (accepted/       │   │
│   │ read_at             │    │ config: JSONB    │  │  delivered/       │   │
│   │ delivered_at        │    │ is_active        │  │  bounced/         │   │
│   │ failed_at           │    │                  │  │  rejected/        │   │
│   │ error_message       │    │                  │  │  complained)      │   │
│   └─────────────────────┘    └──────────────────┘  │ provider_response │   │
│                                                      │ sent_at          │   │
│                                                      │ delivered_at     │   │
│                                                      └──────────────────┘   │
│                                                                             │
│   NOTIFICATION_TEMPLATE                                                      │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ template_id (PK)                                                   │   │
│   │ key: string (UK) (e.g., "approval.requested", "document.uploaded") │   │
│   │ name: string                                                       │   │
│   │ channel: enum (email/in_app)                                       │   │
│   │ subject_template: string (email only)                              │   │
│   │ html_body_template: string                                         │   │
│   │ text_body_template: string                                         │   │
│   │ required_variables: string[]                                       │   │
│   │ optional_variables: string[]                                       │   │
│   │ is_active: boolean                                                 │   │
│   │ current_version: integer                                           │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    │ 1:N (versioning)                       │
│                                    ▼                                        │
│   NOTIFICATION_TEMPLATE_VERSION                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ version_id (PK)                                                    │   │
│   │ template_id (FK)                                                   │   │
│   │ version: integer                                                   │   │
│   │ subject_template: string                                           │   │
│   │ html_body_template: string                                         │   │
│   │ text_body_template: string                                         │   │
│   │ created_by_user_id (FK)                                            │   │
│   │ created_at                                                         │   │
│   │ is_active: boolean                                                 │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   USER_NOTIFICATION_PREFERENCES                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ preference_id (PK)                                                 │   │
│   │ user_id (FK)                                                       │   │
│   │ channel: enum (email/in_app/digest)                                │   │
│   │ category: string (security/approval/document/payment/...)          │   │
│   │ enabled: boolean                                                   │   │
│   │ frequency: enum (immediate/digest_daily/digest_weekly/never)       │   │
│   │ quiet_hours_start: time (optional)                                 │   │
│   │ quiet_hours_end: time (optional)                                   │   │
│   │ timezone: string (IANA)                                            │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   ORGANIZATION_NOTIFICATION_POLICY                                          │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ policy_id (PK)                                                     │   │
│   │ organization_id (FK)                                               │   │
│   │ category: string                                                   │   │
│   │ channel: enum                                                      │   │
│   │ required: boolean (org mandates this channel for this category)    │   │
│   │ default_enabled: boolean                                           │   │
│   │ default_frequency: enum                                            │   │
│   │ quiet_hours_start: time (optional)                                 │   │
│   │ quiet_hours_end: time (optional)                                   │   │
│   │ escalation_enabled: boolean                                        │   │
│   │ escalation_delay_minutes: integer                                  │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   NOTIFICATION_SUBSCRIPTION                                                 │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ subscription_id (PK)                                               │   │
│   │ user_id (FK)                                                       │   │
│   │ event_category: string                                             │   │
│   │ channel: enum                                                      │   │
│   │ is_active: boolean                                                 │   │
│   │ created_at                                                         │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   DELIVERY_PROVIDER_CONFIG                                                  │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ config_id (PK)                                                     │   │
│   │ name: string (e.g., "ses-primary", "resend-transactional")         │   │
│   │ provider_type: enum (ses/resend/postmark/sendgrid/smtp)            │   │
│   │ config_encrypted: bytea (AES-256-GCM encrypted JSON)               │   │
│   │ config_nonce: bytea                                                │   │
│   │ is_active: boolean                                                 │   │
│   │ is_default: boolean                                                │   │
│   │ sender_identity: string (verified sender email/domain)             │   │
│   │ rate_limit_per_second: integer                                     │   │
│   │ rate_limit_per_day: integer                                        │   │
│   │ health_status: enum (healthy/degraded/unavailable)                 │   │
│   │ last_health_check: datetime                                        │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   EMAIL_SUPPRESSION                                                         │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ suppression_id (PK)                                                │   │
│   │ email_lower: string (UK)                                           │   │
│   │ reason: enum (hard_bounce/soft_bounce/complaint/unsubscribe/       │   │
│   │           invalid_recipient/manual_block)                          │   │
│   │ source: enum (provider_webhook/manual_admin)                       │   │
│   │ provider: string (provider name)                                   │   │
│   │ provider_event_id: string (optional)                               │   │
│   │ suppressed_at: datetime                                            │   │
│   │ expires_at: datetime (optional - for temporary suppressions)       │   │
│   │ created_by_user_id (FK, nullable)                                  │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   NOTIFICATION_DIGEST                                                       │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ digest_id (PK)                                                     │   │
│   │ user_id (FK)                                                       │   │
│   │ frequency: enum (daily/weekly)                                     │   │
│   │ last_sent_at: datetime                                             │   │
│   │ next_send_at: datetime                                             │   │
│   │ is_active: boolean                                                 │   │
│   │ created_at                                                         │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   NOTIFICATION_EVENT_PROCESSED (Idempotency)                                │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ processed_id (PK)                                                  │   │
│   │ event_id (FK)                                                      │   │
│   │ idempotency_key: string (UK)                                       │   │
│   │ notification_id (FK, nullable)                                     │   │
│   │ processed_at: datetime                                             │   │
│   │ result: enum (created/duplicate/suppressed/error)                  │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Relationships & Cardinalities

| Parent | Child | Cardinality | Notes |
|--------|-------|-------------|-------|
| BusinessEvent | Notification | 1:N | One event can generate multiple notifications (different recipients/channels) |
| Notification | NotificationRecipient | 1:N | One notification → multiple recipients |
| Notification | NotificationChannel | N:M | Via recipient.channel |
| NotificationRecipient | DeliveryAttempt | 1:N | Per-recipient delivery tracking |
| NotificationTemplate | NotificationTemplateVersion | 1:N | Version history |
| User | UserNotificationPreferences | 1:N | Per channel + category |
| Organization | OrganizationNotificationPolicy | 1:N | Per channel + category |
| User | NotificationSubscription | 1:N | Per event category + channel |
| DeliveryProviderConfig | NotificationChannel | 1:N | Channel references provider |
| User | NotificationDigest | 1:N | One digest config per frequency |
| BusinessEvent | NotificationEventProcessed | 1:1 | Idempotency tracking |

---

## 3. Notification Lifecycle States

```
CREATED
   │
   ▼
PENDING ──(policy/pref eval)──▶ SUPPRESSED (if opted out or policy denies)
   │
   ▼
QUEUED ──(enqueued to job queue)──▶
   │
   ▼
PROCESSING ──(worker picks up)──▶
   │
   ├──▶ SENT_TO_PROVIDER ──(provider accepts)──▶
   │       │
   │       ├──▶ DELIVERED ──(webhook confirms)──▶ READ ──(user opens)──▶
   │       │
   │       ├──▶ BOUNCED ──▶ SUPPRESSED (hard) / RETRY (soft)
   │       │
   │       ├──▶ REJECTED ──▶ FAILED
   │       │
   │       └──▶ COMPLAINED ──▶ SUPPRESSED
   │
   └──▶ FAILED (provider error) ──▶ RETRY (exponential backoff) ──▶ DEAD_LETTER
```

### Valid State Transitions

| From | To | Condition |
|------|-----|-----------|
| CREATED | PENDING | Always |
| CREATED | SUPPRESSED | Preference/policy denies |
| PENDING | QUEUED | Routing complete |
| PENDING | SUPPRESSED | Late preference check |
| PENDING | CANCELLED | Event cancelled |
| QUEUED | PROCESSING | Worker claims job |
| QUEUED | CANCELLED | TTL expired |
| PROCESSING | SENT_TO_PROVIDER | Provider API accepts |
| PROCESSING | FAILED | Provider API error |
| SENT_TO_PROVIDER | DELIVERED | Webhook: delivered |
| SENT_TO_PROVIDER | BOUNCED | Webhook: bounced |
| SENT_TO_PROVIDER | REJECTED | Webhook: rejected |
| SENT_TO_PROVIDER | COMPLAINED | Webhook: complained |
| SENT_TO_PROVIDER | FAILED | Timeout (no webhook) |
| DELIVERED | READ | User reads |
| BOUNCED | SUPPRESSED | Hard bounce |
| BOUNCED | RETRY | Soft bounce (max 3) |
| FAILED | RETRY | Transient error |
| RETRY | PROCESSING | Backoff complete |
| RETRY | DEAD_LETTER | Max attempts exceeded |
| * | EXPIRED | TTL reached |

---

## 4. Channel Definitions

### 4.1 Email Channel
- **Provider**: SES, Resend, Postmark, SendGrid, SMTP
- **Delivery**: Async via job queue
- **Tracking**: Provider webhooks (delivered, bounced, complained)
- **Suppression**: Auto on hard bounce/complaint
- **Templates**: HTML + text, versioned, Jinja2

### 4.2 In-App Channel
- **Delivery**: Immediate (DB write) + Real-time (WebSocket/SSE)
- **Tracking**: Read state per recipient
- **Grouping**: Configurable aggregation windows
- **Deep Links**: Secure, validated on click

### 4.3 Digest Channel
- **Delivery**: Scheduled job (daily/weekly)
- **Aggregation**: Groups notifications by category
- **Deduplication**: Prevents duplicate content
- **Templates**: Separate digest templates

### 4.4 Push Channel (Assessment Only - P18-034)
- **Web Push**: Service Workers, VAPID
- **Mobile**: FCM/APNs (if mobile app exists)

### 4.5 SMS Channel (Assessment Only - P18-035)
- **Providers**: Twilio, Plivo, Vonage
- **Consent**: Explicit opt-in required
- **Cost**: Per-message billing

---

## 5. Priority Classification

| Priority | Value | Email | In-App | Digest | Use Cases |
|----------|-------|-------|--------|--------|-----------|
| **Critical** | 5 | Immediate, high-priority queue | Immediate + push | Never | Security alerts, account compromise, data breach |
| **Urgent** | 4 | Immediate | Immediate | Never | Payment failed, approval overdue, integration down |
| **Important** | 3 | Within 5 min | Immediate | Optional fallback | Discrepancy detected, OCR review needed |
| **Normal** | 2 | Within 30 min | Immediate | Default | Document uploaded, routine approval |
| **Info** | 1 | Next digest | On next load | Default | Weekly summary, feature announcement |

### Priority Governance
- **Module-defined**: Each event type has a default priority
- **Override**: AdminControl can override per organization
- **User preference**: Can downgrade (not upgrade) priority per channel
- **Org policy**: Can mandate minimum priority for categories

---

## 6. Event-to-Notification Mapping

### 6.1 Standard Event Contract

```json
{
  "event_id": "uuid",
  "event_type": "document.uploaded",
  "event_version": "1",
  "source_module": "documenthub",
  "organization_id": "uuid",
  "correlation_id: "string",
  "timestamp": "2026-12-17T10:30:00Z",
  "payload": {
    "document_id": "uuid",
    "file_name": "invoice.pdf",
    "file_size": 1024000,
    "uploaded_by_user_id": "uuid"
  },
  "idempotency_key": "documenthub:document.uploaded:uuid:uuid"
}
```

### 6.2 Mapping Rules (Examples)

| Event Type | Source | Category | Default Priority | Recipients | Channels | Template |
|------------|--------|----------|------------------|------------|----------|----------|
| `document.uploaded` | DocumentHub | document | Normal | Document owner, org admins | In-App, Digest | `document.uploaded` |
| `ocr.job.completed` | TruthOCR | document | Normal | Uploader | In-App, Email | `ocr.completed` |
| `ocr.job.review_required` | TruthOCR | document | Important | Assigned reviewers | In-App, Email | `ocr.review_required` |
| `supplier.unresolved` | EntityLink | discrepancy | Important | AP team, org admins | In-App, Email | `supplier.unresolved` |
| `purchase_order.approved` | PurchaseVerify | approval | Normal | Requester, approvers | In-App, Email | `approval.approved` |
| `discrepancy.detected` | DiscrepancyIQ | discrepancy | Important | AP team, supplier contact | In-App, Email | `discrepancy.detected` |
| `delivery.delivered` | DeliveryProof | delivery | Normal | Recipient, org admins | In-App, Digest | `delivery.delivered` |
| `delivery.exception` | DeliveryProof | delivery | Urgent | Recipient, logistics team | In-App, Email | `delivery.exception` |
| `payment.reconciled` | PayMatch | payment | Normal | Finance team | In-App, Digest | `payment.reconciled` |
| `payment.mismatch` | PayMatch | payment | Urgent | Finance team, approver | In-App, Email | `payment.mismatch` |
| `investigation.assigned` | WorkflowFlow | investigation | Important | Assignee | In-App, Email | `investigation.assigned` |
| `approval.requested` | WorkflowFlow | approval | Important | Approver | In-App, Email | `approval.requested` |
| `evidence.access_requested` | EvidenceVault | security | Urgent | Evidence owner, legal | In-App, Email | `evidence.access_requested` |
| `integration.disconnected` | IntegrationHub | integration | Urgent | Integration owner, admins | In-App, Email | `integration.disconnected` |
| `subscription.limit_approaching` | AdminControl | billing | Important | Billing admin, org owner | In-App, Email | `subscription.limit_approaching` |
| `security.incident.created` | AdminControl | security | Critical | Security team, platform admins | In-App, Email (immediate) | `security.incident` |

---

## 7. Preference & Policy Resolution

### 7.1 Resolution Algorithm

```
For each (notification, recipient, channel):
  
  1. Check ORG POLICY for (category, channel)
     ├─ If required=true → ENABLED (cannot opt out)
     ├─ If default_enabled=false & user has no preference → DISABLED
     └─ Else → Continue
  
  2. Check USER PREFERENCE for (category, channel)
     ├─ If enabled=false → DISABLED (unless org required)
     ├─ If frequency=never → DISABLED
     └─ Else → Continue
  
  3. Check QUIET HOURS
     ├─ If in quiet hours AND priority < Urgent → DEFER to digest/schedule
     └─ Else → Continue
  
  4. Check SUBSCRIPTION
     ├─ If no subscription for category → DISABLED (opt-in categories)
     └─ Else → Continue
  
  5. ENABLED → Determine delivery timing per frequency
```

### 7.2 Conflict Resolution

| Conflict | Resolution |
|----------|------------|
| Org requires, user disables | Org wins (mandatory) |
| User wants email, org defaults to in-app | User wins (explicit preference) |
| Quiet hours active, critical priority | Priority wins (deliver immediately) |
| User unsubscribed, org mandates | Org wins for mandatory categories |
| Digest frequency vs immediate | Immediate for Urgent/Critical; Digest for Normal/Info |

---

## 8. Idempotency Strategy

### 8.1 Idempotency Keys

| Level | Key Format | Scope |
|-------|------------|-------|
| Event Consumption | `{source_module}:{event_type}:{event_id}` | Prevent duplicate event processing |
| Notification Creation | `{event_id}:{channel}:{recipient_user_id}` | Prevent duplicate notifications |
| Recipient Assignment | `{notification_id}:{user_id}:{channel}` | Prevent duplicate recipients |
| Provider Delivery | `{notification_id}:{recipient_id}:{attempt}` | Prevent duplicate sends |
| Webhook Processing | `{provider}:{provider_event_id}` | Prevent duplicate webhook handling |

### 8.2 Idempotency Tables

- `notification_events_processed` - Event-level idempotency
- `notification_recipients` - Unique constraint on (notification_id, user_id, channel)
- `inbox_messages` (existing) - Job-level idempotency
- `outbox_messages` (existing) - Outbox idempotency

---

## 9. Deep Link Architecture

### 9.1 Deep Link Format

```
https://app.invoicetruth.com/notify/{notification_id}/{recipient_id}?token={jwt}
```

### 9.2 JWT Payload

```json
{
  "nid": "notification_uuid",
  "rid": "recipient_uuid",
  "uid": "user_uuid",
  "org": "organization_uuid",
  "target": "document|investigation|approval|discrepancy|delivery|payment|evidence|integration",
  "target_id": "uuid",
  "exp": "timestamp",
  "iat": "timestamp"
}
```

### 9.3 Validation on Click

1. Verify JWT signature (HS256 with notification secret)
2. Check expiration
3. Verify notification exists and not expired
4. Verify recipient matches user
5. Verify user has access to target resource (tenant + permissions)
6. Mark notification as READ
7. Redirect to target resource

---

## 10. Security Boundaries

| Boundary | Enforcement |
|----------|-------------|
| Tenant isolation | All tables have `organization_id` FK; RLS policies |
| Recipient authorization | NotificationRecipient.user_id must match session user |
| Admin access | AdminControl RBAC: `notification.admin`, `notification.read_all` |
| Provider credentials | AES-256-GCM encrypted in `delivery_provider_configs.config_encrypted` |
| Template injection | Jinja2 sandbox; autoescape; no `__import__`, `eval`, `exec` |
| Deep link tokens | Signed JWT; short TTL (24h); single-use option |
| Webhook verification | HMAC per provider; timestamp tolerance; replay protection |
| Sensitive data | Never in email subject/body; only in deep link target |
| Audit trail | All actions → `AdministrativeAuditEvent` |

---

## 11. Retention Policies

| Data | Retention | Archive Strategy |
|------|-----------|------------------|
| Notifications (delivered/read) | 90 days | Move to cold storage |
| Notifications (failed/suppressed) | 180 days | Keep for investigation |
| Delivery attempts | 180 days | Aggregate metrics, purge details |
| Email suppressions | Indefinite | Never auto-delete |
| Template versions | Indefinite | Keep all versions |
| Preferences/policies | Indefinite | Current only |
| Digests | 30 days | Aggregate metrics |
| Event processed records | 365 days | Compliance archive |

---

## 12. Integration Points with Existing Modules

### 12.1 Event Publishing (Modules → Notification System)

Each module publishes events via a shared **EventClient**:

```python
# In each module's service
from invoicetruth.notifications.client import NotificationEventClient

client = NotificationEventClient(session)
client.publish(
    event_type="document.uploaded",
    organization_id=org_id,
    payload={"document_id": str(doc_id), "file_name": doc.file_name},
    correlation_id=correlation_id,
    idempotency_key=f"documenthub:document.uploaded:{doc_id}"
)
```

### 12.2 Module Event Catalog (Complete)

See `docs/phase-18/event-catalog.md` for complete mapping of all 12 modules' events to notifications.

---

## 13. Configuration

```yaml
# config/notifications.yaml
notifications:
  # Core
  default_priority: "normal"
  max_retries: 3
  base_backoff_seconds: 60
  max_backoff_seconds: 3600
  job_visibility_timeout: 300
  
  # Email
  email:
    default_provider: "ses-primary"
    sender_identity: "notifications@invoicetruth.com"
    reply_to: "support@invoicetruth.com"
    rate_limit_per_second: 10
    rate_limit_per_day: 100000
    webhook_secret: "${EMAIL_WEBHOOK_SECRET}"
    max_body_size_kb: 100
  
  # In-App
  in_app:
    real_time_enabled: true
    websocket_endpoint: "/ws/notifications"
    max_unread_display: 100
    grouping_window_minutes: 5
  
  # Digests
  digests:
    daily_send_hour: 8  # User timezone
    weekly_send_day: 1  # Monday
    max_notifications_per_digest: 50
  
  # Reminders
  reminders:
    approval_pending_hours: [24, 72, 168]  # 1d, 3d, 7d
    ocr_review_hours: [4, 24]
    discrepancy_hours: [24, 72]
    invitation_expiring_hours: [24, 2]
  
  # Security
  security:
    deep_link_ttl_hours: 24
    deep_link_single_use: false
    template_sandbox: true
    max_template_variables: 50
  
  # Retention
  retention:
    delivered_days: 90
    failed_days: 180
    suppressions_indefinite: true
    events_processed_days: 365
```

---

## 14. Implementation Sequence

1. **P18-003**: Database schema & migrations (5 migrations)
2. **P18-004**: Event-driven architecture (EventClient, contracts)
3. **P18-005**: Routing engine (recipient resolution, policy eval)
4. **P18-006**: Lifecycle & state machine
5. **P18-007**: Creation service
6. **P18-008**: Queue integration (job types, handlers)
7. **P18-009**: Idempotency implementation
8. **P18-010**: Priority management
9. **P18-011 to P18-020**: Email infrastructure
10. **P18-021 to P18-027**: In-app notifications
11. **P18-028 to P18-031**: Preferences & policies
12. **P18-032 to P18-035**: Digests & advanced channels
13. **P18-036 to P18-040**: Administration & security
14. **P18-041**: Integration & testing
15. **P18-042**: Production readiness

---

## 15. Success Criteria

- [ ] All 12 modules publish events to notification system
- [ ] Events → Notifications → Delivery (email + in-app) works end-to-end
- [ ] User preferences respected; org policies enforced
- [ ] Delivery tracked via provider webhooks
- [ ] Bounces/complaints → suppression
- [ ] Digests generated and delivered on schedule
- [ ] Reminders fire for pending actions
- [ ] Admin dashboard shows delivery metrics
- [ ] All automated tests pass (unit, integration, API, E2E)
- [ ] Tenant isolation verified
- [ ] Security review passed
- [ ] Documentation complete

---

*End of P18-002 Notification Domain Model & Communication Architecture*