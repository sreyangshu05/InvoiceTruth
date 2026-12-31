# DeliveryProof Known Limitations

## Overview

Documented limitations, known issues, and planned improvements for the DeliveryProof module (Phase 10) as of release 0.10.1.

### Resolved in Phase 10 Hardening (2026-12-29)

| Area | Fix Applied | Verification |
| :--- | :--- | :--- |
| **N+1 query in `list_shipments`** | Replaced per-shipment event count queries with a single batched `GROUP BY DeliveryEvent.shipment_id` query. | `backend/tests/test_deliveryproof_phase10.py` |
| **Bounded PO delivery timeline** | Added `GET /api/v1/deliveryproof/purchase-orders/{purchase_order_id}/timeline` returning tenant-scoped, paginated delivery events. | `backend/tests/test_deliveryproof_phase10.py` |
| **Shipment CSV export (formula-safe)** | Added `GET /api/v1/deliveryproof/shipments/export` with `_csv_safe()` spreadsheet formula-injection neutralization. | `backend/tests/test_deliveryproof_phase10.py` |
| **Tracking URL scheme validation** | `ShipmentCreate.tracking_url` now rejects non-`http(s)` schemes (e.g., `javascript:`, `data:`). | `backend/tests/test_deliveryproof_phase10.py` |
| **Concurrent edit protection** | `update_shipment_status` and `capture_carrier_event` now use `SELECT ... FOR UPDATE` (`with_for_update()`) scoped by `organization_id` and `is_deleted IS FALSE`. | `backend/tests/test_deliveryproof_phase10.py` |
| **Date & duplicate reference validation** | `create_shipment` rejects `expected_delivery_date < dispatch_date` (`422`) and `capture_carrier_event` trims `source_reference` before duplicate checking. | `backend/tests/test_deliveryproof_phase10.py` |
| **Session fixation & IP allowlisting** | Shared platform controls implemented (`rotate_browser_session()` in `auth/session.py` and `INVOICETRUTH_ALLOWED_CLIENT_IPS` in `api/security.py`). | `backend/tests/test_security_controls_complete.py` |

---

## Functional Limitations

### Shipment & Carrier Management

| Limitation | Impact | Workaround | Planned Fix |
|------------|--------|------------|-------------|
| **No carrier API adapters** | Only generic `carrier_api` source; no FedEx/UPS/DHL specific adapters | Manual entry or generic API | Phase 11: Carrier adapter framework |
| **No real-time tracking UI** | Tracking events stored but no live map view | External carrier tracking links | Phase 11: Live tracking widget |
| **No carrier performance analytics** | No carrier scorecards or SLA tracking | Manual reporting | Phase 11: Carrier analytics dashboard |
| **No multi-leg shipments** | Single origin→destination per shipment | Create multiple shipments | Phase 11: Multi-leg shipment support |
| **No shipment consolidation** | Cannot combine multiple POs into one shipment | Manual consolidation | Phase 11: Shipment consolidation |

### Goods Receipt & Inspection

| Limitation | Impact | Workaround | Planned Fix |
|------------|--------|------------|-------------|
| **No mobile GRN app** | Warehouse staff need desktop/tablet | Responsive web, offline sync planned | Phase 11: Native mobile app |
| **No voice-based inspection** | Inspectors type on mobile | Text input only | Phase 11: Voice notes |
| **No barcode/QR scanning in web** | Serial/batch entry manual | Camera access limited in browser | Phase 11: Native app with scanner |
| **No automated inspection scheduling** | Manual inspection creation | Manual creation | Phase 11: Auto-schedule by category |
| **No statistical sampling** | 100% inspection or manual sampling | Manual sampling | Phase 11: AQL sampling plans |
| **No calibration tracking** | Inspection equipment calibration not tracked | External tracking | Phase 11: Equipment management |

### Acceptance Workflow

| Limitation | Impact | Workaround | Planned Fix |
|------------|--------|------------|-------------|
| **No delegation** | Reviewers cannot delegate approval | Manual reassignment | Phase 11: Delegation rules |
| **No escalation timers** | Stuck acceptances require manual follow-up | Manual reminders | Phase 11: SLA/escalation timers |
| **No mobile approvals** | Approval via web only | Mobile web | Phase 11: Native mobile/app |
| **No bulk acceptance** | One-by-one line acceptance | Individual acceptance | Phase 11: Bulk accept with conditions |

### Service Completion

| Limitation | Impact | Workaround | Planned Fix |
|------------|--------|------------|-------------|
| **No resource scheduling** | Personnel/equipment scheduling external | External tools | Phase 11: Resource scheduling |
| **No SLA monitoring** | Service level agreements not monitored | Manual monitoring | Phase 11: SLA dashboard |
| **No contract value tracking** | Milestone values tracked but not contract spend | Manual tracking | Phase 11: Contract financials |
| **No subcontractor management** | Subcontractors not modeled | Provider = main contractor | Phase 11: Subcontractor support |

### Evidence & OCR

| Limitation | Impact | Workaround | Planned Fix |
|------------|--------|------------|-------------|
| **No ML-based classification** | Rule-based only; may miss document types | Manual classification | Phase 11: ML classifier |
| **No handwriting verification** | Signature detected but not verified | Manual verification | Phase 11: Handwriting analysis |
| **No document tampering detection** | Only checksum verification | Visual inspection | Phase 11: Forensic analysis |
| **No multi-page document stitching** | Each page processed separately | Manual combine | Phase 11: Document assembly |
| **No custom field extraction** | Fixed extraction schema | Manual entry | Phase 11: Custom extraction templates |

---

## Technical Limitations

### Performance

| Limitation | Current Limit | Impact | Mitigation |
|------------|---------------|--------|------------|
| **Matching latency** | ~100ms per invoice | Batch processing slow | Async processing, caching |
| **Verification latency** | ~200ms per match | High-volume delays | Batch verification job |
| **Database connections** | Pool size 20 | Connection exhaustion under load | Increase pool, read replicas |
| **Index bloat** | Frequent updates on `updated_at` | Degraded query performance | Scheduled `REINDEX` |
| **Audit table growth** | Unbounded | Storage, query slowdown | Partitioning, archiving |
| **Timeline reconstruction** | O(n) per PO | Slow for high-activity POs | Materialized views |

### Scalability

| Limitation | Current Limit | Impact | Mitigation |
|------------|---------------|--------|------------|
| **Single-tenant DB** | All tenants in one DB | Noisy neighbor, blast radius | Multi-tenant sharding (Phase 11) |
| **No horizontal scaling** | Single backend instance | Throughput ceiling | Stateless design, K8s HPA |
| **Synchronous integrations** | DocumentHub/TruthOCR calls block | Cascading failures | Async event-driven (Phase 11) |
| **In-memory caching only** | Redis not fully utilized | Cache misses | Expand Redis usage |

### Data Integrity

| Limitation | Risk | Mitigation |
|------------|------|------------|
| **Deferrable FK constraints** | Temporary FK violations in transaction | Application-level validation |
| **No optimistic locking** | Lost updates on concurrent edits | Pessimistic locking via `SELECT FOR UPDATE` |
| **Soft delete not enforced in all queries** | Accidental hard deletes | Code review, linting rules |
| **No referential integrity on polymorphic FKs** | `target_entity_id` can reference any entity | Application validation |
| **No cascade delete for evidence** | Orphaned evidence if document deleted | Soft delete on documents |

---

## Integration Limitations

### DocumentHub

| Limitation | Impact |
|------------|--------|
| No webhook for document updates | Polling required for status changes |
| OCR job status not real-time | UI shows stale status |
| Document deletion not cascaded | Orphaned evidence records |

### TruthOCR

| Limitation | Impact |
|------------|--------|
| No confidence calibration | Thresholds may not generalize |
| Fixed extraction schema | Custom fields not supported |
| No incremental extraction | Full re-extract on any change |

### EntityLink

| Limitation | Impact |
|------------|--------|
| Supplier creation requires approval | Blocks shipment/GRN creation flow |
| No real-time sync | Supplier changes not immediately visible |
| Merge/split not propagated | Stale supplier references |

### PurchaseVerify

| Limitation | Impact |
|------------|--------|
| Three-way match skeleton only | Full 3-way matching not implemented |
| No automatic credit memo matching | Manual matching required |
| Invoice-PO matching not bidirectional | GRN→Invoice matching only |

---

## UX Limitations

### Dashboard

| Limitation | Impact |
|------------|--------|
| No real-time updates | Manual refresh required |
| Limited customization | Fixed KPI widgets |
| No export to Excel/PDF | Screenshot only |
| No drill-through from KPI | Separate navigation |

### Shipment/GRN Workspace

| Limitation | Impact |
|------------|--------|
| No inline line editing | Modal for each line |
| No bulk line operations | One-by-one |
| Revision diff not visual | JSON comparison only |
| No split-screen for carrier vs buyer | Sequential tabs |

### Inspection Workspace

| Limitation | Impact |
|------------|--------|
| No photo annotation | Cannot mark defects on photos |
| No voice notes | Text only |
| Defect library not searchable | Scroll list |

### Evidence Workspace

| Limitation | Impact |
|------------|--------|
| No side-by-side document/evidence | Sequential views |
| No OCR confidence heatmap | Text only |
| Mapping review not visual | Table only |

---

## Security Limitations

| Limitation | Risk | Mitigation |
|------------|------|------------|
| **No field-level encryption** | PII in DB readable by DBA | App-layer encryption (Phase 11) |
| **Audit logs not tamper-proof** | Admin could modify | WORM storage, blockchain anchor (Phase 11) |
| **No data loss prevention** | Sensitive data export | DLP policies (Phase 11) |
| **Session fixation possible** | Token reuse | Rotate tokens on privilege change |
| **No IP allowlisting** | Credential stuffing | WAF rules, rate limiting |
| **No hardware key support** | 2FA only via TOTP | WebAuthn planned |

---

## Compliance Limitations

| Standard | Gap | Planned |
|----------|-----|---------|
| **SOX** | No automated control testing | Control testing framework (Phase 11) |
| **GDPR** | Right to erasure not automated | Data deletion API (Phase 11) |
| **ISO 27001** | Risk assessment not automated | GRC integration (Phase 11) |

---

## Platform Limitations

| Area | Limitation |
|------|------------|
| **Browser Support** | Chrome/Edge/Firefox/Safari (last 2 versions). No IE11. |
| **Mobile** | Responsive web only. No native app. |
| **Offline** | No offline capability. Requires network. |
| **Accessibility** | WCAG 2.1 AA partial. Some modals not keyboard accessible. |
| **Localization** | English only. No i18n framework yet. |
| **Time Zones** | UTC storage. User TZ conversion in UI only. |

---

## Deprecated / Removed

| Feature | Status | Replacement |
|---------|--------|-------------|
| N/A | Initial release | N/A |

---

## Roadmap: Phase 11 Priorities

1. **ML-based document classification** - Reduce manual review by 60%
2. **Carrier API adapter framework** - FedEx, UPS, DHL, USPS integrations
3. **Advanced workflow engine** - Delegation, escalation, SLA timers
4. **Async event-driven architecture** - Resilience, scalability
5. **Native mobile app** - Inspection, acceptance, approvals
6. **Field-level encryption** - Enhanced PII protection
7. **Automated compliance testing** - SOX/GDPR automation
8. **Multi-tenant sharding** - Horizontal scaling
9. **Supplier/carrier portals** - Self-service evidence submission
10. **Contract financial management** - Service contract spend tracking

---

## Reporting Issues

Found a limitation not listed here? Report via:
- GitHub Issues: `github.com/invoicetruth/invoicetruth/issues`
- Security: `security@invoicetruth.com`
- Internal: `#deliveryproof-support` Slack channel

---

*Last Updated: 2026-12-09*
*Version: 0.10.0*
*Next Review: 2027-03-09*