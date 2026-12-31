# Phase 18 — Template Management Guide

**Version:** 1.0  
**Date:** December 17, 2026

---

## Overview

The template management system provides version-controlled, multi-channel notification templates with safe Jinja2 rendering, preview capabilities, and default templates for all InvoiceTruth modules.

---

## Template Structure

### Template Model

```python
class NotificationTemplate:
    template_id: UUID
    key: str                    # Unique key (e.g., "approval.requested")
    name: str                   # Human-readable name
    description: str | None
    channel: str                # "email" | "in_app" | "digest"
    subject_template: str | None    # Email subject (Jinja2)
    html_body_template: str       # HTML body (Jinja2)
    text_body_template: str       # Plain text body (Jinja2)
    required_variables: list[str] # Required template variables
    optional_variables: list[str] # Optional template variables
    status: str                   # "draft" | "active" | "archived"
    current_version: int          # Active version number
```

### Versioning

- Every content change creates new version
- Previous versions retained indefinitely
- `current_version` tracks active version
- Rollback: activate any previous version

---

## Template Lifecycle

```
DRAFT → ACTIVE → ARCHIVED
  ↑____________|
```

- **Draft**: Editing, not used for delivery
- **Active**: Used for notifications
- **Archived**: Retired, retained for history

---

## API Reference

### List Templates

```bash
GET /api/v1/notifications/templates?channel=email&status=active&limit=50&offset=0
```

### Get Template

```bash
GET /api/v1/notifications/templates/{template_id}
GET /api/v1/notifications/templates/key/{key}/{channel}
```

### Create Template

```bash
POST /api/v1/notifications/templates
{
  "key": "custom.welcome",
  "name": "Custom Welcome Email",
  "channel": "email",
  "subject_template": "Welcome to {{ organization_name }}!",
  "html_body_template": "<p>Welcome {{ user_name }},</p><p>Thanks for joining {{ organization_name }}.</p>",
  "text_body_template": "Welcome {{ user_name }},\nThanks for joining {{ organization_name }}.",
  "required_variables": ["user_name", "organization_name"],
  "optional_variables": ["inviter_name"],
  "description": "Custom welcome email for new users"
}
```

### Update Template

```bash
PATCH /api/v1/notifications/templates/{template_id}
{
  "name": "Updated Name",
  "html_body_template": "<p>Updated content</p>",
  "create_new_version": true
}
```

### Activate/Archive

```bash
POST /api/v1/notifications/templates/{template_id}/activate
POST /api/v1/notifications/templates/{template_id}/archive
```

### Preview Template

```bash
POST /api/v1/notifications/templates/{template_id}/preview
{
  "variables": {
    "user_name": "John Doe",
    "organization_name": "Acme Corp"
  },
  "version": 2
}
```

Response:
```json
{
  "subject": "Welcome to Acme Corp!",
  "html_body": "<p>Welcome John Doe,</p><p>Thanks for joining Acme Corp.</p>",
  "text_body": "Welcome John Doe,\nThanks for joining Acme Corp."
}
```

### List Versions

```bash
GET /api/v1/notifications/templates/{template_id}/versions
```

### Initialize Defaults

```bash
POST /api/v1/notifications/templates/initialize-defaults
```

---

## Template Syntax (Jinja2)

### Basic Variables

```jinja2
{{ variable_name }}
{{ user.name }}
{{ organization.settings.timezone }}
```

### Conditionals

```jinja2
{% if amount %}
  <p>Amount: {{ amount }}</p>
{% endif %}

{% if priority == "critical" %}
  <span class="critical">URGENT</span>
{% elif priority == "urgent" %}
  <span class="urgent">Important</span>
{% else %}
  <span class="normal">Normal</span>
{% endif %}
```

### Loops

```jinja2
{% for item in items %}
  <li>{{ item.name }} - {{ item.amount }}</li>
{% endfor %}
```

### Filters

```jinja2
{{ amount | currency }}
{{ date | datetimeformat("%Y-%m-%d") }}
{{ name | upper }}
{{ description | truncate(100) }}
{{ url | safe }}
```

### Security: Autoescaping

- All variables auto-escaped by default
- Use `| safe` only for trusted HTML content
- Never use `| safe` with user-provided content

---

## Default Templates

The system initializes these templates on first run:

### Email Templates

| Key | Name | Variables |
|-----|------|-----------|
| `document.uploaded` | Document Uploaded | `file_name`, `file_size`, `uploaded_by`, `deep_link` |
| `document.scan_completed` | Document Scan Completed | `file_name`, `scan_status` |
| `ocr.completed` | OCR Processing Completed | `document_name`, `confidence_score`, `page_count` |
| `ocr.review_required` | OCR Review Required | `document_name`, `confidence_score`, `fields_requiring_review`, `deep_link` |
| `supplier.unresolved` | Supplier Identity Unresolved | `supplier_name`, `suggested_matches`, `document_count` |
| `approval.requested` | Approval Requested | `approval_title`, `amount`, `due_date`, `requester`, `deep_link` |
| `approval.approved` | Approval Approved | `approval_title`, `approver`, `approved_at` |
| `discrepancy.detected` | Discrepancy Detected | `discrepancy_type`, `supplier_name`, `amount`, `document_reference`, `deep_link` |
| `delivery.delivered` | Delivery Completed | `tracking_number`, `carrier`, `delivered_at`, `recipient` |
| `delivery.exception` | Delivery Exception | `tracking_number`, `exception_reason`, `carrier`, `next_action`, `deep_link` |
| `payment.reconciled` | Payment Reconciled | `payment_reference`, `amount`, `matched_invoices` |
| `payment.mismatch` | Payment Mismatch | `payment_reference`, `mismatch_details`, `expected_amount`, `actual_amount`, `deep_link` |
| `investigation.assigned` | Investigation Assigned | `investigation_title`, `assignee`, `priority`, `deep_link` |
| `evidence.access_requested` | Evidence Access Requested | `evidence_name`, `requester`, `purpose`, `deep_link` |
| `integration.disconnected` | Integration Disconnected | `integration_name`, `provider`, `error`, `disconnected_at`, `deep_link` |
| `subscription.limit_approaching` | Subscription Limit Approaching | `limit_type`, `current_usage`, `limit`, `percentage_used`, `deep_link` |
| `security.incident` | Security Incident | `incident_title`, `severity`, `category`, `affected_systems`, `detected_at`, `deep_link` |

### In-App Templates

Same keys, shorter content optimized for notification center.

### Digest Templates

| Key | Description |
|-----|-------------|
| `digest.daily` | Daily summary with grouped notifications |
| `digest.weekly` | Weekly summary |

### Reminder Templates

| Key | Description |
|-----|-------------|
| `reminder.approval_pending` | Pending approval reminder |
| `reminder.ocr_review` | OCR review reminder |
| `reminder.discrepancy` | Unresolved discrepancy reminder |
| `reminder.invitation_expiring` | Invitation expiring |
| `reminder.integration_disconnected` | Integration disconnected reminder |

---

## Template Variables Reference

### Common Variables (All Templates)

| Variable | Type | Description |
|----------|------|-------------|
| `event_type` | string | Event type (e.g., "document.uploaded") |
| `source_module` | string | Source module (e.g., "documenthub") |
| `organization_id` | string | Organization UUID |
| `correlation_id` | string | Request correlation ID |
| `timestamp` | string | ISO8601 timestamp |
| `deep_link` | string | Direct link to resource |
| `deep_link_target` | string | Target type (document, approval, etc.) |
| `deep_link_target_id` | string | Target resource UUID |

### Event-Specific Variables

| Event | Variables |
|-------|-----------|
| `document.uploaded` | `file_name`, `file_size`, `uploaded_by`, `category` |
| `ocr.completed` | `document_name`, `confidence_score`, `page_count` |
| `ocr.review_required` | `document_name`, `confidence_score`, `fields_requiring_review` |
| `approval.requested` | `approval_title`, `amount`, `due_date`, `requester` |
| `discrepancy.detected` | `discrepancy_type`, `supplier_name`, `amount`, `document_reference` |
| `payment.mismatch` | `payment_reference`, `mismatch_details`, `expected_amount`, `actual_amount` |

---

## Best Practices

### 1. Variable Naming

```jinja2
<!-- Good -->
{{ user_name }}
{{ approval_title }}
{{ due_date }}

<!-- Avoid -->
{{ name }}        <!-- Ambiguous -->
{{ title }}       <!-- Could be anything -->
{{ date }}        <!-- Which date? -->
```

### 2. Required vs Optional

```python
# Template definition
required_variables = ["user_name", "deep_link"]
optional_variables = ["amount", "due_date", "requester"]

# Template usage
{% if amount %}Amount: {{ amount }}{% endif %}
{% if due_date %}Due: {{ due_date }}{% endif %}
```

### 3. Fallback Values

```jinja2
{{ user_name | default("User") }}
{{ amount | default("N/A") }}
{{ due_date | default("Not set") }}
```

### 4. HTML vs Text

```jinja2
<!-- HTML Template -->
<p>Hello {{ user_name }},</p>
<p>Your approval for <strong>{{ approval_title }}</strong> is requested.</p>
<p><a href="{{ deep_link }}">Review and approve</a></p>

<!-- Text Template -->
Hello {{ user_name }},
Your approval for {{ approval_title }} is requested.
Review at: {{ deep_link }}
```

### 5. Testing

```bash
# Preview with test data
POST /api/v1/notifications/templates/{id}/preview
{
  "variables": {
    "user_name": "John Doe",
    "approval_title": "Q4 Budget Approval",
    "amount": "$50,000",
    "due_date": "2026-12-31",
    "deep_link": "https://app.invoicetruth.com/approvals/uuid"
  }
}
```

---

## Migration from Legacy Templates

If migrating from hardcoded templates:

1. Extract all hardcoded templates
2. Create template records via API
3. Update code to use `TemplateService.preview_template()` or `NotificationCreationService`
4. Test with real data
5. Deploy with feature flag
5. Monitor and iterate

---

## Security Considerations

1. **Sandboxed Rendering**: Jinja2 SandboxedEnvironment prevents code execution
2. **Auto-escaping**: All variables escaped by default
3. **No Arbitrary Code**: No `__import__`, `eval`, `exec`, `subprocess`
4. **Variable Validation**: Required variables checked before render
5. **Size Limits**: Templates limited to 100KB each
6. **Variable Limits**: Max 50 variables per template

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Template not found | Check key + channel match, verify status=active |
| Variable undefined | Add to required/optional variables, provide default |
| Rendering error | Check Jinja2 syntax, test with preview API |
| HTML not rendering | Ensure channel=email for HTML templates |
| Version not activating | Check template status, only draft→active allowed |

---

*End of Template Management Guide*