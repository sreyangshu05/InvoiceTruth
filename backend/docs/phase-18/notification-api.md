# Phase 18 — Notification API Reference

**Version:** 1.0  
**Date:** December 17, 2026  
**Base URL:** `/api/v1`

---

## Authentication

All endpoints require Bearer token authentication:

```
Authorization: Bearer <access_token>
```

---

## Notification Endpoints

### List Notifications

```http
GET /api/v1/notifications
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `organization_id` | UUID | Filter by organization (defaults to user's org) |
| `status` | string | `unread`, `read`, `all`, `pending`, `sent`, `delivered`, `failed`, `suppressed` |
| `category` | string | Filter by category (security, approval, document, etc.) |
| `priority` | string | `info`, `normal`, `important`, `urgent`, `critical` |
| `limit` | int | Max results (1-200, default 50) |
| `offset` | int | Pagination offset (default 0) |

**Response:**

```json
[
  {
    "notification_id": "uuid",
    "recipient_id": "uuid",
    "event_type": "string",
    "category": "string",
    "priority": "string",
    "title": "string",
    "body": "string",
    "deep_link": "string|null",
    "deep_link_target": "string|null",
    "deep_link_target_id": "uuid|null",
    "status": "string",
    "channel": "string",
    "read_at": "ISO8601|null",
    "delivered_at": "ISO8601|null",
    "created_at": "ISO8601",
    "expires_at": "ISO8601|null"
  }
]
```

---

### Get Unread Count

```http
GET /api/v1/notifications/unread-count
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `organization_id` | UUID | Filter by organization |

**Response:**

```json
{
  "unread_count": 5
}
```

---

### Get Grouped Notifications

```http
GET /api/v1/notifications/grouped
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `organization_id` | UUID | Filter by organization |
| `group_window_minutes` | int | Grouping window (1-60, default 5) |
| `limit` | int | Max groups (1-100, default 50) |
| `offset` | int | Pagination offset |

**Response:**

```json
[
  {
    "group_key": "string",
    "category": "string",
    "window_start": "ISO8601",
    "window_end": "ISO8601",
    "notifications": [...],
    "count": 3,
    "highest_priority": "important"
  }
]
```

---

### Get Single Notification

```http
GET /api/v1/notifications/{notification_id}
```

**Response:** Same as list item.

---

### Mark as Read

```http
POST /api/v1/notifications/{notification_id}/read
```

**Response:**

```json
{
  "notification_id": "uuid",
  "recipient_id": "uuid",
  "event_type": "string",
  "category": "string",
  "priority": "string",
  "title": "string",
  "body": "string",
  "deep_link": "string|null",
  "deep_link_target": "string|null",
  "deep_link_target_id": "uuid|null",
  "status": "read",
  "channel": "string",
  "read_at": "ISO8601",
  "delivered_at": "ISO8601|null",
  "created_at": "ISO8601",
  "expires_at": "ISO8601|null"
}
```

---

### Mark as Unread

```http
POST /api/v1/notifications/{notification_id}/unread
```

**Response:** Updated notification object.

---

### Mark All as Read

```http
POST /api/v1/notifications/read-all
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `organization_id` | UUID | Optional org filter |

**Response:**

```json
{
  "marked_count": 12
}
```

---

### Dismiss Notification

```http
POST /api/v1/notifications/{notification_id}/dismiss
```

**Response:** Updated notification object (status: suppressed).

---

### Handle Deep Link

```http
POST /api/v1/notifications/deep-link
Content-Type: application/json

{
  "token": "jwt_token_from_notification_link"
}
```

**Response:**

```json
{
  "target_type": "document|approval|discrepancy|delivery|payment|evidence|integration",
  "target_id": "uuid",
  "url": "https://app.invoicetruth.com/..."
}
```

---

## Preferences Endpoints

### List User Preferences

```http
GET /api/v1/notifications/preferences
```

**Response:**

```json
[
  {
    "preference_id": "uuid",
    "user_id": "uuid",
    "channel": "email|in_app|digest",
    "category": "string",
    "enabled": true,
    "frequency": "immediate|digest_daily|digest_weekly|never",
    "quiet_hours_start": "HH:MM|null",
    "quiet_hours_end": "HH:MM|null",
    "timezone": "UTC",
    "created_at": "ISO8601",
    "updated_at": "ISO8601"
  }
]
```

---

### Get Single Preference

```http
GET /api/v1/notifications/preferences/{channel}/{category}
```

---

### Set Preference

```http
PUT /api/v1/notifications/preferences/{channel}/{category}
Content-Type: application/json

{
  "enabled": true,
  "frequency": "immediate",
  "quiet_hours_start": "22:00",
  "quiet_hours_end": "07:00",
  "timezone": "America/New_York"
}
```

---

### Update Preference (Partial)

```http
PATCH /api/v1/notifications/preferences/{channel}/{category}
Content-Type: application/json

{
  "enabled": false,
  "frequency": "digest_daily"
}
```

---

### Delete Preference

```http
DELETE /api/v1/notifications/preferences/{channel}/{category}
```

---

### Initialize Default Preferences

```http
POST /api/v1/notifications/preferences/initialize
Content-Type: application/json

{
  "timezone": "America/New_York"
}
```

---

### Get Effective Preference

```http
GET /api/v1/notifications/effective-preference/{category}/{channel}
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `organization_id` | UUID | Optional org context |

**Response:**

```json
{
  "enabled": true,
  "frequency": "immediate",
  "quiet_hours_start": "22:00",
  "quiet_hours_end": "07:00",
  "timezone": "UTC",
  "required_by_org": false
}
```

---

## Organization Policies (Admin)

### List Policies

```http
GET /api/v1/notifications/admin/organizations/{organization_id}/policies
```

---

### Set Policy

```http
PUT /api/v1/notifications/admin/organizations/{organization_id}/policies/{channel}/{category}
Content-Type: application/json

{
  "required": false,
  "default_enabled": true,
  "default_frequency": "immediate",
  "quiet_hours_start": "22:00",
  "quiet_hours_end": "07:00",
  "escalation_enabled": false,
  "escalation_delay_minutes": 60
}
```

---

### Update Policy (Partial)

```http
PATCH /api/v1/notifications/admin/organizations/{organization_id}/policies/{channel}/{category}
Content-Type: application/json

{
  "required": true,
  "default_frequency": "immediate"
}
```

---

### Delete Policy

```http
DELETE /api/v1/notifications/admin/organizations/{organization_id}/policies/{channel}/{category}
```

---

### Initialize Default Policies

```http
POST /api/v1/notifications/admin/organizations/{organization_id}/policies/initialize
```

---

## Subscriptions

### List Subscriptions

```http
GET /api/v1/notifications/subscriptions
```

---

### Subscribe

```http
POST /api/v1/notifications/subscriptions
Content-Type: application/json

{
  "event_category": "analytics",
  "channel": "email"
}
```

---

### Unsubscribe

```http
DELETE /api/v1/notifications/subscriptions/{event_category}/{channel}
```

---

## Templates

### List Templates

```http
GET /api/v1/notifications/templates?channel=email&status=active&limit=50&offset=0
```

---

### Get Template

```http
GET /api/v1/notifications/templates/{template_id}
GET /api/v1/notifications/templates/key/{key}/{channel}
```

---

### Create Template

```http
POST /api/v1/notifications/templates
Content-Type: application/json

{
  "key": "custom.welcome",
  "name": "Custom Welcome Email",
  "channel": "email",
  "subject_template": "Welcome to {{ organization_name }}!",
  "html_body_template": "<p>Welcome {{ user_name }},</p>...",
  "text_body_template": "Welcome {{ user_name }},\n...",
  "required_variables": ["user_name", "organization_name"],
  "optional_variables": ["inviter_name"],
  "description": "Custom welcome email"
}
```

---

### Update Template

```http
PATCH /api/v1/notifications/templates/{template_id}
Content-Type: application/json

{
  "name": "Updated Name",
  "html_body_template": "<p>Updated</p>",
  "create_new_version": true
}
```

---

### Activate/Archive Template

```http
POST /api/v1/notifications/templates/{template_id}/activate
POST /api/v1/notifications/templates/{template_id}/archive
```

---

### Delete Template

```http
DELETE /api/v1/notifications/templates/{template_id}
```

---

### Preview Template

```http
POST /api/v1/notifications/templates/{template_id}/preview
Content-Type: application/json

{
  "variables": {
    "user_name": "John Doe",
    "organization_name": "Acme Corp"
  },
  "version": 2
}
```

---

### List Template Versions

```http
GET /api/v1/notifications/templates/{template_id}/versions
```

---

### Initialize Default Templates

```http
POST /api/v1/notifications/templates/initialize-defaults
```

---

## Email Providers (Admin)

### List Providers

```http
GET /api/v1/notifications/admin/providers?provider_type=resend&is_active=true&limit=50
```

---

### Get Provider

```http
GET /api/v1/notifications/admin/providers/{config_id}
```

---

### Create Provider

```http
POST /api/v1/notifications/admin/providers
Content-Type: application/json

{
  "name": "resend-primary",
  "provider_type": "resend",
  "config": {
    "api_key": "re_xxx",
    "webhook_secret": "whsec_xxx"
  },
  "sender_identity": "notifications@invoicetruth.com",
  "reply_to": "support@invoicetruth.com",
  "rate_limit_per_second": 10,
  "rate_limit_per_day": 100000,
  "is_default": true
}
```

---

### Update Provider

```http
PATCH /api/v1/notifications/admin/providers/{config_id}
Content-Type: application/json

{
  "name": "Updated Name",
  "sender_identity": "new@domain.com",
  "rate_limit_per_second": 20
}
```

---

### Set Default Provider

```http
POST /api/v1/notifications/admin/providers/{config_id}/set-default
```

---

### Delete Provider

```http
DELETE /api/v1/notifications/admin/providers/{config_id}
```

---

### Test Email

```http
POST /api/v1/notifications/admin/providers/{config_id}/test
Content-Type: application/json

{
  "to_email": "test@example.com",
  "subject": "Test Email",
  "html_body": "<p>Test</p>",
  "text_body": "Test"
}
```

---

### Provider Health

```http
GET /api/v1/notifications/admin/providers/health
GET /api/v1/notifications/admin/providers/{config_id}/health
```

---

## Webhooks

### Email Webhooks

```http
POST /api/v1/webhooks/email/{provider}
```

**Headers:** Provider-specific (see Email Provider Integration Guide)

**Providers:** `ses`, `resend`, `postmark`, `sendgrid`, `smtp`, `{provider}`

---

## Real-Time (SSE)

```http
GET /api/v1/notifications/stream
```

**Events:**
- `connected` - Initial connection
- `notification` - New notification
- `unread_count` - Count updated
- `ping` - Heartbeat (every 30s)
- `close` - Server closing connection

**Event Format:**
```
event: notification
data: {"type": "notification", "data": {...}, "timestamp": "..."}

event: unread_count
data: {"type": "unread_count", "count": 5, "timestamp": "..."}
```

---

## Push Notifications

### Get VAPID Public Key

```http
GET /api/v1/notifications/push/vapid-key
```

---

### Subscribe

```http
POST /api/v1/notifications/push/subscribe
Content-Type: application/json

{
  "endpoint": "https://fcm.googleapis.com/...",
  "keys": {
    "p256dh": "base64url...",
    "auth": "base64url..."
  }
}
```

---

### Unsubscribe

```http
DELETE /api/v1/notifications/push/unsubscribe?endpoint=...
```

---

### List Subscriptions

```http
GET /api/v1/notifications/push/subscriptions
```

---

### Send Test Push

```http
POST /api/v1/notifications/push/test
Content-Type: application/json

{
  "title": "Test",
  "body": "Test push notification",
  "tag": "test",
  "require_interaction": false
}
```

---

## Admin Dashboard & Analytics

### Admin Dashboard

```http
GET /api/v1/admin/notifications/dashboard?hours=24
```

**Response:**

```json
{
  "total_notifications": 1500,
  "pending_notifications": 23,
  "successful_submissions": 1450,
  "confirmed_deliveries": 1400,
  "failed_deliveries": 50,
  "suppressed_notifications": 27,
  "queue_backlog": 15,
  "avg_processing_time_ms": 245.3,
  "provider_health": {
    "resend-primary": "healthy",
    "postmark-backup": "healthy"
  },
  "bounce_rate": 1.2,
  "complaint_rate": 0.1
}
```

---

### Delivery Logs

```http
GET /api/v1/admin/notifications/delivery-logs?organization_id=uuid&channel=email&status=bounced&limit=100
```

---

### Notification Detail

```http
GET /api/v1/admin/notifications/delivery-logs/{notification_id}
```

---

### Analytics

```http
GET /api/v1/admin/notifications/analytics?days=30&organization_id=uuid
```

**Response:**

```json
{
  "period_start": "ISO8601",
  "period_end": "ISO8601",
  "total_notifications": 1500,
  "by_channel": {"email": 800, "in_app": 600, "digest": 100},
  "by_category": {"security": 200, "approval": 400, ...},
  "by_priority": {"critical": 10, "urgent": 50, ...},
  "by_status": {"delivered": 1200, "read": 800, "failed": 50, ...},
  "delivery_latency": {"email": 1250.5, "in_app": 12.3, "digest": 45000.0},
  "provider_acceptance_rates": {"resend": 99.5, "postmark": 99.8},
  "confirmed_delivery_rates": {"email": 95.2, "in_app": 100.0},
  "failure_rates": {"email": 2.1, "in_app": 0.0},
  "retry_rates": {"email": 5.3, "in_app": 0.0},
  "suppression_rates": {"overall": 1.8},
  "bounce_rates": {"email": 1.2},
  "complaint_rates": {"email": 0.1},
  "unread_trends": [{"date": "2026-12-01", "unread_count": 45}, ...]
}
```

---

## Suppression Management

### List Suppressions

```http
GET /api/v1/admin/notifications/suppressions?reason=hard_bounce&provider=resend&active_only=true&limit=100
```

---

### Suppression Stats

```http
GET /api/v1/admin/notifications/suppressions/stats
```

---

### Cleanup Expired

```http
POST /api/v1/admin/notifications/suppressions/cleanup
```

---

## Error Responses

All errors follow this format:

```json
{
  "status": 400,
  "code": "error_code",
  "title": "Error Title",
  "detail": "Human-readable description"
}
```

**Common Codes:**

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `permission_denied` | 403 | Insufficient permissions |
| `not_found` | 404 | Resource not found |
| `validation_error` | 400 | Invalid request body |
| `invalid_state_transition` | 400 | Invalid notification status change |
| `template_not_found` | 404 | Template not found |
| `provider_not_found` | 404 | Email provider not configured |
| `preference_not_found` | 404 | User preference not set |
| `unauthorized` | 401 | Missing or invalid token |
| `rate_limited` | 429 | Too many requests |

---

## Rate Limits

| Endpoint | Limit |
|----------|-------|
| List/Read | 100/min |
| Create/Update | 30/min |
| Admin | 100/min |
| Webhooks | Provider limits |

---

*End of API Reference*