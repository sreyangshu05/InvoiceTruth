# Phase 18 — Event Catalog

**Version:** 1.0  
**Date:** December 17, 2026

---

## Event Contract

All business events follow this standardized contract:

```json
{
  "event_id": "uuid",
  "event_type": "document.uploaded",
  "event_version": "1",
  "source_module": "documenthub",
  "organization_id": "uuid",
  "correlation_id: "string",
  "timestamp": "2026-12-17T10:30:00Z",
  "payload": {},
  "idempotency_key": "documenthub:document.uploaded:uuid:uuid"
}
```

---

## Event Catalog by Module

### DocumentHub

| Event Type | Description | Payload | Default Priority | Channels | Template |
|------------|-------------|---------|------------------|----------|----------|
| `document.uploaded` | New document uploaded | `document_id`, `file_name`, `file_size`, `category`, `uploaded_by_user_id` | Normal | In-App, Digest, Email (if enabled) | `document.uploaded` |
| `document.scan.completed` | Security scan finished | `document_id`, `file_name`, `scan_status` (clean/quarantined) | Normal | In-App, Digest | `document.scan_completed` |

---

### TruthOCR

| Event Type | Description | Payload | Default Priority | Channels | Template |
|------------|-------------|---------|------------------|----------|----------|
| `ocr.job.completed` | OCR processing finished | `ocr_job_id`, `document_id`, `document_name`, `status`, `confidence_score`, `page_count` | Normal | In-App, Email, Digest | `ocr.completed` |
| `ocr.job.review_required` | Human review needed | `ocr_job_id`, `document_id`, `document_name`, `fields_requiring_review`, `confidence_score` | Important | In-App, Email | `ocr.review_required` |

---

### EntityLink / PurchaseVerify

| Event Type | Description | Payload | Default Priority | Channels | Template |
|------------|-------------|---------|------------------|----------|----------|
| `supplier.unresolved` | Supplier identity not matched | `supplier_name`, `suggested_matches`, `document_count` | Important | In-App, Email | `supplier.unresolved` |
| `purchase_order.approved` | PO approved | `purchase_order_id`, `title`, `amount`, `approver`, `approved_at` | Normal | In-App, Email, Digest | `approval.approved` |

---

### DeliveryProof

| Event Type | Description | Payload | Default Priority | Channels | Template |
|------------|-------------|---------|------------------|----------|----------|
| `delivery.delivered` | Delivery confirmed | `tracking_number`, `carrier`, `delivered_at`, `recipient` | Normal | In-App, Digest | `delivery.delivered` |
| `delivery.exception` | Delivery issue | `tracking_number`, `carrier`, `exception_reason`, `next_action` | Urgent | In-App, Email | `delivery.exception` |

---

### PayMatch

| Event Type | Description | Payload | Default Priority | Channels | Template |
|------------|-------------|---------|------------------|----------|----------|
| `payment.reconciled` | Reconciliation complete | `reconciliation_session_id`, `total_transactions`, `matched`, `partial`, `unmatched`, `exceptions`, `financial_account_id` | Normal | In-App, Digest | `payment.reconciled` |
| `payment.mismatch` | Reconciliation mismatch | `reconciliation_session_id`, `exception_count`, `financial_account_id` | Urgent | In-App, Email | `payment.mismatch` |

---

### DiscrepancyIQ

| Event Type | Description | Payload | Default Priority | Channels | Template |
|------------|-------------|---------|------------------|----------|----------|
| `discrepancy.detected` | New discrepancy found | `discrepancy_id`, `discrepancy_type`, `supplier_name`, `amount`, `document_reference` | Important | In-App, Email | `discrepancy.detected` |

---

### WorkflowFlow

| Event Type | Description | Payload | Default Priority | Channels | Template |
|------------|-------------|---------|------------------|----------|----------|
| `approval.requested` | Approval needed | `approval_id`, `title`, `amount`, `due_date`, `requester` | Important | In-App, Email | `approval.requested` |
| `approval.approved` | Approval granted | `approval_id`, `title`, `approver`, `approved_at` | Normal | In-App, Email, Digest | `approval.approved` |
| `investigation.assigned` | Investigation assigned | `investigation_id`, `title`, `assignee`, `priority` | Important | In-App, Email | `investigation.assigned` |

---

### EvidenceVault

| Event Type | Description | Payload | Default Priority | Channels | Template |
|------------|-------------|---------|------------------|----------|----------|
| `evidence.access_requested` | Legal access requested | `evidence_id`, `evidence_name`, `requester`, `purpose` | Urgent | In-App, Email | `evidence.access_requested` |

---

### IntegrationHub

| Event Type | Description | Payload | Default Priority | Channels | Template |
|------------|-------------|---------|------------------|----------|----------|
| `integration.disconnected` | Provider disconnected | `integration_id`, `integration_name`, `provider`, `error`, `disconnected_at` | Urgent | In-App, Email | `integration.disconnected` |

---

### AdminControl

| Event Type | Description | Payload | Default Priority | Channels | Template |
|------------|-------------|---------|------------------|----------|----------|
| `security.incident.created` | Security incident | `incident_id`, `title`, `severity`, `category`, `affected_systems`, `detected_at` | Critical | In-App, Email (immediate) | `security.incident` |
| `subscription.limit_approaching` | Usage limit warning | `limit_type`, `current_usage`, `limit`, `percentage_used`, `reset_date` | Important | In-App, Email | `subscription.limit_approaching` |

---

## Routing Rules Summary

| Event Type | Recipients | Channels | Priority Override |
|------------|------------|----------|-------------------|
| `document.uploaded` | Owner, Org Admins | In-App, Digest | — |
| `ocr.job.completed` | Uploader | In-App, Email, Digest | — |
| `ocr.job.review_required` | Assigned Reviewers, Org Admins | In-App, Email | — |
| `supplier.unresolved` | AP Team, Org Admins | In-App, Email | — |
| `purchase_order.approved` | Requester, Approvers | In-App, Email, Digest | — |
| `discrepancy.detected` | AP Team, Org Admins | In-App, Email | — |
| `delivery.delivered` | Recipient, Org Admins | In-App, Digest | — |
| `delivery.exception` | Recipient, Logistics Team, Org Admins | In-App, Email | — |
| `payment.reconciled` | Finance Team | In-App, Digest | — |
| `payment.mismatch` | Finance Team, Approver, Org Admins | In-App, Email | — |
| `investigation.assigned` | Assignee | In-App, Email | — |
| `approval.requested` | Approver | In-App, Email | — |
| `evidence.access_requested` | Evidence Owner, Legal Team | In-App, Email | — |
| `integration.disconnected` | Integration Owner, Org Admins | In-App, Email | — |
| `subscription.limit_approaching` | Billing Admin, Org Owner | In-App, Email | — |
| `security.incident.created` | Security Team, Platform Admins | In-App, Email (immediate) | Critical |

---

## Idempotency Keys

| Level | Format | Example |
|-------|--------|---------|
| Event Consumption | `{source}:{event_type}:{event_id}` | `documenthub:document.uploaded:uuid` |
| Notification Creation | `notif:{event_id}:{channel}:{user_id}` | `notif:uuid:email:uuid` |
| Provider Delivery | `provider:{notification_id}:{recipient_id}:{attempt}` | `resend:uuid:uuid:1` |
| Webhook Processing | `{provider}:{provider_event_id}` | `resend:evt_xxx` |

---

## Event Versioning

- All events start at version `1`
- Breaking changes require new version
- Consumers should handle missing fields gracefully
- Version in `event_version` field

---

*End of Event Catalog*