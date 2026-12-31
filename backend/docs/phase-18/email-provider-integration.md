# Phase 18 — Email Provider Integration Guide

**Version:** 1.0  
**Date:** December 17, 2026

---

## Overview

The email delivery system uses a provider adapter pattern supporting 5 transactional email providers. All providers implement a common interface for sending, webhook processing, and health checks.

---

## Supported Providers

| Provider | Class | Free Tier | Best For |
|----------|-------|-----------|----------|
| **Resend** | `ResendAdapter` | 3,000 emails/month | Modern API, great deliverability |
| **Postmark** | `PostmarkAdapter` | 100/month (dev) | Transactional focus, fast delivery |
| **SendGrid** | `SendGridAdapter` | 100/day | Enterprise features, analytics |
| **Amazon SES** | `SESAdapter` | 62K/month (AWS) | High volume, AWS integration |
| **SMTP** | `SMTPAdapter` | Varies | Legacy systems, custom providers |

---

## Provider Configuration

### Resend (Recommended)

```json
{
  "api_key": "re_xxxxxxxxxxxx",
  "webhook_secret": "whsec_xxxxxxxxxxxx"
}
```

**Setup:**
1. Create account at resend.com
2. Verify domain
2. Generate API key
3. Configure webhook endpoint: `https://yourdomain.com/api/v1/webhooks/email/resend`
4. Add webhook secret to config

### Postmark

```json
{
  "server_token": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "account_token": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "webhook_token": "your-webhook-token"
}
```

**Setup:**
1. Create Postmark account
2. Verify sender signature
3. Get server token from server settings
4. Configure webhook: `https://yourdomain.com/api/v1/webhooks/email/postmark`

### SendGrid

```json
{
  "api_key": "SG.xxxxxxxxxxxx",
  "webhook_secret": "your-webhook-secret"
}
```

**Setup:**
1. Create SendGrid account
2. Verify sender identity
3. Create API key with Mail Send permissions
5. Configure Event Webhook: `https://yourdomain.com/api/v1/webhooks/email/sendgrid`

### Amazon SES

```json
{
  "access_key": "<aws-access-key-id>",
  "secret_key": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "region": "us-east-1",
  "webhook_secret": "your-webhook-secret"
}
```

**Setup:**
1. Verify email/domain in SES console
2. Request production access (sandbox limits: 200/day)
3. Create IAM user with `ses:SendEmail` permission
4. Configure SNS topic for bounces/complaints
6. Subscribe HTTPS endpoint: `https://yourdomain.com/api/v1/webhooks/email/ses`

### SMTP (Generic)

```json
{
  "host": "smtp.example.com",
  "port": 587,
  "username": "your-username",
  "password": "your-password",
  "use_tls": true,
  "use_ssl": false
}
```

---

## Webhook Processing

All providers implement standardized webhook handling:

### Event Types Normalized

| Provider | Delivered | Bounced | Complained | Rejected | Unsubscribed |
|----------|-----------|---------|------------|----------|--------------|
| **Resend** | `email.delivered` | `email.bounced` | `email.complained` | — | — |
| **Postmark** | `Delivery` | `Bounce` | `SpamComplaint` | — | — |
| **SendGrid** | `delivered` | `bounce`/`dropped` | `spam_report` | `blocked` | `unsubscribe` |
| **SES** | `Delivery` (SNS) | `Bounce` (SNS) | `Complaint` (SNS) | — | — |
| **SMTP** | N/A | N/A | N/A | N/A | N/A |

### Webhook Security

Each provider implements signature verification:

```python
# Resend - Svix
svix_signature = headers.get("svix-signature")
svix_timestamp = headers.get("svix-timestamp")
svix_id = headers.get("svix-id")
# Verify: HMAC-SHA256(svix_id + "." + svix_timestamp + "." + payload, secret)

# Postmark - Token
token = headers.get("X-Postmark-Webhook-Token")
# Compare with configured token

# SendGrid - HMAC
signature = headers.get("X-Twilio-Email-Event-Webhook-Signature")
timestamp = headers.get("X-Twilio-Email-Event-Webhook-Timestamp")
# Verify: HMAC-SHA256(timestamp + "." + payload, secret)

# SES - SNS Signature
# Verify SNS message signature via AWS SDK
```

---

## Provider Health & Failover

### Health Checks

Each provider implements `check_provider_health()`:

```python
result = provider_service.check_provider_health(config_id)
# Returns: {healthy: bool, provider: str, last_check: datetime, error?: str}
```

**Health States:**
- `healthy` - All checks pass
- `degraded` - 3+ consecutive failures
- `unavailable` - 5+ consecutive failures (circuit breaker open)

### Circuit Breaker

- Opens after 3 consecutive failures
- Prevents cascade failures
- Auto-recovers after 60 seconds
- Manual reset via admin API

### Failover Logic

```python
def get_best_available_provider():
    # 1. Default provider if healthy
    # 2. First healthy provider
    # 3. First non-unavailable provider
    # 4. None (queue for retry)
```

---

## Email Templates

### Template Structure

```json
{
  "key": "approval.requested",
  "name": "Approval Requested",
  "channel": "email",
  "subject_template": "Approval requested: {{ approval_title }}",
  "html_body_template": "<p>Hello,</p><p>Your approval is requested for <strong>{{ approval_title }}</strong>.</p><p><a href=\"{{ deep_link }}\">Review and approve</a></p>",
  "text_body_template": "Hello,\nYour approval is requested for {{ approval_title }}.\nReview at: {{ deep_link }}",
  "required_variables": ["approval_title", "deep_link"],
  "optional_variables": ["amount", "due_date", "requester"]
}
```

### Default Templates (Auto-initialized)

| Key | Channel | Use Case |
|-----|---------|----------|
| `document.uploaded` | email, in_app | New document |
| `ocr.completed` | email, in_app | OCR done |
| `ocr.review_required` | email, in_app | Review needed |
| `supplier.unresolved` | email, in_app | Supplier issue |
| `approval.requested` | email, in_app | Approval request |
| `approval.approved` | email, in_app | Approved |
| `discrepancy.detected` | email, in_app | Discrepancy |
| `delivery.delivered` | email, in_app | Delivered |
| `delivery.exception` | email, in_app | Exception |
| `payment.reconciled` | email, in_app | Reconciled |
| `payment.mismatch` | email, in_app | Mismatch |
| `investigation.assigned` | email, in_app | Assigned |
| `evidence.access_requested` | email, in_app | Access request |
| `integration.disconnected` | email, in_app | Disconnected |
| `subscription.limit_approaching` | email, in_app | Limit warning |
| `security.incident` | email, in_app | Security alert |
| `digest.daily` / `digest.weekly` | digest | Summaries |
| `reminder.*` | email, in_app | Reminders |

### Template Versioning

- Each change creates new version
- Previous versions retained for audit
- `current_version` tracks active version
- Preview API: `POST /api/v1/notifications/templates/{id}/preview`

---

## Suppression Management

### Automatic Suppression

| Reason | Trigger | Duration |
|--------|---------|----------|
| `hard_bounce` | Permanent delivery failure | Permanent |
| `complaint` | Spam complaint | Permanent |
| `unsubscribe` | User unsubscribed | Permanent |
| `soft_bounce` | Temporary failure (3+) | 7 days |
| `invalid_recipient` | Invalid email format | Permanent |

### Suppression API

```bash
# List suppressions
GET /api/v1/admin/notifications/suppressions?reason=hard_bounce&active_only=true

# Add manual suppression
POST /api/v1/admin/notifications/suppressions
{ "email": "user@example.com", "reason": "manual_block", "notes": "Requested by user" }

# Remove suppression
DELETE /api/v1/admin/notifications/suppressions/{email}

# Sync from provider
POST /api/v1/admin/notifications/suppressions/sync
{ "provider": "resend", "suppressions": [...] }
```

---

## Rate Limiting

| Provider | Default Limit | Configurable |
|----------|---------------|--------------|
| Resend | 10/sec, 100K/day | Yes |
| Postmark | 10/sec, 100K/day | Yes |
| SendGrid | 10/sec, 100K/day | Yes |
| SES | Account limit | Yes |
| SMTP | Server limit | Yes |

Configure per-provider:
```json
{
  "rate_limit_per_second": 10,
  "rate_limit_per_day": 100000
}
```

---

## Testing

### Test Email

```bash
POST /api/v1/admin/notifications/providers/{config_id}/test
{
  "to_email": "test@example.com",
  "subject": "Test Email",
  "html_body": "<p>Test</p>",
  "text_body": "Test"
}
```

### SendGrid Event Testing

```bash
# Use SendGrid's test webhook feature or ngrok for local testing
ngrok http 8000
# Configure webhook URL: https://xxx.ngrok.io/api/v1/webhooks/email/sendgrid
```

---

## Troubleshooting

| Issue | Cause | Solution |
|-------|-------|----------|
| Emails not sending | Invalid credentials | Verify API keys, check provider dashboard |
| High bounce rate | Invalid recipients | Clean list, check suppression list |
| Webhooks not received | URL not accessible | Check firewall, use ngrok for local |
| High complaint rate | Unwanted emails | Add unsubscribe, review content |
| Rate limited | Exceeded limits | Increase limits or batch sends |

---

## Production Checklist

- [ ] Provider credentials stored securely (encrypted)
- [ ] Webhook URLs configured in provider dashboards
- [ ] Sender domains verified in all providers
- [ ] SPF/DKIM/DMARC records configured
- [ ] Test emails sent successfully
- [ ] Webhook endpoints receiving events
- [ ] Suppression sync working
- [ ] Rate limits configured appropriately
- [ ] Health checks passing
- [ ] Failover tested
- [ ] Monitoring alerts configured

---

*End of Email Provider Integration Guide*
