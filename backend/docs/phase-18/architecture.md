# Phase 18 — Notifications & Communication Architecture

**Version:** 1.0  
**Date:** December 17, 2026  
**Status:** Complete

---

## 1. Overview

The Notifications & Communication system provides a centralized, multi-tenant, multi-channel communication infrastructure for InvoiceTruth. It receives business events from all modules, routes them to appropriate recipients based on preferences and policies, and delivers via email, in-app, push, and digest channels.

---

## 2. Architecture Diagram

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
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    NOTIFICATION EVENT CLIENT                        │   │
│  │  • Publishes BusinessEvent to database                             │   │
│  │  • Idempotency key generation                                      │   │
│  │  • Correlation ID tracking                                         │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                              │
│                              ▼                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    NOTIFICATION ROUTING ENGINE                      │   │
│  │  • Recipient resolution (user, role, org)                          │   │
│  │  • Channel selection (email, in-app, digest, push)                 │   │
│  │  • Preference & policy evaluation                                  │   │
│  │  • Priority classification                                         │   │
│  │  • Deduplication & grouping                                        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                              │
│                              ▼                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    NOTIFICATION CREATION SERVICE                    │   │
│  │  • Create Notification records                                     │   │
│  │  • Associate recipients                                            │   │
│  │  • Apply templates                                                 │   │
│  │  • Generate deep links                                             │   │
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
│  │  • notification.send.push                                           │   │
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

## 3. Core Components

### 3.1 Event-Driven Architecture

**BusinessEvent** - Source of truth for all notifications
- Published by modules via `NotificationEventClient`
- Contains: event_type, payload, correlation_id, idempotency_key
- Stored in `business_events` table for audit trail

### 3.2 Notification Routing Engine

Determines: who receives what, via which channel, when
- Recipient resolution via role-based rules
- Preference/policy evaluation (user + org)
- Priority classification (5 levels)
- Deduplication via idempotency keys

### 3.3 Notification Lifecycle

```
CREATED → PENDING → QUEUED → PROCESSING → SENT_TO_PROVIDER → DELIVERED → READ
                    ↘ CANCELLED          ↘ FAILED → RETRY → DEAD_LETTER
                    ↘ SUPPRESSED         ↘ BOUNCED → SUPPRESSED
                                               ↘ COMPLAINED → SUPPRESSED
```

Valid transitions enforced at database and service layer.

### 3.4 Multi-Channel Delivery

| Channel | Implementation | Tracking |
|---------|---------------|----------|
| **Email** | 5 provider adapters (SES, Resend, Postmark, SendGrid, SMTP) | Webhook callbacks (delivered, bounced, complained) |
| **In-App** | Direct DB write + SSE real-time | Read state per recipient |
| **Push** | Web Push (VAPID) via Service Worker | Browser push service |
| **Digest** | Scheduled job aggregation | Delivery history |

### 3.5 Preferences & Policies

**Hierarchy:** Org Policy (mandatory) → User Preference → System Default
- User preferences per category + channel
- Org policies can mandate channels
- Quiet hours with priority exceptions
- Opt-in subscriptions for marketing/analytics

---

## 4. Data Model

### Core Tables (15 tables)

| Table | Purpose |
|-------|---------|
| `business_events` | Event source records |
| `notifications` | Core notification records |
| `notification_recipients` | Per-recipient delivery tracking |
| `notification_channels` | Channel configurations |
| `notification_delivery_attempts` | Per-attempt provider tracking |
| `notification_events_processed` | Idempotency tracking |
| `notification_templates` | Template definitions |
| `notification_template_versions` | Template version history |
| `user_notification_preferences` | User-level preferences |
| `organization_notification_policies` | Org-level policies |
| `notification_subscriptions` | Opt-in event subscriptions |
| `delivery_provider_configs` | Encrypted provider credentials |
| `email_suppressions` | Bounce/complaint suppression list |
| `notification_digests` | Digest scheduling |
| `notification_digest_items` | Notifications in digests |

---

## 5. Security Architecture

| Control | Implementation |
|---------|----------------|
| **Tenant Isolation** | All tables have `organization_id` FK; RLS-ready |
| **Provider Credentials** | AES-256-GCM encrypted in `delivery_provider_configs` |
| **Webhook Verification** | HMAC-SHA256 per provider; replay protection |
| **Template Injection Prevention** | Jinja2 SandboxedEnvironment with autoescape |
| **Deep Link Authorization** | JWT (HS256) with expiration; validates auth + tenant + permissions |
| **Rate Limiting** | Per-provider (configurable); per-user channel limits |
| **Audit Trail** | All actions → `AdministrativeAuditEvent` |

---

## 6. API Endpoints

| Router | Prefix | Endpoints |
|--------|--------|-----------|
| `notifications` | `/api/v1/notifications` | List, read/unread, dismiss, grouped, counts, deep links |
| `preferences` | `/api/v1/notifications` | User prefs, org policies, subscriptions, effective resolution |
| `templates` | `/api/v1/notifications` | Template CRUD, versioning, preview, defaults |
| `providers` | `/api/v1/notifications` | Provider CRUD, health checks, test emails, failover |
| `admin` | `/api/v1/admin/notifications` | Dashboard, delivery logs, analytics, suppressions |
| `webhooks` | `/api/v1/webhooks/email` | SES, Resend, Postmark, SendGrid, SMTP |
| `realtime` | `/api/v1/notifications` | SSE endpoint for live updates |
| `push` | `/api/v1/notifications/push` | VAPID key, subscriptions, test sends |

---

## 7. Module Integration Points

Each module publishes events via `NotificationEventClient`:

```python
client = NotificationEventClient(session)
client.publish(
    event_type="document.uploaded",
    organization_id=org_id,
    payload={"document_id": str(doc_id), "file_name": doc.file_name},
    correlation_id=correlation_id,
    source_module="documenthub",
)
```

**Events by Module:**
- DocumentHub: `document.uploaded`, `document.scan.completed`
- TruthOCR: `ocr.job.completed`, `ocr.job.review_required`
- EntityLink: `supplier.unresolved`
- PurchaseVerify: `purchase_order.approved`
- DeliveryProof: `delivery.delivered`, `delivery.exception`
- PayMatch: `payment.reconciled`, `payment.mismatch`
- DiscrepancyIQ: `discrepancy.detected`
- WorkflowFlow: `approval.requested`, `investigation.assigned`
- EvidenceVault: `evidence.access_requested`
- IntegrationHub: `integration.disconnected`
- AdminControl: `security.incident.created`, `subscription.limit_approaching`

---

## 8. Free-Tier Provider Support

| Provider | Free Tier | Setup |
|----------|-----------|-------|
| **Resend** | 3,000 emails/month | API key |
| **Postmark** | 100 emails/month (dev) | Server token |
| **SendGrid** | 100 emails/day | API key |
| **Amazon SES** | 62,000/month (if in AWS) | IAM credentials |
| **SMTP** | Varies by provider | Host/port/credentials |
| **Web Push** | Unlimited (browser) | VAPID keys (self-generated) |

---

## 9. Deployment Configuration

```yaml
# config/notifications.yaml
notifications:
  default_priority: "normal"
  max_retries: 3
  base_backoff_seconds: 60
  max_backoff_seconds: 3600
  
  email:
    default_provider: "resend"
    sender_identity: "notifications@invoicetruth.com"
    rate_limit_per_second: 10
    rate_limit_per_day: 100000
    
  in_app:
    real_time_enabled: true
    websocket_endpoint: "/api/v1/notifications/stream"
    
  digests:
    daily_send_hour: 8
    weekly_send_day: 1
    
  security:
    deep_link_ttl_hours: 24
    template_sandbox: true
```

---

## 10. Monitoring & Observability

**Key Metrics:**
- Notification volume by channel/category
- Delivery latency (p50/p95/p99)
- Provider acceptance rates
- Bounce/complaint rates
- Unread notification trends
- Queue backlog

**Admin Dashboard:** `/api/v1/admin/notifications/dashboard`
- Real-time connection stats
- Provider health status
- Delivery logs with failure investigation
- Analytics with time-range filters

---

## 10. Testing Strategy

| Test Type | Coverage |
|-----------|----------|
| Unit | Services, routing engine, template rendering, preferences |
| Integration | Event→Notification flow, job processing, provider adapters, webhooks |
| API | All endpoints, auth, tenant isolation |
| Queue | Retry logic, dead letter, idempotency, concurrency |
| E2E | Complete flows: event → notification → delivery → read |
| Failure | Provider timeout, invalid recipient, webhook replay, queue restart |

---

*End of Architecture Document*